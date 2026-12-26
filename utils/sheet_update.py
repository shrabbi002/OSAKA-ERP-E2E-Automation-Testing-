"""Writes the latest result, the issue and its marked screenshot into data/test_cases_<module>.xlsx and .md."""
import os
from copy import copy

from openpyxl import load_workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.drawing.image import Image
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils.cell import coordinate_to_tuple

from config import settings
from utils import logger
from utils.data_loader import RESULT_COLUMNS, export_markdown
from utils.excel_report import FILLS

PICTURE_WIDTH = 480  # pixels in the sheet; the linked file is full size
log = logger.get("sheet_update")


def issue_text(result):
    if result["status"] in {"FAIL", "BLOCKED"}:
        return f"{result['problem']}\nActual: {result['actual']}"
    if result["status"] == "SKIPPED":
        return f"Not run: {result['problem']}"
    return "\n".join(f"Note: {n['note']}" for n in result["notes"])


def _columns(sheet):
    """Column number per header; adds the result columns the first time."""
    header = {str(c.value).strip(): c.column for c in sheet[1] if c.value}
    for name, width in zip(RESULT_COLUMNS, (12, 19, 48, PICTURE_WIDTH / 7 + 2)):
        if name not in header:
            column = max(header.values()) + 1
            cell, model = sheet.cell(1, column, name), sheet.cell(1, 1)
            cell.font, cell.fill, cell.border, cell.alignment = map(
                copy, (model.font, model.fill, model.border, model.alignment))
            sheet.column_dimensions[cell.column_letter].width = width
            header[name] = column
    if sheet.auto_filter.ref:
        sheet.auto_filter.ref = sheet.dimensions
    return header


def _picture_row(picture):
    """Pictures read from the file have an anchor object, new ones a cell name such as "Q10"."""
    anchor = picture.anchor
    return coordinate_to_tuple(anchor)[0] if isinstance(anchor, str) else anchor._from.row + 1


def _write_row(sheet, row, columns, result, started):
    shots = result["screenshots"]
    path = settings.REPORTS_DIR / shots[-1]["path"] if shots else None
    link = os.path.relpath(path, settings.DATA_DIR).replace("\\", "/") if path and path.exists() else ""
    values = dict(zip(RESULT_COLUMNS, (result["status"], started, issue_text(result), link)))
    for name, value in values.items():
        cell = sheet.cell(row, columns[name])
        cell.hyperlink = None
        cell.value = ILLEGAL_CHARACTERS_RE.sub("", value)[:32000] or None
        if cell.value:
            cell.data_type = "s"  # text read from the screen must never become a formula
        cell.font, cell.border = copy(sheet.cell(row, 1).font), copy(sheet.cell(row, 1).border)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    sheet.cell(row, columns["Last result"]).fill = PatternFill("solid", fgColor=FILLS[result["status"]])

    cell = sheet.cell(row, columns["Screenshot"])
    if link:
        cell.hyperlink = link
        cell.font = Font(color="0563C1", underline="single")
    sheet._images = [i for i in sheet._images if _picture_row(i) != row]
    sheet.row_dimensions[row].height = None
    if link and result["status"] in {"FAIL", "BLOCKED"}:
        picture = Image(path)
        picture.height = round(picture.height * PICTURE_WIDTH / picture.width)
        picture.width = PICTURE_WIDTH
        sheet.add_image(picture, cell.coordinate)
        sheet.row_dimensions[row].height = min(picture.height * 0.75 + 32, 409)  # points; 409 is Excel's limit
        cell.alignment = Alignment(wrap_text=True, vertical="bottom")  # link under the picture


def update_sheets(meta, results):
    """Update the rows of the cases in this run. Returns messages for the console."""
    if meta["environment"] == "STUB":
        return []  # self-check results say nothing about the ERP
    by_id, messages = {r["tc_id"]: r for r in results}, []
    for path in sorted(settings.DATA_DIR.glob("test_cases_*.xlsx")):
        book = load_workbook(path)
        sheet = book.worksheets[0]
        ids = {str(sheet.cell(r, 1).value): r for r in range(2, sheet.max_row + 1)}
        if not by_id.keys() & ids.keys():
            continue
        columns, changed = _columns(sheet), 0
        for tc_id in by_id.keys() & ids.keys():
            if (sheet.cell(ids[tc_id], columns["Last run"]).value or "") > meta["started"]:
                continue  # rebuilding an old report must not replace a newer result
            _write_row(sheet, ids[tc_id], columns, by_id[tc_id], meta["started"])
            changed += 1
        if not changed:
            continue
        try:
            book.save(path)
        except PermissionError:
            log.warning("%s is open in Excel", path.name)
            messages.append(f"Sheet: NOT updated, {path.name} is open. Close it, then rebuild the report (see README)")
            continue
        export_markdown(path.stem.removeprefix("test_cases_"))
        messages.append(f"Sheet: {path} ({changed} cases updated)")
    return messages
