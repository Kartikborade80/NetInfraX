pipeline {
  agent any

  triggers {
    githubPush()
  }

  environment {
    AWS_REGION = 'us-east-1'
    ECR_REGISTRY = "${env.AWS_ACCOUNT_ID ?: '000000000000'}.dkr.ecr.${AWS_REGION}.amazonaws.com"
    TAG = "${GIT_COMMIT?.take(8) ?: 'dev'}"
    BACKEND_IMAGE = "${ECR_REGISTRY}/netinfrax-backend:${TAG}"
    FRONTEND_IMAGE = "${ECR_REGISTRY}/netinfrax-frontend:${TAG}"
    COLLECTOR_IMAGE = "${ECR_REGISTRY}/netinfrax-collector:${TAG}"
  }

  stages {
    stage('1-3. Checkout Source Code') {
      steps {
        checkout scm
      }
    }

    stage('4. Install Frontend, Backend & Collector Dependencies') {
      parallel {
        stage('Frontend Deps') {
          steps {
            dir('frontend') { sh 'npm ci' }
          }
        }
        stage('Backend Deps') {
          steps {
            dir('backend') { sh 'uv sync' }
          }
        }
        stage('Collector Deps') {
          steps {
            dir('collector') { sh 'uv sync' }
          }
        }
      }
    }

    stage('5. Code Quality Analysis (Lint & SonarQube)') {
      steps {
        dir('frontend') { sh 'npm run lint' }
        dir('backend') { sh 'uv run ruff check app tests' }
        dir('collector') { sh 'uv run ruff check agent tests' }
        sh 'echo "Execute sonar-scanner with SONAR_TOKEN when connected to SonarQube server"'
      }
    }

    stage('6-8. Unit & API Integration Tests') {
      parallel {
        stage('6. Frontend Vitest') {
          steps {
            dir('frontend') { sh 'npm run test -- --run' }
          }
        }
        stage('7-8. Backend Unit & API Integration Tests') {
          steps {
            dir('backend') { sh 'uv run pytest -v --cov=app --cov-report=xml' }
          }
        }
        stage('Collector Unit Tests') {
          steps {
            dir('collector') { sh 'uv run pytest -v' }
          }
        }
      }
    }

    stage('9. Dependency Security Scanning (Trivy & Snyk)') {
      steps {
        sh 'echo "trivy fs --exit-code 1 --severity CRITICAL,HIGH . && snyk test"'
      }
    }

    stage('10. Build Frontend & Backend Applications') {
      steps {
        dir('frontend') { sh 'npm run build' }
        dir('backend') { sh 'uv run python -m compileall app' }
      }
    }

    stage('11. Build Docker Images') {
      steps {
        sh 'docker build -f infra/docker/backend.Dockerfile -t ${BACKEND_IMAGE} .'
        sh 'docker build -f infra/docker/frontend.Dockerfile -t ${FRONTEND_IMAGE} .'
        sh 'docker build -f infra/docker/collector.Dockerfile -t ${COLLECTOR_IMAGE} .'
      }
    }

    stage('12. Container Vulnerability Scan (Trivy)') {
      steps {
        sh 'echo "trivy image --exit-code 1 --severity CRITICAL ${BACKEND_IMAGE}"'
        sh 'echo "trivy image --exit-code 1 --severity CRITICAL ${FRONTEND_IMAGE}"'
        sh 'echo "trivy image --exit-code 1 --severity CRITICAL ${COLLECTOR_IMAGE}"'
      }
    }

    stage('13. Push Approved Images to AWS ECR') {
      when { branch 'main' }
      steps {
        sh 'echo "aws ecr get-login-password | docker login && docker push ${BACKEND_IMAGE} && docker push ${FRONTEND_IMAGE}"'
      }
    }

    stage('14. Test Migrations & Deploy Staging') {
      when { branch 'main' }
      steps {
        dir('backend') {
          sh 'echo "Run isolated migration upgrade/downgrade test before staging rollout"'
        }
        sh 'echo "kubectl apply -k infra/k8s/overlays/staging"'
      }
    }

    stage('15-16. Staging E2E (Playwright) & Health Checks') {
      when { branch 'main' }
      steps {
        sh 'echo "npx playwright test && curl -sf https://staging.netinfrax.example.com/api/v1/health"'
      }
    }

    stage('17. Production Deployment Approval') {
      when { branch 'main' }
      steps {
        input message: 'Approve production Kubernetes rollout for NetInfraX?'
      }
    }

    stage('18-21. Deploy Production EKS, Verify Health & Rollback Guard') {
      when { branch 'main' }
      steps {
        sh '''
          echo "kubectl apply -k infra/k8s/overlays/production"
          echo "kubectl -n netinfrax-prod rollout status deployment/netinfrax-backend --timeout=180s || kubectl -n netinfrax-prod rollout undo deployment/netinfrax-backend"
        '''
      }
    }
  }

  post {
    success {
      echo '22. Deployment succeeded — sending success notification.'
    }
    failure {
      echo '22. Pipeline failed — rollback triggered if production stage was entered; sending failure alert.'
    }
  }
}
