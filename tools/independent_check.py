"""Standalone recomputation of the worked examples. Does not import contrast_audit."""
import sys


def lin(c):
    s = c / 255
    return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4


def lum(h):
    h = h.lstrip("#")
    r, g, b = (lin(int(h[i:i + 2], 16)) for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a, b):
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


CASES = [
    ("#000000", "#ffffff", 21.0, 1e-9), ("#ffffff", "#ffffff", 1.0, 1e-9),
    ("#ff0000", "#ffffff", 1.05 / 0.2626, 1e-9), ("#ff0000", "#000000", 5.252, 1e-9),
    ("#00ff00", "#000000", 15.304, 1e-9), ("#0000ff", "#ffffff", 1.05 / 0.1222, 1e-9),
    ("#0000ff", "#000000", 2.444, 1e-9), ("#ffff00", "#ffffff", 1.05 / 0.9778, 1e-9),
    ("#777777", "#ffffff", 4.478, 2e-3), ("#767676", "#ffffff", 4.542, 2e-3),
    ("#808080", "#ffffff", 3.949, 2e-3),
]
bad = 0
for a, b, want, tol in CASES:
    got = ratio(a, b)
    ok = abs(got - want) <= tol and abs(ratio(b, a) - got) < 1e-12
    bad += not ok
    print(f"{'ok  ' if ok else 'DIFF'} {a} on {b}: {got:.6f} (expected {want:.6f}, tol {tol})")
print("L(#777777) =", round(lum("#777777"), 4), " L(#808080) =", round(lum("#808080"), 4))
sys.exit(1 if bad else 0)
