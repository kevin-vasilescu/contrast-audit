import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from contrast_audit.audit import analyze
from contrast_audit.cli import main
from contrast_audit.colors import ColorError, format_color, parse_color
from contrast_audit.suggest import _mix, suggest_color
from contrast_audit.targets import target_passes
from contrast_audit.tokens import TokenError, load_file
from contrast_audit.wcag import contrast_ratio, derive_kind, format_ratio, linearize, passes

HERE = os.path.dirname(__file__)
SMALL = os.path.join(HERE, "fixtures", "small", "tokens.json")
INVALID = os.path.join(HERE, "fixtures", "invalid")


def ratio(a, b):
    return contrast_ratio(parse_color(a), parse_color(b))


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            code = main(list(argv))
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class Parsing(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(parse_color("#fff"), (255, 255, 255))
        self.assertEqual(format_color(parse_color("#F00")), "#ff0000")
        self.assertEqual(format_color(parse_color("#aBc")), "#aabbcc")

    def test_invalid(self):
        for bad in ["#ff", "#ffff", "#gggggg", "ff0000", "red", "#ff00000", "rgb(0,0,0)", "#ff000080", ""]:
            with self.assertRaises(ColorError, msg=bad) as cm:
                parse_color(bad)
            self.assertIn(repr(bad), str(cm.exception))

    def test_threshold_equivalence_all_256(self):
        for c in range(256):
            s = c / 255
            a = s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4
            b = s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4
            self.assertAlmostEqual(a, b, delta=1e-12)
            self.assertEqual(linearize(c), a)


class Ratios(unittest.TestCase):
    def test_closed_forms(self):
        for a, b, want in [("#000000", "#ffffff", 21.0), ("#ffffff", "#ffffff", 1.0),
                           ("#ff0000", "#ffffff", 1.05 / 0.2626), ("#ff0000", "#000000", 5.252),
                           ("#00ff00", "#000000", 15.304), ("#0000ff", "#ffffff", 1.05 / 0.1222),
                           ("#0000ff", "#000000", 2.444), ("#ffff00", "#ffffff", 1.05 / 0.9778)]:
            self.assertAlmostEqual(ratio(a, b), want, delta=1e-9)
            self.assertEqual(ratio(a, b), ratio(b, a))

    def test_grays(self):
        self.assertAlmostEqual(ratio("#777777", "#ffffff"), 4.478, delta=2e-3)
        self.assertAlmostEqual(ratio("#767676", "#ffffff"), 4.542, delta=2e-3)
        self.assertAlmostEqual(ratio("#808080", "#ffffff"), 3.949, delta=2e-3)

    def test_kinds(self):
        cases = [((16, False), "text"), ((24, False), "large-text"), ((23.9, False), "text"),
                 ((18, True), "text"), ((18.67, True), "large-text"), ((18.67, False), "text"),
                 ((56 / 3, True), "large-text")]
        for (size, bold), want in cases:
            self.assertEqual(derive_kind(None, size, bold), want)
        self.assertEqual(derive_kind(), "text")
        for bad in (0, -4):
            with self.assertRaises(ValueError):
                derive_kind(None, bad)
        with self.assertRaises(ValueError):
            derive_kind("text", 16)

    def test_tolerance(self):
        self.assertFalse(passes(4.4999, "text", "AA"))
        self.assertTrue(passes(4.5, "text", "AA"))

    def test_format_ratio(self):
        for r, req, want in [(4.4999, 4.5, "4.499"), (4.4781, 4.5, "4.48"), (21.0, 4.5, "21.00"),
                             (4.5, 4.5, "4.50"), (4.50004, 4.5, "4.50"), (3.9985, 4.5, "4.00")]:
            self.assertEqual(format_ratio(r, req), want)


class Targets(unittest.TestCase):
    def test_sizes(self):
        for w, h, aa, aaa in [(24, 24, True, False), (44, 44, True, True), (48, 44, True, True),
                              (23.9, 40, False, False), (24, 23, False, False), (44, 43.99, True, False),
                              (20, 16, False, False)]:
            self.assertEqual(target_passes(w, h, "AA"), aa, (w, h))
            self.assertEqual(target_passes(w, h, "AAA"), aaa, (w, h))

    def test_invalid(self):
        for w, h in [(0, 10), (-1, 10), ("a", 10)]:
            with self.assertRaises(ValueError):
                target_passes(w, h, "AA")


def sug(fg, bg, kind, level, adjust="fg"):
    rgb, r, k, d = suggest_color(parse_color(fg), parse_color(bg), kind, level, adjust)
    return (format_color(rgb) if rgb else None), r, k, d


class Suggestions(unittest.TestCase):
    def test_examples(self):
        c, r, k, d = sug("#777777", "#ffffff", "text", "AA")
        self.assertEqual((c, k, d), ("#767676", 2, "darker"))
        self.assertAlmostEqual(r, 4.542, delta=2e-3)
        c, _, k, _ = sug("#ffffff", "#ffffff", "text", "AA")
        self.assertEqual((c, k), ("#767676", 137))
        c, r, k, d = sug("#777777", "#000000", "text", "AAA")
        self.assertEqual((c, k, d), ("#959595", 56, "lighter"))
        self.assertAlmostEqual(r, 7.01, delta=2e-2)
        c, r, k, d = sug("#ff0000", "#ffffff", "text", "AA")
        self.assertEqual((c, k), ("#ee0000", 17))
        self.assertAlmostEqual(r, 4.530, delta=2e-3)
        c, _, k, _ = sug("#000000", "#ffffff", "text", "AA")
        self.assertEqual((c, k), ("#000000", 0))
        c, r, k, d = sug("#808080", "#808080", "text", "AAA")
        self.assertIsNone(c)
        self.assertAlmostEqual(r, 5.317, delta=2e-3)

    def test_k_boundaries(self):
        self.assertEqual(format_color(_mix((0x77,) * 3, 0, 1)), "#777777")
        self.assertEqual(format_color(_mix((255, 0, 0), 0, 16)), "#ef0000")
        self.assertEqual(format_color(_mix((0x77,) * 3, 255, 55)), "#949494")

    def test_adjust_bg(self):
        c, r, k, d = sug("#777777", "#ffffff", "text", "AA", "bg")
        self.assertGreater(k, 0)
        self.assertTrue(passes(r, "text", "AA"))


class Small(unittest.TestCase):
    def setUp(self):
        self.audit, _ = load_file(SMALL)

    def test_ratios_and_counts(self):
        res = analyze(self.audit, "AA")
        want = {"body": 21.0, "caption": 4.478, "caption-ok": 4.542, "heading": 4.478, "error": 3.9985, "link": 8.5925, "focus-ring": 5.252}
        for p in res["pairs"]:
            self.assertAlmostEqual(p["ratio"], want[p["id"]], delta=2e-3)
        self.assertEqual({p["id"] for p in res["pairs"] if p["pass"]["AA"]}, {"body", "caption-ok", "heading", "link", "focus-ring"})
        self.assertEqual({p["id"] for p in res["pairs"] if p["pass"]["AAA"]}, {"body", "link", "focus-ring"})
        self.assertEqual({t["id"] for t in res["targets"] if t["pass"]["AA"]}, {"icon-button", "primary-button"})
        self.assertEqual({t["id"] for t in res["targets"] if t["pass"]["AAA"]}, {"primary-button"})
        self.assertEqual(res["worst"]["id"], "error")
        self.assertEqual(res["failures"], 3)
        self.assertEqual(analyze(self.audit, "AAA")["failures"], 6)
        by = {p["id"]: p for p in res["pairs"]}
        self.assertEqual(by["caption"]["suggestion"]["color"], "#767676")
        self.assertEqual(by["error"]["suggestion"]["color"], "#ee0000")
        self.assertEqual({t["id"]: t["suggestion"] for t in res["targets"]}["tiny-link"], 24)
        self.assertEqual(by["heading"]["kind"], "large-text")

    def test_cli_headline_and_exit(self):
        code, out, _ = run("check", SMALL)
        self.assertEqual(code, 0)
        self.assertIn("small: 5 of 7 color pairs and 2 of 3 touch targets pass WCAG AA. Worst pair: error at 4.00:1 (needs 4.5).", out)
        self.assertEqual(run("check", SMALL, "--fail-on-fail")[0], 3)
        self.assertEqual(run("check", SMALL, "--level", "AAA", "--fail-on-fail")[0], 3)

    def test_formats_deterministic(self):
        for fmt in ("md", "json", "csv", "text"):
            a, b = run("check", SMALL, "--format", fmt)[1], run("check", SMALL, "--format", fmt)[1]
            self.assertEqual(a, b)
            self.assertNotIn("\r", a)
        data = json.loads(run("check", SMALL, "--format", "json")[1])
        self.assertEqual(data["worst"], "error")
        header = run("check", SMALL, "--format", "csv")[1].splitlines()[0]
        self.assertEqual(header, "item_type,id,foreground,background,kind,ratio,required,aa,aaa,width,height,min_size,suggestion")

    def test_bom_crlf_equals_small(self):
        with open(SMALL, encoding="utf-8") as fh:
            text = fh.read()
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "bom_crlf_ok.tokens.json")
            with open(path, "wb") as fh:
                fh.write(b"\xef\xbb\xbf" + text.replace("\n", "\r\n").encode("utf-8"))
            a, _ = load_file(path)
        self.assertEqual(analyze(a)["failures"], analyze(self.audit)["failures"])
        self.assertEqual(analyze(a)["worst"]["id"], "error")


