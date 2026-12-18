"""Selenium helpers for pages whose data is only reachable through the
"Share & Export -> Get table as CSV" widget."""

from __future__ import annotations

from selenium import webdriver
from selenium.webdriver import ActionChains
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By

MOBILE_UA = (
    "Mozilla/5.0 (Windows Phone 10.0; Android 4.2.1; Microsoft; Lumia 640 XL LTE) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/42.0.2311.135 Mobile Safari/537.36 Edge/12.10166"
)


def make_driver(headless: bool = True, fast_load: bool = False) -> webdriver.Chrome:
    """Create a Chrome driver.

    ``fast_load`` stops waiting for full page load (``page_load_strategy='none'``)
    and uses a mobile user agent; callers must then wait explicitly for elements.
    """
    options = Options()
    if headless:
        options.add_argument("--headless")
    if fast_load:
        options.page_load_strategy = "none"
        options.add_argument(f"--user-agent={MOBILE_UA}")
    return webdriver.Chrome(options=options)


def export_table_csv(
    driver: webdriver.Chrome,
    share_xpath: str,
    csv_element_id: str,
    hover_xpath: str | None = None,
) -> str:
    """Open a table's *Share & Export* menu, click *Get table as CSV* and return the CSV text.

    The site renders the CSV inside a ``<pre id=csv_...>`` element; the text before the
    header row (the table caption) is stripped by the caller.
    """
    if hover_xpath:
        ActionChains(driver).move_to_element(driver.find_element(By.XPATH, hover_xpath)).perform()
    ActionChains(driver).move_to_element(driver.find_element(By.XPATH, share_xpath)).perform()
    driver.find_elements(By.CLASS_NAME, "tooltip")[2].click()  # third entry: "Get table as CSV"
    return driver.find_element(By.ID, csv_element_id).get_attribute("innerHTML")
