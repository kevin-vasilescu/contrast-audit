PYTHON ?= python

.PHONY: test check-small

test:
	$(PYTHON) tools/independent_check.py
	$(PYTHON) -m unittest discover -s tests -v

check-small:
	contrastaudit check tests/fixtures/small/tokens.json
