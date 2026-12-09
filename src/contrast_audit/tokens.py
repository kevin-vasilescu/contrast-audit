"""Loading and validating *.tokens.json files."""
import json
import os
import re

from .colors import ColorError, parse_color
from .wcag import KINDS, derive_kind

_ID = re.compile(r"^[A-Za-z0-9_.-]+$")


class DuplicateKey(Exception):
    pass


class TokenError(Exception):
    def __init__(self, problems):
        self.problems = list(problems)
        super().__init__("; ".join(self.problems))


def default_name(path):
    base = os.path.basename(path)
    for suffix in (".tokens.json", ".json"):
        if base.endswith(suffix):
            return base[: -len(suffix)]
    return base


def load_file(path):
    """Return (audit dict, warnings). Raises TokenError listing every problem."""
    label = os.path.basename(path)
    if not os.path.exists(path):
        raise TokenError([f"{path}: path does not exist"])
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise TokenError([f"{path}: file is not valid UTF-8"])
    except OSError as exc:
        raise TokenError([f"{path}: cannot read file ({exc.strerror})"])

    def hook(pairs):
        keys = [k for k, _ in pairs]
        for k in keys:
            if keys.count(k) > 1:
                raise DuplicateKey(k)
        return dict(pairs)

    try:
        data = json.loads(text, object_pairs_hook=hook)
    except DuplicateKey as exc:
        raise TokenError([f"{label}: duplicate name {exc.args[0]!r} in an object"])
    except json.JSONDecodeError as exc:
        raise TokenError([f"{path}: invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}"])
    return build(data, default_name(path), label)


def build(data, fallback_name, label):
    errs, warns = [], []
    if not isinstance(data, dict):
        raise TokenError([f"{label}: top level must be a JSON object"])
    name = data.get("name", fallback_name)
    if not isinstance(name, str) or not name:
        errs.append(f"{label}: name must be a non-empty string")
        name = fallback_name
    colors = {}
    raw_colors = data.get("colors", {})
    if not isinstance(raw_colors, dict):
        errs.append(f"{label}: colors must be an object")
        raw_colors = {}
    for tok, val in raw_colors.items():
        if not _ID.match(tok):
            errs.append(f"{label}: invalid token name {tok!r}")
            continue
        try:
            colors[tok] = parse_color(val)
        except ColorError as exc:
            errs.append(f"{label}: color {tok!r}: {exc}")

    def resolve(ref, where):
        if isinstance(ref, str) and ref in raw_colors:
            return colors.get(ref)
        try:
            return parse_color(ref)
        except ColorError:
            errs.append(f"{label}: {where}: unknown token or invalid color {ref!r}")
            return None

    pairs, seen = [], set()
    raw_pairs = data.get("pairs", [])
    if not isinstance(raw_pairs, list):
        errs.append(f"{label}: pairs must be a list")
        raw_pairs = []
    for i, p in enumerate(raw_pairs):
        if not isinstance(p, dict):
            errs.append(f"{label}: pairs[{i}] must be an object")
            continue
        pid = p.get("id")
        where = f"pair {pid!r}"
        if not isinstance(pid, str) or not _ID.match(pid):
            errs.append(f"{label}: pairs[{i}]: invalid id {pid!r}")
            continue
        if pid in seen:
            errs.append(f"{label}: duplicate pair id {pid!r}")
            continue
        seen.add(pid)
        fg = resolve(p.get("foreground"), where)
        bg = resolve(p.get("background"), where)
        bold = p.get("bold", False)
        if not isinstance(bold, bool):
            errs.append(f"{label}: {where}: bold must be true or false")
            continue
        kind_in, size = p.get("kind"), p.get("size_px")
        try:
            if kind_in is not None and kind_in not in KINDS:
                raise ValueError(f"kind must be one of {', '.join(KINDS)}, got {kind_in!r}")
            kind = derive_kind(kind_in, size, bold)
        except ValueError as exc:
            errs.append(f"{label}: {where}: {exc}")
            continue
        if fg is None or bg is None:
            continue
        if fg == bg:
            warns.append(f"{label}: {where}: foreground and background are the same color")
        pairs.append({"id": pid, "fg": fg, "bg": bg, "kind": kind, "note": p.get("note", "")})
    targets, seen = [], set()
    raw_targets = data.get("targets", [])
    if not isinstance(raw_targets, list):
        errs.append(f"{label}: targets must be a list")
        raw_targets = []
    for i, t in enumerate(raw_targets):
        if not isinstance(t, dict):
            errs.append(f"{label}: targets[{i}] must be an object")
            continue
        tid = t.get("id")
        if not isinstance(tid, str) or not _ID.match(tid):
            errs.append(f"{label}: targets[{i}]: invalid id {tid!r}")
            continue
        if tid in seen:
            errs.append(f"{label}: duplicate target id {tid!r}")
            continue
        seen.add(tid)
        w_, h_ = t.get("width"), t.get("height")
        ok = all(isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 for v in (w_, h_))
        if not ok:
            errs.append(f"{label}: target {tid!r}: width and height must be positive numbers")
            continue
        targets.append({"id": tid, "width": w_, "height": h_})
    if not errs and not colors and not pairs and not targets:
        errs.append(f"{label}: nothing to audit (no colors, pairs or targets)")
    elif not errs and not pairs and not targets:
        errs.append(f"{label}: nothing to audit (no pairs or targets)")
    if errs:
        raise TokenError(errs)
    return {"name": name, "colors": colors, "pairs": pairs, "targets": targets}, warns


def expand_paths(paths):
    out = []
    for p in paths:
        if os.path.isdir(p):
            out += [os.path.join(p, f) for f in sorted(os.listdir(p)) if f.endswith(".tokens.json")]
        else:
            out.append(p)
    return out
