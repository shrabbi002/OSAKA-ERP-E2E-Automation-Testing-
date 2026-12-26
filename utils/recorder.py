"""Collects the evidence for one test case. Tests use it through the `tc` fixture."""
from datetime import datetime

from selenium.common.exceptions import WebDriverException

from config import settings
from utils import logger
from utils.annotate import mark_issue
from utils.data_loader import test_cases
from utils.driver_factory import browser_label, console_errors
from utils.helpers import slug

SEVERITY_BY_PRIORITY = {"High": "High", "Med": "Medium", "Medium": "Medium", "Low": "Low"}
log = logger.get("recorder")


class Blocked(Exception):
    """The case could not be executed, for a reason that is not the behaviour under test."""


class Recorder:
    def __init__(self, tc_id, node_id, run_id):
        case = test_cases().get(tc_id)
        if case is None:
            raise ValueError(f"{node_id}: TC-ID {tc_id!r} is not in data/test_cases_*.xlsx")
        self.run_id = run_id
        self.driver = None
        self.locator_requests, self.notes = [], []
        self._problem, self._marks = "", []
        self.data = {
            "tc_id": tc_id, "node_id": node_id, "module": case["Module"], "feature": case["Screen"],
            "scenario": case["Scenario"], "type": case["Type"], "priority": case["Priority"],
            "precondition": case["Pre-condition"], "steps": case["Steps"], "test_data": case["Test data"],
            "expected": case["Expected result"], "reference": case["Reference"],
            "severity": case["Severity"] or SEVERITY_BY_PRIORITY.get(case["Priority"], "Medium"),
            "actual": "", "status": "", "problem": "", "screenshots": [], "url": "", "console_errors": [],
            "duration": 0.0, "browser": "", "executed_by": "", "started": f"{datetime.now():%Y-%m-%d %H:%M:%S}",
        }

    # --- called from tests ---------------------------------------------------
    def actual(self, text):
        """Record the real text / value read from the screen."""
        self.data["actual"] = str(text)

    def check(self, condition, actual, problem, mark=()):
        """Record the actual value, then fail with `problem` if the condition is false.

        mark: list of locators to box in red on the failure screenshot.
        """
        self.actual(actual)
        if not condition:
            self._problem, self._marks = problem, list(mark)
            raise AssertionError(f"{problem} | Actual: {actual}")

    def block(self, reason):
        raise Blocked(reason)

    def note(self, text):
        """A UI-vs-SRS difference or other remark for the test case sheet."""
        self.notes.append({"tc_id": self.data["tc_id"], "note": text})

    def _boxes(self):
        """Screenshot pixels of the elements to mark. The first one is scrolled into view."""
        try:
            elements = [e for locator in self._marks for e in self.driver.find_elements(*locator)[:1]]
            return self.driver.execute_script("""
                const seen = arguments[0].filter(e => e.getClientRects().length), k = window.devicePixelRatio;
                if (seen.length) seen[0].scrollIntoView({block: 'center', behavior: 'instant'});
                return seen.map(e => e.getBoundingClientRect())
                    .filter(b => b.width && b.height && b.bottom > 0 && b.right > 0
                                 && b.top < innerHeight && b.left < innerWidth)
                    .map(b => [b.left * k, b.top * k, b.right * k, b.bottom * k]);""", elements)
        except WebDriverException as error:
            log.warning("could not locate the area to mark: %s", error.msg)
            return []

    def shot(self, caption, issue=False):
        """Save a screenshot in screenshots/<Module>/<run>/. issue=True marks the problem on it."""
        if self.driver is None:
            return
        folder = settings.REPORTS_DIR / "screenshots" / slug(self.data["module"]) / self.run_id
        folder.mkdir(parents=True, exist_ok=True)
        number = len(self.data["screenshots"]) + 1
        name = "ISSUE" if issue else slug(caption, 40)
        path = folder / f"{slug(self.data['tc_id'])}_{number}_{name}.png"
        try:
            boxes = self._boxes() if issue and self._marks else []
            png = self.driver.get_screenshot_as_png()
            if issue:
                png = mark_issue(png, boxes, f"{self.data['tc_id']} {self.data['status']}: {self.data['problem']}",
                                 {"Expected": self.data["expected"], "Actual": self.data["actual"]})
            path.write_bytes(png)
        except WebDriverException as error:
            log.warning("screenshot failed: %s", error.msg)
            return
        self.data["screenshots"].append({"caption": caption,
                                         "path": path.relative_to(settings.REPORTS_DIR).as_posix()})

    # --- called from conftest ------------------------------------------------
    def attach(self, driver):
        self.driver = driver
        self.data["browser"] = browser_label(driver)

    def unstable_locator(self, **request):
        if request not in self.locator_requests:
            self.locator_requests.append(request)

    def drain_console(self):
        """New console errors, also kept for the report."""
        errors = console_errors(self.driver) if self.driver else []
        self.data["console_errors"] += errors
        return errors

    def finish(self, status, error, duration):
        """Close the record after the setup or call phase that decided the result."""
        data = self.data
        data["status"], data["duration"] = status, round(duration, 2)
        if status in {"FAIL", "BLOCKED"}:
            data["problem"] = self._problem or error
            data["actual"] = data["actual"] or error
        elif status == "SKIPPED":
            data["problem"] = error
        if self.driver:
            if status in {"FAIL", "BLOCKED"}:
                self.shot("Issue marked at the moment of failure", issue=True)
            elif not data["screenshots"]:
                self.shot("End of test")
            try:
                data["url"] = self.driver.current_url
                self.drain_console()
            except WebDriverException as exc:
                log.warning("browser state not readable: %s", exc.msg)

    def export(self):
        return {**self.data, "locator_requests": self.locator_requests, "notes": self.notes}
