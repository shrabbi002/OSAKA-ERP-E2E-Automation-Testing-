"""Login screen."""
import pytest

from config import settings
from utils.helpers import unique_code

pytestmark = pytest.mark.smoke


@pytest.mark.tc("TC-LOGIN-001")
def test_valid_login(login_as, tc):
    sidebar = login_as()
    tc.shot("After login")
    shown = sidebar.is_visible(sidebar.item("Dashboard"), settings.TIMEOUT)
    tc.check(shown, f"Login form closed; sidebar item 'Dashboard' visible: {'yes' if shown else 'no'}",
             "The sidebar did not appear after a valid login")
    for error in sorted(set(tc.drain_console())):
        tc.note(f"Browser console error right after login: {error}")


@pytest.mark.negative
@pytest.mark.tc("TC-LOGIN-002")
def test_unknown_user_is_rejected(login_page, tc):
    # An unknown user name, so repeated runs can never lock a real test account.
    login_page.open().submit(unique_code("nouser"), "wrong-password-by-automation")
    message = login_page.error_text()
    tc.shot("After submitting invalid credentials")
    still_there = login_page.is_displayed()
    if "not found" in message.lower():
        tc.note(f"Security remark: '{message}' tells anyone that this user name does not exist. "
                "A neutral message such as 'Invalid user name or password' is safer. The SRS is silent on this.")
    tc.check(still_there and message,
             f"Login form still shown: {'yes' if still_there else 'no'}. Message: {message or '(none)'}",
             "Invalid credentials must keep the user on the login page with an error message")
