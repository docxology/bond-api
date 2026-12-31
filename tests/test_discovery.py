"""Discovery tests: slug loading, binding, autodiscovery, and failure modes.

Providers are real film packages written to temporary directories — no mocks.
Unique slugs per test keep ``sys.modules`` isolation deterministic.
"""

from __future__ import annotations

import importlib
import os
import sys
import types
from pathlib import Path

import pytest

from bond_api.discovery import DiscoveryError, discover, load_provider
from bond_api.protocol import MissionProvider, ReconRequest, run_mission

FILMS_DIR = Path(__file__).resolve().parents[1] / "films"

_IMPORTS = (
    "from bond_api.protocol import (Asset, Constraint, Debrief, Finding, MissionBrief, "
    "MissionOutcome, MissionPlan, Provenance, ReconReport, ReconRequest, Step)\n"
)

_UNBOUND_PROVIDER = (
    _IMPORTS
    + '''
class MissionProvider:
    """Deliberately declares no film attribute; discovery must bind it."""

    def brief(self) -> MissionBrief:
        return MissionBrief(film="", codename="UNBOUND", objectives=("o",))

    def recon(self, request: ReconRequest) -> ReconReport:
        return ReconReport(findings=(Finding(label="g", detail=request.goal),))

    def plan(self, brief: MissionBrief) -> MissionPlan:
        return MissionPlan(steps=(Step(name="s", action="a"),))

    def execute(self, plan: MissionPlan) -> MissionOutcome:
        return MissionOutcome(
            success=True,
            results={},
            provenance=Provenance(package_version="0.1.0", seed=1, input_hash="h", wall_time_s=0.0),
        )

    def debrief(self, outcome: MissionOutcome) -> Debrief:
        return Debrief(outcome=outcome, lessons=("ok",))
'''
)

_MISMATCHED_PROVIDER = (
    _IMPORTS
    + """
class MissionProvider:
    film = "other"

    def brief(self) -> MissionBrief:
        return MissionBrief(film=self.film, codename="MISMATCH", objectives=("o",))

    def recon(self, request: ReconRequest) -> ReconReport:
        return ReconReport(findings=(Finding(label="g", detail=request.goal),))

    def plan(self, brief: MissionBrief) -> MissionPlan:
        return MissionPlan(steps=(Step(name="s", action="a"),))

    def execute(self, plan: MissionPlan) -> MissionOutcome:
        return MissionOutcome(
            success=True,
            results={},
            provenance=Provenance(package_version="0.1.0", seed=1, input_hash="h", wall_time_s=0.0),
        )

    def debrief(self, outcome: MissionOutcome) -> Debrief:
        return Debrief(outcome=outcome, lessons=("ok",))
"""
)

_INCOMPLETE_PROVIDER = (
    _IMPORTS
    + """
class MissionProvider:
    film = "incomplete"

    def brief(self) -> MissionBrief:
        return MissionBrief(film=self.film, codename="INCOMPLETE", objectives=("o",))

    # execute() is deliberately missing: protocol violation.
"""
)

_RISING_PROVIDER = (
    _IMPORTS
    + """
class MissionProvider:
    film = "rising"

    def __init__(self) -> None:
        raise RuntimeError("boom")

    def brief(self) -> MissionBrief:
        return MissionBrief(film=self.film, codename="RISING", objectives=("o",))

    def recon(self, request: ReconRequest) -> ReconReport:
        return ReconReport()

    def plan(self, brief: MissionBrief) -> MissionPlan:
        return MissionPlan()

    def execute(self, plan: MissionPlan) -> MissionOutcome:
        return MissionOutcome(
            success=True,
            results={},
            provenance=Provenance(package_version="0.1.0", seed=1, input_hash="h", wall_time_s=0.0),
        )

    def debrief(self, outcome: MissionOutcome) -> Debrief:
        return Debrief(outcome=outcome)
"""
)

