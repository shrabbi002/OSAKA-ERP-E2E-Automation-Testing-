# OSAKA ERP Automation: Procurement, Inventory, Production Managaement, Refine Return Managaement, Wastege Managaement, HR & Payroll Managaement System
 
Python, Selenium 4 and pytest. Runs against **UAT / staging only**.

## Install (Windows PowerShell)

```powershell
cd osaka_automation
py -3.12 -m venv .venv          # Python 3.11 or newer
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Chrome must be installed. Selenium Manager downloads the matching driver on first use.

## Configure

```powershell
copy config\.env.example .env
```

Fill in `BASE_URL`, `LOGIN_PATH`, `OSAKA_USER`, `OSAKA_PASS`, and **`LIVE_HOSTS`** (the Live host name).
Role users are optional. `.env` is git-ignored.

The run stops before opening a browser if `BASE_URL` or the login is missing, if `ENVIRONMENT` is not
`UAT` or `STAGING`, or if the host is in `LIVE_HOSTS`. The host is checked again after login.
The suite cannot recognise a Live server that is not listed in `LIVE_HOSTS`.

## Run

```powershell
pytest                              # everything
pytest -m smoke                     # by marker: smoke, functional, negative, role, e2e
pytest -m production                # by module: production, inventory, refine, waste
pytest tests/e2e -m e2e
$env:HEADLESS="true"; pytest -m smoke
pytest -m smoke -n 3                # 3 browsers in parallel (only if UAT allows shared logins)
```

`pytest --html=reports/report.html` also works, as a plain extra report.

## Report

Every run writes to `reports/`:

| File | Content |
|---|---|
| `OSAKA_Test_Report_latest.html` | Newest report. Open it in any browser, offline |
| `OSAKA_Test_Report_<module>_<date_time>.html` / `.xlsx` | The same run, kept |
| `results_<run>.json` | Raw results. Used for the "Last 5 runs" table |
| `locator_requests.md` | Elements that need a stable id |
| `screenshots/<Module>/<run>/` | Screenshots, one folder per module. `..._ISSUE.png` has the problem marked |

Every run also updates `data/test_cases_<module>.xlsx` and `.md` for the cases it ran: last result, last run,
issue found and screenshot. Failed cases show the marked screenshot in the sheet. Close the workbook in Excel
before a run; if it was open, the sheet is not updated and the console says so. Rebuild the report to retry.

Set `EMBED_SCREENSHOTS=false` to link screenshots instead of embedding them; then share the
`reports/screenshots/` folder with the HTML.

Rebuild a report: `python -m utils.report_builder reports/results_<run>.json`

- **FAIL**: the application did not do what was expected.
- **BLOCKED**: the case could not be run, for example because login failed.
- **SKIPPED**: not applicable, for example no user is configured for that role.

## Add a test

1. Add the case to `data/test_cases_<module>.xlsx` (the source of truth), then run
   `python -m utils.data_loader <module>` to refresh the markdown copy.
2. Put locators and actions in a page class under `pages/<module>/`.
3. Mark the test with `@pytest.mark.tc("TC-...")` and use `tc.shot("...")` at the key step and
   `tc.check(condition, actual, problem, mark=[locator])` for the result. `mark` is what gets the red
   box on the screenshot if the check fails.

## Self-check without UAT

`python -m selfcheck.run` runs the suite against a small local fake app. `--broken` makes three modules
fail on purpose. It tests the framework, **not** the OSAKA ERP, and writes to `selfcheck/output/`.
