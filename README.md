# NetInfraX — Enterprise Network Infrastructure Management Platform

NetInfraX is a full-stack enterprise network infrastructure management, interactive diagramming, monitoring, asset/IPAM/VLAN governance, and troubleshooting platform.

## Architecture Overview

- **Frontend (`frontend/`)**: React 18 (strictly `.js` and `.jsx` files — no TypeScript or Next.js), Vite, Tailwind CSS, Shadcn-style UI primitives, React Router DOM, React Flow (`@xyflow/react`), Zustand, Axios, Lucide React, Dagre, `html-to-image`, `jspdf`, `qrcode.react`.
- **Backend (`backend/`)**: Python 3.12+, FastAPI, REST APIs + WebSockets (`/api/v1/ssh/ws/{session_id}`, `/api/v1/monitoring/ws`), SQLAlchemy 2.x, Alembic migrations, Pydantic v2, Celery + Redis, NetworkX, ReportLab (PDF), OpenPyXL (Excel), Prometheus `/metrics`.
- **Local Network Collector Agent (`collector/`)**: Standalone outbound-authenticated Python agent (`agent/main.py`) with durable SQLite offline buffering (`OfflineBufferQueue`), authorized CIDR/ICMP/DNS scanning, telemetry push, and optional vendor library extras (`netmiko`, `napalm`, `pysnmp`).
- **Infrastructure & DevOps (`infra/`, `docker-compose.yml`, `Jenkinsfile`, `tests/e2e/`)**:
  - Docker Compose stack: PostgreSQL 16, Redis 7, MinIO (`pgsty/minio` + `pgsty/mc`), Prometheus, Grafana Loki, Grafana, plus optional `--profile full` (`backend`, `celery-worker`, `celery-beat`, `frontend` Nginx) and `--profile collector`.
  - AWS Terraform IaC (`infra/terraform/`): VPC, subnets, security groups, EKS, ECR, RDS PostgreSQL, S3, Secrets Manager, ALB, Route 53, ACM, CloudWatch.
  - Kubernetes Kustomize base + staging/production overlays (`infra/k8s/`).
  - Ansible playbooks (`infra/ansible/`) for on-premises and collector host provisioning.
  - 22-stage CI/CD pipeline (`Jenkinsfile`), SonarQube config (`sonar-project.properties`), and Playwright E2E suite (`tests/e2e/`).

---

## Windows 10 / 11 Prerequisites

1. **Docker Desktop for Windows** (with WSL 2 backend enabled) and `docker compose` plugin.
   - Start Docker Desktop before running any `docker compose` commands.
2. **Python 3.11 / 3.12+** and **`uv`** (`https://docs.astral.sh/uv/`).
3. **Node.js 22+ / npm** (`https://nodejs.org/`).
4. **Git** (`https://git-scm.com/`).

---

## Quick Start on Windows (PowerShell)

### 1. Prepare Environment Secrets (`.env`)

Copy `.env.example` to `.env` (never commit `.env` to Git):

```powershell
Copy-Item .env.example .env
```

Generate cryptographically random keys for `JWT_SECRET_KEY` and `CREDENTIALS_ENCRYPTION_KEY`:

```powershell
backend\.venv\Scripts\python.exe -c "import secrets, cryptography.fernet as f; print('JWT_SECRET_KEY=' + secrets.token_urlsafe(48)); print('CREDENTIALS_ENCRYPTION_KEY=' + f.Fernet.generate_key().decode())"
```

Open `.env` and replace all `CHANGE_ME_*` placeholders (`JWT_SECRET_KEY`, `CREDENTIALS_ENCRYPTION_KEY`, `POSTGRES_PASSWORD`, `S3_ACCESS_KEY`/`S3_SECRET_KEY`, `GRAFANA_PASSWORD`, and keep `DATABASE_URL` password matching `POSTGRES_PASSWORD`).

---

### Option A — One-Command Full Docker Compose Stack

Build and start **PostgreSQL, Redis, MinIO (+ bucket init), Prometheus, Loki, Grafana, FastAPI Backend, Celery Worker, Celery Beat, and Nginx Frontend** in one command:

```powershell
docker compose --profile full up -d --build
```

Verify container health:

```powershell
docker compose --profile full ps
```

Optional containerized collector (`--profile collector`):

```powershell
docker compose --profile full --profile collector up -d --build
```

