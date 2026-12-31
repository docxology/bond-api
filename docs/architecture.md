# Architecture — BOND-API Layer Boundaries

## Overview

BOND-API defines the shared provider protocol and the package tools that
implement it. Provider packages and scripts depend on `src/bond_api/`.
Tests exercise the package and the bundled fixture.

```
scripts/  ──▶  src/bond_api/  ◀──  films/<slug>/mission.py
                    ▲
tests/  ────────────┘  (+ films/)
```

The project declares Python 3.11 or newer and one third-party runtime
dependency, PyYAML. The manuscript config adapter uses it. The protocol
module uses the standard library. See the [project metadata](../pyproject.toml)
and [package API index](api/README.md).

## Module-by-module

### `src/bond_api/protocol.py` — the frozen contract

The module defines the shared record shapes and provider method signatures.
See the [compatibility discussion](manuscript/04_conclusion.md) for the
distinction between stable declarations and tightened validation.

| Symbol | What it is |
|---|---|
| `Asset(kind, name, payload)` | A typed, named artifact attached to a brief. `payload` is untyped at construction. Encoding applies the wire rules below. |
| `Constraint(kind, detail)` | A declared mission constraint (e.g. `determinism`). |
| `Finding(label, detail)` | One recon observation. |
| `Step(name, action, params)` | One plan step; `params` is a plain dict. |
| `ReconRequest(goal)` | What a mission needs to learn. |
| `MissionBrief(film, codename, objectives, assets, constraints)` | The mission definition a film declares for itself. `objectives` must be non-empty. |
| `ReconReport(findings)` | Ordered recon output. |
| `MissionPlan(steps)` | Ordered plan output. |
| `Provenance(package_version, seed, input_hash, wall_time_s)` | The audit record every outcome carries. |
| `MissionOutcome(success, results, provenance)` | Execution result. |
| `Debrief(outcome, lessons)` | Final stage: outcome plus lessons learned. |
| `MissionProvider` | `@runtime_checkable` `typing.Protocol` — `film` plus the five stages. |
| `run_mission(provider, request)` | Composes the five stages in order, returns the `Debrief`. |
| `protocol_surface()` | Deterministic inventory of the surface (identity, sorted dataclass names, provider flow). Manuscript tokens and preflight read this instead of hardcoding names. |
| `MISSION_FLOW`, `IDENTITY`, `CODENAME` | Constants; `MISSION_FLOW` is the canonical stage order. |

The protocol dataclasses are frozen and validate their declared invariants at
construction. Freezing a dataclass leaves mutable field values mutable.
`Provenance` requires nonblank `package_version` and `input_hash` strings, a
nonnegative non-boolean integer `seed`, and a finite nonnegative
non-boolean number for `wall_time_s`. Violations raise `ValueError`.
[Protocol source](../src/bond_api/protocol.py)

`run_mission()` calls `brief()` without arguments and passes the resulting
brief to `plan()`. It also calls `recon(request)` and discards the returned
report. Call the stages directly if the caller needs that report. Any
cross-call state belongs to the provider. The composition helper runs one
provider in process. Scheduling and coordination are outside the package.

Discovery uses `isinstance(provider, MissionProvider)` to check for the
required members. It does not check signature compatibility, behavior,
purity, or determinism. Typed clients can use static signature checking.
Replaying a stage safely depends on the provider's behavior.

### `src/bond_api/serialization.py` — the wire format

The [serializer](../src/bond_api/serialization.py) encodes exact protocol
dataclass types and recursive composites of strings, integers, finite floats,
booleans, `None`, tuples, lists, and dictionaries with string keys. A payload
dictionary cannot contain the reserved key named by `SERIALIZATION_TAG`.
An unsupported value can be valid inside an in-process asset but still fail
encoding. `BriefReport` and other non-protocol dataclasses, callables, and
handlers are outside the wire domain.

- `to_dict` requires a value with a dictionary encoding. `from_dict` decodes
  that representation. `to_json` accepts the full encodable domain and emits
  sorted keys with fixed indentation.
- `from_json(text, expected=Type)` checks the decoded value with `isinstance`.
  It rejects explicit non-finite literals and numbers that overflow Python's
  finite float range, even inside nested payloads.
