"""Shared behaviour of the two Procurement list screens: a table plus modal forms."""
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By

from config import settings
from pages.base_page import BasePage
from utils.helpers import xpath_text


class ModalListPage(BasePage):
    PATH = ""
    OPEN_FORM = ""   # text of the button that opens the create form
    SEARCH = (By.CSS_SELECTOR, "main input[placeholder^='Search']")
    TABLE = (By.CSS_SELECTOR, "main table")
    FORM = (By.CSS_SELECTOR, "div.fixed form")
    DIALOG = (By.XPATH, "(//div[contains(@class,'fixed') and contains(@class,'inset-0') and .//button])[last()]")

    def open(self):
        self.driver.get(settings.BASE_URL + self.PATH)
        self.wait_ready()
        self.visible(self.TABLE)
        return self

    def open_form(self):
        self.click((By.XPATH, f"//main//button[normalize-space()={xpath_text(self.OPEN_FORM)}]"))
        self.visible(self.FORM)
        self.wait_ready()
        return self

    def field(self, label):
        """Form control under a label. The labels are not linked to their controls."""
        self._on_unstable(screen=type(self).__name__, element=label, used="XPath by visible label")
        return (By.XPATH, "//div[contains(@class,'fixed')]//form//label[starts-with(normalize-space(),"
                          f"{xpath_text(label)})]/following::*[self::input or self::select or self::textarea][1]")

    def dialog_text(self):
        return self.visible(self.DIALOG).text

    def field_errors(self):
        """Every validation message on the form: the browser's own and the ones the app shows."""
        return self.driver.execute_script("""
            const f = document.querySelector('div.fixed form'); if (!f) return [];
            const own = [...f.querySelectorAll('input,select,textarea')].filter(e => !e.checkValidity())
                .map(e => e.validationMessage);
            const app = [...f.querySelectorAll('p,span,div')].filter(e => !e.children.length && e.offsetParent
                && /text-(red|rose)-/.test(e.className) && e.innerText.trim().length > 3).map(e => e.innerText.trim());
            return [...own, ...app];""")

    def rows_with(self, code):
        return [r for r in self.table_rows(self.TABLE) if any(v.split("\n")[0].strip() == code for v in r.values())]

    def find_row(self, code):
        """Search for a code and return its table row as a dict, or None."""
        self.type(self.SEARCH, code)
        try:
            return self.wait(8).until(lambda _: next(iter(self.rows_with(code)), None))
        except TimeoutException:
            return None

    def row_of(self, code):
        """Locator of the table row that shows a code."""
        return (By.XPATH, f"//main//tbody/tr[.//*[normalize-space()={xpath_text(code)}]]")

    def open_details(self, code):
        self.click((By.XPATH, f"//main//tbody//button[normalize-space()={xpath_text(code)}]"))
        self.visible(self.DIALOG)
        self.wait_ready()
        return self.dialog_text()

    def error_text(self):
        """All validation text on the form plus any pop-up since capture_messages(), for the report."""
        popups = [m for m in self.messages() if "Yes, Create" not in m and "Confirm & Post" not in m and "\t" not in m]
        return " | ".join(dict.fromkeys(self.field_errors() + popups)) or "no message"

    def capture_messages(self):
        """Remember every message added to the page from now on; short toasts are easy to miss."""
        self.driver.execute_script("""
            window.__msgs = [];
            new MutationObserver(m => m.forEach(r => r.addedNodes.forEach(n => {
                const t = (n.innerText || n.textContent || '').trim(); if (t && t.length < 300) window.__msgs.push(t);
            }))).observe(document.body, {childList: true, subtree: true});""")

    def messages(self):
        return list(dict.fromkeys(self.driver.execute_script("return window.__msgs || []")))
