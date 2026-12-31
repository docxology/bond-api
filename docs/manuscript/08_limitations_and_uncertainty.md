# Limitations and Uncertainty

Every engineering claim in this manuscript is scoped honestly. This section
collects the limits that a hostile reviewer of a protocol library would care
about — where the package is deliberately permissive, where a value is a
declared contract rather than a measurement, and where a reader should not
over-read the evidence.

## Deliberately permissive boundaries (documented, not bugs)

These are accepted design decisions, recorded so nobody re-litigates them:

- **`discover()` silently skips an invalid slug.** Slug validation happens
  inside `load_provider`, whose `DiscoveryError` `discover` catches, so
  `discover(slugs=["9bad-slug"])` returns the healthy remainder rather than
  raising — the "one broken film never hides the rest" design. The strict
  entry point is `load_provider`, which raises. A caller who passes a
  typo'd slug to `discover` gets silence, not an error; both sides are pinned
  by `tests/test_discovery.py`.
- **`sys.modules` caches slug imports.** When an explicit search resolves to a
  different package or mission module location, `load_provider` raises
  `DiscoveryError` and leaves the cache intact. Use distinct slugs to load both
  packages in one interpreter. Explicit roots are resolved to absolute
  locations per call, so a relative path follows the current working directory
  and retargeting a symlink changes the requested root.
- **Discovery mutates `sys.path` for the duration of an import.** It snapshots
  the original list and restores it exactly in a `finally` block, reverting any
  film-side changes. Because the path is shared across threads, use discovery
  during startup.
- **Protocol objects that contain unhashable values are unhashable.** For
  example, an asset with a dictionary payload cannot serve as a dictionary key.
- **`run_mission` executes `recon` but does not thread its report into
  `plan`.** The frozen signature is `plan(brief)`; callers needing the report
  drive the five stages directly.
- **The manuscript PDF is rendered outside this package.** The
  [runbook](https://github.com/docxology/bond-api/blob/7bb8874445cc50ad72b6de89769e4458552019f5/docs/runbook.md#render-and-validate-the-manuscript)
  gives the pinned Template checkout and tool requirements. Hydrate the
  manuscript first, then run Template Stage 03 to render the ordered sources
  and Stage 04 to validate the outputs. The combined PDF is under
  `output/pdf/` and validation and source provenance reports are under
  `output/reports/` in the staged project.

The package tests exercise discovery behavior. The pinned Template stages
verify the rendering workflow separately.

## Wire-format strictness

[The Round 2 change](https://github.com/docxology/bond-api/commit/2028d7b70e07dc9cecbd13803954ccb13147a423)
tightened validation of the existing record and wire formats.

- **Validity is checked at different layers.** The `Provenance` constructor
  requires nonblank `package_version` and `input_hash` strings, a
  nonnegative non-boolean integer `seed`, and a finite nonnegative
  `wall_time_s` supplied as a non-boolean integer or float. The encoder
  separately rejects non-finite floats in any encoded value, including
  nested payloads. `from_json` rejects bare `NaN` and infinity literals as well
  as numeric exponents that produce infinity.
- **The wire key and its tag values have different roles.** Ordinary payload
  dictionaries use string keys and cannot use `{{BOND_SERIALIZATION_TAG}}`.
  In a tagged wire object the reserved key must hold a recognized string tag
  for a tuple, list, or protocol record. Malformed data under a recognized
  tag can also fail decoding. The regression suite checks round trips for
  representative supported documents.

## Where the evidence is bounded

- **Coverage is a floor, not a proof.** The enforced gate is
  {{BOND_COVERAGE_FLOOR}}% coverage on `src/`
  (`--cov-fail-under={{BOND_COVERAGE_FLOOR}}`), with branch measurement enabled.
  The suite reports the measured value for each run.
- **Determinism is bounded by the interpreter.** `to_json` output and the
  provenance fingerprints are byte-deterministic and pinned to checked-in
  literal goldens, re-derived in a freshly spawned interpreter under
  `PYTHONHASHSEED=random` (the "across processes" claim). Platform
  independence is established only over the platforms the suite actually runs
  on; no test in this package can assert a platform it has never executed on.
- **Manuscript hydration is checked for byte-identical regeneration.** With
  fixed inputs and interpreter, the regeneration test compares the variable
  JSON and generated Markdown from two runs. `generate_variables()`
  reads no wall clock. `{{PYTHON_VERSION}}` comes from the running interpreter,
  so changing Python can change the hydrated bytes.

## Uncertainty in provenance

`Provenance.wall_time_s` is a recorded duration for auditability, not a
causal claim: nothing in this package asserts a wall-clock bound, and the
reference film stamps `0.0` by design so outcomes are reproducible regardless
of when they run. Where timing is measured by a film package, the same
constructor constraints apply. Interpret measured values with the granularity
and uncertainty of the measurement.

## Versioning uncertainty

For package version {{BOND_VERSION}},
`tests/test_exports.py::test_version_copies_agree_across_the_package` compares
`pyproject.toml` with `bond_api.__version__`, the manuscript configuration's
`paper.version`, and the reference film's provenance version. The release and
citation metadata in `CITATION.cff`, `codemeta.json`, and `.zenodo.json` also
declare a version and are outside that test's scope. The deferred move to a
single loaded value is recorded in the
[project backlog](https://github.com/docxology/bond-api/blob/7bb8874445cc50ad72b6de89769e4458552019f5/docs/TODO.md#left-for-a-future-round).
