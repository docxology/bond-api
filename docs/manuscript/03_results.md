# Results

## Protocol surface

The frozen surface consists of {{BOND_NUM_DATACLASSES}} dataclasses —
{{BOND_PROTOCOL_DATACLASSES}} — and the {{BOND_NUM_PROVIDER_METHODS}}-stage
provider flow ({{BOND_PROVIDER_METHODS}}). The surface is verified by
`protocol_surface()` and pinned by `tests/test_protocol.py`, so any accidental
addition or removal of a contract type fails the suite.

## Conformance evidence

Run the conformance suite and write a machine-readable coverage report from
the repository root:

```sh
uv run --extra dev pytest tests/ --cov=src --cov-branch \
  --cov-fail-under={{BOND_COVERAGE_FLOOR}} --cov-report=json:coverage.json
```

`pyproject.toml` defines `src/` as the coverage source, enables branch
measurement, and sets the single combined `fail_under` threshold that
supplies the manuscript token.

The [recorded conformance run](https://github.com/docxology/bond-api/blob/main/docs/runbook.md#recorded-conformance-run)
passed the suite with full combined coverage of its measured source.
The runbook identifies the exact source tree, native environment,
coverage counts, and validation artifacts for that observation.

- **Round-trip serialization**: `tests/test_serialization.py` checks exact
  type and value equality for fixtures covering each protocol dataclass
  with supported field values. It also checks that tuples, lists, and
  nested protocol values retain their types, and that unsupported values
  such as a payload dictionary using the reserved key or a distinct
  dataclass with a protocol type's name are rejected during encoding.
  The manuscript takes its wire key (`{{BOND_SERIALIZATION_TAG}}`) from
  `bond_api.serialization.SERIALIZATION_TAG`.
  `test_config_serialization_tag_matches_code` checks the manuscript config's
  declaration against this constant.
- **Registry semantics**: gadget registration/merging/overwrite/drop and
  mission-provider register/lookup/drop are exercised with real providers.
- **Discovery**: the reference film ({{BOND_REFERENCE_FILM}}) is discovered by
  slug and by autodiscovery. The strict loader raises `DiscoveryError` for
  malformed packages. The directory fixture sets mode `0o000` and verifies
  that the provider in the readable sibling is still discovered. The same
  test also passes when a privileged user can list the empty directory.
- **Determinism**: the reference film runs the full lifecycle with fixed
  seed and zero wall-clock dependence; outcomes are byte-identical across
  runs. The wire text and the fingerprint digests are pinned to checked-in
  literal goldens (`tests/test_golden_determinism.py`) rather than to
  same-process self-comparisons, and the same goldens are re-derived in a
  freshly spawned interpreter under a randomized hash seed — which is what the
  "across processes" half of the claim asserts. Platform independence is
  established only over the platforms the suite actually runs on; a literal
  golden makes a platform-dependent encoding fail there rather than pass
  silently, but no test in this package can assert an untested platform.
- **Capability helpers**: each of the {{BOND_NUM_CAPABILITIES}} helpers
  ({{BOND_CAPABILITIES}}) has dedicated tests — advisory brief issues,
  plan-schema matches and violations, SHA-256 fingerprint determinism and
  key-order independence, derived provenance records, and lesson
  normalization (strip/drop/dedupe, first-occurrence order).

## Capability-helper surface

The {{BOND_NUM_CAPABILITIES}} capability helpers layer reusable semantics on
the frozen contract without changing a field. Their names are public API
(pinned by ``CAPABILITY_NAMES`` and exercised by ``tests/test_capabilities.py``);

| Helper(s) | Role |
|---|---|
| `brief_issues` / `validate_brief` | Advisory brief validation — duplicate asset names, duplicate constraint kinds, duplicate objectives, whitespace-slack asset names |
| `plan_schema_issues` / `require_plan_schema` | Plan-step schema checks — duplicate step names, param-key sanity, JSON-serializable params, optional exact step-name sequence |
| `fingerprint` | Deterministic SHA-256 over the canonical JSON encodings of supported input values |
| `hash_provenance` | Fingerprint of a full provenance record (all four fields) |
| `derive_provenance` | Provenance whose `input_hash` derives from the mission inputs |
| `normalize_lessons` / `normalize_debrief` | Strip, drop, and dedupe lessons preserving first-occurrence order; verify the outcome type |

The helper fixtures in `tests/test_capabilities.py` cover these operations.
The issue and lesson helpers produce tuples of strings and fingerprint
helpers produce strings. `require_plan_schema` returns `None` on success and raises `ValueError`
with the collected issues otherwise. `fingerprint` uses canonical UTF-8
JSON followed by a NUL byte for each part. Unsupported parts raise
`SerializationError`. `normalize_debrief` raises `ValueError` when the
outcome is outside the `MissionOutcome` type.
`derive_provenance` and `normalize_debrief` return protocol records that
can use the wire serializer when their contents are supported.
`validate_brief` returns a capabilities-layer `BriefReport`. Its constituent
brief and issue tuple can be encoded separately when their contents are
supported. The serializer does not accept the report object itself.

## Gate integrity

The suite includes controls for the verification gates:

- **The unresolved-token gate is non-vacuous.** `resolve_manuscript_tree`
  scans every `NN_*.md` section for leftover brace-delimited tokens. A
  manuscript directory containing no sections raises in strict mode.
  `test_resolve_manuscript_tree_strict_rejects_empty_section_set` exercises
  a real directory without sections.
- **The empty-surface gate has a positive control.** The check that the
  protocol exposes dataclasses lives in `require_surface()`, which is called
  directly in `test_require_surface_rejects_empty_surface`, which checks
  that the gate rejects an empty surface.
- **The determinism assertions pin values, not themselves.** Assertions of the
  form `fingerprint(x) == fingerprint(x)` and `to_json(o) == to_json(o)` hold
  for any deterministic function and cannot fail; they have been replaced by
  literal goldens plus a fresh-interpreter re-derivation.
- **The claim ledger is read by a gate.** The `claims` list in
  `data/claim_ledger.yaml` records identifiers, types, values, sources,
  source tiers, and freshness rules, with optional artifact paths.
  `tests/test_claim_ledger.py` checks the schema and an exact match between
  claim identifiers and registered verifiers, then compares each stored
  value with the value derived by its verifier.

`test_scripts_are_thin_orchestrators` checks the inventoried scripts' ASTs
for `main`, a `bond_api` import, and the absence of top-level classes or
other public top-level functions. This is a structural check. The named
fixture controls exercise package objects, temporary files and subprocesses.