class Invalid(unittest.TestCase):
    EXPECT = {"bad_json": "invalid JSON at line 2", "bad_hex": "invalid color", "unknown_ref": "unknown token",
              "duplicate_color": "duplicate name", "duplicate_pair": "duplicate pair id", "bad_id": "invalid id",
              "bad_kind": "kind must be one of", "kind_and_size": "either kind or size_px", "bad_size": "size_px must be",
              "bad_target": "width and height", "empty_audit": "nothing to audit", "not_an_object": "top level"}

    def test_each(self):
        for name, msg in self.EXPECT.items():
            with self.assertRaises(TokenError, msg=name) as cm:
                load_file(os.path.join(INVALID, name + ".tokens.json"))
            self.assertEqual(len(cm.exception.problems), 1, (name, cm.exception.problems))
            self.assertIn(msg, cm.exception.problems[0], name)

    def test_missing_path(self):
        code, _, err = run("validate", os.path.join(INVALID, "nope.json"))
        self.assertEqual(code, 1)
        self.assertIn("does not exist", err)
        self.assertNotIn("Traceback", err)


class Cli(unittest.TestCase):
    def test_ratio(self):
        code, out, _ = run("ratio", "#fff", "#000")
        self.assertEqual(code, 0)
        self.assertIn("contrast ratio 21.0000:1", out)
        self.assertIn("ui             PASS", out)
        code, out, _ = run("ratio", "#777777", "#fff")
        self.assertIn("text AA        FAIL", out)
        self.assertIn("large-text AA  PASS", out)

    def test_bad_color_friendly(self):
        code, _, err = run("ratio", "red", "#fff")
        self.assertEqual(code, 1)
        self.assertIn("'red'", err)

    def test_suggest(self):
        self.assertIn("#767676", run("suggest", "#777777", "#ffffff")[1])
        self.assertIn("No suggestion", run("suggest", "#808080", "#808080", "--level", "AAA")[1])
        self.assertIn("Already passes", run("suggest", "#000", "#fff")[1])

    def test_usage_errors(self):
        self.assertEqual(run("check")[0], 2)
        self.assertEqual(run("check", SMALL, SMALL, "--out", "x.txt")[0], 2)

    def test_out_dir_and_duplicate_names(self):
        with tempfile.TemporaryDirectory() as d:
            code, _, _ = run("check", SMALL, "--out-dir", d, "--formats", "md,json,csv")
            self.assertEqual(code, 0)
            self.assertEqual(sorted(os.listdir(d)), ["small.csv", "small.json", "small.md"])
        code, _, err = run("check", SMALL, SMALL)
        self.assertEqual(code, 1)
        self.assertIn("already used", err)


if __name__ == "__main__":
    unittest.main()
