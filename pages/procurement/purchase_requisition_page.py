"""Procurement > Purchase Requisitions."""
from selenium.webdriver.common.by import By

from pages.procurement.modal_page import ModalListPage


class PurchaseRequisitionPage(ModalListPage):
    PATH = "/procurement/requisitions"
    OPEN_FORM = "New Requisition"
    SAVE = (By.XPATH, "//form//button[@type='submit']")
    FIRST_SECTION = (By.CSS_SELECTOR, "div.fixed form section")
    COMPONENTS = (By.XPATH, "//div[contains(@class,'fixed')]//table[contains(.,'STOCK') or contains(.,'Stock')]")
    ITEM = (By.CSS_SELECTOR, "div.fixed form tbody tr:last-child select")
    SKD = (By.CSS_SELECTOR, "div.fixed form tbody tr:last-child td:nth-child(3) input")
    CKD = (By.CSS_SELECTOR, "div.fixed form tbody tr:last-child td:nth-child(4) input")

    def fill(self, order_no, supplier, item=None, skd=None, ckd=None, remarks=""):
        self.type(self.field("Order No."), order_no)
        self.select(self.field("Supplier"), supplier)
        if item:
            self.select(self.ITEM, item)
        for locator, quantity in ((self.SKD, skd), (self.CKD, ckd)):
            if quantity is not None:
                self.type(locator, quantity)
        if remarks:
            self.type(self.field("Remarks"), remarks)

    CONFIRM = (By.XPATH, "//button[normalize-space()='Yes, Create']")

    def save(self):
        """Submit the form, and confirm if the app asks "Are you sure?"."""
        self.capture_messages()
        if not self.visible(self.SAVE).is_enabled():
            return  # the form is already flagged as invalid
        self.click(self.SAVE)
        if self.is_visible(self.CONFIRM, 3):
            self.click(self.CONFIRM)

    def saved(self, timeout=10):
        """True once the form has closed after saving."""
        return self.is_gone(self.FORM, timeout)

    def created_message(self):
        return next((m for m in self.messages() if "success" in m.lower()), "")

    def components(self, order_no):
        """Open the details and read each component: recipe quantity, stock, received, expected."""
        self.open()
        assert self.find_row(order_no), f"{order_no} is not in the list"
        text = self.open_details(order_no)
        rows = self.driver.execute_script("""
            const n = t => +t.replace(/[^0-9.]/g, '');
            return [...arguments[0].querySelectorAll('table')].filter(t => /STOCK/i.test(t.tHead?.innerText || ''))
                .flatMap(t => [...t.tBodies[0].rows]).filter(r => r.cells.length > 4).map(r => {
                    const [rec, exp] = r.cells[2].innerText.split('\\n')[0].split('/').map(n);
                    return {name: r.cells[0].innerText.split('\\n')[0].trim(),
                            per_unit: n((r.cells[0].innerText.match(/×([\\d.]+)/) || [0, '0'])[1]),
                            stock: n(r.cells[1].innerText), received: rec, expected: exp};});""",
                                          self.visible(self.DIALOG))
        return {r["name"]: r for r in rows}, text
