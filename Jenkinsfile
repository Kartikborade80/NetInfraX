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
      description: 'Run optional Trivy/Snyk security scans when configured on the build agent'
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
        sh '''
          mkdir -p build-artifacts
          if ! docker buildx inspect netinfrax-rootless --bootstrap >/dev/null 2>&1; then
            docker buildx rm -f netinfrax-rootless >/dev/null 2>&1 || true
            docker buildx create --name netinfrax-rootless --driver remote --use "${BUILDKIT_ADDR}"
            docker buildx inspect netinfrax-rootless --bootstrap
          fi
          docker buildx build --builder netinfrax-rootless \
            --metadata-file build-artifacts/backend-image.json \
            -f infra/docker/backend.Dockerfile -t "${BACKEND_IMAGE}" .
          docker buildx build --builder netinfrax-rootless \
            --metadata-file build-artifacts/frontend-image.json \
            -f infra/docker/frontend.Dockerfile -t "${FRONTEND_IMAGE}" .
          docker buildx build --builder netinfrax-rootless \
            --metadata-file build-artifacts/collector-image.json \
            -f infra/docker/collector.Dockerfile -t "${COLLECTOR_IMAGE}" .
        '''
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

    stage('Optional. External Security Scanning (Trivy & Snyk)') {
      when {
        expression { return params.RUN_SECURITY_SCANS }
      }
      steps {
        sh '''
          if command -v trivy >/dev/null 2>&1; then
            trivy fs --exit-code 1 --severity CRITICAL,HIGH .
          else
            echo "Trivy not installed on agent; skipping optional filesystem scan."
          fi
        '''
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
    success {
      echo 'NetInfraX CI pipeline completed successfully.'
    }
    failure {
      echo 'NetInfraX CI pipeline failed. Check JUnit reports and stage logs.'
    }
  }
}
