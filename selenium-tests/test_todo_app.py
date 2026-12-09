"""Selenium functional tests for the deployed Flask Todo web application.

The tests run inside their own Docker container (headless Chromium) and reach
the application container over the shared Docker network via BASE_URL.
"""
import os
import time
import uuid

import pytest
from selenium import webdriver
from selenium.common.exceptions import StaleElementReferenceException
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

BASE_URL = os.environ.get("BASE_URL", "http://localhost:5000").rstrip("/")


@pytest.fixture(scope="module")
def driver():
    options = webdriver.ChromeOptions()
    options.binary_location = os.environ.get("CHROME_BIN", "/usr/bin/chromium")
    for arg in ("--headless=new", "--no-sandbox", "--disable-dev-shm-usage",
                "--disable-gpu", "--window-size=1280,900"):
        options.add_argument(arg)
    service = Service(os.environ.get("CHROMEDRIVER_PATH", "/usr/bin/chromedriver"))
    drv = webdriver.Chrome(service=service, options=options)
    drv.implicitly_wait(0)  # explicit waits only
    yield drv
    drv.quit()


def wait(driver):
    return WebDriverWait(driver, 10)


def add_task(driver, title):
    driver.get(BASE_URL + "/")
    box = wait(driver).until(EC.presence_of_element_located((By.ID, "task-input")))
    box.clear()
    box.send_keys(title)
    driver.find_element(By.ID, "add-button").click()
    wait(driver).until(EC.text_to_be_present_in_element((By.ID, "task-list"), title))


def task_xpath(title, extra_class=None):
    cls = "contains(@class,'task')" + (f" and contains(@class,'{extra_class}')" if extra_class else "")
    return f"//ul[@id='task-list']/li[{cls}][span[@class='task-title' and text()='{title}']]"


def find_task(driver, title):
    """Return the <li> of the task with this title, or None (no stale references kept)."""
    items = driver.find_elements(By.XPATH, task_xpath(title))
    return items[0] if items else None


def click_task_button(driver, title, button_class):
    """Click a button inside the task row, re-locating it if the page re-renders."""
    locator = (By.XPATH, task_xpath(title) + f"//button[contains(@class,'{button_class}')]")
    for _ in range(5):
        try:
            wait(driver).until(EC.element_to_be_clickable(locator)).click()
            return
        except StaleElementReferenceException:
            time.sleep(0.3)
    raise AssertionError(f"Could not click {button_class} for task {title!r}")


def test_01_home_page_loads(driver):
    """The home page is served and shows the title, heading and add form."""
    driver.get(BASE_URL + "/")
    assert "Todo App" in driver.title
    assert driver.find_element(By.ID, "page-heading").text == "My Todo List"
    assert driver.find_element(By.ID, "task-input").is_displayed()
    assert driver.find_element(By.ID, "add-button").is_displayed()


def test_02_health_endpoint_reports_database(driver):
    """The app reports a live connection to its PostgreSQL database server."""
    driver.get(BASE_URL + "/health")
    body = driver.find_element(By.TAG_NAME, "body").text
    assert '"status":"ok"' in body.replace(" ", "")
    assert "PostgreSQL" in body


def test_03_add_task_is_persisted(driver):
    """A task added through the UI is stored in the DB and survives a reload."""
    title = f"Selenium task {uuid.uuid4().hex[:8]}"
    add_task(driver, title)
    driver.refresh()
    wait(driver).until(EC.presence_of_element_located((By.ID, "task-list")))
    assert find_task(driver, title) is not None


def test_04_mark_task_done(driver):
    """Clicking Done marks the task as completed (strike-through)."""
    title = f"Complete me {uuid.uuid4().hex[:8]}"
    add_task(driver, title)
    click_task_button(driver, title, "toggle-button")
    done_row = wait(driver).until(EC.presence_of_element_located((By.XPATH, task_xpath(title, "done"))))
    assert done_row.find_element(By.CLASS_NAME, "toggle-button").text == "Undo"


def test_05_delete_task(driver):
    """Clicking Delete removes the task from the list and the database."""
    title = f"Delete me {uuid.uuid4().hex[:8]}"
    add_task(driver, title)
    click_task_button(driver, title, "delete-button")
    wait(driver).until(EC.invisibility_of_element_located((By.XPATH, task_xpath(title))))
    assert find_task(driver, title) is None
