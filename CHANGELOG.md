# Changelog

All notable changes to `bond-api` are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and
[Calendar Versioning](https://calver.org/).

## [Unreleased]

### Fixed

- Explicit provider searches resolve directories to absolute locations and
  reject cached packages or mission modules that conflict with the requested
  search order, including when relative or symlinked roots move between calls.
- `from_json` raises `SerializationError` when a number overflows the finite
  float range, including in nested payloads.

## [2026.12.29] (planned)

### Changed

- Use calendar versions in the form `YYYY.MM.DD`, with an optional same-day revision. Earlier release identifiers remain unchanged.

## [0.1.0] - 2026-12-26

### Added

- Adopted the docxology public-repository standard documentation surfaces: guides, API reference index, verification record, compliance profile, and manuscript metadata.
- Added repository-standard sanity tests and a GitHub Actions CI workflow for the test suite.
- Aligned package, citation, changelog, and manuscript metadata at version `0.1.0`.