---

### Option B — Hybrid Local Development (Recommended While Coding)

#### 1. Start Infrastructure Containers (PostgreSQL, Redis, MinIO, Monitoring)

```powershell
docker compose up -d postgres redis minio minio-init prometheus loki grafana
docker compose ps
```

#### 2. Backend Setup, Alembic Migrations & FastAPI Server

```powershell
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

#### 3. Background Worker & Beat Scheduler (Separate Terminals on Windows)

Celery requires `--pool=solo` on Windows:

```powershell
cd backend
uv run celery -A app.tasks.worker.celery_app worker --pool=solo --loglevel=info
```

Scheduler terminal:

```powershell
cd backend
uv run celery -A app.tasks.worker.celery_app beat --loglevel=info -s celerybeat-schedule
```

#### 4. Frontend Setup & Vite Dev Server (Separate Terminal)

```powershell
cd frontend
npm install
npm run dev
```

#### 5. Optional Local Network Collector Agent (Separate Terminal)

1. Sign in to NetInfraX UI -> **Discovery & Operations -> Local Collectors -> Register Collector**.
2. Copy the generated `agent_identifier` and `plaintext_token` (shown once).
3. Run the collector locally inside your authorized network:

```powershell
cd collector
uv sync
$env:NETINFRAX_BACKEND_URL="http://localhost:8000/api/v1"
$env:NETINFRAX_COLLECTOR_ID="col-xxxxxxxxxx"
$env:NETINFRAX_COLLECTOR_TOKEN="nxc_xxxxxxxxxxxxxxxx"
$env:COLLECTOR_MODE="lab" # or "production" for authorized internal CIDR probes
uv run python -m agent.main
```

*(Append `$env:COLLECTOR_RUN_ONCE="1"` for a single heartbeat/poll/sync execution.)*

---

## Local Service URLs

All Docker Compose host ports in [`docker-compose.yml`](docker-compose.yml) are bound strictly to `127.0.0.1` loopback (matching Jenkins on `127.0.0.1:8080`) so local application, database, storage, and monitoring ports are not exposed on LAN or public network interfaces.

| Service | Local URL | Notes |
|---|---|---|
| **NetInfraX Web App (UI)** | `http://localhost:5173` | React SPA (Vite dev or Nginx in `--profile full`) |
| **FastAPI Swagger API Docs** | `http://localhost:8000/docs` | OpenAPI interactive docs |
| **Backend Health Endpoint** | `http://localhost:8000/api/v1/health` | Verifies PostgreSQL `SELECT 1` |
| **Prometheus Metrics** | `http://localhost:8000/metrics` | Raw FastAPI Prometheus scrape endpoint |
| **Prometheus UI** | `http://localhost:9090` | Targets & alert rule metrics |
| **Grafana** | `http://localhost:3000` | Login with `GRAFANA_USER` / `GRAFANA_PASSWORD` from `.env` |
| **MinIO Object Storage Console** | `http://localhost:9001` | Login with `S3_ACCESS_KEY` / `S3_SECRET_KEY` from `.env` |
| **Grafana Loki** | `http://localhost:3100/ready` | Centralized log ingestion endpoint |
| **SonarQube Community Build** | `http://127.0.0.1:9002` | Local code quality UI (`infra/sonarqube/docker-compose.sonarqube.yml`) |

---

## Creating Your Administrator Account & Demo Lab Workspace

NetInfraX intentionally avoids hardcoded credentials in version control:

1. **Create a Production Organization Admin**:
   - Open `http://localhost:5173/register`.
   - Select **Production Workspace** (starts clean with zero fabricated devices).
   - Enter your organization name, full name, valid work email (avoid reserved `.local` domains because RFC 6761 `EmailStr` rejects `.local`), and a strong password (`8+` characters).
2. **Create an Isolated Demo / Lab Workspace**:
   - Open `http://localhost:5173/register`.
   - Select **Isolated Lab / Demo** and check **Pre-seed sample isolated lab topology**.
   - All seeded devices, telemetry, and lab SSH outputs display an explicit **`ISOLATED LAB / DEMO MODE`** banner and are isolated from production tenants.
3. **Enable TOTP MFA**:
   - After signing in, open **Administration -> User Profile** (`/profile`) -> **Set Up Authenticator MFA**.

---

## Running Tests, Linters & Security Checks

