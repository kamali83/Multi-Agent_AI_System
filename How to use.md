# How to Use the Multi-Agent AI Platform

This guide explains how to install, start, check, and stop the platform on Windows, macOS, and Linux. The platform runs the web dashboard on your computer and runs the API and Redis in Docker.

## Before you start

Install these applications first:

1. **Docker Desktop** on Windows or macOS, or **Docker Engine** on Linux. Make sure Docker is running and that `docker compose` (Compose v2) is available.
2. **Node.js 20.9 or newer**, including npm. The current Node.js LTS release is recommended.
3. **Ollama** on your computer. The AI model files are separate downloads; install the models in step 3 below.

Keep the project folder in a location your account can read and write. Do not share your `.env` file: the installer creates a private API key there.

## 1. Install the Ollama models

Open a terminal (PowerShell on Windows, Terminal on macOS, or a terminal on Linux) and run:

```sh
ollama pull llama3
ollama pull nomic-embed-text
```

These downloads can take a while. Check that both models are present:

```sh
ollama list
```

Ollama must be running when you use the platform. Its app normally starts the service for you. You can check it at `http://localhost:11434`.

## 2. Install project dependencies

Run the installer from the matching folder. It installs the locked frontend packages, builds the frontend, and builds the API container. It also creates `.env` and a private API key if they do not already exist.

### Windows

1. Start Docker Desktop and wait for it to say that the engine is running.
2. Open the project folder in File Explorer.
3. Open the `Windows` folder.
4. Double-click **Install-Dependencies.bat** and wait for it to finish. The window pauses at the end so you can read any error message.

If Windows blocks the script, open PowerShell in the project folder and run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Windows\Install-Dependencies.ps1
```

### macOS

1. Start Docker Desktop and wait until it is ready.
2. Open Terminal and change to the project folder. For example:

   ```sh
   cd "/path/to/Multi-Agent_AI_System"
   ```

3. Run the installer:

   ```sh
   ./macOS/install-dependencies.sh
   ```

   You can also double-click `macOS/Install-Dependencies.command` in Finder. If macOS does not open it, right-click the file, choose **Open**, and confirm.

### Linux

1. Start Docker and confirm your account can run Docker commands.
2. Open a terminal in the project folder.
3. Run:

   ```sh
   ./Linux/install-dependencies.sh
   ```

   If the executable permission was lost when copying the project, run `chmod +x Linux/*.sh` once, then retry. If Docker requires `sudo` on your system, configure Docker access for your user or run the launcher with the permissions your system requires.

## 3. Start the platform

Start Docker Desktop/Engine and Ollama first, then start the platform using its Run launcher.

### Windows

Double-click `Windows/Run.bat`. Or, from PowerShell in the project folder, run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Windows\Run.ps1
```

### macOS

From Terminal in the project folder, run:

```sh
./macOS/run.sh
```

Alternatively, double-click `macOS/Run.command` in Finder.

### Linux

From a terminal in the project folder, run:

```sh
./Linux/run.sh
```

When startup finishes, open **http://localhost:3000** in your browser. The API health endpoint is **http://localhost:8000/health**.

On Linux, Docker must be able to reach Ollama on the host. If health says Ollama is unreachable, configure Ollama to listen on an address reachable from the Docker bridge (commonly `0.0.0.0:11434`) and allow access from Docker in your host firewall. Do not expose that port to untrusted networks.

## 4. Check that it is ready

Open `http://localhost:8000/health` in a browser. A healthy response reports `"status":"ok"`. If it reports `"status":"degraded"`, the services may still be running, but chat can fail until the reported dependency is fixed. Check that:

1. Docker is running.
2. Ollama is running and both `llama3` and `nomic-embed-text` appear in `ollama list`.
3. On Linux, Ollama is reachable from Docker as described above.
4. The API container logs contain no startup errors. You can inspect them with `docker compose logs --tail 60 api` from the project folder.

The dashboard and API need to remain running while you use the app.

## 5. Stop the platform

Use the Stop launcher. It stops the dashboard, API, and Redis containers. Stored Redis and retrieval data are kept for the next run.

### Windows

Double-click `Windows/Stop.bat`, or run in PowerShell from the project folder:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Windows\Stop.ps1
```

### macOS

Run `./macOS/stop.sh` in Terminal, or double-click `macOS/Stop.command`.

### Linux

Run `./Linux/stop.sh` in a terminal.

The Stop launcher needs Docker running so it can shut down the containers cleanly. You may leave Ollama running for other applications; stop it separately using its app or service controls if you want.

## Common questions

### The browser cannot open the dashboard

Run the platform launcher again and check that it reports the frontend at `http://localhost:3000`. Make sure another application is not already using port 3000.

### The API does not become ready

Check Docker Desktop/Engine, then inspect the API logs with `docker compose logs --tail 60 api`. Ensure port 8000 is available. If the logs mention Ollama or models, follow the readiness steps above.

### I changed configuration or the API key

The installer creates `.env` in the project root and synchronizes the dashboard key. Keep this file private. After changing it, stop and start the platform again. Do not commit `.env` or paste its API key into chat or support requests.

### I want to install again

Run the same Install Dependencies launcher again. It uses `npm ci` to install the versions recorded in the lockfile and rebuilds the services.

## Launcher reference

| System | Install dependencies | Start | Stop |
| --- | --- | --- | --- |
| Windows | `Windows/Install-Dependencies.bat` | `Windows/Run.bat` | `Windows/Stop.bat` |
| macOS | `macOS/install-dependencies.sh` or `Install-Dependencies.command` | `macOS/run.sh` or `Run.command` | `macOS/stop.sh` or `Stop.command` |
| Linux | `Linux/install-dependencies.sh` | `Linux/run.sh` | `Linux/stop.sh` |
