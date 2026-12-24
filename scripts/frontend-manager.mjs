import { spawn, spawnSync } from "node:child_process";
import { openSync, readFileSync, writeFileSync, mkdirSync, existsSync, unlinkSync, closeSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const scriptDir = dirname(fileURLToPath(import.meta.url));
const projectRoot = resolve(scriptDir, "..");
const managerPath = resolve(scriptDir, "frontend-manager.mjs");
const standaloneDir = resolve(projectRoot, "frontend", ".next", "standalone");
const serverPath = resolve(standaloneDir, "server.js");
const stateDir = resolve(projectRoot, "workspace");
const pidPath = resolve(stateDir, "frontend.pid");
const logPath = resolve(stateDir, "frontend.log");

function readEnv(name) {
  const envPath = resolve(projectRoot, ".env");
  if (!existsSync(envPath)) throw new Error(".env is missing. Run Install Dependencies first.");
  const prefix = `${name}=`;
  const line = readFileSync(envPath, "utf8").split(/\r?\n/).find((item) => item.startsWith(prefix));
  return line ? line.slice(prefix.length).trim() : "";
}

function apiKey() {
  const explicit = readEnv("AGENT_API_KEY");
  if (explicit) return explicit;
  const configured = readEnv("API_KEYS");
  try {
    const list = JSON.parse(configured);
    if (Array.isArray(list)) return String(list[0] ?? "").trim();
  } catch {
    // The documented fallback format is a comma-separated key list.
  }
  return configured.split(",", 1)[0].trim();
}

function readPid() {
  if (!existsSync(pidPath)) return null;
  try {
    const value = JSON.parse(readFileSync(pidPath, "utf8"));
    return Number.isInteger(value.pid) && value.pid > 0 ? value.pid : null;
  } catch {
    return null;
  }
}

function processIsOurs(pid) {
  const command = process.platform === "win32"
    ? spawnSync("powershell.exe", ["-NoProfile", "-Command", `$p=Get-CimInstance Win32_Process -Filter 'ProcessId=${pid}'; if ($p) { $p.CommandLine }`], { encoding: "utf8", timeout: 5000 })
    : spawnSync("ps", ["-p", String(pid), "-o", "command="], { encoding: "utf8", timeout: 5000 });
  return command.status === 0 && command.stdout.includes(managerPath) && command.stdout.includes("serve");
}

function processExists(pid) {
  try {
    process.kill(pid, 0);
    return true;
  } catch {
    return false;
  }
}

function removePidFile() {
  if (existsSync(pidPath)) unlinkSync(pidPath);
}

async function waitForFrontend(pid, timeoutMs = 30_000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (!processExists(pid) || !processIsOurs(pid)) return false;
    try {
      const response = await fetch("http://127.0.0.1:3000/", { signal: AbortSignal.timeout(1500) });
      if (response.ok) return true;
    } catch {
      // The Next.js server is still starting.
    }
    await new Promise((resolveDelay) => setTimeout(resolveDelay, 500));
  }
  return false;
}

async function start() {
  if (!existsSync(serverPath)) {
    throw new Error("Production frontend is missing. Run Install Dependencies to install npm packages and build it.");
  }
  const key = apiKey();
  if (!key || key === "[]") throw new Error("API_KEYS is empty. Run Install Dependencies to configure authentication.");

  const oldPid = readPid();
  if (oldPid && processExists(oldPid) && processIsOurs(oldPid)) {
    if (await waitForFrontend(oldPid, 3000)) {
      console.log("Frontend is already running at http://localhost:3000");
      return;
    }
    throw new Error(`Frontend process ${oldPid} exists but is not responding. Inspect ${logPath}.`);
  }
  removePidFile();

  mkdirSync(stateDir, { recursive: true });
  const logFd = openSync(logPath, "a");
  const child = spawn(process.execPath, [managerPath, "serve"], {
    cwd: projectRoot,
    detached: true,
    stdio: ["ignore", logFd, logFd],
    env: {
      ...process.env,
      NODE_ENV: "production",
      HOSTNAME: "127.0.0.1",
      PORT: "3000",
      AGENT_API_URL: "http://127.0.0.1:8000",
      AGENT_API_KEY: key,
      NEXT_TELEMETRY_DISABLED: "1",
      MULTI_AGENT_FRONTEND_ROOT: projectRoot,
    },
  });
  closeSync(logFd);
  if (!child.pid) throw new Error("Could not start the frontend server process.");
  child.unref();
  writeFileSync(pidPath, JSON.stringify({ pid: child.pid, server: serverPath }) + "\n", { mode: 0o600 });

  if (!(await waitForFrontend(child.pid))) {
    if (processExists(child.pid) && processIsOurs(child.pid)) await terminate(child.pid);
    removePidFile();
    const logs = existsSync(logPath) ? readFileSync(logPath, "utf8").slice(-6000) : "No frontend log was created.";
    throw new Error(`Frontend did not become ready. Recent log output:\n${logs}`);
  }
  console.log("Frontend is ready at http://localhost:3000");
}

async function terminate(pid) {
  if (!processIsOurs(pid)) throw new Error(`Refusing to stop PID ${pid}: it is not this project's Next.js server.`);
  if (process.platform === "win32") {
    const result = spawnSync("taskkill.exe", ["/PID", String(pid), "/T", "/F"], { encoding: "utf8", timeout: 10000 });
    if (result.status !== 0 && processExists(pid)) throw new Error(result.stderr || "taskkill failed.");
    return;
  }
  try { process.kill(-pid, "SIGTERM"); } catch (error) {
    if (error.code !== "ESRCH") throw error;
  }
  const deadline = Date.now() + 5000;
  while (Date.now() < deadline && processExists(pid)) {
    await new Promise((resolveDelay) => setTimeout(resolveDelay, 100));
  }
  if (processExists(pid)) process.kill(-pid, "SIGKILL");
}

async function stop() {
  const pid = readPid();
  if (!pid || !processExists(pid)) {
    removePidFile();
    console.log("Frontend is already stopped.");
    return;
  }
  await terminate(pid);
  removePidFile();
  console.log("Frontend stopped.");
}

function serve() {
  if (process.env.MULTI_AGENT_FRONTEND_ROOT !== projectRoot) {
    throw new Error("Refusing to launch an unmanaged frontend supervisor.");
  }
  if (!existsSync(serverPath)) throw new Error("Standalone frontend server is missing.");
  const child = spawn(process.execPath, [serverPath], {
    cwd: standaloneDir,
    detached: false,
    stdio: "inherit",
    env: process.env,
  });
  let stopping = false;
  const shutdown = () => {
    if (stopping) return;
    stopping = true;
    if (child.exitCode === null) child.kill("SIGTERM");
  };
  process.on("SIGTERM", shutdown);
  process.on("SIGINT", shutdown);
  child.on("error", (error) => {
    console.error(error.message);
    process.exitCode = 1;
  });
  child.on("exit", (code) => {
    process.exitCode = code ?? 1;
  });
}

const action = process.argv[2];
try {
  if (action === "start") await start();
  else if (action === "stop") await stop();
  else if (action === "serve") serve();
  else throw new Error("Usage: node scripts/frontend-manager.mjs {start|stop}");
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