_SLOTTED_PROVIDER = (
    _IMPORTS
    + '''
class MissionProvider:
    """Slotted: instances cannot be bound to a slug by discovery."""

    __slots__ = ()

    def brief(self) -> MissionBrief:
        return MissionBrief(film="", codename="SLOTTED", objectives=("o",))

    def recon(self, request: ReconRequest) -> ReconReport:
        return ReconReport()

    def plan(self, brief: MissionBrief) -> MissionPlan:
        return MissionPlan()

    def execute(self, plan: MissionPlan) -> MissionOutcome:
        return MissionOutcome(
            success=True,
            results={},
            provenance=Provenance(package_version="0.1.0", seed=1, input_hash="h", wall_time_s=0.0),
        )

    def debrief(self, outcome: MissionOutcome) -> Debrief:
        return Debrief(outcome=outcome)
'''
)


def _write_film(tmp_path: Path, slug: str, source: str) -> Path:
    films_dir = tmp_path / f"films_{slug}"
    (films_dir / slug).mkdir(parents=True)
    (films_dir / slug / "mission.py").write_text(source, encoding="utf-8")
    return films_dir


def _write_slug_dir(root: Path, slug: str, source: str) -> Path:
    (root / slug).mkdir(parents=True)
    (root / slug / "mission.py").write_text(source, encoding="utf-8")
    return root


def _tagged_provider(slug: str, origin: str) -> str:
    """A real provider tagged with its directory so precedence is observable."""
    return (
        _IMPORTS
        + f"""
class MissionProvider:
    film = {slug!r}
    origin = {origin!r}

    def brief(self) -> MissionBrief:
        return MissionBrief(film=self.film, codename="TAGGED", objectives=("o",))

    def recon(self, request: ReconRequest) -> ReconReport:
        return ReconReport()

    def plan(self, brief: MissionBrief) -> MissionPlan:
        return MissionPlan()

    def execute(self, plan: MissionPlan) -> MissionOutcome:
        return MissionOutcome(
            success=True,
            results={{}},
            provenance=Provenance(package_version="0.1.0", seed=1, input_hash="h", wall_time_s=0.0),
        )

    def debrief(self, outcome: MissionOutcome) -> Debrief:
        return Debrief(outcome=outcome)
"""
    )


def test_load_reference_provider() -> None:
    provider = load_provider("sable", search_paths=[FILMS_DIR])
    assert isinstance(provider, MissionProvider)
    assert provider.film == "sable"
    debrief = run_mission(provider, ReconRequest(goal="smoke"))
    assert debrief.outcome.success is True
    assert debrief.outcome.results["steps_completed"] == 3


def test_load_provider_default_sys_path() -> None:
    """With no explicit search paths, the provider comes from ``sys.path``."""
    provider = load_provider("sable")
    assert provider.film == "sable"


def test_load_provider_binds_missing_film(tmp_path: Path) -> None:
    films_dir = _write_film(tmp_path, "zeta", _UNBOUND_PROVIDER)
    provider = load_provider("zeta", search_paths=[films_dir])
    assert provider.film == "zeta"


def test_load_provider_rejects_identity_mismatch(tmp_path: Path) -> None:
    films_dir = _write_film(tmp_path, "eta", _MISMATCHED_PROVIDER)
    with pytest.raises(DiscoveryError, match="declares film 'other'"):
        load_provider("eta", search_paths=[films_dir])


def test_load_provider_missing_module() -> None:
    with pytest.raises(DiscoveryError, match="not discoverable"):
        load_provider("does_not_exist_42", search_paths=[FILMS_DIR])


def test_load_provider_module_without_mission_class(tmp_path: Path) -> None:
    films_dir = _write_film(tmp_path, "iota", "VALUE = 1\n")
    with pytest.raises(DiscoveryError, match="must expose a MissionProvider class"):
        load_provider("iota", search_paths=[films_dir])


def test_load_provider_non_class_mission_provider(tmp_path: Path) -> None:
    films_dir = _write_film(tmp_path, "kappa", 'MissionProvider = "not a class"\n')
    with pytest.raises(DiscoveryError, match="must expose a MissionProvider class"):
        load_provider("kappa", search_paths=[films_dir])


def test_load_provider_protocol_violation(tmp_path: Path) -> None:
    films_dir = _write_film(tmp_path, "lambda", _INCOMPLETE_PROVIDER)
    with pytest.raises(DiscoveryError, match="does not satisfy"):
        load_provider("lambda", search_paths=[films_dir])


