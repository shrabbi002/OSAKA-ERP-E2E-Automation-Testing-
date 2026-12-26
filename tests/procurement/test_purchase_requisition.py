"""Procurement > Purchase Requisition (SRS v1.1 Procurement, function 7)."""
import pytest
from selenium.common.exceptions import TimeoutException

from utils.helpers import unique_code

pytestmark = pytest.mark.procurement


@pytest.mark.smoke
@pytest.mark.tc("TC-PROC-001")
def test_list_opens(sidebar, requisitions, tc):
    requisitions.open()
    error = sidebar.page_error()
    tc.check(not error, error or f"List opened with {len(requisitions.table_rows(requisitions.TABLE))} rows",
             "The requisition list shows an error", mark=[requisitions.TABLE])


@pytest.mark.functional
@pytest.mark.tc("TC-PROC-002")
def test_create_requisition(requisitions, tc, data, same_wording):
    code = unique_code("PR")
    requisitions.open().open_form()
    requisitions.fill(code, data["supplier"], data["item"], data["quantity"], remarks=data["remarks"])
    tc.shot("Form filled in")
    requisitions.save()
    saved, message = requisitions.saved(), requisitions.created_message()
    row = requisitions.find_row(code) if saved else None
    tc.check(row, f'{code}: listed={bool(row)}; message: "{message or requisitions.error_text()}"',
             "The requisition was not saved and listed")
    tc.check(row["TOTAL QTY"] == str(data["quantity"]) and message, f'{code}: quantity {row["TOTAL QTY"]}, '
             f'status {row["STATUS"]}; message: "{message}"', "Wrong quantity in the list, or no confirmation message",
             mark=[requisitions.row_of(code)])
    same_wording(message, data["messages"]["created"])


@pytest.mark.functional
@pytest.mark.tc("TC-PROC-003")
def test_details_match(requisitions, new_order, tc, data):
    code = new_order()
    _, text = requisitions.components(code)
    missing = [v for v in (code, data["supplier"], data["item_name"], f'SKD {data["quantity"]}')
               if v not in text.replace("\n", " ")]
    tc.check(not missing, f"Missing from the details: {missing}" if missing else f"{code}: all values shown",
             "The details do not show what was entered", mark=[requisitions.DIALOG])


def rejected(requisitions, tc, code):
    """Save, then confirm nothing was stored. Returns the message on the form."""
    requisitions.save()
    saved = requisitions.saved(4)
    message = requisitions.error_text() if not saved else "none, the form closed"
    tc.shot("After Save")
    tc.check(not saved, f'{code}: saved={saved}; message: "{message}"', "The invalid requisition was saved")
    tc.check(message != "no message", f'{code}: not saved; message: "{message}"', "No message explains why it was not saved",
             mark=[requisitions.SAVE])
    return message


@pytest.mark.negative
@pytest.mark.parametrize("item, quantity, expected", [
    pytest.param(False, None, "mandatory", id="blank", marks=pytest.mark.tc("TC-PROC-004")),
    pytest.param(True, 0, "invalid_quantity", id="zero", marks=pytest.mark.tc("TC-PROC-005")),
    pytest.param(True, -5, "invalid_quantity", id="negative", marks=pytest.mark.tc("TC-PROC-006")),
])
def test_invalid_item_or_quantity(requisitions, tc, data, same_wording, item, quantity, expected):
    code = unique_code("PR")
    requisitions.open().open_form()
    if not item:
        requisitions.select(requisitions.ITEM, "Select finished product...")
    requisitions.fill(code, data["supplier"], data["item"] if item else None, quantity, remarks=data["remarks"])
    same_wording(rejected(requisitions, tc, code), data["messages"][expected])


@pytest.mark.negative
@pytest.mark.tc("TC-PROC-007")
def test_order_number_required(requisitions, tc, data):
    requisitions.open().open_form()
    requisitions.fill("", data["supplier"], data["item"], data["quantity"], remarks=data["remarks"])
    rejected(requisitions, tc, "Blank order number")


@pytest.mark.negative
@pytest.mark.tc("TC-PROC-008")
def test_duplicate_order_number(requisitions, new_order, tc, data):
    code = new_order()
    new_order()  # a later order, so the check cannot rely on the latest number only
    requisitions.open().open_form()
    requisitions.fill(code, data["supplier"], data["item"], data["quantity"], remarks=data["remarks"])
    requisitions.save()
    saved = requisitions.saved(5)
    message = requisitions.error_text()
    tc.shot("After the second Save")
    requisitions.open().find_row(code)
    count = len(requisitions.rows_with(code))
    tc.check(count == 1 and not saved, f"{code} listed {count} time(s); message: {message}",
             "A second requisition with the same order number was accepted", mark=[requisitions.TABLE])


@pytest.mark.functional
@pytest.mark.tc("TC-PROC-009")
def test_suggested_quantity(requisitions, tc, data):
    requisitions.open().open_form()
    requisitions.select(requisitions.ITEM, data["item"])
    text = requisitions.visible(requisitions.FORM).text
    prefilled = requisitions.visible(requisitions.SKD).get_attribute("value")
    tc.check("suggest" in text.lower() or prefilled not in ("", "0"),
             f"No suggestion on the form; quantity after choosing the item: '{prefilled}'",
             "The form does not suggest a net quantity from the stock balance", mark=[requisitions.SKD])


@pytest.mark.functional
@pytest.mark.tc("TC-PROC-010")
def test_lot_reference_field(requisitions, tc):
    requisitions.open().open_form()
    labels = [e.text.strip(" *") for e in requisitions.driver.find_elements("css selector", "div.fixed form label")]
    tc.check(any(w in label.lower() for label in labels for w in ("lot", "packing", "reference")),
             f"Fields on the form: {', '.join(labels)}", "There is no lot / packing-list reference field",
             mark=[requisitions.FIRST_SECTION])


@pytest.mark.functional
@pytest.mark.tc("TC-PROC-011")
def test_search(requisitions, new_order, tc):
    code = new_order()
    requisitions.open()
    requisitions.find_row(code)
    listed = lambda: [r["ORDER NO"] for r in requisitions.table_rows(requisitions.TABLE)]
    try:
        requisitions.wait(8).until(lambda _: listed() == [code])
    except TimeoutException:
        pass
    orders = listed()
    tc.check(orders == [code], f"Search for {code} lists: {orders}", "Search lists other requisitions too", mark=[requisitions.TABLE])
