# DevOps Status Monitor

[![CI/CD Pipeline](https://github.com/andhony07/devops-status-monitor/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/andhony07/devops-status-monitor/actions/workflows/ci-cd.yml)

A beginner-friendly **DevOps Status Monitor** web application built with **Python 3**, **Flask**, **HTML5**, and **CSS3**, containerized with **Docker** and **Docker Compose**.

This project demonstrates core Docker concepts for an internship submission:

- Writing a clean, non-root `Dockerfile` with a lightweight Python base image
- Building and running Docker images and containers
- Using a custom Docker bridge network
- Persisting application data with a named Docker volume mounted at `/app/data`
- Orchestrating a service with `compose.yaml`, restart policy, and container health check
- Publishing an image to Docker Hub and versioning source code on GitHub

---

## Project Overview

The dashboard displays **real, measured runtime information** from the running Flask process—no simulated CPU/memory numbers:

- Application operational status indicator
- Server health status and data-storage writability check
- Application start time (UTC) and live uptime
- Runtime metadata (hostname/container ID, OS, Python version, process PID)
- API endpoint health overview (`/`, `/health`, `/api/status`)
- Persisted request and startup counters saved to `/app/data/status_log.json`
- Recent recorded events table for verifying persistence across container restarts

---

## Technology Stack

- **Backend:** Python 3.12, Flask 3.1.0
- **Frontend:** HTML5, CSS3 (modern dark theme, responsive layout)
- **Containerization:** Docker, Docker Compose
- **Storage:** JSON file (`status_log.json`) stored in a named Docker volume

---

## Project Structure

```text
devops-status-monitor/
├── .github/
│   └── workflows/
│       └── ci-cd.yml       # GitHub Actions CI/CD workflow
├── app/
│   ├── app.py              # Flask backend, routes, and persistent JSON logger
│   ├── templates/
│   │   └── index.html      # Dark-themed responsive monitoring dashboard
│   └── static/
│       └── style.css       # Dashboard styling and mobile breakpoints
├── data/
│   └── .gitkeep            # Keeps data/ tracked locally (runtime JSON is ignored)
├── tests/
│   └── test_app.py         # Automated pytest suite using isolated temp storage
├── Dockerfile              # Lightweight non-root container image definition
├── compose.yaml            # Docker Compose service, volume, network, health check
├── requirements.txt        # Pinned production Python dependencies
├── requirements-dev.txt    # Development & testing dependencies (includes pytest)
├── .dockerignore           # Files excluded from the Docker build context
├── .gitignore              # Files excluded from Git version control
└── README.md               # Project documentation and PowerShell commands
```

---

## Prerequisites

Install these tools on Windows before running the project:

- [Python 3.10+](https://www.python.org/downloads/) (for running locally without Docker)
- [Docker Desktop for Windows](https://www.docker.com/products/docker-desktop/) (includes Docker CLI and Docker Compose v2)
- [Git](https://git-scm.com/download/win) (for GitHub repository setup)

Verify installations in Windows PowerShell:

```powershell
python --version
docker --version
docker compose version
git --version
```

---

## Installation Instructions

Open Windows PowerShell and move into the project directory:

```powershell
cd e:\Projects\devops-status-monitor
```

Create and activate a Python virtual environment, then install dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

> **Note:** If PowerShell blocks script activation, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` and retry activating `.venv`.

---

## Running Locally (Without Docker)

With your virtual environment active:

```powershell
python app\app.py
```

The server listens on `0.0.0.0:5000`. Open your browser at:

- Dashboard: `http://localhost:5000/`
- Health check: `http://localhost:5000/health`
- Status API: `http://localhost:5000/api/status`

When running locally, monitoring data is stored in `e:\Projects\devops-status-monitor\data\status_log.json`.

Press `Ctrl + C` to stop the local server.

---

## Building a Docker Image

From the project root in Windows PowerShell:

```powershell
docker build -t devops-status-monitor .
```

Verify the newly built image:

```powershell
docker images devops-status-monitor
```

---

## Running a Docker Container

Create a custom bridge network and a named volume first (recommended for standalone `docker run`):

```powershell
docker network create devops-status-monitor-net
docker volume create devops-status-monitor-data
```

Start the container:

```powershell
docker run -d `
  --name devops-status-monitor `
  -p 5000:5000 `
  --network devops-status-monitor-net `
  -v devops-status-monitor-data:/app/data `
  --restart unless-stopped `
  devops-status-monitor
```

Check running container status and logs:

```powershell
docker ps
docker logs devops-status-monitor
```

Stop and remove the standalone container when finished:

```powershell
docker stop devops-status-monitor
docker rm devops-status-monitor
```

---

## Docker Networking

In `compose.yaml`, the application connects to a custom Docker bridge network named `devops-status-monitor-net`.

Why use a custom bridge network instead of the default bridge?

- **Container DNS resolution:** Other services attached to the same network can reach this service by name (`web` or `devops-status-monitor`).
- **Isolation:** Traffic is separated from unrelated containers running on the default bridge network.

Inspect the network in Windows PowerShell:

```powershell
docker network ls
docker network inspect devops-status-monitor-net
```

---

## Docker Volumes and Persistence Testing

The application writes real counters (`app_starts`, `dashboard_views`, `health_checks`, `status_requests`, and `recent_events`) to `/app/data/status_log.json`.

In `compose.yaml`, the named volume `devops-status-monitor-data` is mounted at `/app/data`.

### Step-by-Step Persistence Test (PowerShell)

1. Start the application with Docker Compose:

   ```powershell
   docker compose up --build -d
   ```

2. Open `http://localhost:5000/` in your browser and refresh 3–4 times. Note the **Persisted Requests** and **App Starts** counts.

3. Check the JSON file inside the container:

   ```powershell
   docker exec devops-status-monitor cat /app/data/status_log.json
   ```

4. Stop and remove the container (**do not** add `-v`, so the named volume is kept):

   ```powershell
   docker compose down
   ```

5. Start the application again:

   ```powershell
   docker compose up -d
   ```

6. Refresh `http://localhost:5000/`. You will see:
   - Previous request counts and event history are **preserved**.
   - **App Starts** incremented by `1`, confirming a new container instance read the existing volume data.

To inspect the named volume metadata:

```powershell
docker volume ls
docker volume inspect devops-status-monitor-data
```

---

## Docker Compose Commands

Run these from the project root in Windows PowerShell:

```powershell
# Build image and start service in the background
docker compose up --build -d

# View running service and health status
docker compose ps

# Follow live logs
docker compose logs -f

# Stop and remove containers & network (keeps persisted volume)
docker compose down

# Stop and remove containers, network, AND persisted volume (full reset)
docker compose down -v
```

Check the container health check result directly:

```powershell
docker inspect --format='{{json .State.Health}}' devops-status-monitor
```

---

## Testing Application Endpoints

With the app running locally or in Docker, test each endpoint in Windows PowerShell:

```powershell
# 1. Test health endpoint
Invoke-RestMethod -Uri "http://localhost:5000/health" | ConvertTo-Json -Depth 4

# 2. Test full status API endpoint
Invoke-RestMethod -Uri "http://localhost:5000/api/status" | ConvertTo-Json -Depth 5

# 3. Verify HTTP 200 status on dashboard
(Invoke-WebRequest -Uri "http://localhost:5000/" -UseBasicParsing).StatusCode
```

You can also use `curl.exe` on Windows:

```powershell
curl.exe -i http://localhost:5000/health
curl.exe -i http://localhost:5000/api/status
```

---

## Docker Hub Image Publishing Instructions

Replace `<your-dockerhub-username>` with your actual Docker Hub username.

1. Log in to Docker Hub:

   ```powershell
   docker login
   ```

2. Tag the local image for Docker Hub:

   ```powershell
   docker tag devops-status-monitor <your-dockerhub-username>/devops-status-monitor:1.0.0
   docker tag devops-status-monitor <your-dockerhub-username>/devops-status-monitor:latest
   ```

3. Push the tagged images:

   ```powershell
   docker push <your-dockerhub-username>/devops-status-monitor:1.0.0
   docker push <your-dockerhub-username>/devops-status-monitor:latest
   ```

4. Anyone can then pull and run your published image with:

   ```powershell
   docker pull <your-dockerhub-username>/devops-status-monitor:latest
   docker run -d -p 5000:5000 -v devops-status-monitor-data:/app/data <your-dockerhub-username>/devops-status-monitor:latest
   ```

---

## GitHub Repository Setup

Replace `<your-github-username>` with your actual GitHub username.

1. Create an empty repository named `devops-status-monitor` on GitHub (without README or `.gitignore`).

2. Initialize Git locally and commit your files:

   ```powershell
   git init
   git add .
   git commit -m "Initial commit: DevOps Status Monitor with Docker and Compose"
   ```

3. Link the remote repository and push:

   ```powershell
   git branch -M main
   git remote add origin https://github.com/<your-github-username>/devops-status-monitor.git
   git push -u origin main
   ```

---

## Continuous Integration and Continuous Deployment (CI/CD)

This repository includes a **GitHub Actions** workflow defined at:

```text
.github/workflows/ci-cd.yml
```

The workflow runs automatically on:

- **Pushes to `main`**
- **Pull requests targeting `main`**

### Pipeline Stages

1. **Repository Checkout:** Checks out the source code with `actions/checkout@v4`.
2. **Python 3.12 Setup:** Configures Python `3.12` with `actions/setup-python@v5` and caches pip downloads using `requirements-dev.txt`.
3. **Dependency Installation:** Installs both production and development dependencies from `requirements-dev.txt` (which includes `-r requirements.txt` and `pytest==9.1.1`).
4. **Automated Testing:** Runs the pytest suite (`python -m pytest -v`) against isolated temporary storage (`tmp_path`).
5. **Docker Image Build:** Sets up Docker Buildx (`docker/setup-buildx-action@v3`) and builds the existing `Dockerfile` as `devops-status-monitor:ci`.
6. **Docker Container Startup:** Launches a temporary test container (`devops-status-monitor-ci`) publishing port `5000:5000`.
7. **Health Endpoint Verification:** Polls `http://127.0.0.1:5000/health` with retries (up to 15 attempts, 2-second interval), verifying HTTP `200` and a JSON payload containing `"status": "healthy"`. If all retries fail, container logs are printed and the workflow fails.
8. **Container Cleanup:** Always removes the temporary test container (`if: always()`), whether the health check passes or fails.
9. **Docker Hub Authentication and Image Publishing:** Authenticates with `docker/login-action@v3`, tags the verified image as `andhony07/devops-status-monitor:latest`, and pushes it to Docker Hub.

> **Publishing Gate:** Docker Hub authentication and image publishing run **only after** all tests and container health checks succeed **and** the event is a push to `main` (`if: success() && github.event_name == 'push' && github.ref == 'refs/heads/main'`). Pull requests skip login and publishing.

### Required GitHub Repository Secrets

Before running the publish stage, configure these secrets in your GitHub repository under **Settings → Secrets and variables → Actions → New repository secret**:

- `DOCKERHUB_USERNAME` — Your Docker Hub username.
- `DOCKERHUB_TOKEN` — A Docker Hub personal access token with write/push access.

Never commit credentials or access tokens to the repository.

### Running Tests Locally

With your virtual environment activated, install the development requirements and run pytest:

```powershell
pip install -r requirements-dev.txt
python -m pytest -v
```

The test suite uses Flask's built-in test client and pytest's `tmp_path` fixture, so it does not require a running Docker container and does not modify `data/status_log.json`.

### Inspecting GitHub Actions Runs and Logs

1. Open `https://github.com/andhony07/devops-status-monitor/actions` in your browser (or click the **CI/CD Pipeline** badge at the top of this README).
2. Select **CI/CD Pipeline** from the workflows list on the left.
3. Click any workflow run to view its status and trigger event (`push` or `pull_request`).
4. Select the **Test, Verify Container & Publish** job to expand individual steps (pytest output, Docker build output, `/health` retry attempts, container logs on failure, and publishing status).

> **Note:** The CI/CD workflow file has been configured in the repository; push changes to GitHub with the required secrets configured to trigger and verify live workflow runs and Docker Hub publishing.

---

## Known Limitations & Beginner Notes

- **Development WSGI server:** `app/app.py` runs Flask's built-in server so the exact same command works on both Windows and Linux containers without extra dependencies. For high-traffic production workloads, consider using a production WSGI server such as Gunicorn (Linux) or Waitress (Windows/Linux).
- **JSON file storage:** Persisting counters to a JSON file is ideal for demonstrating Docker volumes without adding a database. For multi-container horizontal scaling, replace it with a shared database or key-value store.
