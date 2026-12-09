# Separate Docker image containing the Selenium test cases and all dependencies
FROM python:3.12-slim

# Headless Chromium browser + matching ChromeDriver from Debian repositories
RUN apt-get update \
 && apt-get install -y --no-install-recommends chromium chromium-driver \
 && rm -rf /var/lib/apt/lists/*

ENV CHROME_BIN=/usr/bin/chromium \
    CHROMEDRIVER_PATH=/usr/bin/chromedriver \
    HOME=/tmp \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /tests
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY test_todo_app.py .

# JUnit XML report is written into /reports (mounted from the Jenkins workspace)
CMD ["pytest", "-v", "test_todo_app.py", "--junitxml=/reports/report.xml", "-o", "junit_family=xunit2", "-p", "no:cacheprovider"]
