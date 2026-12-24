param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("install", "run", "stop")]
    [string]$Action
)

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$EnvPath = Join-Path $ProjectRoot ".env"
$ComposePath = Join-Path $ProjectRoot "compose.yaml"

function Invoke-Compose {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Arguments)
    Push-Location $ProjectRoot
    try {
        & docker compose -f $ComposePath @Arguments
        if ($LASTEXITCODE -ne 0) { throw "docker compose failed with exit code $LASTEXITCODE" }
    }
    finally { Pop-Location }
}

function Test-Docker {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        throw "Docker Desktop is required. Install and start it, then retry."
    }
    & docker compose version *> $null
    if ($LASTEXITCODE -ne 0) { throw "Docker Compose v2 ('docker compose') is required." }
    & docker info *> $null
    if ($LASTEXITCODE -ne 0) { throw "Docker is installed, but its engine is not running or accessible." }
}

function Test-Node {
    $script:NpmCommand = if ($env:OS -eq "Windows_NT") { "npm.cmd" } else { "npm" }
    if (-not (Get-Command node -ErrorAction SilentlyContinue) -or -not (Get-Command $script:NpmCommand -ErrorAction SilentlyContinue)) {
        throw "Node.js 20.9 or newer with npm is required. Install the current Node.js LTS release, then retry."
    }
    & node -e 'const [major, minor] = process.versions.node.split(".").map(Number); process.exit(major > 20 || (major === 20 && minor >= 9) ? 0 : 1)'
    if ($LASTEXITCODE -ne 0) { throw "Node.js 20.9 or newer is required by Next.js 16." }
}

function Get-EnvValue {
    param([string]$Name)
    $prefix = "$Name="
    $line = Get-Content -LiteralPath $EnvPath | Where-Object { $_.StartsWith($prefix, [StringComparison]::Ordinal) } | Select-Object -First 1
    if ($null -eq $line) { return "" }
    return $line.Substring($prefix.Length).Trim()
}

function Set-EnvValue {
    param([string]$Name, [string]$Value)
    $prefix = "$Name="
    $lines = [System.Collections.Generic.List[string]]::new()
    $written = $false
    foreach ($line in (Get-Content -LiteralPath $EnvPath)) {
        if ($line.StartsWith($prefix, [StringComparison]::Ordinal)) {
            if (-not $written) {
                $lines.Add("$prefix$Value")
                $written = $true
            }
        }
        else { $lines.Add($line) }
    }
    if (-not $written) { $lines.Add("$prefix$Value") }
    [System.IO.File]::WriteAllLines($EnvPath, $lines.ToArray(), [System.Text.UTF8Encoding]::new($false))
}

function Ensure-Environment {
    if (-not (Test-Path -LiteralPath $EnvPath)) {
        Copy-Item -LiteralPath (Join-Path $ProjectRoot ".env.example") -Destination $EnvPath
        Write-Host "Created .env from .env.example."
    }

    $keys = Get-EnvValue "API_KEYS"
    if ([string]::IsNullOrWhiteSpace($keys) -or $keys -in @("[]", "null", "none")) {
        $bytes = New-Object byte[] 32
        $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
        try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
        $keys = ([BitConverter]::ToString($bytes)).Replace("-", "").ToLowerInvariant()
        Set-EnvValue "API_KEYS" $keys
        Write-Host "Generated a private API key and saved it in .env."
    }

    $primary = ($keys -split ",", 2)[0].Trim().Trim([char[]]@('"', "'", '[', ']'))
    if ([string]::IsNullOrWhiteSpace($primary)) { throw "API_KEYS must contain at least one key." }
    Set-EnvValue "AGENT_API_KEY" $primary
}

try {
    Test-Docker
    Test-Node
    switch ($Action) {
        "install" {
            Ensure-Environment
            Write-Host "Installing frontend dependencies and creating a production build."
            Push-Location (Join-Path $ProjectRoot "frontend")
            try {
                & $script:NpmCommand ci --no-audit --no-fund
                if ($LASTEXITCODE -ne 0) { throw "npm ci failed with exit code $LASTEXITCODE" }
                & $script:NpmCommand run build
                if ($LASTEXITCODE -ne 0) { throw "Frontend build failed with exit code $LASTEXITCODE" }
            }
            finally { Pop-Location }
            Write-Host "Building the API image and installing Python dependencies."
            Invoke-Compose -Arguments @("build", "api")
            Write-Host "Before chat requests can succeed, install these Ollama models on the host:"
            Write-Host "  ollama pull llama3"
            Write-Host "  ollama pull nomic-embed-text"
            Write-Host "On Windows, Docker Desktop provides host.docker.internal automatically."
        }
        "run" {
            Ensure-Environment
            Invoke-Compose -Arguments @("up", "-d", "--build", "redis", "api")
            Write-Host "Waiting for the API to respond..."
            $health = $null
            for ($attempt = 0; $attempt -lt 90; $attempt++) {
                try {
                    $health = Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -TimeoutSec 8
                    break
                }
                catch { Start-Sleep -Seconds 2 }
            }
            if ($null -eq $health) {
                Invoke-Compose -Arguments @("logs", "--tail", "60", "api")
                throw "API did not become ready."
            }
            & node (Join-Path $ProjectRoot "scripts/frontend-manager.mjs") start
            if ($LASTEXITCODE -ne 0) { throw "Frontend did not become ready." }
            Write-Host "Frontend: http://localhost:3000"
            Write-Host "API:      http://localhost:8000"
            Write-Host "API health: $($health | ConvertTo-Json -Compress)"
            if ($health.status -ne "ok") { Write-Warning "API is running but degraded. Check Ollama reachability and both required models." }
        }
        "stop" {
            & node (Join-Path $ProjectRoot "scripts/frontend-manager.mjs") stop
            if ($LASTEXITCODE -ne 0) { throw "Could not stop the frontend server." }
            Invoke-Compose -Arguments @("down")
            Write-Host "Platform stopped. Persistent Redis and FAISS volumes were kept."
        }
    }
}
catch {
    Write-Error $_
    exit 1
}
