#!/usr/bin/env bash
set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd)"
ENV_FILE="$PROJECT_ROOT/.env"
PLATFORM="$(uname -s)"

compose() {
  if [[ "$PLATFORM" == Linux* ]]; then
    docker compose -f "$PROJECT_ROOT/compose.yaml" \
      -f "$PROJECT_ROOT/compose.linux.yaml" "$@"
  else
    docker compose -f "$PROJECT_ROOT/compose.yaml" "$@"
  fi
}

read_env() {
  local name="$1"
  awk -v name="$name" 'index($0, name "=") == 1 { value=substr($0, length(name)+2) } END { print value }' "$ENV_FILE"
}

write_env() {
  local name="$1" value="$2" temp_file
  temp_file="$(mktemp "$PROJECT_ROOT/.env.XXXXXX")"
  awk -v name="$name" -v value="$value" '
    BEGIN { written=0 }
    index($0, name "=") == 1 {
      if (!written) { print name "=" value; written=1 }
      next
    }
    { print }
    END { if (!written) print name "=" value }
  ' "$ENV_FILE" > "$temp_file"
  chmod 600 "$temp_file"
  mv -f "$temp_file" "$ENV_FILE"
}

check_docker() {
  if ! command -v docker >/dev/null 2>&1; then
    echo "Docker is required. Install Docker Desktop (macOS) or Docker Engine (Linux), then retry." >&2
    return 1
  fi
  docker compose version >/dev/null 2>&1 || {
    echo "Docker Compose v2 is required (the 'docker compose' command)." >&2
    return 1
  }
  docker info >/dev/null 2>&1 || {
    echo "Docker is installed but its engine is not running or is not accessible." >&2
    return 1
  }
}

check_node() {
  command -v node >/dev/null 2>&1 || {
    echo "Node.js 20.9 or newer is required. Install the current Node.js LTS release, then retry." >&2
    return 1
  }
  command -v npm >/dev/null 2>&1 || {
    echo "npm is required and normally ships with Node.js." >&2
    return 1
  }
  node -e 'const [major, minor] = process.versions.node.split(".").map(Number); process.exit(major > 20 || (major === 20 && minor >= 9) ? 0 : 1)' || {
    echo "Node.js 20.9 or newer is required by Next.js 16." >&2
    return 1
  }
}

ensure_env() {
  if [[ ! -f "$ENV_FILE" ]]; then
    cp "$PROJECT_ROOT/.env.example" "$ENV_FILE"
    chmod 600 "$ENV_FILE"
    echo "Created .env from .env.example."
  fi

  local keys primary
  keys="$(read_env API_KEYS)"
  case "$(printf '%s' "$keys" | tr -d '[:space:]')" in
    ""|"[]"|"null"|"none")
      if ! command -v openssl >/dev/null 2>&1; then
        echo "OpenSSL is required to generate a local API key." >&2
        return 1
      fi
      keys="$(openssl rand -hex 32)"
      write_env API_KEYS "$keys"
      echo "Generated a private API key and saved it in .env."
      ;;
  esac

  # Accept either the documented comma-separated form or a JSON string array.
  primary="${keys#\[}"
  primary="${primary%\]}"
  primary="${primary%%,*}"
  primary="$(printf '%s' "$primary" | tr -d '"[:space:]')"
  if [[ -z "$primary" ]]; then
    echo "API_KEYS must contain at least one non-empty key." >&2
    return 1
  fi
  write_env AGENT_API_KEY "$primary"
}

install_dependencies() {
  check_docker
  check_node
  ensure_env
  echo "Installing the locked frontend dependencies and creating a production build."
  (cd "$PROJECT_ROOT/frontend" && npm ci --no-audit --no-fund && npm run build)
  echo "Building the API image and installing Python dependencies."
  compose build api
  cat <<'EOF'
Project dependencies are installed. Before chat requests can succeed, install the configured Ollama models:
  ollama pull llama3
  ollama pull nomic-embed-text

On Linux, Ollama must listen on an address reachable from Docker (for example OLLAMA_HOST=0.0.0.0:11434); restrict host firewall access to the Docker bridge.
EOF
}

run_platform() {
  check_docker
  check_node
  ensure_env
  compose up -d --build redis api
  echo "Waiting for the API to respond..."
  local attempt health=""
  for attempt in {1..90}; do
    health="$(curl --silent --fail --max-time 8 http://127.0.0.1:8000/health 2>/dev/null || true)"
    if [[ -n "$health" ]]; then break; fi
    sleep 2
  done
  if [[ -z "$health" ]]; then
    echo "The API did not become ready. Recent container logs:" >&2
    compose logs --tail 60 api >&2 || true
    return 1
  fi
  node "$PROJECT_ROOT/scripts/frontend-manager.mjs" start
  echo "Frontend: http://localhost:3000"
  echo "API:      http://localhost:8000"
  echo "API health: ${health:-unavailable}"
  if [[ "$health" == *'"status":"degraded"'* || "$health" == *'"status": "degraded"'* ]]; then
    echo "The services are running, but API health is degraded. Check Redis, API_KEYS, Ollama reachability, and the two required models."
  fi
}

stop_platform() {
  check_docker
  check_node
  node "$PROJECT_ROOT/scripts/frontend-manager.mjs" stop
  compose down
  echo "Platform stopped. Persistent Redis and FAISS volumes were kept."
}

case "${1:-}" in
  install) install_dependencies ;;
  run) run_platform ;;
  stop) stop_platform ;;
  *) echo "Usage: $0 {install|run|stop}" >&2; exit 2 ;;
esac