- Tuple and list tags preserve container types. The decoder rejects unknown
  tags, malformed tagged containers, and missing declared fields.
  Protocol constructors run when records are decoded. Constructor validation
  can therefore raise `ValueError` independently of `SerializationError`.
- Encoding rejects non-finite floats independently of the constructor's
  timing check. Protocol dataclasses must match the exact recognized class;
  subclasses and unrelated dataclasses with a matching name are rejected.

### `src/bond_api/discovery.py` — finding films

The convention: a film package is a **top-level importable module named by its
slug** containing `mission.py` that exposes a `MissionProvider` class.

- `load_provider(slug, search_paths=...)` validates the slug and paths before
  importing and constructing the selected provider. Explicit `search_paths`
  are resolved to absolute locations once per call, placed ahead of the rest of
  `sys.path` in their supplied order, and `sys.path` is restored exactly
  afterward. Before reusing a cached package or mission module, an explicit
  search checks its origin against a fresh lookup on the resolved paths. A
  conflict raises `DiscoveryError` and leaves the cache intact. It binds a
  missing `film` value to the slug before checking the structural protocol, and
  rejects a conflicting declaration. It reports discovery failures as
  `DiscoveryError`, including import-time exceptions, so one broken film cannot
  abort bulk discovery.
- `discover(slugs=..., search_paths=...)` validates paths before loading any
  provider. It iterates the supplied slugs or scans for directories
  containing `mission.py` and tries the sorted candidates. It skips
  candidates that raise `DiscoveryError`.
- Both functions reject an explicit missing path or non-directory with
  `DiscoveryError`. With the default `sys.path`, non-directory entries are
  filtered out. During automatic discovery, a directory that passed path
  validation is skipped if listing it raises `OSError`.

`load_provider()` snapshots `sys.path` before importing and restores the
original list exactly in a `finally` block, so any film-side `sys.path`
changes are reverted. [Discovery source](../src/bond_api/discovery.py)

### `src/bond_api/registry.py` — holding what was found

- `GadgetRegistry` — film slug → gadget name → opaque payload. Registration
  merges (re-registering a name replaces only that payload); `lookup`, `drop`,
  `drop_film`, `films`, `gadgets_for`, `contains`, `__contains__`, `__len__`.
  A film's entry disappears with its last gadget. The registry never
  interprets a payload.
- `MissionRegistry` — film slug → `MissionProvider`. `register` (keyed on the
  provider's own `film`), `register_all` (takes the mapping `discover()`
  returns), `lookup`, `drop`, `slugs`, `providers`, plus iteration,
  containment, and length.

Both preserve insertion order. Lookup and removal raise `KeyError` for
missing registered items. `GadgetRegistry.register()` validates the
film string and mapping and stores payloads as supplied.
`MissionRegistry.register()` checks the provider's nonblank `film`
string. Discovery performs the separate structural check.
[Registry source](../src/bond_api/registry.py)

### `src/bond_api/capabilities.py` — semantics on top of the freeze

These helpers operate on caller-provided values. See the
[capabilities source](../src/bond_api/capabilities.py) for their inputs
and return values.

| Helper | Behavior |
|---|---|
| `brief_issues(brief)` | Advisory issues beyond the constructor's hard invariants: duplicate asset names, duplicate constraint kinds, duplicate objectives, whitespace-slack asset names. |
| `validate_brief(brief)` | Wraps the above in a `BriefReport` (`.brief`, `.issues`, `.ok`). |
| `plan_schema_issues(plan, expected_steps=None)` | Duplicate step names, non-string/blank param keys, non-JSON-serializable params, and — when `expected_steps` is given — an exact name-and-order match. |
| `require_plan_schema(plan, expected_steps=None)` | The same checks, raising `ValueError` on any issue. |
| `fingerprint(*parts)` | Accepts values supported by `to_json` and propagates `SerializationError` for values the serializer rejects. |
| `hash_provenance(provenance)` | Fingerprint of all four provenance fields. |
| `derive_provenance(*, package_version, seed, inputs=(), wall_time_s=0.0)` | Builds a `Provenance` record and computes `input_hash` from the supplied inputs. Recomputing that fingerprint requires the same inputs in the same order. |
| `normalize_lessons(lessons)` | Strip, drop empties, dedupe; first occurrence wins, order preserved. |
| `normalize_debrief(debrief)` | Checks that the outcome is a `MissionOutcome` and raises `ValueError` if the check fails. The new `Debrief` reuses that outcome and contains normalized lessons. |

