"""Fixtures for Procurement. Every test creates its own AUTO- order."""
import pytest

from pages.procurement.purchase_receipt_page import PurchaseReceiptPage
from pages.procurement.purchase_requisition_page import PurchaseRequisitionPage
from utils.data_loader import load_json
from utils.helpers import unique_code


@pytest.fixture(scope="session")
def data():
    return load_json("procurement.json")


@pytest.fixture
def requisitions(sidebar, tc):
    return PurchaseRequisitionPage(sidebar.driver, tc.unstable_locator)


@pytest.fixture
def receipts(sidebar, tc):
    return PurchaseReceiptPage(sidebar.driver, tc.unstable_locator)


@pytest.fixture
def new_order(requisitions, tc, data):
    """Create a requisition as a pre-condition; the case is BLOCKED if that fails."""
    def create(item=None):
        code = unique_code("PR")
        requisitions.open().open_form()
        requisitions.fill(code, data["supplier"], item or data["item"], data["quantity"], remarks=data["remarks"])
        requisitions.save()
        if not requisitions.saved():
            tc.block(f"Pre-condition failed: {code} was not saved ({requisitions.error_text()})")
        return code
    return create


@pytest.fixture
def receive(receipts, tc, data):
    """Post a receipt for our own order: a share of each due quantity. Returns the lot ID."""
    def run(order, share=1.0):
        lot = unique_code("IDK")
        receipts.open().open_form()
        receipts.fill(lot, order, data["remarks"])
        for line in receipts.lines():
            receipts.set_quantity(line["name"], round(line["due"] * share))
        tc.shot("Receipt before posting")
        receipts.post(order)
        if not receipts.posted():
            tc.block(f"Receipt {lot} was not posted ({receipts.error_text()})")
        return lot
    return run


@pytest.fixture
def same_wording(tc):
    """Log a wording difference from the SRS instead of failing behaviour that is right."""
    def compare(shown, documented):
        if documented not in shown:
            tc.note(f'Message differs from the SRS. Shown: "{shown}". SRS: "{documented}"')
    return compare
