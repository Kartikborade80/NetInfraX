# NetInfraX Local SonarQube Stack

This directory runs an isolated local **SonarQube Community Build** (`26.12.0.136340-community`) paired with a dedicated **PostgreSQL 16.16 Alpine** database for Jenkins CI code quality analysis.

## Security & Network Architecture

- **`netinfrax-sonarqube`** binds strictly to loopback **`127.0.0.1:9002`** -> container port `9000`.
- **Internal CI URL**: `http://netinfrax-sonarqube:9000` over the shared `netinfrax-ci` Docker network (used by `netinfrax-agent` and `netinfrax-jenkins`).
- **`netinfrax-sonarqube-db`** sits solely on the private `sonarqube-internal` (`internal: true`) network with zero published host ports.
- **Elasticsearch Bootstrap Checks**: Enabled by default (`sonar.es.bootstrap.checks.disable` is never set). Requires host `vm.max_map_count >= 262144` (SonarSource recommends `524288`), `fs.file-max >= 131072`, and `nofile >= 131072`.
- **Secrets**: Real database credentials live only in gitignored `infra/sonarqube/.env.sonarqube` (never committed).

## Startup Commands

```powershell
# 1. Verify Compose configuration
docker compose -f infra/sonarqube/docker-compose.sonarqube.yml config -q

# 2. Start PostgreSQL and SonarQube
docker compose -f infra/sonarqube/docker-compose.sonarqube.yml up -d

# 3. Check container health and API readiness
docker ps --filter "name=netinfrax-sonarqube"
(Invoke-WebRequest -UseBasicParsing http://127.0.0.1:9002/api/system/status).Content
```

## First-Time Manual Setup

1. Open [http://127.0.0.1:9002](http://127.0.0.1:9002) and sign in with default credentials (`admin` / `admin`), then change the admin password immediately when prompted.
2. Create project key **`netinfrax`** (Local project / Jenkins CI).
3. Generate a **Project Analysis Token** (`netinfrax-jenkins-token`), add it to Jenkins as Secret Text credential ID **`sonarqube-netinfrax-token`**, configure **Manage Jenkins -> System -> SonarQube servers** (`NetInfraX-SonarQube`, URL `http://netinfrax-sonarqube:9000`), and register webhook `http://netinfrax-jenkins:8080/sonarqube-webhook/` inside SonarQube.
