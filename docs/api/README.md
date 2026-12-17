# BOND-API interfaces

Install `bond-api` and import `bond_api`. The [package initializer](../../src/bond_api/__init__.py)
lists the public exports. The [SABLE reference provider](../../films/sable/mission.py)
exercises the contract with an invented deterministic fixture.

| Area | Public exports and contract |
| --- | --- |
| Identity | `MANUSCRIPT_IDENTITY`, `CODENAME`, and `__version__` identify the library. `MISSION_FLOW` defines the order of the provider methods. |
| [Protocol records](../../src/bond_api/protocol.py) | `Asset`, `Constraint`, `Finding`, `Step`, `ReconRequest`, `MissionBrief`, `ReconReport`, `MissionPlan`, `Provenance`, `MissionOutcome`, and `Debrief` are frozen dataclasses. They validate declared fields at construction. Nested mutable values keep their normal Python behavior. |
| [Provider protocol](../../src/bond_api/protocol.py) | `MissionProvider` declares a provider identity and its method signatures. `run_mission(provider, request)` returns a `Debrief`. `protocol_surface()` reports the supported type and method inventory. |
| [Package discovery](../../src/bond_api/discovery.py) | `load_provider(slug, *, search_paths=None)` returns one provider or raises `DiscoveryError` for an invalid or undiscoverable package. `discover(slugs=..., search_paths=...)` collects providers and skips slugs whose loads raise `DiscoveryError`. Keep discovery in startup code and select trusted package directories. |
| [Registries](../../src/bond_api/registry.py) | `GadgetRegistry` maps a film and key to an opaque registered payload. `MissionRegistry` maps a slug to a provider. Listings follow insertion order, and missing lookups raise `KeyError`. |
| [Wire format](../../src/bond_api/serialization.py) | `to_dict` and `from_dict` convert protocol records to and from their tagged object form. `to_json` emits deterministic text. `from_json(text, expected=Type)` can check the decoded type. `SERIALIZATION_TAG` is reserved and malformed or unsupported values raise `SerializationError`. |
| [Validation helpers](../../src/bond_api/capabilities.py) | `brief_issues` lists issues, and `validate_brief` wraps them in a `BriefReport`. `plan_schema_issues` lists plan findings and `require_plan_schema` raises for an invalid plan. |
| [Evidence helpers](../../src/bond_api/capabilities.py) | `fingerprint`, `hash_provenance`, and `derive_provenance` produce deterministic input and provenance values. `normalize_lessons` and `normalize_debrief` clean up duplicate or empty lesson text. |

The [architecture guide](../architecture.md) describes how these modules
fit together. The [runbook](../runbook.md) documents the local fixture and
the manuscript hydrator. The [testing guide](../testing_philosophy.md)
describes the checks that guard the frozen contract.
