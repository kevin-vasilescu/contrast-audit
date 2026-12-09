"""Run an audit and render reports."""
import csv
import io
import json

from .colors import format_color
from .suggest import suggest_color
from .targets import MIN_SIZE, suggest_target, target_passes, target_size
from .wcag import contrast_ratio, format_ratio, passes, required_ratio

LEVELS = ("AA", "AAA")


def analyze(audit, level="AA"):
    pairs = []
    for p in audit["pairs"]:
        r = contrast_ratio(p["fg"], p["bg"])
        res = {
            "id": p["id"], "foreground": format_color(p["fg"]), "background": format_color(p["bg"]),
            "kind": p["kind"], "ratio": r,
            "required": {lv: required_ratio(p["kind"], lv) for lv in LEVELS},
            "pass": {lv: passes(r, p["kind"], lv) for lv in LEVELS},
            "suggestion": None,
        }
        if not res["pass"][level]:
            rgb, sr, k, direction = suggest_color(p["fg"], p["bg"], p["kind"], level)
            res["suggestion"] = (
                {"color": format_color(rgb), "ratio": sr, "k": k, "direction": direction}
                if rgb else {"color": None, "best_ratio": sr})
        pairs.append(res)
    targets = []
    for t in audit["targets"]:
        res = {"id": t["id"], "width": t["width"], "height": t["height"],
               "size": target_size(t["width"], t["height"]),
               "pass": {lv: target_passes(t["width"], t["height"], lv) for lv in LEVELS},
               "suggestion": None if target_passes(t["width"], t["height"], level) else suggest_target(level)}
        targets.append(res)
    failing = [p for p in pairs if not p["pass"][level]]
    worst = min(failing, key=lambda p: (p["ratio"] / p["required"][level], p["id"])) if failing else None
    return {"name": audit["name"], "level": level, "pairs": pairs, "targets": targets,
            "worst": worst, "failures": len(failing) + sum(1 for t in targets if not t["pass"][level])}


def count(items, level):
    return sum(1 for i in items if i["pass"][level]), len(items)


def headline(res):
    lv = res["level"]
    pp, pn = count(res["pairs"], lv)
    tp, tn = count(res["targets"], lv)
    s = f"{res['name']}: {pp} of {pn} color pairs and {tp} of {tn} touch targets pass WCAG {lv}."
    w = res["worst"]
    if w:
        s += f" Worst pair: {w['id']} at {format_ratio(w['ratio'], w['required'][lv])}:1 (needs {w['required'][lv]:g})."
    return s


def _sugg(p):
    s = p["suggestion"]
    if not s:
        return ""
    if s["color"] is None:
        return f"none (best reachable {s['best_ratio']:.2f}:1)"
    return f"{s['color']} ({s['ratio']:.2f}:1, {s['direction']})"


def _tsugg(t):
    return f"{t['suggestion']} px" if t["suggestion"] else ""


def _num(v):
    return f"{v:g}"


def _pair_cells(p, lv):
    return [p["id"], p["foreground"], p["background"], p["kind"],
            format_ratio(p["ratio"], p["required"][lv]), f"{p['required'][lv]:g}",
            "PASS" if p["pass"]["AA"] else "FAIL", "PASS" if p["pass"]["AAA"] else "FAIL", _sugg(p)]


def to_text(res):
    lv = res["level"]
    out = [headline(res), ""]
    for p in res["pairs"]:
        c = _pair_cells(p, lv)
        out.append(f"{c[0]:<16} {c[1]} on {c[2]}  {c[3]:<10} {c[4]:>7}:1 (needs {c[5]})  AA {c[6]}  AAA {c[7]}" + (f"  -> {c[8]}" if c[8] else ""))
    for t in res["targets"]:
        out.append(f"{t['id']:<16} {_num(t['width'])}x{_num(t['height'])} px  AA {'PASS' if t['pass']['AA'] else 'FAIL'}  AAA {'PASS' if t['pass']['AAA'] else 'FAIL'}" + (f"  -> {_tsugg(t)}" if t["suggestion"] else ""))
    return "\n".join(out) + "\n"


