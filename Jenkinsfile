// Flow: test -> build images -> deploy dev -> (approval) deploy UAT -> (sign-off) deploy production.
// Requires: a Linux agent with Python 3.12, Node 22, Chromium dependencies and Docker; a registry;
// SSH access to each on-prem server, which holds a checkout of this repository and its deploy/env/<env>.env.
// Set REGISTRY, DEV_HOST, UAT_HOST and PROD_HOST as Jenkins variables, and add an SSH credential "finedge-deploy".
pipeline {
  agent any
  options { timestamps(); disableConcurrentBuilds() }
  stages {
    stage('Backend') {
      steps {
        dir('backend') {
          sh 'python3 -m venv .venv && .venv/bin/pip install -q -r requirements-dev.txt'
          sh '.venv/bin/python -m pytest -q'
          sh '.venv/bin/pip install -q pip-audit && .venv/bin/pip-audit -r requirements.txt'
        }
      }
    }
    stage('Migrations on PostgreSQL') {
      steps {
        sh '''
          docker run -d --rm --name pg-$BUILD_TAG -e POSTGRES_PASSWORD=ci -p 127.0.0.1:55432:5432 postgres:16-alpine
          until docker exec pg-$BUILD_TAG pg_isready -U postgres; do sleep 1; done
          cd backend
          export FINEDGE_DATABASE_URL=postgresql+psycopg://postgres:ci@127.0.0.1:55432/postgres
          .venv/bin/alembic upgrade head && .venv/bin/alembic check
        '''
      }
      post { always { sh 'docker stop pg-$BUILD_TAG || true' } }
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
      when { branch 'main' }
      steps {
        script { env.TAG = sh(returnStdout: true, script: 'git rev-parse --short=12 HEAD').trim() }
        sh 'docker build -t ${REGISTRY}finedge-api:$TAG backend && docker push ${REGISTRY}finedge-api:$TAG'
        sh 'docker build -t ${REGISTRY}finedge-web:$TAG frontend && docker push ${REGISTRY}finedge-web:$TAG'
      }
    }
    stage('Deploy dev') {
      when { branch 'main' }
      steps { deploy('dev', env.DEV_HOST) }
    }
    stage('Deploy UAT') {
      when { branch 'main'; beforeInput true }
      input { message 'Dev checked. Deploy this build to UAT?' }
      steps { deploy('uat', env.UAT_HOST) }
    }
    stage('Deploy production') {
      when { branch 'main'; beforeInput true }
      input { message 'Has UAT signed off this build? Deploy to production?'; ok 'Release' }
      steps { deploy('prod', env.PROD_HOST) }
    }
  }
  post { cleanup { sh 'rm -f backend/*.db' } }
}

def deploy(String name, String host) {
  sshagent(['finedge-deploy']) {
    // The server checks out the same commit as the images, so compose files and code always match.
    sh """ssh deploy@${host} 'cd /opt/finedge && git fetch -q && git checkout -q ${env.TAG} && \
      REGISTRY=${env.REGISTRY} UAT_APPROVED_TAG=${env.TAG} deploy/deploy.sh ${name} ${env.TAG}'"""
  }
}
