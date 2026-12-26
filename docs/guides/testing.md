# Testing

CI (`.github/workflows/ci.yml`) installs the package with development extras and runs `python -m pytest -q`.

Run the local test checks with:

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
```

Keep tests deterministic, offline, and based on real files or crafted temporary fixtures.
