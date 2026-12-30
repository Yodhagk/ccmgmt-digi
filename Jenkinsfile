// Build and test only. Deployment stages are not written: no target infrastructure exists yet.
// Needs a Linux agent with Python 3.12, Node 22, Chromium dependencies and Docker.
pipeline {
  agent any
  options { timestamps(); disableConcurrentBuilds() }
  stages {
    stage('Backend') {
      steps {
        dir('backend') {
          sh 'python3 -m venv .venv && .venv/bin/pip install -q -r requirements-dev.txt'
          sh '.venv/bin/python -m pytest -q'
          sh 'FINEDGE_DATABASE_URL=sqlite:///./ci.db sh -c ".venv/bin/alembic upgrade head && .venv/bin/alembic check"'
          sh '.venv/bin/pip install -q pip-audit && .venv/bin/pip-audit -r requirements.txt'
        }
      }
    }
    stage('Frontend') {
      steps {
        dir('frontend') {
          sh 'npm ci && npm run build && npm run typecheck'
          sh 'npm audit --omit=dev --audit-level=high'
        }
      }
    }
    stage('End to end') {
      steps {
        dir('frontend') {
          sh 'npx playwright install chromium && PW_CHANNEL=chromium npm run e2e'
        }
      }
    }
    stage('Images') {
      steps {
        sh 'docker build -t finedge-api:${BUILD_NUMBER} backend'
        sh 'docker build -t finedge-web:${BUILD_NUMBER} frontend'
      }
    }
  }
  post { cleanup { sh 'rm -f backend/*.db' } }
}
