# Abstract

{{BOND_IDENTITY}} (codename *{{BOND_CODENAME}}*) is the frozen mission
protocol contract for the BOND film suite — Layer 1 of the suite. It
defines {{BOND_NUM_DATACLASSES}} frozen dataclasses
({{BOND_PROTOCOL_DATACLASSES}}) and a {{BOND_NUM_PROVIDER_METHODS}}-method
provider contract ({{BOND_PROVIDER_METHODS}}) that film packages must
implement.

The package ships the machinery every coordinator needs: deterministic JSON
round-trip serialization for supported protocol records, a gadget registry and a
mission/package registry for discovered providers, slug-based film discovery
on `sys.path`, and {{BOND_NUM_CAPABILITIES}} capability helpers
({{BOND_CAPABILITIES}}) layered on the frozen surface — soft brief
validation, plan-step schema checks, provenance hashing, and debrief
normalization. The bundled reference film ({{BOND_REFERENCE_FILM}}) exercises
the full lifecycle. The manuscript configuration declares a suite count of
{{BOND_NUM_FILMS}} film packages. The serializer supports protocol records and
JSON-compatible composites, using reserved key `{{BOND_SERIALIZATION_TAG}}`
for type tags. Process-local gadget payloads such as callables fall outside
that wire format. The package
test configuration measures branch coverage and enforces a
{{BOND_COVERAGE_FLOOR}}% coverage floor on `src/`. This is version
{{BOND_VERSION}} of the contract.
