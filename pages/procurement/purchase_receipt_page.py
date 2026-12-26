"""Procurement > Purchase Receipts."""
import re

from selenium.webdriver.common.by import By

from pages.procurement.modal_page import ModalListPage
from utils.helpers import xpath_text


class PurchaseReceiptPage(ModalListPage):
    PATH = "/procurement/receipts"
    OPEN_FORM = "New Purchase Receipt"
    REVIEW = (By.XPATH, "//form//button[@type='submit']")
    ORDER_SEARCH = (By.CSS_SELECTOR, "input[aria-label='Search receivable orders']")

    LINES = (By.CSS_SELECTOR, "div.fixed form tbody")

    @staticmethod
    def card(order_no):
        """An order that can be ticked for receiving."""
        return (By.XPATH, f"//form//section[2]//button[.//span[normalize-space()={xpath_text(order_no)}]]")

    @staticmethod
    def review_quantity(quantity):
        """The cell with this receive quantity on the review step."""
        return (By.XPATH, f"//div[contains(@class,'fixed')]//td[normalize-space()='{quantity}']")

    def orders_in_lines(self):
        """Order numbers whose lines are in the receive table, i.e. what would be posted."""
        return self.driver.execute_script("""
            return [...new Set([...document.querySelectorAll('div.fixed form tbody td[colspan]')]
                .map(c => c.querySelector('span')).filter(Boolean).map(s => s.innerText.trim()))];""")

    def select_only(self, order_no):
        """The form pre-selects other open orders: untick them, then make sure ours is the only one."""
        self.visible(self.card(order_no))
        for other in self.orders_in_lines():
            if other != order_no:
                self.click(self.card(other))
        if order_no not in self.orders_in_lines():
            self.click(self.card(order_no))
        self.wait().until(lambda _: self.orders_in_lines() == [order_no],
                          f"Could not select only {order_no}")
        self.wait().until(lambda _: self.is_routed(), "The lines never got a destination warehouse")

    def is_routed(self):
        """Every line has a warehouse: SKD WH + SMT WH = Receiving.

        The warehouse list can load after the lines, which have no warehouse until then. Once, in a test
        run, they stayed that way and the receipt could not be posted (see docs/findings_procurement.md).
        """
        totals = dict(re.findall(r"(Receiving|SKD WH|SMT WH):\s*([\d,.]+)", self.visible(self.FORM).text))
        number = lambda key: float(totals.get(key, "0").replace(",", ""))
        return number("Receiving") > 0 and number("SKD WH") + number("SMT WH") == number("Receiving")

    def lines(self):
        """Component lines: name, due and receive quantity."""
        return self.driver.execute_script("""
            return [...document.querySelectorAll('div.fixed form tbody tr')].filter(r => r.cells.length > 6).map(r => ({
                name: r.cells[0].innerText.split('\\n')[0].trim(),
                due: +r.cells[4].innerText.split('\\n')[0].replace(/,/g, ''),
                qty: +r.cells[5].querySelector('input').value}));""")

    def set_quantity(self, component, quantity):
        self.type((By.XPATH, f"//form//tbody/tr[td[1][contains(.,{xpath_text(component)})]]/td[6]//input"), quantity)

    def fill(self, lot, order_no, remarks=""):
        self.select_only(order_no)
        if lot:
            self.type(self.field("Lot / Batch No."), lot)
        if remarks:
            self.type(self.field("Remarks"), remarks)

    def review(self, order_no):
        """Submit the form. Refuses if any order other than ours would be received."""
        assert self.orders_in_lines() == [order_no], f"Refusing to post: {self.orders_in_lines()}"
        self.capture_messages()
        self.click(self.REVIEW)

    POST = (By.XPATH, "//button[normalize-space()='Confirm & Post Receipt']")

    def reached_review(self, timeout=4):
        return self.is_visible(self.POST, timeout)

    def post(self, order_no):
        """Review and post, for our own order only."""
        self.review(order_no)
        self.click(self.POST)

    def posted(self, timeout=12):
        return self.is_gone(self.FORM, timeout) and self.is_gone(self.POST, timeout)

    def posted_message(self):
        return next((m for m in self.messages() if len(m) < 200 and "\t" not in m
                     and any(w in m.lower() for w in ("success", "recorded", "posted", "updated"))), "")

    def offers(self, order_no):
        """Is the order among the ones that can be received?"""
        self.type(self.ORDER_SEARCH, order_no)
        return self.is_visible(self.card(order_no), 4)
