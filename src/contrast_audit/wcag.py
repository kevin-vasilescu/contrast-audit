"""WCAG 2.x contrast math."""
import math

REQUIRED = {
    "text": {"AA": 4.5, "AAA": 7.0},
    "large-text": {"AA": 3.0, "AAA": 4.5},
    "ui": {"AA": 3.0, "AAA": 3.0},
}
KINDS = tuple(REQUIRED)
EPS = 1e-9


def linearize(c8):
    s = c8 / 255
    return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4


def luminance(rgb):
    r, g, b = (linearize(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a, b):
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def required_ratio(kind, level):
    return REQUIRED[kind][level]


def passes(ratio, kind, level):
    return ratio >= required_ratio(kind, level) - EPS


def derive_kind(kind=None, size_px=None, bold=False):
    if kind is not None and size_px is not None:
        raise ValueError("give either kind or size_px, not both")
    if kind is not None:
        if kind not in KINDS:
            raise ValueError(f"kind must be one of {', '.join(KINDS)}, got {kind!r}")
        return kind
    if size_px is None:
        return "text"
    if isinstance(size_px, bool) or not isinstance(size_px, (int, float)) or not size_px > 0:
        raise ValueError(f"size_px must be a positive number, got {size_px!r}")
    if size_px >= 24 - EPS or (bold and size_px >= 56 / 3 - EPS):
        return "large-text"
    return "text"


def format_ratio(ratio, required):
    s = "%.2f" % ratio
    if ratio < required - EPS and float(s) >= required - EPS:
        return "%.3f" % (math.floor(ratio * 1000) / 1000)
    return s
