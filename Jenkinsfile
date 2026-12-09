// CSC336 DevOps - Assignment 3 (FA23-BCT-020)
// Declarative CI/CD pipeline: Lint -> Build -> Containerized Deploy -> Containerized Selenium Tests -> Email
pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        buildDiscarder(logRotator(numToKeepStr: '20'))
        timeout(time: 30, unit: 'MINUTES')
    }

    // Build is started automatically by the GitHub webhook (push event)
    triggers {
        githubPush()
    }

    environment {
        APP_IMAGE      = 'todo-flask-app'
        TEST_IMAGE     = 'todo-selenium-tests'
        DOCKER_NETWORK = 'todo-net'
        DB_CONTAINER   = 'todo-db'
        APP_CONTAINER  = 'todo-app'
        DB_VOLUME      = 'todo-db-data'
        APP_HOST_PORT  = '8000'
        DB_NAME        = 'tododb'
        DB_USER        = 'todo'
        DB_PASSWORD    = 'todo_pass_020'
        REPORT_DIR     = 'reports'
    }

    stages {
        stage('Stage 1: Code Linting') {
            agent {
                docker {
                    image 'python:3.12-slim'
                    reuseNode true
                }
            }
            environment { HOME = "${WORKSPACE}" }
            steps {
                echo 'Fetching source code from GitHub...'
                script {
                    def scmVars = checkout scm
                    echo "Repository : ${scmVars.GIT_URL}"
                    echo "Branch     : ${scmVars.GIT_BRANCH}"
                    echo "Commit     : ${scmVars.GIT_COMMIT}"
                }
                sh '''
                    rm -rf "${REPORT_DIR}" && mkdir -p "${REPORT_DIR}"

                    python -m venv .venv-lint
                    . .venv-lint/bin/activate
                    pip install --quiet --no-cache-dir -r requirements-dev.txt

                    echo "===== flake8 lint report ====="
                    # JUnit-style lint report (archived) + human readable report (console + file)
                    flake8 --format junit-xml --output-file "${REPORT_DIR}/lint-report.xml" app selenium-tests || true
                    flake8 --count --statistics --show-source --tee \
                           --output-file "${REPORT_DIR}/lint-report.txt" app selenium-tests
                    echo "flake8 finished: 0 issues found in app/ and selenium-tests/" | tee -a "${REPORT_DIR}/lint-report.txt"
                    echo "Lint passed: no syntax errors or PEP8 violations found."
                '''
            }
            post {
                always {
                    archiveArtifacts artifacts: 'reports/lint-report.*', allowEmptyArchive: true
                }
            }
        }

        stage('Stage 2: Code Build') {
            agent {
                docker {
                    image 'python:3.12-slim'
                    reuseNode true
                }
            }
            environment { HOME = "${WORKSPACE}" }
            steps {
                sh '''
                    python -m venv .venv-build
                    . .venv-build/bin/activate
                    echo "Installing application dependencies..."
                    pip install --quiet --no-cache-dir -r app/requirements.txt
                    pip check
                    pip list | grep -Ei "flask|psycopg2|gunicorn"

                    echo "Compiling application sources..."
                    python -m compileall -q app
                    cd app && python -c "import app; print('Application module imported successfully:', app.app.name)"
                '''
                echo 'Build completed successfully.'
            }
        }

        stage('Stage 3: Containerized Deployment') {
            steps {
                sh '''
                    echo "Building application Docker image..."
                    docker build -t ${APP_IMAGE}:${BUILD_NUMBER} -t ${APP_IMAGE}:latest app

                    echo "Creating Docker network for app <-> database communication..."
                    docker network inspect ${DOCKER_NETWORK} >/dev/null 2>&1 || docker network create ${DOCKER_NETWORK}

                    echo "Removing previous deployment (if any)..."
                    docker rm -f ${APP_CONTAINER} ${DB_CONTAINER} >/dev/null 2>&1 || true

                    echo "Starting PostgreSQL database server container..."
                    docker run -d --name ${DB_CONTAINER} --network ${DOCKER_NETWORK} \
                        --restart unless-stopped \
                        -e POSTGRES_DB=${DB_NAME} -e POSTGRES_USER=${DB_USER} -e POSTGRES_PASSWORD=${DB_PASSWORD} \
                        -v ${DB_VOLUME}:/var/lib/postgresql/data \
                        postgres:16-alpine

                    echo "Starting web application container..."
                    docker run -d --name ${APP_CONTAINER} --network ${DOCKER_NETWORK} \
                        --restart unless-stopped \
                        -p ${APP_HOST_PORT}:5000 \
                        -e DB_HOST=${DB_CONTAINER} -e DB_NAME=${DB_NAME} \
                        -e DB_USER=${DB_USER} -e DB_PASSWORD=${DB_PASSWORD} \
                        ${APP_IMAGE}:${BUILD_NUMBER}

                    echo "Waiting for the application to become healthy on port ${APP_HOST_PORT}..."
                    for i in $(seq 1 30); do
                        if curl -fsS http://localhost:${APP_HOST_PORT}/health; then
                            echo ""
                            echo "Application is reachable on port ${APP_HOST_PORT} and connected to the database."
                            break
                        fi
                        if [ "$i" -eq 30 ]; then
                            echo "Application did not become healthy in time"
                            docker logs ${APP_CONTAINER} || true
                            exit 1
                        fi
                        sleep 2
                    done

                    curl -fsS -o /dev/null -w "GET / -> HTTP %{http_code}\\n" http://localhost:${APP_HOST_PORT}/
                    docker ps --filter "name=todo-" --format "table {{.Names}}\\t{{.Image}}\\t{{.Status}}\\t{{.Ports}}"
                '''
            }
        }

        stage('Stage 4: Containerized Selenium Testing') {
            steps {
                sh '''
                    echo "Building Selenium test image..."
                    docker build -t ${TEST_IMAGE}:latest selenium-tests

                    mkdir -p "${WORKSPACE}/${REPORT_DIR}"
                    echo "Running Selenium tests in a container against http://${APP_CONTAINER}:5000 ..."
                    docker run --rm --name todo-selenium-${BUILD_NUMBER} \
                        --network ${DOCKER_NETWORK} --shm-size=1g \
                        --user "$(id -u):$(id -g)" \
                        -e BASE_URL=http://${APP_CONTAINER}:5000 \
                        -v "${WORKSPACE}/${REPORT_DIR}:/reports" \
                        ${TEST_IMAGE}:latest

                    echo "JUnit XML report generated:"
                    ls -l "${REPORT_DIR}/report.xml"
                '''
            }
        }
    }

    post {
        always {
            junit allowEmptyResults: true, testResults: 'reports/report.xml'
            archiveArtifacts artifacts: 'reports/**', allowEmptyArchive: true, fingerprint: true
            echo 'Pipeline execution completed'
            emailext(
                to: "${env.NOTIFY_EMAIL}",
                subject: "Jenkins Build #${env.BUILD_NUMBER} - ${env.JOB_NAME} - ${currentBuild.currentResult}",
                mimeType: 'text/html',
                attachmentsPattern: 'reports/report.xml',
                body: """
                    <h2>Jenkins CI/CD Pipeline Notification</h2>
                    <table border="1" cellpadding="6" style="border-collapse:collapse">
                      <tr><td><b>Job</b></td><td>${env.JOB_NAME}</td></tr>
                      <tr><td><b>Build Number</b></td><td>${env.BUILD_NUMBER}</td></tr>
                      <tr><td><b>Status</b></td><td>${currentBuild.currentResult}</td></tr>
                      <tr><td><b>Build URL</b></td><td><a href="${env.BUILD_URL}">${env.BUILD_URL}</a></td></tr>
                      <tr><td><b>Duration</b></td><td>${currentBuild.durationString}</td></tr>
                    </table>
                    <p>The Selenium test execution report (<code>report.xml</code>, JUnit XML format) is attached
                    when the test stage was reached.</p>
                    <p>Console output: <a href="${env.BUILD_URL}console">${env.BUILD_URL}console</a></p>
                """
            )
        }
        success {
            echo 'Pipeline executed successfully'
        }
        failure {
            echo 'Pipeline execution failed'
        }
    }
}
