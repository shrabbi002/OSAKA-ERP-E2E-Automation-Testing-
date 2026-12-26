"""Writes the run's JSON, HTML, Excel and locator-request files.

Rebuild a report from saved results:  python -m utils.report_builder reports/results_<run>.json
"""
import base64
import json
import re
import shutil
from collections import Counter
from html import escape
from pathlib import Path

from config import settings
from utils.excel_report import write_excel
from utils.helpers import slug
from utils.sheet_update import update_sheets

STATUSES = ["PASS", "FAIL", "BLOCKED", "SKIPPED"]
SEVERITIES = ["Critical", "High", "Medium", "Low"]
ICONS = {"PASS": "✓", "FAIL": "✕", "BLOCKED": "!", "SKIPPED": "–"}
TEMPLATE = Path(__file__).with_name("report_template.html")


# --- data -------------------------------------------------------------------
def count(results):
    """Totals. Pass % is passed / executed cases, where skipped cases are not executed."""
    by_status = Counter(r["status"] for r in results)
    executed = len(results) - by_status["SKIPPED"]
    return {"total": len(results), **{s: by_status[s] for s in STATUSES},
            "rate": round(100 * by_status["PASS"] / executed, 1) if executed else None}


def rate(counts):
    return "n/a" if counts["rate"] is None else f"{counts['rate']:g}%"


def group(results, key):
    groups = {}
    for result in results:
        groups.setdefault(result[key], []).append(result)
    return groups


def defects(results):
    """FAIL and BLOCKED cases with a Bug-ID, sorted by severity, then module."""
    bad = [r for r in results if r["status"] in {"FAIL", "BLOCKED"}]
    rank = lambda r: SEVERITIES.index(r["severity"]) if r["severity"] in SEVERITIES else len(SEVERITIES)
    bad.sort(key=lambda r: (rank(r), r["module"], r["tc_id"]))
    numbers = Counter()
    listed = []
    for result in bad:
        numbers[result["module"]] += 1
        bug_id = f"BUG-{slug(result['module']).upper()}-{numbers[result['module']]:03d}"
        listed.append({"bug_id": bug_id, **result})
    return listed


def history(folder, limit=5):
    runs = []
    for path in sorted(folder.glob("results_*.json"), reverse=True)[:limit]:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            runs.append((data["meta"], count(data["results"]), sorted(group(data["results"], "module"))))
        except (ValueError, KeyError):
            continue  # not a results file written by this suite
    return runs


# --- HTML -------------------------------------------------------------------
def text(value):
    return escape(str(value or "")).replace("\n", "<br>") or "<span class='muted'>–</span>"


def badge(status):
    return f"<span class='badge {status}'>{ICONS[status]} {status}</span>"