def test_load_provider_instantiation_failure(tmp_path: Path) -> None:
    films_dir = _write_film(tmp_path, "mu", _RISING_PROVIDER)
    with pytest.raises(DiscoveryError, match="failed to instantiate"):
        load_provider("mu", search_paths=[films_dir])


def test_load_provider_cannot_bind_slotted_provider(tmp_path: Path) -> None:
    films_dir = _write_film(tmp_path, "xi", _SLOTTED_PROVIDER)
    with pytest.raises(DiscoveryError, match="cannot be bound"):
        load_provider("xi", search_paths=[films_dir])


def test_load_provider_invalid_slugs() -> None:
    for bad in ("", "bad/slug", "with space", "1starts_with_digit", "a.b"):
        with pytest.raises(DiscoveryError, match="invalid film slug"):
            load_provider(bad, search_paths=[FILMS_DIR])


def test_load_provider_nonexistent_search_path(tmp_path: Path) -> None:
    with pytest.raises(DiscoveryError, match="search path"):
        load_provider("sable", search_paths=[tmp_path / "nope"])


def test_discover_autodiscovery_finds_reference_film() -> None:
    providers = discover(search_paths=[FILMS_DIR])
    assert set(providers) == {"sable"}
    assert isinstance(providers["sable"], MissionProvider)


def test_discover_default_sys_path_finds_reference_film() -> None:
    providers = discover()
    assert "sable" in providers


def test_discover_explicit_slugs_skip_failures() -> None:
    providers = discover(slugs=["sable", "missing_zzz_42"], search_paths=[FILMS_DIR])
    assert set(providers) == {"sable"}


def test_discover_binds_and_collects_tmp_films(tmp_path: Path) -> None:
    films_dir = _write_film(tmp_path, "nu", _UNBOUND_PROVIDER)
    providers = discover(slugs=["nu"], search_paths=[films_dir])
    assert set(providers) == {"nu"}
    assert providers["nu"].film == "nu"


def test_discover_skips_invalid_slugs_instead_of_raising() -> None:
    """An invalid slug is skipped by ``discover``, not raised.

    The methodology table used to claim ``discover`` raised ``DiscoveryError``
    here because "slug validation precedes loading". It does not: validation
    lives inside ``load_provider``, whose error ``discover`` catches. This test
    pins the real behavior on both sides of the contrast so the documented
    split cannot drift again.
    """
    assert discover(slugs=["9bad-slug"], search_paths=[FILMS_DIR]) == {}
    assert discover(slugs=["bad/slug", "with space", "a.b", ""], search_paths=[FILMS_DIR]) == {}
    # A healthy film alongside a malformed slug still loads.
    assert set(discover(slugs=["9bad-slug", "sable"], search_paths=[FILMS_DIR])) == {"sable"}
    # ...while the strict entry point is loud about the very same slug.
    with pytest.raises(DiscoveryError, match="invalid film slug"):
        load_provider("9bad-slug", search_paths=[FILMS_DIR])


def test_discover_nonexistent_search_path() -> None:
    with pytest.raises(DiscoveryError, match="search path"):
        discover(search_paths=["/definitely/not/a/real/dir_xyz"])


def test_discover_skips_unreadable_search_path_entry(tmp_path: Path) -> None:
    """An unlistable directory is skipped, never fatal — with a real chmod, no mocks.

    Running as root defeats the permission bits; the assertion holds either
    way (an empty or unreadable directory yields no providers), so the test is
    honest under both conditions rather than silently skipped.
    """
    blocked = tmp_path / "blocked"
    blocked.mkdir()
    films_dir = _write_film(tmp_path / "readable", "omicron", _UNBOUND_PROVIDER)
    blocked.chmod(0o000)
    try:
        providers = discover(search_paths=[blocked, films_dir])
    finally:
        blocked.chmod(0o700)
    assert set(providers) == {"omicron"}


def test_load_provider_restores_sys_path(tmp_path: Path) -> None:
    """Discovery must leave ``sys.path`` exactly as it found it."""
    films_dir = _write_film(tmp_path, "upsilon", _UNBOUND_PROVIDER)
    before = list(sys.path)
    load_provider("upsilon", search_paths=[films_dir])
    assert sys.path == before


