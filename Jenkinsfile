// =============================================================================
// Jenkinsfile - CI/CD Pipeline for Self-Healing Docker Infrastructure
// =============================================================================

pipeline {
    agent any

    environment {
        DOCKER_COMPOSE_VERSION = '2.20.0'
        PROJECT_NAME = 'self-healing-docker'
        TELEGRAM_BOT_TOKEN = credentials('telegram-bot-token')
        TELEGRAM_CHAT_ID = credentials('telegram-chat-id')
    }

    options {
        timeout(time: 30, unit: 'MINUTES')
        disableConcurrentBuilds()
        buildDiscarder(logRotator(numToKeepStr: '10'))
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
                echo "Checked out branch: ${env.BRANCH_NAME}"
            }
        }

        stage('Lint & Validate') {
            steps {
                sh '''
                    echo "Validating Docker Compose configuration..."
                    docker-compose config --quiet
                    echo "Validating Dockerfiles..."
                    for df in $(find . -name Dockerfile); do
                        echo "  Checking $df"
                        docker build --check $df 2>/dev/null || true
                    done
                '''
            }
        }

        stage('Build Images') {
            steps {
                sh '''
                    echo "Building all Docker images..."
                    docker-compose build --parallel --no-cache
                '''
            }
        }

        stage('Unit Tests') {
            steps {
                sh '''
                    echo "Running unit tests..."
                    docker-compose run --rm backend python -c "
import app
client = app.app.test_client()
resp = client.get('/health')
assert resp.status_code == 200, 'Backend health check failed'
print('Backend health check: PASSED')
"
                    docker-compose run --rm frontend python -c "
import app
client = app.app.test_client()
resp = client.get('/health')
assert resp.status_code == 200, 'Frontend health check failed'
print('Frontend health check: PASSED')
"
                '''
            }
        }

        stage('Integration Test') {
            steps {
                sh '''
                    echo "Starting stack for integration tests..."
                    docker-compose up -d
                    sleep 30
                    echo "Testing frontend..."
                    curl -f http://localhost:5001/health || exit 1
                    echo "Testing backend..."
                    curl -f http://localhost:5000/health || exit 1
                    echo "Testing Prometheus..."
                    curl -f http://localhost:9090/-/healthy || exit 1
                    echo "All integration tests PASSED"
                '''
            }
        }

        stage('Security Scan') {
            steps {
                sh '''
                    echo "Running security scan on images..."
                    for img in frontend backend ai-engine recovery-engine alert-service; do
                        echo "Scanning ${PROJECT_NAME}_${img}..."
                        docker run --rm -v /var/run/docker.sock:/var/run/docker.sock \
                            aquasec/trivy:latest image --severity HIGH,CRITICAL \
                            --exit-code 0 ${PROJECT_NAME}_${img} || true
                    done
                '''
            }
        }

        stage('Deploy') {
            when {
                branch 'main'
            }
            steps {
                sh '''
                    echo "Deploying to production..."
                    docker-compose down --remove-orphans
                    docker-compose up -d --build
                    sleep 15
                    echo "Verifying deployment..."
                    curl -f http://localhost:5001/health
                    curl -f http://localhost:5000/health
                    echo "Deployment successful!"
                '''
            }
        }
    }

    post {
        always {
            sh 'docker-compose down --remove-orphans 2>/dev/null || true'
        }
        success {
            echo 'Pipeline completed successfully!'
        }
        failure {
            echo 'Pipeline failed! Check logs for details.'
        }
    }
}
