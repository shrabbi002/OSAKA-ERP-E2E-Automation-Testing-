"""Fixtures, evidence capture and report generation."""
import os
from datetime import datetime

import pytest

from config import settings
from pages.login_page import LoginPage
from pages.sidebar import Sidebar
from utils import logger
from utils.driver_factory import create_driver
from utils.recorder import Blocked, Recorder

RESULT_KEY = "osaka_result"
_recorder = pytest.StashKey()


class RunReport:
    """Collects results (also from pytest-xdist workers) and writes the report files."""

    def __init__(self, run_id):
        self.run_id = run_id
        self.started = datetime.now()
        self.results = []

    @pytest.hookimpl
    def pytest_runtest_logreport(self, report):
        if report.when == "teardown":
            self.results += [value for key, value in report.user_properties if key == RESULT_KEY]

    @pytest.hookimpl(trylast=True)
    def pytest_sessionfinish(self, session):
        if not self.results:
            return
        from utils.report_builder import write_reports
        meta = {
            "run_id": self.run_id, "environment": settings.ENVIRONMENT, "base_url": settings.BASE_URL,
            "version": settings.APP_VERSION, "started": f"{self.started:%Y-%m-%d %H:%M:%S}",
            "duration": round((datetime.now() - self.started).total_seconds(), 1),
        }
        self.summary = write_reports(meta, self.results)

    def pytest_terminal_summary(self, terminalreporter):
        if hasattr(self, "summary"):
            terminalreporter.section("OSAKA test report")
            terminalreporter.write_line(self.summary)


def pytest_configure(config):
    is_worker = hasattr(config, "workerinput")
    if not is_worker:
        os.environ["OSAKA_RUN_ID"] = f"{datetime.now():%Y-%m-%d_%H%M%S}"
    config.osaka_run_id = os.environ["OSAKA_RUN_ID"]
    logger.setup(config.osaka_run_id)
    if not is_worker:
        config.pluginmanager.register(RunReport(config.osaka_run_id), "osaka-report")


def pytest_collection_modifyitems(config, items):
    """Never open a browser on a missing, Live or unknown target."""
    if config.option.collectonly:
        return
    if any("driver" in item.fixturenames for item in items):
        try:
            settings.validate()
        except settings.ConfigError as error:
            pytest.exit(f"Configuration: {error}", returncode=4)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    recorder = item.stash.get(_recorder, None)
    if recorder is None:
        return report
    if report.when == "teardown":
        item.user_properties.append((RESULT_KEY, recorder.export()))
        report.user_properties = list(item.user_properties)
    elif report.when == "call" or not report.passed:
        if report.passed:
            status, error = "PASS", ""
        elif report.skipped:
            status, error = "SKIPPED", str(call.excinfo.value)
        else:
            # A setup failure or any non-assertion problem in setup means the case never ran.
            blocked = report.when == "setup" or call.excinfo.errisinstance(Blocked)
            status = "BLOCKED" if blocked else "FAIL"
            error = (str(call.excinfo.value).split("\nStacktrace")[0].strip()
                     or call.excinfo.typename)[:1500]
        recorder.finish(status, error, call.duration)
    return report


@pytest.fixture
def tc(request):
    """Evidence recorder for the test case named by @pytest.mark.tc("TC-...")."""
    marker = request.node.get_closest_marker("tc")
    if marker is None:
        pytest.fail(f"{request.node.nodeid} has no @pytest.mark.tc(...)")
    recorder = Recorder(marker.args[0], request.node.nodeid, request.config.osaka_run_id)
    request.node.stash[_recorder] = recorder
    return recorder


@pytest.fixture
def driver(tc):
    browser = create_driver()
    tc.attach(browser)
    yield browser
    browser.quit()


@pytest.fixture
def login_page(driver, tc):
    tc.data["executed_by"] = "Not logged in"
    return LoginPage(driver, tc.unstable_locator)


@pytest.fixture
def login_as(login_page, tc):
    """Log in as a role key from settings.ROLES, or as the default user. Returns the sidebar."""
    def login(role=None):
        user = settings.user(role)
        if user is None:
            pytest.skip(f"No credentials in .env for role: {settings.ROLES[role]}")
        tc.data["executed_by"] = f"{user.role} ({user.username})"
        login_page.login(user)
        return Sidebar(login_page.driver, tc.unstable_locator)
    return login


@pytest.fixture
def sidebar(login_as):
    return login_as()
