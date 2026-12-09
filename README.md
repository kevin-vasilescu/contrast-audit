# contrast-audit

Audit design-token colors and touch targets against WCAG, get minimal passing fixes, and ship shareable reports in one command.

Zero runtime dependencies (Python 3.11+, standard library only).

## Install

```
pip install git+https://github.com/kevin-vasilescu/contrast-audit.git
```

## Tokens file

```json
{
  "name": "small",
  "colors": {"white": "#ffffff", "gray777": "#777777"},
  "pairs": [{"id": "caption", "foreground": "gray777", "background": "white", "kind": "text"}],
  "targets": [{"id": "tiny-link", "width": 20, "height": 16}]
}
```

A pair gives either `kind` (`text`, `large-text`, `ui`) or `size_px` (with optional `bold`), never both. Foreground and background are token names or literal hex values.

## Commands

- `contrastaudit ratio FG BG` prints luminances, the ratio and PASS/FAIL for each kind.
- `contrastaudit suggest FG BG [--kind] [--level] [--adjust fg|bg]` finds the smallest mix toward black or white that passes.
- `contrastaudit check TOKENS... [--level AA|AAA] [--fail-on-fail] [--format text|md|json|csv] [--out PATH] [--out-dir DIR --formats md,json]` audits files or directories.
- `contrastaudit validate TOKENS...` reports problems with file names and JSON line and column.

Exit codes: 0 success, 1 data error, 2 usage error, 3 failures (only with `--fail-on-fail`).

## Output from a real run

```
$ contrastaudit ratio "#777777" "#ffffff"
foreground #777777  luminance 0.1845
background #ffffff  luminance 1.0000
contrast ratio 4.4781:1
text AA        FAIL (needs 4.5)
text AAA       FAIL (needs 7)
large-text AA  PASS (needs 3)
large-text AAA FAIL (needs 4.5)
ui             PASS (needs 3)

$ contrastaudit check tests/fixtures/small/tokens.json
small: 5 of 7 color pairs and 2 of 3 touch targets pass WCAG AA. Worst pair: error at 4.00:1 (needs 4.5).

body             #000000 on #ffffff  text         21.00:1 (needs 4.5)  AA PASS  AAA PASS
caption          #777777 on #ffffff  text          4.48:1 (needs 4.5)  AA FAIL  AAA FAIL  -> #767676 (4.54:1, darker)
caption-ok       #767676 on #ffffff  text          4.54:1 (needs 4.5)  AA PASS  AAA FAIL
heading          #777777 on #ffffff  large-text    4.48:1 (needs 3)  AA PASS  AAA FAIL
error            #ff0000 on #ffffff  text          4.00:1 (needs 4.5)  AA FAIL  AAA FAIL  -> #ee0000 (4.53:1, darker)
link             #0000ff on #ffffff  text          8.59:1 (needs 4.5)  AA PASS  AAA PASS
focus-ring       #ff0000 on #000000  ui            5.25:1 (needs 3)  AA PASS  AAA PASS
icon-button      24x24 px  AA PASS  AAA FAIL
primary-button   48x44 px  AA PASS  AAA PASS
tiny-link        20x16 px  AA FAIL  AAA FAIL  -> 24 px
```

## Scope

Target checks are size only (WCAG 2.2 SC 2.5.8 at 24 px, SC 2.5.5 at 44 px); the spacing exception is not implemented. UI components (SC 1.4.11) have one 3:1 level, so AA and AAA match. Not yet built: HTML reports, `matrix`, `sample`, built-in themes, composite action and pre-commit hook. See [docs/decisions.md](docs/decisions.md).

## Tests

```
python tools/independent_check.py
python -m unittest discover -s tests -v
```

`tools/independent_check.py` recomputes the worked examples without importing the package.

## License

MIT
