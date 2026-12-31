# Methodology

## The mission lifecycle

The provider contract declares a {{BOND_NUM_PROVIDER_METHODS}}-stage flow.
`brief()` takes no argument beyond the provider instance. The table lists
the declared inputs and outputs for each stage.

| Stage | Input | Output |
|---|---|---|
| `brief` | — | `MissionBrief` |
| `recon` | `ReconRequest` | `ReconReport` |
| `plan` | `MissionBrief` | `MissionPlan` |
| `execute` | `MissionPlan` | `MissionOutcome` |
| `debrief` | `MissionOutcome` | `Debrief` |

: Inputs and outputs of the provider lifecycle. {#tbl:mission_lifecycle}

`run_mission(provider, request)` invokes the stages in this order and
returns the final `Debrief`. The caller supplies the `ReconRequest`.
The helper calls `recon(request)` and discards its return value, then
passes the original brief to `plan(brief)`. A caller that needs the
report can call the stages directly and retain that result.
Deterministic behavior is a provider requirement. The structural check
does not verify that behavior or prevent a provider from retaining state.

## Frozen dataclasses

The protocol records are frozen dataclasses with field-based equality.
Fields cannot be reassigned through the normal dataclass interface.
Contained values can still be mutable. A dictionary payload, for example,
makes its enclosing record unhashable.

Constructors check their declared invariants and raise `ValueError` on
violations. `MissionBrief` requires nonblank `film` and `codename` strings,
a nonempty tuple of nonblank objective strings, and tuples of the declared
asset and constraint types. `Provenance` requires nonblank
`package_version` and `input_hash` strings, a nonnegative non-boolean
integer `seed`, and a finite nonnegative non-boolean number for
`wall_time_s`. `Asset.payload` is opaque at construction. Its contents
are checked by the serializer if the record is encoded.

## The provider contract

`MissionProvider` is a `typing.Protocol` marked `@runtime_checkable`.
Discovery instantiates the provider class exposed as
`<slug>.mission.MissionProvider`. It fills a missing or empty `film` with
the slug before checking the required members with `isinstance`, and
rejects a declared identity that differs from the slug. The runtime check
does not validate call signatures or return values.

## Discovery

`load_provider(slug, search_paths=...)` imports `<slug>.mission` using
Python's import mechanism and the given search paths. Explicit paths are
resolved to absolute locations before lookup and import. A cached package or
mission module from a different location raises `DiscoveryError` rather than
being reused. `discover(slugs=..., search_paths=...)` accepts an explicit slug
list or autodetects candidates from top-level directories containing
`mission.py`. The manuscript configuration declares a suite count of
{{BOND_NUM_FILMS}}; discovery returns the providers found in the current
environment.

### Failure semantics

Explicit search paths must be existing directories. When callers omit
`search_paths`, discovery filters `sys.path` to nonempty entries that are
directories. Per-slug failures are handled separately.

| Situation | `load_provider` (single film) | `discover` (bulk) |
|---|---|---|
| An explicit search path is not an existing directory | `DiscoveryError` | `DiscoveryError` before loading |
| Slug fails module-name validation | `DiscoveryError` | slug skipped |
| Cached package or mission module comes from a different location | `DiscoveryError` | slug skipped |
| Import raises an exception (including `ImportError`), provider export is missing or is not a class, or constructor raises | `DiscoveryError` | slug skipped |
| Missing provider identity cannot be set | `DiscoveryError` when setting it raises `AttributeError` | slug skipped |
| Provider fails the structural protocol check | `DiscoveryError` | slug skipped |
| Provider declares a film different from its slug | `DiscoveryError` (identity mismatch) | slug skipped |
| Listing an existing directory raises `OSError` | no listing step | autodetection skips that entry |

Bulk discovery catches `DiscoveryError` from each individual load. Explicit
search paths are placed ahead of the rest of `sys.path` in the order supplied,
and the loader restores the original `sys.path` in a `finally` block after
success or failure. Because explicit roots are resolved per call, changing the
working directory or a symlink target changes the requested root and conflicts
with cached imports from the previous one. The cases are exercised in
`tests/test_discovery.py`.

## Serialization

`to_json` and `from_json` handle exact protocol record types and supported
composites. Records, tuples, and lists use type tags under the reserved
key `{{BOND_SERIALIZATION_TAG}}`, preserving that type information when
decoded. Ordinary payload dictionaries use string keys and cannot use
the reserved key. The encoder raises `SerializationError` for unsupported
values, including non-finite floats and other dataclass types. Output is
key-sorted with fixed indentation. The decoder rejects numbers that overflow
the finite float range, checks the tag and runs record field validation.

## Registries

`GadgetRegistry` maps film slugs to named opaque values, including
process-local callables. A second registration merges the named values,
replacing those with matching names. `MissionRegistry` registers provider
objects by their nonblank `film` value and can consume the mapping
returned by `discover()` through `register_all`. It does not perform
discovery itself. Looking up a missing key in either registry raises
`KeyError`.

## Capability helpers

The frozen contract is deliberately minimal; capability helpers layer
reusable semantics on top of it without changing a single field or flow
(`src/bond_api/capabilities.py`):

- **Soft brief validation** — `brief_issues` returns a tuple of advisory
  issues. `validate_brief` packages the brief and issues in a `BriefReport`.
  The report is a capability-layer type outside the protocol serializer.
- **Plan-step schema checks** — `plan_schema_issues` reports duplicate names,
  non-string or blank parameter keys, unsupported parameter values, and a
  mismatch with an optional exact step-name sequence. It returns issues as
  a tuple. `require_plan_schema` raises `ValueError` for reported issues
  and returns `None` on success.
- **Provenance fingerprints** — `fingerprint` accepts values supported by
  the protocol serializer and returns a digest string. Unsupported inputs
  raise `SerializationError`. `hash_provenance` fingerprints the four fields of a provenance record.
  `derive_provenance` builds a `Provenance` record from the supplied
  version, seed and timing, with an input digest derived from the ordered
  inputs. Checking that digest requires retaining or reconstructing those
  inputs in the same order.
- **Debrief normalization** — `normalize_lessons` returns a tuple with
  whitespace stripped, empty values removed, and first occurrences
  retained. `normalize_debrief` raises `ValueError` if the outcome is not a
  `MissionOutcome`. Otherwise it returns a new `Debrief` using the same
  outcome and normalized lessons. Protocol records returned by helpers
  can be encoded when their contents are supported.

The [recorded conformance run](https://github.com/docxology/bond-api/blob/1afb6c103526b58d074df4d2dc10fec6dca4d3ea/docs/runbook.md#recorded-conformance-run)
includes the bundled reference provider and the package fixtures covering
these interfaces. That run supplies evidence for the tested package and
fixture on its recorded source and environment.