def test_load_provider_respects_explicit_search_path_order(tmp_path: Path) -> None:
    """The first supplied directory wins; inserting each at index 0 reversed it."""
    slug = "precedence_alpha"
    first = _write_slug_dir(tmp_path / "first", slug, _tagged_provider(slug, "FIRST"))
    second = _write_slug_dir(tmp_path / "second", slug, _tagged_provider(slug, "SECOND"))

    provider = load_provider(slug, search_paths=[first, second])

    assert provider.film == slug
    assert getattr(provider, "origin") == "FIRST"


@pytest.mark.parametrize("kind", ["regular", "namespace"])
def test_explicit_search_rejects_a_cached_provider_from_another_root(tmp_path: Path, kind: str) -> None:
    slug = f"cached_{kind}_film"
    first = _write_slug_dir(tmp_path / "first", slug, _tagged_provider(slug, "FIRST"))
    second = _write_slug_dir(tmp_path / "second", slug, _tagged_provider(slug, "SECOND"))
    if kind == "regular":
        for root in (first, second):
            (root / slug / "__init__.py").touch()

    before = list(sys.path)
    try:
        original = load_provider(slug, search_paths=[first])
        assert getattr(original, "origin") == "FIRST"
        for paths in ([second], [second, first], [tmp_path]):
            with pytest.raises(DiscoveryError, match="cached"):
                load_provider(slug, search_paths=paths)
            assert sys.path == before
        assert discover(search_paths=[second]) == {}
        alias = first / ".." / first.name
        assert isinstance(load_provider(slug, search_paths=[alias, second]), type(original))
        assert isinstance(load_provider(slug), type(original))
    finally:
        sys.modules.pop(f"{slug}.mission", None)
        sys.modules.pop(slug, None)


def test_cached_package_alone_cannot_redirect_a_fresh_mission_import(tmp_path: Path) -> None:
    slug = "cached_parent_film"
    first = _write_slug_dir(tmp_path / "first", slug, _tagged_provider(slug, "FIRST"))
    second = _write_slug_dir(tmp_path / "second", slug, _tagged_provider(slug, "SECOND"))
    for root in (first, second):
        (root / slug / "__init__.py").touch()
    before = list(sys.path)
    try:
        sys.path.insert(0, str(first))
        importlib.import_module(slug)
        sys.path[:] = before
        assert slug in sys.modules and f"{slug}.mission" not in sys.modules
        with pytest.raises(DiscoveryError, match="cached"):
            load_provider(slug, search_paths=[second])
        assert f"{slug}.mission" not in sys.modules
        assert getattr(load_provider(slug, search_paths=[first]), "origin") == "FIRST"
    finally:
        sys.path[:] = before
        sys.modules.pop(f"{slug}.mission", None)
        sys.modules.pop(slug, None)


@pytest.mark.parametrize("kind", ["regular", "namespace"])
def test_explicit_relative_search_paths_follow_the_working_directory(tmp_path: Path, kind: str) -> None:
    slug = f"relative_{kind}_film"
    first_cwd = tmp_path / "first_cwd"
    second_cwd = tmp_path / "second_cwd"
    for base, origin in ((first_cwd, "FIRST"), (second_cwd, "SECOND")):
        root = _write_slug_dir(base / "films", slug, _tagged_provider(slug, origin))
        if kind == "regular":
            (root / slug / "__init__.py").touch()

    before_sys_path = list(sys.path)
    before_cwd = Path.cwd()
    try:
        os.chdir(first_cwd)
        original = load_provider(slug, search_paths=["films"])
        assert getattr(original, "origin") == "FIRST"
        assert sys.path == before_sys_path

        os.chdir(second_cwd)
        with pytest.raises(DiscoveryError, match="cached"):
            load_provider(slug, search_paths=["films"])
        assert sys.path == before_sys_path
        assert discover(search_paths=["films"]) == {}
        assert sys.path == before_sys_path

        sys.modules.pop(f"{slug}.mission", None)
        sys.modules.pop(slug, None)
        fresh = load_provider(slug, search_paths=["films"])
        assert getattr(fresh, "origin") == "SECOND"
        assert sys.path == before_sys_path
    finally:
        os.chdir(before_cwd)
        sys.path[:] = before_sys_path
        sys.modules.pop(f"{slug}.mission", None)
        sys.modules.pop(slug, None)


