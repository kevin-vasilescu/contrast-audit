"""Color parsing and formatting."""
import re

_HEX = re.compile(r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


class ColorError(ValueError):
    pass


def parse_color(text):
    if not isinstance(text, str) or not _HEX.match(text):
        raise ColorError(f"invalid color {text!r}: use #RGB or #RRGGBB")
    h = text[1:]
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def format_color(rgb):
    return "#%02x%02x%02x" % tuple(rgb)
