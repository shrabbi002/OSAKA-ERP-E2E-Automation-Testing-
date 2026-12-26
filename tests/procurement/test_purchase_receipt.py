"""Procurement > Purchase Receipt (SRS v1.1 Procurement, function 9)."""
import pytest

from utils.helpers import unique_code

pytestmark = pytest.mark.procurement


def progress(components):
    return "; ".join(f'{n}: {c["received"]:g}/{c["expected"]:g}' for n, c in components.items())


@pytest.mark.smoke
@pytest.mark.tc("TC-PROC-012")
def test_list_opens(sidebar, receipts, tc):
    receipts.open()
    error = sidebar.page_error()
    tc.check(not error, error or f"List opened with {len(receipts.table_rows(receipts.TABLE))} rows",
             "The receipt list shows an error", mark=[receipts.TABLE])


@pytest.mark.functional
@pytest.mark.tc("TC-PROC-013")
def test_lines_follow_recipe(requisitions, receipts, new_order, tc, data):
    code = new_order()
    recipe = {n: c["per_unit"] * data["quantity"] for n, c in requisitions.components(code)[0].items()}
    receipts.open().open_form()
    receipts.select_only(code)
    due = {line["name"]: line["due"] for line in receipts.lines()}
    tc.check(recipe and due == recipe, f"Due: {due}; recipe x {data['quantity']}: {recipe}",
             "The due quantities do not match the recipe", mark=[receipts.LINES])


@pytest.mark.functional
@pytest.mark.tc("TC-PROC-014")
def test_partial_receipt(requisitions, receipts, new_order, receive, tc, data, same_wording):
    code = new_order()
    lot = receive(code, data["partial_share"])
    message = receipts.posted_message()
    components, _ = requisitions.components(code)
    tc.shot("Requisition after the partial receipt")
    status = requisitions.open().find_row(code)["STATUS"]
    right = components and all(c["received"] == round(c["expected"] * data["partial_share"]) for c in components.values())
    actual = f'{lot}: {progress(components)}; status {status}; message: "{message}"'
    tc.check(right and "partial" in status.lower(), actual,
             "Received quantity or status is wrong after a partial receipt", mark=[requisitions.row_of(code)])
    tc.check(message, actual, "No confirmation message after posting")
    same_wording(message, data["messages"]["received"])


@pytest.mark.functional
@pytest.mark.tc("TC-PROC-015")
def test_second_shipment_completes(requisitions, new_order, receive, tc, data):
    code = new_order()
    lots = [receive(code, data["partial_share"]), receive(code)]
    components, text = requisitions.components(code)
    tc.shot("Requisition after both receipts")
    status = requisitions.open().find_row(code)["STATUS"]
    right = components and all(c["received"] == c["expected"] for c in components.values())
    tc.check(right and status == "Completed" and all(lot in text for lot in lots),
             f"{progress(components)}; status {status}; lots shown: {[lot for lot in lots if lot in text]}",
             "The order is not complete, or a lot ID is missing, after the second shipment",
             mark=[requisitions.row_of(code)])


@pytest.mark.functional
@pytest.mark.tc("TC-PROC-016")
def test_stock_increases(requisitions, new_order, receive, tc, data):
    # Its own item, so receipts posted by other tests at the same time do not change the figures.
    code = new_order(data["stock_item"])
    before, _ = requisitions.components(code)
    receive(code)
    after, _ = requisitions.components(code)
    change = {n: (after[n]["stock"] - c["stock"], c["expected"]) for n, c in before.items()}
    tc.check(change and all(got == want for got, want in change.values()),
             "; ".join(f"{n}: {before[n]['stock']:g} to {after[n]['stock']:g} (received {w:g})" for n, (_, w) in change.items()),
             "Stock did not rise by the quantity received", mark=[requisitions.COMPONENTS])


@pytest.mark.negative
@pytest.mark.tc("TC-PROC-017")
def test_lot_is_mandatory(receipts, new_order, tc, data, same_wording):
    code = new_order()
    receipts.open().open_form()
    receipts.fill("", code, data["remarks"])
    receipts.review(code)
    accepted, message = receipts.reached_review(), receipts.error_text()
    tc.check(not accepted and message != "no message", f'Accepted: {accepted}; message: "{message}"',
             "A receipt without a lot ID was accepted", mark=[receipts.POST])
    same_wording(message, data["messages"]["lot_mandatory"])


@pytest.mark.negative
@pytest.mark.tc("TC-PROC-018")
def test_more_than_balance(receipts, new_order, tc, data, same_wording):
    # Stops at the review step: posting would leave an over-delivery credit that other users' orders can use.
    code = new_order()
    receipts.open().open_form()
    receipts.fill(unique_code("IDK"), code, data["remarks"])
    line = receipts.lines()[0]
    receipts.set_quantity(line["name"], line["due"] + 1)
    receipts.review(code)
    accepted, message = receipts.reached_review(), receipts.error_text()
    tc.check(not accepted, f'{line["due"] + 1} of {line["due"]} accepted up to "Confirm & Post Receipt"; message: "{message}"',
             "A quantity above the order balance is not blocked",
             mark=[receipts.review_quantity(line["due"] + 1), receipts.POST])
    same_wording(message, data["messages"]["over_balance"])


@pytest.mark.negative
@pytest.mark.tc("TC-PROC-019")
def test_duplicate_lot(receipts, new_order, receive, tc, data):
    code = new_order()
    lot = receive(code, data["partial_share"])
    receipts.open().open_form()
    receipts.fill(lot, code, data["remarks"])
    receipts.review(code)
    if receipts.reached_review():
        receipts.click(receipts.POST)
    accepted = receipts.posted(6)
    messages = [m for m in receipts.messages() if "exist" in m.lower() or "duplicate" in m.lower() or "already" in m.lower()]
    tc.shot("After the second receipt")
    tc.check(not accepted, f"{lot} accepted twice: {accepted}; message: {messages or receipts.error_text()}",
             "A second receipt with the same lot ID was accepted")


@pytest.mark.functional
@pytest.mark.tc("TC-PROC-020")
def test_completed_order_not_offered(receipts, new_order, receive, tc):
    code = new_order()
    receipts.open().open_form()
    if not receipts.offers(code):
        tc.block(f"{code} is not offered even before it is received")
    receive(code)
    receipts.open().open_form()
    offered = receipts.offers(code)
    tc.check(not offered, f"{code} offered after full receipt: {offered}", "A completed order can still be received",
             mark=[receipts.card(code)])
