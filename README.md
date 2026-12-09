# Todo App – Jenkins CI/CD Pipeline (CSC336 Assignment 3)

A simple **Flask** Todo web application that stores its data in a **PostgreSQL** database server,
deployed by a **Jenkins Declarative Pipeline** running on an **AWS EC2** instance.

## Pipeline stages
| Stage | What happens |
|-------|--------------|
| 1. Code Linting | Checkout from GitHub, `flake8` lint (console + `lint-report.txt` / `lint-report.xml`) inside a `python:3.12-slim` Docker agent |
| 2. Code Build | Install dependencies in a virtualenv, `pip check`, `compileall`, import check |
| 3. Containerized Deployment | Build `todo-flask-app` image, run `postgres:16-alpine` (`todo-db`) and app (`todo-app`) on Docker network `todo-net`, verify `/health` on port **8000** |
| 4. Containerized Selenium Testing | Build `todo-selenium-tests` image (Python + Chromium + ChromeDriver + Selenium + pytest), run 5 tests against `http://todo-app:5000`, write `reports/report.xml` (JUnit XML), publish & archive |
| 5. Email Notification | `emailext` in `post { always }` – build number, status, build URL, `report.xml` attached |

The pipeline is triggered automatically by a GitHub webhook (`http://<EC2-IP>:8082/github-webhook/`).

## Layout
```
app/              Flask app, templates, Dockerfile
selenium-tests/   Selenium test cases + Dockerfile for the test image
Jenkinsfile       Declarative pipeline
```
