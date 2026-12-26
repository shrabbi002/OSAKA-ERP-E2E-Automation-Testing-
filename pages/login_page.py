"""Login screen (/login)."""
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By

from config import settings
from pages.base_page import TOASTS, BasePage

PASSWORD_INPUT = (By.CSS_SELECTOR, "form input[type='password']")


class LoginPage(BasePage):
    # Stable locators to use once the developers add them (see reports/locator_requests.md).
    USERNAME = [(By.ID, "username"), (By.NAME, "username"), (By.CSS_SELECTOR, "[data-testid='username']")]
    PASSWORD = [(By.ID, "password"), (By.NAME, "password"), (By.CSS_SELECTOR, "[data-testid='password']")]
    # What the screen offers today: no id, name or data-testid on either field.
    USERNAME_FALLBACK = [(By.CSS_SELECTOR, "form input[placeholder='Enter your email or ID']")]
    PASSWORD_FALLBACK = [PASSWORD_INPUT]
    SUBMIT = [(By.CSS_SELECTOR, "form button[type='submit']")]
    # The red message box has no role or test id, only styling classes.
    ERROR = (By.CSS_SELECTOR, ".bg-red-50.text-red-700, " + TOASTS[1])

    def open(self):
        self.driver.get(settings.login_url())
        settings.assert_not_live(self.driver.current_url)  # catches a redirect to Live
        self.wait_ready()
        return self

    def submit(self, username, password):
        self.type(self.first_visible("Username field", self.USERNAME, self.USERNAME_FALLBACK), username)
        self.type(self.first_visible("Password field", self.PASSWORD, self.PASSWORD_FALLBACK), password, secret=True)
        self.click(self.first_visible("Login button", self.SUBMIT))

    def is_displayed(self):
        return any(e.is_displayed() for e in self.driver.find_elements(*PASSWORD_INPUT))

    def error_text(self, timeout=None):
        def read(driver):
            for element in driver.find_elements(*self.ERROR):
                if element.is_displayed() and element.text.strip():
                    return element.text.strip()
            return False
        try:
            return self.wait(timeout).until(read)
        except TimeoutException:
            return ""

    def login(self, user):
        """Log in and wait until the login form is gone."""
        self.log.info("login as %s", user.role)
        self.open().submit(user.username, user.password)
        try:
            self.wait().until(lambda d: not self.is_displayed())
        except TimeoutException:
            raise AssertionError(f"Login as {user.role} did not leave the login page. "
                                 f"Message on screen: {self.error_text(1) or '(none)'}") from None
        settings.assert_not_live(self.driver.current_url)
        self.wait_ready()
