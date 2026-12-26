"""Base class for every page object. Explicit waits only."""
from selenium.common.exceptions import (ElementClickInterceptedException, NoSuchElementException,
                                        StaleElementReferenceException, TimeoutException)
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

from config import settings
from utils import logger
from utils.helpers import xpath_text

# role=progressbar is NOT a loader here: the dashboard uses it for production progress bars.
LOADERS = (By.CSS_SELECTOR, "[aria-busy='true'], .animate-spin, .animate-pulse, .loader, .spinner")
# Generic patterns; confirm OSAKA's real toast during Discovery.
TOASTS = (By.CSS_SELECTOR, "[role='alert'], [role='status'], .toast, .toast-message, .Toastify__toast, "
                           ".swal2-popup, .ant-message-notice, .ant-notification-notice, .alert")


class BasePage:
    def __init__(self, driver, on_unstable_locator=None):
        self.driver = driver
        self.log = logger.get(type(self).__name__)
        self._on_unstable = on_unstable_locator or (lambda **_: None)

    def wait(self, timeout=None):
        return WebDriverWait(self.driver, timeout or settings.TIMEOUT,
                             ignored_exceptions=(NoSuchElementException, StaleElementReferenceException))

    # --- finding -----------------------------------------------------------
    def visible(self, locator, timeout=None):
        return self.wait(timeout).until(EC.visibility_of_element_located(locator),
                                        f"Not visible: {locator}")

    def is_visible(self, locator, timeout=1):
        try:
            return bool(self.visible(locator, timeout))
        except TimeoutException:
            return False

    def is_gone(self, locator, timeout=1):
        try:
            return bool(self.wait(timeout).until(EC.invisibility_of_element_located(locator)))
        except TimeoutException:
            return False

    def first_visible(self, name, stable, fallback=(), timeout=None):
        """First match from the stable locators, else a fallback (logged as a locator request)."""
        def search(driver):
            for is_fallback, group in ((False, stable), (True, fallback)):
                for locator in group:
                    for element in driver.find_elements(*locator):
                        if element.is_displayed():
                            return element, locator, is_fallback
            return False
        element, locator, is_fallback = self.wait(timeout).until(
            search, f"No visible element for '{name}'. Tried: {[*stable, *fallback]}")
        if is_fallback:
            self._on_unstable(screen=type(self).__name__, element=name, used=f"{locator[0]}: {locator[1]}")
        return element

    # --- actions -----------------------------------------------------------
    def click(self, target):
        """Click a locator or element, waiting out overlays that cover it."""
        def attempt(driver):
            element = driver.find_element(*target) if isinstance(target, tuple) else target
            driver.execute_script("arguments[0].scrollIntoView({block:'center'})", element)
            if not (element.is_displayed() and element.is_enabled()):
                return False
            try:
                element.click()
                return True
            except ElementClickInterceptedException:
                return False
        self.log.info("click %s", target if isinstance(target, tuple) else "element")
        self.wait().until(attempt, f"Not clickable: {target}")

    def type(self, target, text, secret=False):
        element = self.visible(target) if isinstance(target, tuple) else target
        element.send_keys(Keys.CONTROL, "a")
        element.send_keys(Keys.DELETE)
        element.send_keys(str(text))
        self.log.info("type %s", "***" if secret else repr(text))

    def select(self, locator, label):
        """Choose by visible text: native <select>, or a custom dropdown with role=option."""
        element = self.visible(locator)
        if element.tag_name == "select":
            self.wait().until(lambda d: label in [o.text.strip() for o in Select(element).options],
                              f"Option {label!r} not in {locator}")
            Select(element).select_by_visible_text(label)
        else:
            self.click(element)
            self.click((By.XPATH, f"//*[@role='option'][normalize-space()={xpath_text(label)}]"))
        self.log.info("select %r", label)

    def pick_date(self, locator, date):
        """Set a date. Native inputs take ISO via JS; others are typed (dd/mm/yyyy, to be confirmed)."""
        element = self.visible(locator)
        if element.get_attribute("type") == "date":
            self.driver.execute_script(
                "const e=arguments[0];"
                "Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,arguments[1]);"
                "e.dispatchEvent(new Event('input',{bubbles:true}));"
                "e.dispatchEvent(new Event('change',{bubbles:true}));", element, date.isoformat())
        else:
            self.type(element, f"{date:%d/%m/%Y}")
            element.send_keys(Keys.TAB)

    # --- reading -----------------------------------------------------------
    def table_rows(self, locator=(By.CSS_SELECTOR, "table")):
        """Table body as a list of dicts keyed by column header."""
        return self.driver.execute_script("""
            const t = arguments[0], txt = c => c.innerText.trim();
            const head = [...t.querySelectorAll('thead th')].map(txt);
            return [...t.querySelectorAll('tbody tr')].map(r => Object.fromEntries(
                [...r.cells].map((c, i) => [head[i] || `col${i + 1}`, txt(c)])));
        """, self.visible(locator))

    def wait_toast(self, timeout=None):
        """Text of the first visible toast / alert message."""
        def read(driver):
            for element in driver.find_elements(*TOASTS):
                if element.is_displayed() and element.text.strip():
                    return element.text.strip()
            return False
        return self.wait(timeout).until(read, "No toast or alert message appeared")

    def wait_ready(self, timeout=None):
        """Document loaded and no visible loader."""
        def ready(driver):
            return (driver.execute_script("return document.readyState") == "complete"
                    and not any(e.is_displayed() for e in driver.find_elements(*LOADERS)))
        self.wait(timeout).until(ready, "Page still loading (a loader stayed visible)")
