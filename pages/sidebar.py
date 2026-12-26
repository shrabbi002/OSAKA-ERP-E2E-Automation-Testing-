"""Left menu, found by visible label (the items have no id or data-testid)."""
import re

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By

from pages.base_page import BasePage
from utils.helpers import xpath_text

MODULES = ["Dashboard", "HR Management", "Payroll Management", "Procurement Management",
           "Inventory Management", "Production Management", "Refine Management",
           "Waste Management", "System Configuration"]

ERROR_PAGE = re.compile(
    r"page you are looking for does not exist|server returned status \d+|page not found|not found\s*404|404\s*(-|\||:)?\s*not found|internal server error|"
    r"something went wrong|service unavailable|bad gateway|unexpected application error|"
    r"access denied|unauthori[sz]ed|forbidden|this site can.t be reached", re.I)


class Sidebar(BasePage):
    """Dashboard is a link. Every other module is a button that reveals its sub-menu links."""

    def item(self, label):
        return (By.XPATH, f"//aside//*[self::a or self::button][normalize-space()={xpath_text(label)}]")

    def sub_links(self, label):
        return (By.XPATH, f"//aside//button[normalize-space()={xpath_text(label)}]/..//a[@href]")

    def content(self):
        """Visible page text without the menu."""
        return self.driver.execute_script("""
            const main = document.querySelector('main, [role=main]');
            if (main) return main.innerText.trim();
            const menu = document.querySelector('aside');
            return document.body.innerText.replace(menu ? menu.innerText : '', '').trim();
        """) or ""

    def expand(self, label):
        """Open a module's group if needed. Returns its sub-menu links as [(name, url)]."""
        if not self.is_visible(self.sub_links(label), 0.5):
            self.click(self.item(label))
            self.visible(self.sub_links(label))
        return [(e.text.strip(), e.get_attribute("href")) for e in self.driver.find_elements(*self.sub_links(label))]

    def open_module(self, label):
        """Open Dashboard, or a module's first sub-menu. Returns (what was opened, reached its URL)."""
        if label == "Dashboard":
            opened, link = label, self.item(label)
        else:
            opened, link = f"{label} > {self.expand(label)[0][0]}", self.sub_links(label)
        url = self.visible(link).get_attribute("href")
        self.click(link)
        try:
            self.wait().until(lambda d: d.current_url.split("?")[0].rstrip("/") == url.rstrip("/"))
            reached = True
            self.wait().until(lambda d: self.content())
        except TimeoutException:
            reached = self.driver.current_url.split("?")[0].rstrip("/") == url.rstrip("/")
        self.wait_ready()
        return opened, reached

    def page_error(self):
        """Text of an error page, or '' when the page looks healthy."""
        content = self.content()
        if not content:
            return "The page content is blank"
        match = ERROR_PAGE.search(content)
        return f"Error page shown: {content[:200]}" if match else ""
