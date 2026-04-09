"""
Page Object Model — XSS Testing Page (the-internet.herokuapp.com/xss)
Tests that the application correctly sanitises user input.
An XSS vulnerability exists if a script tag executes in the browser.
"""
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from utils.logger import get_logger

logger = get_logger("XSSPage")

XSS_URL = "https://the-internet.herokuapp.com/xss"

# Common XSS payloads to test
XSS_PAYLOADS = [
    "<script>alert('XSS')</script>",
    "<img src=x onerror=alert('XSS')>",
    "'\"><script>alert(document.cookie)</script>",
    "<svg onload=alert('XSS')>",
]


class XSSPage:
    INPUT_FIELD   = (By.ID, "search")
    SUBMIT_BUTTON = (By.CSS_SELECTOR, "input[type='submit']")
    RESULT_DIV    = (By.ID, "result")

    def __init__(self, driver):
        self.driver = driver
        self.wait = WebDriverWait(driver, 10)

    def open(self):
        logger.info(f"Navigating to {XSS_URL}")
        self.driver.get(XSS_URL)
        return self

    def enter_input(self, text: str):
        logger.debug(f"Entering input: {text[:50]}")
        field = self.wait.until(EC.presence_of_element_located(self.INPUT_FIELD))
        field.clear()
        field.send_keys(text)
        return self

    def submit(self):
        self.wait.until(EC.element_to_be_clickable(self.SUBMIT_BUTTON)).click()
        return self

    def alert_is_present(self) -> bool:
        """Returns True if a JS alert fired — means XSS was successful (BUG)."""
        try:
            WebDriverWait(self.driver, 2).until(EC.alert_is_present())
            alert = self.driver.switch_to.alert
            logger.warning(f"XSS ALERT FIRED: {alert.text} — this is a vulnerability!")
            alert.dismiss()
            return True
        except Exception:
            return False

    def get_result_text(self) -> str:
        try:
            return self.wait.until(EC.presence_of_element_located(self.RESULT_DIV)).text
        except Exception:
            return ""

    def test_payload(self, payload: str) -> dict:
        """Tests a single XSS payload. Returns result dict."""
        self.open().enter_input(payload).submit()
        fired = self.alert_is_present()
        result_text = self.get_result_text()
        status = "VULNERABLE" if fired else "SAFE"
        logger.info(f"XSS test [{status}] payload={payload[:40]}")
        return {"payload": payload, "status": status, "alert_fired": fired, "result_text": result_text}
