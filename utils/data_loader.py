"""Loads test data (JSON / Excel) and the test case sheets."""
import json
from functools import lru_cache

from openpyxl import load_workbook

from config import settings

CASE_COLUMNS = ["TC-ID", "Module", "Screen", "Scenario", "Pre-condition", "Steps", "Test data",
                "Expected result", "Reference", "Type", "Priority", "Severity"]
RESULT_COLUMNS = ["Last result", "Last run", "Issue found", "Screenshot"]  # filled in after each run


def load_json(name):
    return json.loads((settings.DATA_DIR / name).read_text(encoding="utf-8"))


def load_sheet(path):
    """Rows of the first sheet as dicts keyed by the header row."""
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        rows = book.worksheets[0].iter_rows(values_only=True)
        header = [str(c or "").strip() for c in next(rows)]
        return [dict(zip(header, ("" if c is None else str(c) for c in row))) for row in rows if any(row)]
    finally:
        book.close()


@lru_cache(maxsize=1)
def test_cases():
    """All cases from data/test_cases_*.xlsx, keyed by TC-ID. IDs must be unique."""
    cases = {}
    for path in sorted(settings.DATA_DIR.glob("test_cases_*.xlsx")):
        for row in load_sheet(path):
            missing = set(CASE_COLUMNS) - set(row)
            if missing:
                raise ValueError(f"{path.name}: missing columns {sorted(missing)}")
            if row["TC-ID"] in cases:
                raise ValueError(f"{path.name}: duplicate TC-ID {row['TC-ID']}")
            cases[row["TC-ID"]] = row
    return cases


test_cases.__test__ = False  # not a pytest test


def export_markdown(module):
    """Write data/test_cases_<module>.md from the Excel sheet (the sheet is the source)."""
    rows = load_sheet(settings.DATA_DIR / f"test_cases_{module}.xlsx")
    clean = lambda v: v.replace("|", "\\|").replace("\n", "<br>")
    link = lambda p: f"[{'Marked screenshot' if p.endswith('_ISSUE.png') else 'Screenshot'}](<{p}>)" if p else ""
    for row in rows:
        row["Screenshot"], row["shot"] = link(row.get("Screenshot", "")), row.get("Screenshot", "")
    columns = CASE_COLUMNS + [c for c in rows[0] if c not in CASE_COLUMNS and c != "shot"
                              and (c != "Screenshot" or "Last result" in rows[0])]
    lines = [f"# Test cases: {module}", "", "| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    lines += ["| " + " | ".join(clean(r[c]) for c in columns) + " |" for r in rows]
    issues = [r for r in rows if r.get("Last result") in {"FAIL", "BLOCKED"}]
    if issues:
        lines += ["", "## Issues found"]
    for r in issues:
        lines += ["", f"### {r['TC-ID']}: {r['Scenario']}", "",
                  f"**{r['Last result']}**, {r['Severity']}, {r['Screen']}, run {r['Last run']}", "",
                  f"- **Expected:** {clean(r['Expected result'])}", f"- **Issue:** {clean(r['Issue found'])}",
                  f"- **Reference:** {clean(r['Reference'])}"]
        lines += ["", f"![{r['TC-ID']} issue](<{r['shot']}>)"] if r["shot"] else []
    path = settings.DATA_DIR / f"test_cases_{module}.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


if __name__ == "__main__":
    import sys
    print(export_markdown(sys.argv[1]))
