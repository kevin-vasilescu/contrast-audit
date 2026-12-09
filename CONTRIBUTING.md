# Contributing

1. Fork and clone the repository.
2. Install with `python -m pip install -e .` (Python 3.11 or newer; there are no runtime dependencies).
3. Run `python tools/independent_check.py` and `python -m unittest discover -s tests -v` before opening a pull request.
4. Test expectations must come from hand-calculated values, never from the code under test.
