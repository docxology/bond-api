# Getting started

BOND-API: the frozen mission protocol contract for the BOND film suite (Layer 1: protocol, discovery, registry, and serialization).

## Install and run local checks

```bash
uv sync --extra dev
uv run pytest tests/ -q
```

## Verification

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
```

Inspect [../verification.md](../verification.md) for what each check proves and
[../repository-standard.md](../repository-standard.md) for the repository
contract. See [../README.md](../README.md) for the documentation front door.
