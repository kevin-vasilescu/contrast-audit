"""Minimal passing color suggestions."""
from .wcag import contrast_ratio, passes


def _mix(a, e, k):
    return tuple((2 * (c * (255 - k) + e * k) + 255) // 510 for c in a)


def suggest_color(fg, bg, kind, level, adjust="fg"):
    """Return (rgb, ratio, k, direction), or (None, best_ratio, None, None)."""
    def ratio_of(c):
        return contrast_ratio(c, bg) if adjust == "fg" else contrast_ratio(fg, c)

    base = fg if adjust == "fg" else bg
    r0 = ratio_of(base)
    if passes(r0, kind, level):
        return base, r0, 0, "unchanged"
    found, best = [], 0.0
    for end, name in ((0, "darker"), (255, "lighter")):
        for k in range(1, 256):
            cand = _mix(base, end, k)
            r = ratio_of(cand)
            best = max(best, r)
            if passes(r, kind, level):
                found.append((k, 0 if end == 0 else 1, cand, r, name))
                break
    if not found:
        return None, best, None, None
    k, _, cand, r, name = min(found)
    return cand, r, k, name