@pytest.mark.parametrize("kind", ["regular", "namespace"])
def test_explicit_search_rejects_a_retargeted_symlink_root(tmp_path: Path, kind: str) -> None:
    slug = f"symlink_{kind}_film"
    first = _write_slug_dir(tmp_path / "real_first", slug, _tagged_provider(slug, "FIRST"))
    second = _write_slug_dir(tmp_path / "real_second", slug, _tagged_provider(slug, "SECOND"))
    if kind == "regular":
        for root in (first, second):
            (root / slug / "__init__.py").touch()
    alias = tmp_path / "alias"
    alias.symlink_to(first, target_is_directory=True)

    before_sys_path = list(sys.path)
    try:
        original = load_provider(slug, search_paths=[alias])
        assert getattr(original, "origin") == "FIRST"
        alias.unlink()
        alias.symlink_to(second, target_is_directory=True)
        with pytest.raises(DiscoveryError, match="cached"):
            load_provider(slug, search_paths=[alias])
        assert sys.path == before_sys_path

        sys.modules.pop(f"{slug}.mission", None)
        sys.modules.pop(slug, None)
        fresh = load_provider(slug, search_paths=[alias])
        assert getattr(fresh, "origin") == "SECOND"
        assert sys.path == before_sys_path
    finally:
        sys.path[:] = before_sys_path
        sys.modules.pop(f"{slug}.mission", None)
        sys.modules.pop(slug, None)


def test_explicit_search_rejects_a_cached_module_without_a_spec(tmp_path: Path) -> None:
    slug = "missing_spec_film"
    root = _write_slug_dir(tmp_path / "films", slug, _tagged_provider(slug, "ROOT"))
    (root / slug / "__init__.py").touch()
    before_sys_path = list(sys.path)
    sys.modules[slug] = types.ModuleType(slug)
    try:
        with pytest.raises(DiscoveryError, match="cached"):
            load_provider(slug, search_paths=[root])
        assert sys.path == before_sys_path
    finally:
        sys.modules.pop(slug, None)
        sys.modules.pop(f"{slug}.mission", None)
        sys.path[:] = before_sys_path


def test_load_provider_wraps_import_time_exception_and_restores_sys_path(tmp_path: Path) -> None:
    slug = "import_boom_beta"
    films_dir = _write_film(tmp_path, slug, "raise RuntimeError('boom at import')\n")
    before = list(sys.path)

    with pytest.raises(DiscoveryError, match="failed during import"):
        load_provider(slug, search_paths=[films_dir])

    assert sys.path == before


def test_discover_skips_import_time_failure_and_keeps_valid_siblings(tmp_path: Path) -> None:
    """A film that raises at import must not hide the rest of the scan."""
    films_dir = tmp_path / "films"
    _write_slug_dir(films_dir, "aaa_broken_import", "raise RuntimeError('boom at import')\n")
    _write_slug_dir(films_dir, "zzz_valid_import", _UNBOUND_PROVIDER)

    providers = discover(search_paths=[films_dir])

    assert set(providers) == {"zzz_valid_import"}
    assert providers["zzz_valid_import"].film == "zzz_valid_import"


#: A real film that rewrites ``sys.path`` while being imported. Discovery
#: snapshots and restores the original list, so the film's mutation is reverted.
_PATH_MUTATING_PROVIDER = (
    "import sys\nsys.path = [entry for entry in sys.path if 'films_phi' not in entry]\n"
) + _UNBOUND_PROVIDER


def test_load_provider_reverts_film_sys_path_changes(tmp_path: Path) -> None:
    """A film that rewrites ``sys.path`` on import does not leak its mutation."""
    films_dir = _write_film(tmp_path, "phi", _PATH_MUTATING_PROVIDER)
    before = list(sys.path)
    provider = load_provider("phi", search_paths=[films_dir])
    assert provider.film == "phi"
    assert sys.path == before
