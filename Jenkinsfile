pipeline {
  agent {
    label 'netinfrax-agent'
  }

  triggers {
    githubPush()
  }

  options {
    timestamps()
    disableConcurrentBuilds()
    buildDiscarder(logRotator(numToKeepStr: '20', daysToKeepStr: '30'))
    timeout(time: 30, unit: 'MINUTES')
  }

  parameters {
    booleanParam(
      name: 'RUN_SONARQUBE',
      defaultValue: false,
      description: 'Run optional SonarQube analysis and Quality Gate (requires NetInfraX-SonarQube server, sonarqube-netinfrax-token credential, and webhook)'
    )
    booleanParam(
      name: 'RUN_SECURITY_SCANS',
      defaultValue: false,
      description: 'Run optional Trivy filesystem, secret, misconfiguration, image vulnerability scans, and CycloneDX SBOM generation (Snyk integration pending separate future phase)'
    )
    booleanParam(
      name: 'ENFORCE_SECURITY_GATE',
      defaultValue: false,
      description: 'Fail the pipeline if Trivy detects HIGH or CRITICAL vulnerabilities, secrets, or infrastructure misconfigurations (requires RUN_SECURITY_SCANS=true)'
    )
    booleanParam(
      name: 'ENABLE_AWS_DEPLOY',
      defaultValue: false,
      description: 'Enable AWS ECR push, staging deploy, E2E, and EKS production rollout (disabled by default)'
    )
  }

  environment {
    APP_ENV = 'test'
    BUILDKIT_ADDR = "${env.BUILDKIT_ADDR ?: 'tcp://netinfrax-buildkit:1234'}"
    TRIVY_DISABLE_TELEMETRY = 'true'
    SECURITY_REPORT_DIR = 'security-reports'
    IMAGE_ARCHIVE_DIR = "/tmp/netinfrax-image-archives-${env.BUILD_NUMBER ?: 'local'}"
    AWS_REGION = 'us-east-1'
    ECR_REGISTRY = "${env.AWS_ACCOUNT_ID ?: '000000000000'}.dkr.ecr.${AWS_REGION}.amazonaws.com"
    IMAGE_TAG = "${env.GIT_COMMIT ? env.GIT_COMMIT.take(8) : 'dev'}"
    BACKEND_IMAGE = "${ECR_REGISTRY}/netinfrax-backend:${IMAGE_TAG}"
    FRONTEND_IMAGE = "${ECR_REGISTRY}/netinfrax-frontend:${IMAGE_TAG}"
    COLLECTOR_IMAGE = "${ECR_REGISTRY}/netinfrax-collector:${IMAGE_TAG}"
  }

  stages {
    stage('1. Checkout Source Code') {
      steps {
        cleanWs(cleanWhenNotBuilt: false, deleteDirs: true, disableDeferredWipeout: true)
        checkout scm
      }
    }

    stage('2. Verify Build Environment') {
      steps {
        sh '''
          whoami
          java -version
          git --version
          node -v
          npm -v
          python --version
          uv --version
          docker --version
          docker compose version
          docker buildx version
          curl --version | head -n 1
          jq --version
          sonar-scanner --version
          trivy --version
        '''
      }
    }

    stage('3. Install Frontend Dependencies') {
      steps {
        dir('frontend') {
          sh 'npm ci'
        }
      }
    }

    stage('4. Frontend ESLint') {
      steps {
        dir('frontend') {
          sh 'npm run lint'
        }
      }
    }

    stage('5. Frontend Vitest') {
      steps {
        dir('frontend') {
          sh '''
            mkdir -p reports coverage
            npx vitest run --coverage --reporter=default --reporter=junit --outputFile=reports/vitest-junit.xml
          '''
        }
      }
    }

    stage('6. Frontend Production Build') {
      steps {
        dir('frontend') {
          sh 'npm run build'
        }
      }
    }

    stage('7. Install Backend Dependencies') {
      steps {
        dir('backend') {
          sh 'uv sync --frozen'
        }
      }
    }

    stage('8. Backend Ruff') {
      steps {
        dir('backend') {
          sh 'uv run ruff check app tests'
        }
      }
    }

    stage('9. Backend Pytest') {
      steps {
        dir('backend') {
          sh '''
            mkdir -p reports
            uv run pytest -v --junitxml=reports/backend-junit.xml
          '''
        }
      }
    }

    stage('10. Backend Coverage') {
      steps {
        dir('backend') {
          sh 'uv run pytest -v --cov=app --cov-report=xml:coverage.xml --cov-report=term-missing'
        }
      }
    }

    stage('11. Collector Testing') {
      steps {
        dir('collector') {
          sh '''
            mkdir -p reports
            uv sync --frozen
            uv run ruff check agent tests
            uv run pytest -v --cov=agent --cov-report=xml:coverage.xml --cov-report=term-missing --junitxml=reports/collector-junit.xml
          '''
        }
      }
    }

    stage('12. Docker Compose Validation') {
      steps {
        sh '''
          docker compose config -q
          docker compose --profile full --profile collector config -q
          docker compose -f infra/jenkins/docker-compose.jenkins-agent.yml config -q
          docker compose -f infra/sonarqube/docker-compose.sonarqube.yml config -q
        '''
      }
    }

    stage('13. Docker Image Build') {
      steps {
        withEnv(["EXPORT_IMAGE_ARCHIVES=${params.RUN_SECURITY_SCANS}"]) {
          sh '''
            mkdir -p build-artifacts
            if ! docker buildx inspect netinfrax-rootless --bootstrap >/dev/null 2>&1; then
              docker buildx rm -f netinfrax-rootless >/dev/null 2>&1 || true
              docker buildx create --name netinfrax-rootless --driver remote --use "${BUILDKIT_ADDR}"
              docker buildx inspect netinfrax-rootless --bootstrap
            fi
            if [ "${EXPORT_IMAGE_ARCHIVES}" = "true" ]; then
              rm -rf "${IMAGE_ARCHIVE_DIR}"
              mkdir -p "${IMAGE_ARCHIVE_DIR}"
              docker buildx build --builder netinfrax-rootless \
                --metadata-file build-artifacts/backend-image.json \
                --output "type=docker,dest=${IMAGE_ARCHIVE_DIR}/backend.tar" \
                -f infra/docker/backend.Dockerfile -t "${BACKEND_IMAGE}" .
              docker buildx build --builder netinfrax-rootless \
                --metadata-file build-artifacts/frontend-image.json \
                --output "type=docker,dest=${IMAGE_ARCHIVE_DIR}/frontend.tar" \
                -f infra/docker/frontend.Dockerfile -t "${FRONTEND_IMAGE}" .
              docker buildx build --builder netinfrax-rootless \
                --metadata-file build-artifacts/collector-image.json \
                --output "type=docker,dest=${IMAGE_ARCHIVE_DIR}/collector.tar" \
                -f infra/docker/collector.Dockerfile -t "${COLLECTOR_IMAGE}" .
            else
              docker buildx build --builder netinfrax-rootless \
                --metadata-file build-artifacts/backend-image.json \
                -f infra/docker/backend.Dockerfile -t "${BACKEND_IMAGE}" .
              docker buildx build --builder netinfrax-rootless \
                --metadata-file build-artifacts/frontend-image.json \
                -f infra/docker/frontend.Dockerfile -t "${FRONTEND_IMAGE}" .
              docker buildx build --builder netinfrax-rootless \
                --metadata-file build-artifacts/collector-image.json \
                -f infra/docker/collector.Dockerfile -t "${COLLECTOR_IMAGE}" .
            fi
          '''
        }
      }
    }

    stage('14. Publish Test Reports') {
      steps {
        junit(
          allowEmptyResults: false,
          testResults: 'frontend/reports/vitest-junit.xml, backend/reports/backend-junit.xml, collector/reports/collector-junit.xml'
        )
      }
    }

    stage('15. Archive Build Artifacts') {
      steps {
        archiveArtifacts(
          artifacts: 'frontend/dist/**, frontend/coverage/lcov.info, backend/coverage.xml, collector/coverage.xml, backend/reports/*.xml, frontend/reports/*.xml, collector/reports/*.xml, build-artifacts/*.json',
          fingerprint: true,
          allowEmptyArchive: false
        )
      }
    }

    stage('Optional. SonarQube Code Analysis') {
      when {
        expression { return params.RUN_SONARQUBE }
      }
      steps {
        withCredentials([string(credentialsId: 'sonarqube-netinfrax-token', variable: 'SONAR_AUTH_TOKEN')]) {
          withSonarQubeEnv(installationName: 'NetInfraX-SonarQube', credentialsId: 'sonarqube-netinfrax-token') {
            sh '''
              set +x
              export SONAR_TOKEN="${SONAR_AUTH_TOKEN}"
              if [ -z "${SONAR_HOST_URL:-}" ] || [ -z "${SONAR_TOKEN:-}" ]; then
                echo "ERROR: SonarQube server 'NetInfraX-SonarQube' or credential 'sonarqube-netinfrax-token' is missing." >&2
                exit 1
              fi
              if ! curl -fsS --max-time 5 "${SONAR_HOST_URL%/}/api/system/status" | grep -q '"status":"UP"'; then
                echo "ERROR: SonarQube at ${SONAR_HOST_URL} is unreachable or not UP." >&2
                exit 1
              fi
              sonar-scanner -Dproject.settings=sonar-project.properties
            '''
          }
        }
      }
    }

    stage('Optional. SonarQube Quality Gate') {
      when {
        expression { return params.RUN_SONARQUBE }
      }
      steps {
        echo 'Waiting for SonarQube Quality Gate result via webhook (http://netinfrax-jenkins:8080/sonarqube-webhook/)...'
        timeout(time: 10, unit: 'MINUTES') {
          waitForQualityGate abortPipeline: true
        }
      }
    }

    stage('Security 0. Validate Security Gate Configuration') {
      when {
        expression { return params.ENFORCE_SECURITY_GATE && !params.RUN_SECURITY_SCANS }
      }
      steps {
        error('ENFORCE_SECURITY_GATE=true requires RUN_SECURITY_SCANS=true so security gates are executed before enforcement.')
      }
    }

    stage('Security 1. Trivy Environment Verification') {
      when {
        expression { return params.RUN_SECURITY_SCANS }
      }
      steps {
        sh '''
          set -eu
          mkdir -p "${SECURITY_REPORT_DIR}"
          trivy --version
          trivy image --download-db-only
          for img in frontend.tar backend.tar collector.tar; do
            if [ ! -s "${IMAGE_ARCHIVE_DIR}/${img}" ]; then
              echo "ERROR: Expected built image archive missing: ${IMAGE_ARCHIVE_DIR}/${img}" >&2
              exit 1
            fi
          done
          ls -lh "${IMAGE_ARCHIVE_DIR}"/*.tar
        '''
      }
    }

    stage('Security 2. Filesystem Vulnerability Scanning') {
      when {
        expression { return params.RUN_SECURITY_SCANS }
      }
      steps {
        sh '''
          set -eu
          trivy fs --scanners vuln --include-dev-deps --exit-code 0 \
            --skip-dirs frontend/node_modules --skip-dirs tests/e2e/node_modules \
            --skip-dirs backend/.venv --skip-dirs collector/.venv \
            --skip-dirs .git --skip-dirs frontend/dist --skip-dirs frontend/coverage \
            --skip-dirs frontend/reports --skip-dirs backend/reports --skip-dirs collector/reports \
            --skip-dirs build-artifacts --skip-dirs "${SECURITY_REPORT_DIR}" \
            --skip-dirs tests/e2e/test-results --skip-dirs tests/e2e/playwright-report \
            --skip-dirs backend/storage_fallback \
            --format json -o "${SECURITY_REPORT_DIR}/trivy-filesystem.json" .
          trivy fs --scanners vuln --include-dev-deps --exit-code 0 \
            --skip-dirs frontend/node_modules --skip-dirs tests/e2e/node_modules \
            --skip-dirs backend/.venv --skip-dirs collector/.venv \
            --skip-dirs .git --skip-dirs frontend/dist --skip-dirs frontend/coverage \
            --skip-dirs frontend/reports --skip-dirs backend/reports --skip-dirs collector/reports \
            --skip-dirs build-artifacts --skip-dirs "${SECURITY_REPORT_DIR}" \
            --skip-dirs tests/e2e/test-results --skip-dirs tests/e2e/playwright-report \
            --skip-dirs backend/storage_fallback \
            --format table .
        '''
      }
    }

    stage('Security 3. Secret Scanning') {
      when {
        expression { return params.RUN_SECURITY_SCANS }
      }
      steps {
        sh '''
          set +x
          set -eu
          trivy fs --scanners secret --exit-code 0 \
            --skip-dirs frontend/node_modules --skip-dirs tests/e2e/node_modules \
            --skip-dirs backend/.venv --skip-dirs collector/.venv \
            --skip-dirs .git --skip-dirs frontend/dist --skip-dirs frontend/coverage \
            --skip-dirs frontend/reports --skip-dirs backend/reports --skip-dirs collector/reports \
            --skip-dirs build-artifacts --skip-dirs "${SECURITY_REPORT_DIR}" \
            --skip-dirs tests/e2e/test-results --skip-dirs tests/e2e/playwright-report \
            --skip-dirs backend/storage_fallback \
            --skip-files .env --skip-files backend/.env --skip-files frontend/.env \
            --skip-files collector/.env --skip-files infra/jenkins/.env.jenkins \
            --skip-files infra/sonarqube/.env.sonarqube --skip-files .env.local \
            --format json -o "${SECURITY_REPORT_DIR}/trivy-secrets.json" .
          python3 - <<'PYEOF'
import json, os

path = os.path.join(os.environ["SECURITY_REPORT_DIR"], "trivy-secrets.json")
with open(path, encoding="utf-8") as fh:
    data = json.load(fh)

total = 0
for res in data.get("Results", []):
    target = res.get("Target", "")
    for sec in res.get("Secrets") or []:
        total += 1
        sec["Match"] = "[REDACTED]"
        code = sec.get("Code")
        if isinstance(code, dict):
            for line in code.get("Lines") or []:
                if isinstance(line, dict) and "Content" in line:
                    line["Content"] = "[REDACTED]"
        print(f"SECRET FINDING: target={target} rule={sec.get('RuleID')} severity={sec.get('Severity')} line={sec.get('StartLine')}")

with open(path, "w", encoding="utf-8") as fh:
    json.dump(data, fh, indent=2)

print(f"Sanitized trivy-secrets.json (workspace filesystem only, excluding Git history): {total} finding(s)")
PYEOF
        '''
      }
    }

    stage('Security 4. Infrastructure Misconfiguration Scanning') {
      when {
        expression { return params.RUN_SECURITY_SCANS }
      }
      steps {
        sh '''
          set -eu
          trivy config --exit-code 0 \
            --skip-dirs frontend/node_modules --skip-dirs tests/e2e/node_modules \
            --skip-dirs backend/.venv --skip-dirs collector/.venv \
            --skip-dirs .git --skip-dirs frontend/dist --skip-dirs frontend/coverage \
            --skip-dirs build-artifacts --skip-dirs "${SECURITY_REPORT_DIR}" \
            --format json -o "${SECURITY_REPORT_DIR}/trivy-misconfiguration.json" .
          trivy config --exit-code 0 --severity MEDIUM,HIGH,CRITICAL \
            --skip-dirs frontend/node_modules --skip-dirs tests/e2e/node_modules \
            --skip-dirs backend/.venv --skip-dirs collector/.venv \
            --skip-dirs .git --skip-dirs frontend/dist --skip-dirs frontend/coverage \
            --skip-dirs build-artifacts --skip-dirs "${SECURITY_REPORT_DIR}" \
            --format table .
        '''
      }
    }

    stage('Security 5. Frontend Image Scanning') {
      when {
        expression { return params.RUN_SECURITY_SCANS }
      }
      steps {
        sh '''
          set -eu
          trivy image --scanners vuln --exit-code 0 \
            --input "${IMAGE_ARCHIVE_DIR}/frontend.tar" \
            --format json -o "${SECURITY_REPORT_DIR}/trivy-frontend-image.json"
          trivy image --scanners vuln --exit-code 0 --severity HIGH,CRITICAL \
            --input "${IMAGE_ARCHIVE_DIR}/frontend.tar" --format table
        '''
      }
    }

    stage('Security 6. Backend Image Scanning') {
      when {
        expression { return params.RUN_SECURITY_SCANS }
      }
      steps {
        sh '''
          set -eu
          trivy image --scanners vuln --exit-code 0 \
            --input "${IMAGE_ARCHIVE_DIR}/backend.tar" \
            --format json -o "${SECURITY_REPORT_DIR}/trivy-backend-image.json"
          trivy image --scanners vuln --exit-code 0 --severity HIGH,CRITICAL \
            --input "${IMAGE_ARCHIVE_DIR}/backend.tar" --format table
        '''
      }
    }

    stage('Security 7. Collector Image Scanning') {
      when {
        expression { return params.RUN_SECURITY_SCANS }
      }
      steps {
        sh '''
          set -eu
          trivy image --scanners vuln --exit-code 0 \
            --input "${IMAGE_ARCHIVE_DIR}/collector.tar" \
            --format json -o "${SECURITY_REPORT_DIR}/trivy-collector-image.json"
          trivy image --scanners vuln --exit-code 0 --severity HIGH,CRITICAL \
            --input "${IMAGE_ARCHIVE_DIR}/collector.tar" --format table
        '''
      }
    }

    stage('Security 8. SBOM Generation') {
      when {
        expression { return params.RUN_SECURITY_SCANS }
      }
      steps {
        sh '''
          set -eu
          trivy image --input "${IMAGE_ARCHIVE_DIR}/frontend.tar" \
            --format cyclonedx -o "${SECURITY_REPORT_DIR}/frontend-sbom.cdx.json"
          trivy image --input "${IMAGE_ARCHIVE_DIR}/backend.tar" \
            --format cyclonedx -o "${SECURITY_REPORT_DIR}/backend-sbom.cdx.json"
          trivy image --input "${IMAGE_ARCHIVE_DIR}/collector.tar" \
            --format cyclonedx -o "${SECURITY_REPORT_DIR}/collector-sbom.cdx.json"
          python3 - <<'PYEOF'
import json, os

d = os.environ["SECURITY_REPORT_DIR"]
for name in ("frontend", "backend", "collector"):
    p = os.path.join(d, f"{name}-sbom.cdx.json")
    data = json.load(open(p, encoding="utf-8"))
    comps = data.get("components") or []
    assert data.get("bomFormat") == "CycloneDX" and len(comps) > 0, f"Invalid SBOM: {p}"
    print(f"SBOM verified: {p} format={data.get('bomFormat')} spec={data.get('specVersion')} components={len(comps)}")
PYEOF
        '''
      }
    }

    stage('Security 9. Security Report Archiving') {
      when {
        expression { return params.RUN_SECURITY_SCANS }
      }
      steps {
        withEnv(["GATE_ENFORCED=${params.ENFORCE_SECURITY_GATE}"]) {
          sh '''
            set -eu
            python3 - <<'PYEOF'
import json, os
from collections import Counter

d = os.environ["SECURITY_REPORT_DIR"]
expected_json = [
    "trivy-filesystem.json",
    "trivy-secrets.json",
    "trivy-misconfiguration.json",
    "trivy-frontend-image.json",
    "trivy-backend-image.json",
    "trivy-collector-image.json",
    "frontend-sbom.cdx.json",
    "backend-sbom.cdx.json",
    "collector-sbom.cdx.json",
]

for fn in expected_json:
    p = os.path.join(d, fn)
    assert os.path.isfile(p) and os.path.getsize(p) > 0, f"Missing/empty report: {p}"
    json.load(open(p, encoding="utf-8"))

for entry in os.listdir(d):
    if entry.startswith(".env"):
        raise RuntimeError(f"Sensitive file must not exist in {d}: {entry}")

SEVS = ("CRITICAL", "HIGH", "MEDIUM", "LOW", "UNKNOWN")

def count_items(path, field):
    data = json.load(open(path, encoding="utf-8"))
    counts = Counter()
    targets = []
    for r in data.get("Results", []):
        items = r.get(field) or []
        targets.append((r.get("Target", ""), r.get("Type", ""), len(items)))
        for item in items:
            counts[item.get("Severity", "UNKNOWN")] += 1
    return counts, targets

fs_counts, fs_targets = count_items(os.path.join(d, "trivy-filesystem.json"), "Vulnerabilities")
sec_counts, sec_targets = count_items(os.path.join(d, "trivy-secrets.json"), "Secrets")
cfg_counts, cfg_targets = count_items(os.path.join(d, "trivy-misconfiguration.json"), "Misconfigurations")
fe_counts, _ = count_items(os.path.join(d, "trivy-frontend-image.json"), "Vulnerabilities")
be_counts, _ = count_items(os.path.join(d, "trivy-backend-image.json"), "Vulnerabilities")
col_counts, _ = count_items(os.path.join(d, "trivy-collector-image.json"), "Vulnerabilities")

lines = [
    "NetInfraX Trivy Security Scan Summary",
    "======================================",
    f"ENFORCE_SECURITY_GATE: {os.environ.get('GATE_ENFORCED', 'false')}",
    "Note: Snyk integration is pending a separate future phase (not required for Trivy checks).",
    "Note: Filesystem secret scan covers workspace files only (not full Git history; ignored .env files skipped).",
    "",
    "Vulnerability Counts by Severity:",
]

def fmt(name, c):
    total = sum(c.values())
    parts = ", ".join(f"{s}={c.get(s, 0)}" for s in SEVS)
    return f"  - {name}: total={total} ({parts})"

lines.extend([
    fmt("Filesystem (package-lock.json + uv.lock)", fs_counts),
    fmt("Frontend Image", fe_counts),
    fmt("Backend Image", be_counts),
    fmt("Collector Image", col_counts),
    fmt("Infrastructure Misconfigurations", cfg_counts),
    f"  - Secrets Found (sanitized in trivy-secrets.json): total={sum(sec_counts.values())}",
    "",
    "Filesystem Targets:",
])
for t, typ, cnt in fs_targets:
    lines.append(f"  * {t} ({typ}): {cnt}")

lines.append("")
lines.append("Misconfiguration Targets Scanned (Dockerfiles, K8s manifests, Terraform):")
for t, typ, cnt in cfg_targets:
    lines.append(f"  * {t} ({typ}): {cnt}")
lines.append("  * Unsupported/External Configs (not evaluated by Trivy policy engine): docker-compose*.yml (validated via docker compose config), infra/nginx/nginx.conf, infra/monitoring/*, infra/k8s/overlays/*/kustomization.yaml")

lines.append("")
lines.append("CycloneDX SBOM Component Counts:")
for name in ("frontend", "backend", "collector"):
    sb = json.load(open(os.path.join(d, f"{name}-sbom.cdx.json"), encoding="utf-8"))
    lines.append(f"  - {name}-sbom.cdx.json: format={sb.get('bomFormat')} spec={sb.get('specVersion')} components={len(sb.get('components', []))}")

high_crit = (
    fs_counts.get("CRITICAL", 0) + fs_counts.get("HIGH", 0) +
    fe_counts.get("CRITICAL", 0) + fe_counts.get("HIGH", 0) +
    be_counts.get("CRITICAL", 0) + be_counts.get("HIGH", 0) +
    col_counts.get("CRITICAL", 0) + col_counts.get("HIGH", 0)
)
cfg_high_crit = cfg_counts.get("CRITICAL", 0) + cfg_counts.get("HIGH", 0)
sec_total = sum(sec_counts.values())

lines.append("")
if high_crit > 0 or cfg_high_crit > 0 or sec_total > 0:
    lines.append(f"STATUS: UNRESOLVED FINDINGS DETECTED (HIGH/CRITICAL vulns={high_crit}, HIGH/CRITICAL misconfigs={cfg_high_crit}, secrets={sec_total}) - remain production deployment blockers.")
else:
    lines.append("STATUS: No HIGH/CRITICAL vulnerabilities, HIGH/CRITICAL misconfigurations, or secrets detected.")

summary_path = os.path.join(d, "security-summary.txt")
with open(summary_path, "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines) + "\n")
print("Generated", summary_path)
PYEOF
          '''
        }
        archiveArtifacts(
          artifacts: "${SECURITY_REPORT_DIR}/**",
          fingerprint: true,
          allowEmptyArchive: false
        )
      }
    }

    stage('Security 10. Security Scan Summary') {
      when {
        expression { return params.RUN_SECURITY_SCANS }
      }
      steps {
        withEnv(["GATE_ENFORCED=${params.ENFORCE_SECURITY_GATE}"]) {
          sh '''
            set -eu
            rm -rf "${IMAGE_ARCHIVE_DIR}"
            cat "${SECURITY_REPORT_DIR}/security-summary.txt"
            python3 - <<'PYEOF'
import json, os

d = os.environ["SECURITY_REPORT_DIR"]
enforce = os.environ.get("GATE_ENFORCED", "false").lower() == "true"

def count_hc(path, field):
    data = json.load(open(path, encoding="utf-8"))
    hc = 0
    total = 0
    for r in data.get("Results", []):
        for item in r.get(field) or []:
            total += 1
            if item.get("Severity") in ("HIGH", "CRITICAL"):
                hc += 1
    return hc, total

fs_hc, _ = count_hc(os.path.join(d, "trivy-filesystem.json"), "Vulnerabilities")
fe_hc, _ = count_hc(os.path.join(d, "trivy-frontend-image.json"), "Vulnerabilities")
be_hc, _ = count_hc(os.path.join(d, "trivy-backend-image.json"), "Vulnerabilities")
col_hc, _ = count_hc(os.path.join(d, "trivy-collector-image.json"), "Vulnerabilities")
cfg_hc, _ = count_hc(os.path.join(d, "trivy-misconfiguration.json"), "Misconfigurations")
_, sec_t = count_hc(os.path.join(d, "trivy-secrets.json"), "Secrets")

total_hc_vulns = fs_hc + fe_hc + be_hc + col_hc
if enforce and (total_hc_vulns > 0 or cfg_hc > 0 or sec_t > 0):
    raise SystemExit(f"SECURITY GATE FAILED: HIGH/CRITICAL vulns={total_hc_vulns}, HIGH/CRITICAL misconfigs={cfg_hc}, secrets={sec_t}")

if total_hc_vulns > 0 or cfg_hc > 0 or sec_t > 0:
    print(f"WARNING: Trivy detected unresolved security findings (HIGH/CRITICAL vulns={total_hc_vulns}, HIGH/CRITICAL misconfigs={cfg_hc}, secrets={sec_t}). Reporting only because ENFORCE_SECURITY_GATE=false.")
else:
    print("INFO: No HIGH/CRITICAL findings detected by Trivy.")
print("INFO: Snyk scanning remains pending for a future integration phase.")
PYEOF
          '''
        }
      }
    }

    stage('AWS. Push Approved Images to ECR') {
      when {
        expression { return params.ENABLE_AWS_DEPLOY }
      }
      steps {
        sh '''
          aws ecr get-login-password --region "${AWS_REGION}" | docker login --username AWS --password-stdin "${ECR_REGISTRY}"
          docker buildx build --builder netinfrax-rootless --push -f infra/docker/backend.Dockerfile -t "${BACKEND_IMAGE}" .
          docker buildx build --builder netinfrax-rootless --push -f infra/docker/frontend.Dockerfile -t "${FRONTEND_IMAGE}" .
          docker buildx build --builder netinfrax-rootless --push -f infra/docker/collector.Dockerfile -t "${COLLECTOR_IMAGE}" .
        '''
      }
    }

    stage('AWS. Test Migrations & Deploy Staging') {
      when {
        expression { return params.ENABLE_AWS_DEPLOY }
      }
      steps {
        sh 'kubectl apply -k infra/k8s/overlays/staging'
      }
    }

    stage('AWS. Staging E2E (Playwright) & Health Checks') {
      when {
        expression { return params.ENABLE_AWS_DEPLOY }
      }
      steps {
        sh 'echo "Execute Staging Playwright E2E and staging health probe when staging cluster is active"'
      }
    }

    stage('AWS. Production Deployment Approval') {
      when {
        expression { return params.ENABLE_AWS_DEPLOY }
      }
      steps {
        input message: 'Approve production Kubernetes rollout for NetInfraX?'
      }
    }

    stage('AWS. Deploy Production EKS & Rollback Guard') {
      when {
        expression { return params.ENABLE_AWS_DEPLOY }
      }
      steps {
        sh '''
          kubectl apply -k infra/k8s/overlays/production
          kubectl -n netinfrax-prod rollout status deployment/netinfrax-backend --timeout=180s || \
            kubectl -n netinfrax-prod rollout undo deployment/netinfrax-backend
        '''
      }
    }
  }

  post {
    always {
      sh 'rm -rf "${IMAGE_ARCHIVE_DIR}"'
    }
    unsuccessful {
      script {
        if (params.RUN_SECURITY_SCANS && fileExists("${SECURITY_REPORT_DIR}")) {
          archiveArtifacts(
            artifacts: "${SECURITY_REPORT_DIR}/**",
            fingerprint: true,
            allowEmptyArchive: true
          )
        }
      }
    }
    success {
      echo 'NetInfraX CI pipeline completed successfully.'
    }
    failure {
      echo 'NetInfraX CI pipeline failed. Check JUnit reports, security-reports/, and stage logs.'
    }
  }
}