```powershell
# Backend unit/API integration tests (SQLite TestClient) + Ruff
cd backend
uv run pytest -v --cov=app
uv run ruff check app tests
cd ..

# Collector unit tests + Ruff
cd collector
uv run pytest -v
uv run ruff check agent tests
cd ..

# Frontend ESLint, Vitest, production bundle & audit
cd frontend
npm run lint
npm run test -- --run
npm run build
npm audit --omit=dev --audit-level=high
cd ..

# Playwright End-to-End tests (requires frontend :5173 and backend :8000 running)
cd tests\e2e
npm install
npx playwright install chromium
npx playwright test
cd ..\..
```

---

## GitHub, Docker & Jenkins CI/CD Setup

### 1. Jenkins Controller & Dedicated Build Agent Architecture

Do not install Node.js, Python, `uv`, or Docker inside the `netinfrax-jenkins` controller container. NetInfraX isolates builds in dedicated containers over the Docker bridge network `netinfrax-ci`:

- **Jenkins Controller**: `netinfrax-jenkins` (`jenkins/jenkins:lts-jdk21`, persistent volume `netinfrax_jenkins_home`, UI on `http://localhost:8080`).
- **Build Agent (`netinfrax-agent`)**: Built from [`infra/jenkins/Dockerfile.agent`](infra/jenkins/Dockerfile.agent) (`jenkins/inbound-agent:latest-jdk21`, non-root user `jenkins` UID `1000`) with OpenJDK 21, Git 2.47+, Node.js 22 LTS + npm, Python 3.12 + `uv`, Docker CLI, Docker Buildx, Docker Compose v2, `curl`, `jq`, and Linux native build headers (`build-essential`, `libpq-dev`, `libffi-dev`, `libssl-dev`).
- **Isolated Rootless Docker Builder (`netinfrax-buildkit`)**: Runs `moby/buildkit:rootless` (`user: 1000:1000`, `seccomp=unconfined`, `apparmor=unconfined`) on `tcp://netinfrax-buildkit:1234` inside `netinfrax-ci` **without** mounting `/var/run/docker.sock` and **without** `--privileged`.

### 2. Connect Network, Build Agent Image & Start Rootless BuildKit

```powershell
# 1. Create the shared isolated CI network and attach the existing controller (non-destructive)
docker network create netinfrax-ci
docker network connect netinfrax-ci netinfrax-jenkins

# 2. Build the agent image and start the rootless BuildKit builder
docker compose -f infra/jenkins/docker-compose.jenkins-agent.yml build jenkins-agent
docker compose -f infra/jenkins/docker-compose.jenkins-agent.yml up -d buildkit
```

### 3. Configure `netinfrax-agent` in Jenkins Dashboard (`http://localhost:8080`)

1. Sign in to Jenkins at `http://localhost:8080`.
2. Open **Manage Jenkins** -> **Nodes** (or **Nodes and Clouds** -> **Nodes**).
3. Click **+ New Node** (`New node`):
   - **Node name**: `netinfrax-agent`
   - Select **Permanent Agent** and click **Create**.
4. Configure the agent fields:
   - **Number of executors**: `2`
   - **Remote root directory**: `/home/jenkins/agent`
   - **Labels**: `netinfrax-agent`
   - **Usage**: Select **Only build jobs with label expressions matching this node**
   - **Launch method**: Select **Launch agent by connecting it to the controller**
   - Check **Use WebSocket** (connects over HTTP port `8080`, requiring zero extra host ports)
   - **Availability**: Select **Keep this agent online as much as possible**
   - **Node Properties**: Leave unchecked unless overriding tool paths (tools are preconfigured in `PATH`)
5. Click **Save**.
6. Click **`netinfrax-agent`** in the Nodes table and copy only the `-secret <TOKEN>` value from the controller's CLI command instructions (never commit or share the secret).

### 4. Supply the Secret & Start the Agent Container

```powershell
# 1. Copy the template to gitignored infra/jenkins/.env.jenkins
Copy-Item infra\jenkins\.env.jenkins.example infra\jenkins\.env.jenkins
# Edit infra\jenkins\.env.jenkins and replace REPLACE_WITH_SECRET_FROM_JENKINS_UI with your secret

# 2. Start the agent container (connects via http://netinfrax-jenkins:8080 with WebSocket)
docker compose -f infra/jenkins/docker-compose.jenkins-agent.yml up -d

# 3. Verify the agent connected cleanly (look for "Connected" in logs)
docker logs netinfrax-agent --tail 25
```

