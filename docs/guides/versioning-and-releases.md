# Versioning and releases

`bond-api` uses calendar versioning (`YYYY.MM.DD[.N]`). The version
must agree in `pyproject.toml`, the package `__version__` when present,
`CITATION.cff`, and the first version heading in `CHANGELOG.md`.

The development version is `2026.12.29`.

Before release: regenerate derived docs, run tests, add release notes under
`docs/releases/`, and tag only with maintainer authorization. Never move or
delete tags or minted DOIs.

The historical `0.1.0` citation and the manuscript record use `2026-08-04`.
The public-standard changelog entry is dated `2026-12-26`. Leave the
development citation undated until a software release is published.

Keep the package version in the SABLE provider, claim ledger, CodeMeta,
Zenodo metadata and manuscript consistent with `pyproject.toml`. A new
calendar version does not change the frozen mission protocol or downstream
compatibility pins.
