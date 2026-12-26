"""Excel copy of the report."""
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

FIELDS = [("TC-ID", "tc_id"), ("Module", "module"), ("Feature", "feature"), ("Scenario", "scenario"),
          ("Type", "type"), ("Priority", "priority"), ("Pre-condition", "precondition"), ("Steps", "steps"),
          ("Test data", "test_data"), ("Expected result", "expected"), ("Actual result", "actual"),
          ("Status", "status"), ("Problem description", "problem"), ("Severity", "severity"),
          ("Reference", "reference"), ("Screenshots", "screenshots"), ("Page URL", "url"),
          ("Console errors", "console_errors"), ("Duration (s)", "duration"), ("Browser", "browser"),
          ("Executed by", "executed_by"), ("Date-time", "started")]
FILLS = {"PASS": "D8F3DC", "FAIL": "FBD5D5", "BLOCKED": "FDEBC1", "SKIPPED": "E7E7E7"}


def _sheet(book, title, headers, rows):
    sheet = book.create_sheet(title)
    for r, row in enumerate([headers, *rows], 1):
        for c, value in enumerate(row, 1):
            cell = sheet.cell(r, c)
            if isinstance(value, str):
                cell.value = ILLEGAL_CHARACTERS_RE.sub("", value)[:32000]
                cell.data_type = "s"  # text read from the screen must never become a formula
            else:
                cell.value = value
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            if r == 1:
                cell.font = Font(bold=True)
                cell.fill = PatternFill("solid", fgColor="E7E7E7")
            elif value in FILLS:
                cell.fill = PatternFill("solid", fgColor=FILLS[value])
    for c, header in enumerate(headers, 1):
        longest = max([len(str(header)), *(len(str(row[c - 1])) for row in rows)])
        sheet.column_dimensions[get_column_letter(c)].width = min(max(longest + 2, 10), 45)
    sheet.freeze_panes = "A2"
    if rows:
        sheet.auto_filter.ref = sheet.dimensions


def write_excel(path, meta, results):
    from utils.report_builder import STATUSES, count, defects, group, rate
    book = Workbook()
    book.remove(book.active)
    totals = count(results)
    _sheet(book, "Summary", ["Item", "Value"], [
        ["Project", "OSAKA ERP"], ["Environment", f"{meta['environment']} · {meta['base_url']}"],
        ["Build / version", meta["version"]], ["Run", meta["started"]], ["Duration (s)", meta["duration"]],
        ["Total cases", totals["total"]], *[[s.title(), totals[s]] for s in STATUSES],
        ["Pass rate (of executed)", rate(totals)]])
    numbers = lambda c: [c["total"], *(c[s] for s in STATUSES), rate(c)]
    heads = ["Total", "Pass", "Fail", "Blocked", "Skipped", "Pass %"]
    modules = group(results, "module")
    _sheet(book, "Module-wise", ["Module", "Features tested", *heads],
           [[m, len(group(items, "feature")), *numbers(count(items))] for m, items in modules.items()])
    _sheet(book, "Feature-wise", ["Module", "Feature", *heads],
           [[m, f, *numbers(count(rows))] for m, items in modules.items()
            for f, rows in group(items, "feature").items()])

    def value(result, key):
        if key == "screenshots":
            return "\n".join(s["path"] for s in result[key])
        return "\n".join(result[key]) if key == "console_errors" else result[key]

    _sheet(book, "Test Cases", [h for h, _ in FIELDS], [[value(r, k) for _, k in FIELDS] for r in results])
    _sheet(book, "Defects", ["Bug-ID", "Module", "Feature", "TC-ID", "Status", "Problem", "Steps to reproduce",
                             "Expected", "Actual", "Severity", "Screenshot"],
           [[b["bug_id"], b["module"], b["feature"], b["tc_id"], b["status"], b["problem"], b["steps"], b["expected"],
             b["actual"], b["severity"], b["screenshots"][-1]["path"] if b["screenshots"] else ""]
            for b in defects(results)])
    book.save(path)
