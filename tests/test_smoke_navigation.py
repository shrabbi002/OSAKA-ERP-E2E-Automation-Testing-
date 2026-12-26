"""Smoke: login, open each sidebar module, the page loads without an error."""
import pytest

from pages.sidebar import MODULES

pytestmark = pytest.mark.smoke


@pytest.mark.parametrize("module", [
    pytest.param(name, id=name.replace(" ", "-"), marks=pytest.mark.tc(f"TC-SMOKE-{number:03d}"))
    for number, name in enumerate(MODULES, 1)
])
def test_module_opens(sidebar, tc, module):
    shown = sidebar.is_visible(sidebar.item(module), 5)
    tc.check(shown, f"Sidebar item visible: {'yes' if shown else 'no'}",
             f"'{module}' is not in the sidebar for this user")
    tc.drain_console()  # keep login-time errors out of this module's verdict
    opened, reached = sidebar.open_module(module)
    tc.shot(f"{module} opened")

    error = sidebar.page_error()
    heading = sidebar.content().split("\n")[0][:120]
    tc.check(not error, error or heading, f"{opened} shows an error instead of its page")
    tc.check(reached, f"Page did not change; URL is {sidebar.driver.current_url}, showing: {heading}",
             f"Clicking {opened} did not open a page")

    broken = [m for m in tc.drain_console() if "Uncaught" in m or "status of 5" in m]
    tc.check(not broken, broken[0] if broken else f"{opened} opened. First line on page: {heading}",
             f"{opened} loaded with a script or server error")