def to_md(res):
    lv = res["level"]
    o = [f"# Contrast audit: {res['name']}", "", f"**{headline(res)}**", "", "## Summary", "", "| Level | Color pairs passing | Targets passing |", "|---|---|---|"]
    for l in LEVELS:
        a, b = count(res["pairs"], l)
        c, d = count(res["targets"], l)
        o.append(f"| {l} | {a} of {b} | {c} of {d} |")
    o += ["", "## Color pairs", "", "| id | foreground | background | kind | ratio | required | AA | AAA | suggestion |", "|---|---|---|---|---|---|---|---|---|"]
    o += ["| " + " | ".join(_pair_cells(p, lv)) + " |" for p in res["pairs"]]
    o += ["", "## Touch targets", "", "| id | width | height | min size | AA | AAA | suggestion |", "|---|---|---|---|---|---|---|"]
    for t in res["targets"]:
        o.append(f"| {t['id']} | {_num(t['width'])} | {_num(t['height'])} | {_num(t['size'])} | {'PASS' if t['pass']['AA'] else 'FAIL'} | {'PASS' if t['pass']['AAA'] else 'FAIL'} | {_tsugg(t)} |")
    o += ["", f"## Worst first (failing pairs at {lv})", ""]
    fails = sorted((p for p in res["pairs"] if not p["pass"][lv]), key=lambda p: (p["ratio"] / p["required"][lv], p["id"]))
    o += [f"{i}. {p['id']}: {format_ratio(p['ratio'], p['required'][lv])}:1 (needs {p['required'][lv]:g})" for i, p in enumerate(fails, 1)] or ["No failing pairs."]
    o += ["", "## Assumptions", "", "Ratios use WCAG 2.x relative luminance and are never rounded before comparison. UI components (SC 1.4.11) have a single 3:1 requirement, so AA and AAA are identical for them. Target checks are size only (SC 2.5.8 at 24 px, SC 2.5.5 at 44 px); the spacing exception is not implemented."]
    return "\n".join(o) + "\n"


def to_json(res):
    def clean(p):
        d = dict(p)
        d["ratio"] = round(p["ratio"], 4)
        s = p["suggestion"]
        if s:
            d["suggestion"] = {k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.items()}
        return d
    doc = {"name": res["name"], "level": res["level"], "failures": res["failures"], "headline": headline(res),
           "pairs": [clean(p) for p in res["pairs"]], "targets": res["targets"],
           "worst": res["worst"]["id"] if res["worst"] else None}
    return json.dumps(doc, sort_keys=True, indent=2) + "\n"


def to_csv(res):
    buf = io.StringIO()
    wr = csv.writer(buf, lineterminator="\n")
    wr.writerow("item_type,id,foreground,background,kind,ratio,required,aa,aaa,width,height,min_size,suggestion".split(","))
    lv = res["level"]
    for p in res["pairs"]:
        wr.writerow(["pair", p["id"], p["foreground"], p["background"], p["kind"], f"{p['ratio']:.4f}", f"{p['required'][lv]:g}",
                     "PASS" if p["pass"]["AA"] else "FAIL", "PASS" if p["pass"]["AAA"] else "FAIL", "", "", "", _sugg(p)])
    for t in res["targets"]:
        wr.writerow(["target", t["id"], "", "", "", "", "", "PASS" if t["pass"]["AA"] else "FAIL", "PASS" if t["pass"]["AAA"] else "FAIL",
                     _num(t["width"]), _num(t["height"]), _num(t["size"]), _tsugg(t)])
    return buf.getvalue()


RENDER = {"text": to_text, "md": to_md, "json": to_json, "csv": to_csv}
EXT = {"text": "txt", "md": "md", "json": "json", "csv": "csv"}