Return to **Manage Jenkins** -> **Nodes**: `netinfrax-agent` should now show as **Online**. Open job **`NetInfraX-CI`** and click **Build Now**.

### 5. Push Changes to GitHub (Before Triggering `NetInfraX-CI`)

`NetInfraX-CI` pulls `Jenkinsfile` from `https://github.com/Kartikborade80/NetInfraX.git` (`*/main`) using credential ID `github-netinfrax`. Always exclude secrets (`.env`, `infra/jenkins/.env.jenkins`, `infra/sonarqube/.env.sonarqube`) and generated runtime files (`backend/celerybeat-schedule.*`):

```powershell
git status --short
git add .gitignore Jenkinsfile README.md docker-compose.yml sonar-project.properties backend/pyproject.toml backend/uv.lock collector/pyproject.toml collector/uv.lock frontend/package.json frontend/package-lock.json frontend/vite.config.js infra/jenkins/Dockerfile.agent infra/jenkins/docker-compose.jenkins-agent.yml infra/jenkins/.env.jenkins.example infra/sonarqube/docker-compose.sonarqube.yml infra/sonarqube/.env.sonarqube.example infra/sonarqube/README.md
git commit -m "Add local SonarQube stack, SonarScanner CLI, coverage configs, and Jenkins Quality Gate stages"
git push origin main
```

*(Local generated `backend/celerybeat-schedule.*` files are untracked via `.gitignore` and removed from the Git index with `git rm --cached`. See [infra/sonarqube/README.md](infra/sonarqube/README.md) for SonarQube server startup, token setup, and Jenkins webhook configuration.)*

### 6. Jenkins Pipeline Stages (`Jenkinsfile`)

`Jenkinsfile` targets `agent { label 'netinfrax-agent' }`, runs all 15 mandatory CI stages (`Checkout Source Code`, `Verify Build Environment`, `Install Frontend Dependencies`, `Frontend ESLint`, `Frontend Vitest` with LCOV coverage, `Frontend Production Build`, `Install Backend Dependencies`, `Backend Ruff`, `Backend Pytest`, `Backend Coverage`, `Collector Testing` with XML coverage, `Docker Compose Validation`, `Docker Image Build` via rootless BuildKit, `Publish Test Reports` via JUnit XML, `Archive Build Artifacts`), optionally runs `Optional. SonarQube Code Analysis` (`withSonarQubeEnv('NetInfraX-SonarQube')`) and `Optional. SonarQube Quality Gate` (`waitForQualityGate abortPipeline: true`) when `RUN_SONARQUBE=true`, keeps external Trivy/Snyk scans optional, and disables AWS ECR/EKS/Staging/Production stages (`ENABLE_AWS_DEPLOY=false`) by default.

---

## Current Scope & Deployment-Time Integrations

- **Collector Hardware Drivers**: Outbound agent HTTP polling, offline SQLite queuing, authorized IPv4 TCP/DNS scanning, and ping diagnostics are active. Optional `netmiko`, `napalm`, and `pysnmp` packages are declared under `collector/pyproject.toml` `[project.optional-dependencies].network` for site-specific hardware integration.
- **Browser SSH Terminal**: Role/permission validation, Vault credential encryption, read-only guards, critical-command approval gating, activity logs, and `lab` CLI simulation are active; `production` SSH commands queue relay intents for an authorized branch collector rather than opening direct public-internet SSH sockets from the API container.
- **Email & Enterprise SSO / External Scanners**: In-app alert/report persistence and notification records are active; external SMTP relay, SAML/OIDC IdP credentials, live LLM keys (`GEMINI_API_KEY`/`OPENAI_API_KEY`/`OLLAMA_BASE_URL`), SonarQube, Trivy, and Snyk run when connected in staging/CI.

## Automated Continuous Integration

NetInfraX uses Jenkins for automated continuous integration.

### Build Trigger Configuration

- Trigger Method: Poll SCM
- Polling Schedule: H/5 * * * *
- Monitored Branch: main
- Build Agent: netinfrax-agent
- Docker Builder: netinfrax-rootless

The Jenkins pipeline automatically detects new commits and
executes code quality checks, automated tests, production
builds, Docker image builds, and artifact generation.