def table(headers, rows, attrs=""):
    head = "".join(f"<th>{h}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows)
    return f"<div class='scroll'><table {attrs}><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"


def image_src(shot, folder, embed):
    path = folder / shot["path"]
    if not embed:
        return escape(shot["path"])
    if not path.exists():
        return ""
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def steps_html(steps):
    items = [re.sub(r"^\s*\d+[.)]\s*", "", s) for s in steps.splitlines() if s.strip()]
    return "<ol>" + "".join(f"<li>{escape(i)}</li>" for i in items) + "</ol>" if items else text("")


def bars(modules):
    rows = []
    for name, results in modules.items():
        counts = count(results)
        segments = "".join(
            f"<span class='seg {s}' style='flex:{counts[s]}' tabindex='0' "
            f"title='{escape(name)}: {counts[s]} {s} of {counts['total']}'></span>"
            for s in STATUSES if counts[s])
        words = ", ".join(f"{counts[s]} {s.lower()}" for s in STATUSES if counts[s])
        rows.append(f"<div class='bar-name'>{escape(name)}</div><div class='bar'>{segments}</div>"
                    f"<div class='bar-text'>{words}</div>")
    legend = "".join(f"<span><i class='key {s}'></i>{ICONS[s]} {s}</span>" for s in STATUSES)
    return f"<div class='legend'>{legend}</div><div class='bars'>{''.join(rows)}</div>"


def case_html(result, folder, embed):
    shots = "".join(
        f"<figure><img class='thumb' id='img-{escape(slug(s['path'], 200))}' src='{image_src(s, folder, embed)}' "
        f"alt='{escape(s['caption'])}' tabindex='0'><figcaption>{escape(s['caption'])}</figcaption></figure>"
        for s in result["screenshots"])
    differs = " differs" if result["status"] == "FAIL" else ""
    console = "<pre>" + escape("\n".join(result["console_errors"])) + "</pre>" if result["console_errors"] else text("")
    problem = (f"<div><h5>Problem</h5><p>{text(result['problem'])}</p></div>"
               f"<div><h5>Severity</h5><p>{text(result['severity'])}</p></div>") if result["status"] != "PASS" else ""
    data = {"module": result["module"], "feature": result["feature"], "status": result["status"],
            "type": result["type"], "severity": result["severity"],
            "search": f"{result['tc_id']} {result['scenario']}".lower()}
    attrs = " ".join(f'data-{k}="{escape(v)}"' for k, v in data.items())
    return f"""<details class="case" {attrs}>
<summary><b>{escape(result['tc_id'])}</b><span class="scenario">{escape(result['scenario'])}</span>
<span class="muted">{escape(result['type'])}</span><span class="muted">{escape(result['priority'])}</span>
{badge(result['status'])}<span class="muted">{result['duration']:.1f}s</span></summary>
<div class="body">
<div class="compare"><div><h5>Expected result</h5><p>{text(result['expected'])}</p></div>
<div class="actual{differs}"><h5>Actual result</h5><p>{text(result['actual'])}</p></div></div>
<div class="grid">{problem}
<div><h5>Pre-condition</h5><p>{text(result['precondition'])}</p></div>
<div><h5>Steps</h5>{steps_html(result['steps'])}</div>
<div><h5>Test data</h5><p>{text(result['test_data'])}</p></div>
<div><h5>SRS / feature-doc reference</h5><p>{text(result['reference'])}</p></div>
<div><h5>Page URL</h5><p>{text(result['url'])}</p></div>
<div><h5>Run</h5><p>{text(result['browser'])}<br>{text(result['executed_by'])}<br>{text(result['started'])}</p></div>
</div><h5>Browser console errors</h5>{console}
<h5>Screenshots</h5><div class="shots">{shots or text('')}</div></div></details>"""


def module_html(name, results, folder, embed):
    features = group(results, "feature")
    rows = []
    for feature, items in features.items():
        counts = count(items)
        bad = counts["FAIL"] + counts["BLOCKED"]
        label = "<span class='badge FAIL'>✕ Issues</span>" if bad else (
            "<span class='badge PASS'>✓ OK</span>" if counts["PASS"] else "<span class='badge SKIPPED'>– Not run</span>")
        rows.append([escape(feature), counts["total"], counts["PASS"], counts["FAIL"], counts["BLOCKED"],
                     counts["SKIPPED"], rate(counts), label])
    cases = "".join(f"<div class='feature'><h4>{escape(feature)}</h4>"
                    + "".join(case_html(r, folder, embed) for r in items) + "</div>"
                    for feature, items in features.items())
    return (f"<section class='module' id='m-{slug(name)}'><h3>{escape(name)}</h3>"
            + table(["Feature", "Total", "Pass", "Fail", "Blocked", "Skipped", "Pass %", "Status"], rows)
            + cases + "</section>")


def build_html(meta, results, folder, embed):
    totals, modules, bugs = count(results), group(results, "module"), defects(results)
    joined = lambda key: ", ".join(sorted({r[key] for r in results if r[key]})) or "–"
    header = {"Project": "OSAKA ERP", "Environment": f"{meta['environment']} · {meta['base_url']}",
              "Build / version": meta["version"], "Run": meta["started"], "Browser": joined("browser"),
              "Executed by": joined("executed_by"), "Total duration": f"{meta['duration']}s"}
    tiles = [("Total cases", totals["total"], ""), ("Passed", totals["PASS"], "PASS"),
             ("Failed", totals["FAIL"], "FAIL"), ("Blocked", totals["BLOCKED"], "BLOCKED"),
             ("Skipped", totals["SKIPPED"], "SKIPPED"), ("Pass rate", rate(totals), "")]
    by_severity = Counter(b["severity"] for b in bugs)
    module_rows = []
    for name, items in modules.items():
        c = count(items)
        module_rows.append([f"<a href='#m-{slug(name)}'>{escape(name)}</a>", len(group(items, "feature")),
                            c["total"], c["PASS"], c["FAIL"], c["BLOCKED"], c["SKIPPED"], rate(c)])
    bug_rows = []
    for b in bugs:
        ref = slug(b["screenshots"][-1]["path"], 200) if b["screenshots"] else ""
        thumb = f"<img class='thumb small' data-ref='img-{escape(ref)}' alt='Failure screenshot' tabindex='0'>" if ref else "–"
        bug_rows.append([b["bug_id"], escape(b["module"]), escape(b["feature"]), escape(b["tc_id"]),
                         badge(b["status"]) + "<br>" + text(b["problem"]), steps_html(b["steps"]),
                         text(b["expected"]), text(b["actual"]), escape(b["severity"]), thumb])
    requests = [[escape(r["tc_id"]), escape(q["screen"]), escape(q["element"]), f"<code>{escape(q['used'])}</code>"]
                for r in results for q in r["locator_requests"]]
    runs = [[escape(m["started"]), escape(", ".join(names)), c["total"], rate(c), c["FAIL"]]
            for m, c, names in history(folder)]
    options = lambda key, order=None: "".join(
        f"<option>{escape(v)}</option>" for v in (order or sorted({r[key] for r in results})))
    none = "<p class='muted'>None in this run.</p>"
    stub = ("<p class='stub'>Framework self-check against a local stub. "
            "These results say nothing about the OSAKA ERP.</p>") if meta["environment"] == "STUB" else ""
    values = {
        "STUB": stub,
        "META": "".join(f"<div><dt>{k}</dt><dd>{escape(str(v))}</dd></div>" for k, v in header.items()),
        "TILES": "".join(f"<div class='tile {c}'><span>{k}</span><strong>{v}</strong></div>" for k, v, c in tiles),
        "BARS": bars(modules),
        "SEVERITY": table(SEVERITIES, [[by_severity[s] for s in SEVERITIES]]),
        "HISTORY": table(["Date", "Modules", "Total", "Pass %", "Failed"], runs) if runs else none,
        "MODULES": table(["Module", "Features tested", "Total", "Pass", "Fail", "Blocked", "Skipped", "Pass %"], module_rows),
        "OPT_MODULE": options("module"), "OPT_FEATURE": options("feature"), "OPT_TYPE": options("type"),
        "OPT_STATUS": options("status", STATUSES), "OPT_SEVERITY": options("severity", SEVERITIES),
        "DETAILS": "".join(module_html(n, items, folder, embed) for n, items in modules.items()),
        "DEFECTS": table(["Bug-ID", "Module", "Feature", "TC-ID", "Problem", "Steps to reproduce", "Expected",
                          "Actual", "Severity", "Screenshot"], bug_rows, "id='defects'") if bugs else none,
        "LOCATORS": table(["TC-ID", "Screen", "Element", "Fallback locator used"], requests) if requests else none,
    }
    # One pass, so text read from the screen can never be treated as a placeholder.
    return re.sub(r"\{\{(\w+)\}\}", lambda m: values[m[1]], TEMPLATE.read_text(encoding="utf-8"))


# --- files ------------------------------------------------------------------
def write_locator_requests(results, path):
    unique = sorted({(q["screen"], q["element"], q["used"]) for r in results for q in r["locator_requests"]})
    lines = ["# Locator requests for developers", "",
             "Please add a stable `id` or `data-testid` to these elements.", "",
             "| Screen | Element | Fallback locator used |", "|---|---|---|"]
    lines += [f"| {s} | {e} | `{u.replace('|', chr(92) + '|')}` |" for s, e, u in unique] or ["| – | None in this run | – |"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_reports(meta, results):
    """Write every report file and return the console summary."""
    folder = settings.REPORTS_DIR
    folder.mkdir(parents=True, exist_ok=True)
    results = sorted(results, key=lambda r: (r["module"], r["feature"], r["tc_id"]))
    (folder / f"results_{meta['run_id']}.json").write_text(
        json.dumps({"meta": meta, "results": results}, indent=1, ensure_ascii=False), encoding="utf-8")
    modules = sorted({r["module"] for r in results})
    scope = slug(modules[0]) if len(modules) == 1 else "All-Modules"
    name = f"OSAKA_Test_Report_{scope}_{meta['run_id'][:-2]}"
    if (folder / f"{name}.html").exists():
        name = f"OSAKA_Test_Report_{scope}_{meta['run_id']}"  # second run in the same minute
    html_path, excel_path = folder / f"{name}.html", folder / f"{name}.xlsx"
    html_path.write_text(build_html(meta, results, folder, settings.EMBED_SCREENSHOTS), encoding="utf-8")
    shutil.copyfile(html_path, folder / "OSAKA_Test_Report_latest.html")
    write_excel(excel_path, meta, results)
    write_locator_requests(results, folder / "locator_requests.md")

    totals = count(results)
    lines = [f"Total {totals['total']} | " + " | ".join(f"{s} {totals[s]}" for s in STATUSES)
             + f" | Pass rate {rate(totals)}"]
    lines += [f"  {b['status']:<7} {b['tc_id']}: {b['problem'].splitlines()[0][:150]}" for b in defects(results)]
    lines += [f"HTML : {html_path}", f"Excel: {excel_path}", *update_sheets(meta, results)]
    return "\n".join(lines)


if __name__ == "__main__":
    import sys
    saved = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    print(write_reports(saved["meta"], saved["results"]))
