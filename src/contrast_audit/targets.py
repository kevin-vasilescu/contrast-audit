"""Touch-target size checks (WCAG 2.2 SC 2.5.8 and 2.5.5, size only)."""
from .wcag import EPS

MIN_SIZE = {"AA": 24, "AAA": 44}


def _num(v, name):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not v > 0:
        raise ValueError(f"{name} must be a positive number, got {v!r}")
    return v


def target_size(width, height):
    return min(_num(width, "width"), _num(height, "height"))


def target_passes(width, height, level):
    return target_size(width, height) >= MIN_SIZE[level] - EPS


def suggest_target(level):
    return MIN_SIZE[level]