`CAPABILITY_NAMES` is the deterministic inventory the manuscript token map
consumes: the count in the prose is derived from this tuple, never typed.

### `src/bond_api/manuscript_variables.py` — the config adapter

This module reads YAML configuration and writes the hydrated sections.

- The [package API index](api/README.md) documents the exported
  `MANUSCRIPT_IDENTITY`, the package-level alias for `protocol.IDENTITY`.
- `load_manuscript_config(config_path=None)` — reads the default
  `docs/manuscript/config.yaml` or an explicit path. It returns the top-level
  YAML mapping, raises `FileNotFoundError` if the file is missing, and raises
  `ValueError` if the YAML root is not a mapping. The token builder validates
  individual fields separately.
- [`require_manuscript_date(paper)`](../src/bond_api/manuscript_variables.py)
  returns `paper.date` after trimming whitespace. It raises `ValueError` for
  a missing, blank, or non-string value, a string that does not match the
  `YYYY-MM-DD` format, or a shape-valid date that is not a real calendar date.
- `read_coverage_floor(pyproject_path=None)` — parses the TOML document and
  reads `fail_under` out of `[tool.coverage.report]` only. The manuscript
  therefore quotes the gate that actually runs; a missing table or key raises
  rather than defaulting.
- `require_surface(surface)` — fails when the protocol exposes no dataclasses.
  Extracted so the gate has a positive control (it is called with a genuinely
  empty surface in the tests) instead of being green only because the real
  package always populates one.
- `generate_variables(...)` — the token map, assembled from the live package,
  `config.yaml`, `pyproject.toml`, and the interpreter.
- `resolve_manuscript_tree(variables, ...)` — copies each `NN_*.md` section to
  `output/manuscript/` with tokens substituted. Sections are validated in
  memory first, and the completed set replaces the output directory only after
  every section succeeds. Strict mode fails on leftover tokens **and** on an
  empty section set, because scanning nothing would make the token gate
  vacuous.

## Bundled provider fixture

[SABLE](../films/sable/mission.py) is the local provider fixture. It declares
the matching slug and implements the structural protocol without inheriting
from it. The [discovery test](../tests/test_discovery.py) exercises loading
the fixture and running its lifecycle. The separate
[golden tests](../tests/test_golden_determinism.py) compare serialization
of independently constructed protocol records against fixed expected bytes.
The [runbook](runbook.md) records the checks and their scope.

## Key flows

**Discovery** — `discover()` scans search paths for top-level directories
containing `mission.py`, imports `<slug>.mission`, instantiates
`MissionProvider`, binds it to its slug, verifies the structural contract, and
returns `{slug: provider}`.

**Serialization** — `to_json(obj)` encodes supported values. Tagged records
use `SERIALIZATION_TAG` as the reserved key and the class name as its value.
`from_json(text)` reconstructs the tagged protocol and container types.

**Mission flow** — `run_mission(provider, request)` composes
brief → recon → plan → execute → debrief in that exact order.

**Token hydration** — `generate_variables()` builds the map,
`resolve_manuscript_tree()` writes the resolved sections, and
`scripts/z_generate_manuscript_variables.py` is the thin wrapper that runs
both and fails loudly on unresolved tokens.

## Forbidden patterns

- Keep protocol logic in the package (Rule 3 of
  [documentation guidance](AGENTS.md)). The
  [AST test](../tests/test_scripts_smoke.py) checks the script inventory,
  a top-level `main`, absence of public helpers and top-level classes, and
  a `from bond_api` import or import from one of its submodules. Review
  checks whether logic has remained in the package.
- `infrastructure.*` imports in `src/bond_api/*.py`.
- Mocks in tests.
- Silent edits to `protocol.py` fields, defaults, or validation.
- Restating a code-derived value (a count, a floor, the wire tag) as a literal
  in prose instead of a token.
