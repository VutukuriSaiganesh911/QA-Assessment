"""
Page Object Model — Login Page (the-internet.herokuapp.com/login)
Encapsulates all interactions with the login form.
Keeps test code clean — tests call methods, not raw Selenium selectors.
"""
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from utils.logger import get_logger

logger = get_logger("LoginPage")

LOGIN_URL = "https://the-internet.herokuapp.com/login"


class LoginPage:
    # Locators — centralised so changes to UI only need one update here
    USERNAME_INPUT = (By.ID, "username")
    PASSWORD_INPUT = (By.ID, "password")
    LOGIN_BUTTON   = (By.CSS_SELECTOR, "button[type='submit']")
    SUCCESS_MSG    = (By.CSS_SELECTOR, ".flash.success")
    ERROR_MSG      = (By.CSS_SELECTOR, ".flash.error")
    LOGOUT_BUTTON  = (By.CSS_SELECTOR, "a[href='/logout']")

    def __init__(self, driver):
        self.driver = driver
        self.wait = WebDriverWait(driver, 10)

    def open(self):
        logger.info(f"Navigating to {LOGIN_URL}")
        self.driver.get(LOGIN_URL)
        return self

    def enter_username(self, username: str):
        logger.debug(f"Entering username: {username}")
        field = self.wait.until(EC.presence_of_element_located(self.USERNAME_INPUT))
        field.clear()
        field.send_keys(username)
        return self

    def enter_password(self, password: str):
        logger.debug("Entering password")
        field = self.wait.until(EC.presence_of_element_located(self.PASSWORD_INPUT))
        field.clear()
        field.send_keys(password)
        return self

    def click_login(self):
        logger.info("Clicking login button")
        self.wait.until(EC.element_to_be_clickable(self.LOGIN_BUTTON)).click()
        return self

    def login(self, username: str, password: str):
        """Full login flow in one call."""
        return self.open().enter_username(username).enter_password(password).click_login()

    def get_success_message(self) -> str:
        msg = self.wait.until(EC.presence_of_element_located(self.SUCCESS_MSG)).text
        logger.info(f"Success message: {msg}")
        return msg

    def get_error_message(self) -> str:
        msg = self.wait.until(EC.presence_of_element_located(self.ERROR_MSG)).text
        logger.info(f"Error message: {msg}")
        return msg

    def is_logged_in(self) -> bool:
        try:
            self.wait.until(EC.presence_of_element_located(self.LOGOUT_BUTTON))
            return True
        except Exception:
            return False

    def logout(self):
        logger.info("Logging out")
        self.wait.until(EC.element_to_be_clickable(self.LOGOUT_BUTTON)).click()
