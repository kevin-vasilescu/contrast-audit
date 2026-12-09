"""Command line interface."""
import argparse
import os
import sys

from . import __version__
from .audit import EXT, RENDER, analyze, headline
from .colors import ColorError, format_color, parse_color
from .suggest import suggest_color
from .tokens import TokenError, expand_paths, load_file
from .wcag import contrast_ratio, luminance, passes, required_ratio

CASES = (("text AA", "text", "AA"), ("text AAA", "text", "AAA"),
         ("large-text AA", "large-text", "AA"), ("large-text AAA", "large-text", "AAA"),
         ("ui", "ui", "AA"))


def _out(text):
    sys.stdout.write(text)


def _err(msg):
    sys.stderr.write(msg.rstrip("\n") + "\n")


def cmd_ratio(a):
    fg, bg = parse_color(a.fg), parse_color(a.bg)
    r = contrast_ratio(fg, bg)
    _out(f"foreground {format_color(fg)}  luminance {luminance(fg):.4f}\n")
    _out(f"background {format_color(bg)}  luminance {luminance(bg):.4f}\n")
    _out(f"contrast ratio {r:.4f}:1\n")
    for label, kind, lv in CASES:
        _out(f"{label:<14} {'PASS' if passes(r, kind, lv) else 'FAIL'} (needs {required_ratio(kind, lv):g})\n")
    return 0


def cmd_suggest(a):
    fg, bg = parse_color(a.fg), parse_color(a.bg)
    kind = a.kind
    rgb, r, k, d = suggest_color(fg, bg, kind, a.level, a.adjust)
    if rgb is None:
        _out(f"No suggestion: changing the {'foreground' if a.adjust == 'fg' else 'background'} cannot reach {required_ratio(kind, a.level):g}:1 (best reachable {r:.4f}:1).\n")
    elif k == 0:
        _out(f"Already passes {kind} {a.level} at {r:.4f}:1.\n")
    else:
        _out(f"Suggested {'foreground' if a.adjust == 'fg' else 'background'}: {format_color(rgb)} ({r:.4f}:1, {d}, k={k}).\n")
    return 0


def _load_all(paths):
    problems, loaded, seen = [], [], {}
    files = expand_paths(paths)
    for f in files:
        try:
            audit, warns = load_file(f)
        except TokenError as exc:
            problems += exc.problems
            continue
        for w in warns:
            _err("warning: " + w)
        if audit["name"] in seen:
            problems.append(f"{f}: name {audit['name']!r} is already used by {seen[audit['name']]}")
            continue
        seen[audit["name"]] = f
        loaded.append(audit)
    if not files:
        problems.append("no tokens files found")
    return loaded, problems


def cmd_check(a):
    if a.out and (a.out_dir or len(a.tokens) != 1 or os.path.isdir(a.tokens[0])):
        _err("error: --out works with exactly one tokens file; use --out-dir for several")
        return 2
    formats = [f.strip() for f in a.formats.split(",") if f.strip()] if a.formats else []
    bad = [f for f in formats if f not in RENDER]
    if bad:
        _err(f"error: unknown format {bad[0]!r}; choose from {', '.join(RENDER)}")
        return 2
    loaded, problems = _load_all(a.tokens)
    if problems:
        for p in problems:
            _err("error: " + p)
        return 1
    results = [analyze(x, a.level) for x in loaded]
    for res in results:
        text = RENDER[a.format](res)
        if a.out:
            with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
            _out(headline(res) + "\n")
        else:
            _out(text)
        if a.out_dir:
            os.makedirs(a.out_dir, exist_ok=True)
            for fmt in formats:
                with open(os.path.join(a.out_dir, f"{res['name']}.{EXT[fmt]}"), "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(RENDER[fmt](res))
    if a.fail_on_fail and any(r["failures"] for r in results):
        return 3
    return 0


def cmd_validate(a):
    loaded, problems = _load_all(a.tokens)
    for p in problems:
        _err("error: " + p)
    if problems:
        return 1
    for x in loaded:
        _out(f"{x['name']}: OK ({len(x['pairs'])} pairs, {len(x['targets'])} targets)\n")
    return 0


def build_parser():
    p = argparse.ArgumentParser(prog="contrastaudit", description="Audit design-token colors and touch targets against WCAG.")
    p.add_argument("--version", action="version", version=f"contrastaudit {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("ratio", help="contrast ratio of two colors")
    r.add_argument("fg")
    r.add_argument("bg")
    r.set_defaults(fn=cmd_ratio)
    s = sub.add_parser("suggest", help="minimal passing color")
    s.add_argument("fg")
    s.add_argument("bg")
    s.add_argument("--kind", choices=["text", "large-text", "ui"], default="text")
    s.add_argument("--level", choices=["AA", "AAA"], default="AA")
    s.add_argument("--adjust", choices=["fg", "bg"], default="fg")
    s.set_defaults(fn=cmd_suggest)
    c = sub.add_parser("check", help="audit tokens files")
    c.add_argument("tokens", nargs="+")
    c.add_argument("--level", choices=["AA", "AAA"], default="AA")
    c.add_argument("--fail-on-fail", action="store_true")
    c.add_argument("--format", choices=list(RENDER), default="text")
    c.add_argument("--out")
    c.add_argument("--out-dir")
    c.add_argument("--formats")
    c.set_defaults(fn=cmd_check)
    v = sub.add_parser("validate", help="validate tokens files")
    v.add_argument("tokens", nargs="+")
    v.set_defaults(fn=cmd_validate)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        return args.fn(args)
    except ColorError as exc:
        _err(f"error: {exc}")
        return 1
    except OSError as exc:
        _err(f"error: {exc}")
        return 1
