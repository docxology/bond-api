"""Manuscript variable tests: config loading, token map, and live cross-reference.

The live cross-reference gate (``test_all_manuscript_tokens_are_generated``)
scans every manuscript section for ``{{TOKEN}}`` and fails if any token is
missing from :func:`~bond_api.manuscript_variables.generate_variables` — the
same gate that keeps prose from drifting from the code.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from bond_api import __version__
from bond_api.manuscript_variables import (
    PACKAGE_ROOT,
    generate_variables,
    load_manuscript_config,
    read_coverage_floor,
    require_config_field,
    require_manuscript_date,
    require_surface,
    resolve_manuscript_tree,
)
from bond_api.protocol import protocol_surface
from bond_api.serialization import SERIALIZATION_TAG

# Match any brace expression, not just well-formed uppercase tokens, so a
# typo'd or mixed-case token in a manuscript is reported as missing too.
_TOKEN_RE = re.compile(r"\{\{([^{}]+)\}\}")


def test_generate_variables_defaults() -> None:
    variables = generate_variables()
    assert variables["BOND_IDENTITY"] == "BOND-API"
    assert variables["BOND_CODENAME"] == "THE PROTOCOL"
    assert variables["BOND_VERSION"] == __version__
    assert variables["BOND_NUM_DATACLASSES"] == "11"
    assert "Asset" in variables["BOND_PROTOCOL_DATACLASSES"]
    assert variables["BOND_NUM_PROVIDER_METHODS"] == "5"
    assert "brief" in variables["BOND_PROVIDER_METHODS"]
    assert variables["BOND_NUM_CAPABILITIES"] == "9"
    assert "validate_brief" in variables["BOND_CAPABILITIES"]
    assert "fingerprint" in variables["BOND_CAPABILITIES"]
    assert all(isinstance(value, str) for value in variables.values())


def test_all_manuscript_tokens_are_generated() -> None:
    variables = generate_variables()
    used: set[str] = set()
    for section in sorted(PACKAGE_ROOT.glob("docs/manuscript/[0-9][0-9]_*.md")):
        used.update(_TOKEN_RE.findall(section.read_text(encoding="utf-8")))
    assert used, "manuscript sections use no tokens — the gate would be vacuous"
    missing = used - set(variables)
    assert missing == set(), f"manuscript tokens missing from generate_variables(): {sorted(missing)}"


def test_generate_variables_custom_config(tmp_path: Path) -> None:
    config = tmp_path / "config.yaml"
    config.write_text(
        'paper:\n  title: "Custom Title"\n  subtitle: "Custom Subtitle"\n  version: "9.9.9"\n  date: "1963-10-10"\n'
        'protocol:\n  reference_film: "sable"\n  film_count: 27\n',
        encoding="utf-8",
    )
    variables = generate_variables(config_path=config)
    assert variables["BOND_TITLE"] == "Custom Title"
    assert variables["BOND_SUBTITLE"] == "Custom Subtitle"
    assert variables["BOND_VERSION"] == "9.9.9"
    assert variables["BOND_MANUSCRIPT_DATE"] == "1963-10-10"


def test_example_config_hydrates_with_film_count_and_resolves_strictly(tmp_path: Path) -> None:
    example = PACKAGE_ROOT / "docs" / "manuscript" / "config.yaml.example"
    variables = generate_variables(config_path=example)
    assert variables["BOND_NUM_FILMS"] == "27"
    output_dir, resolved = resolve_manuscript_tree(variables, output_dir=tmp_path / "out")
    assert resolved
    assert all("{{" not in section.read_text(encoding="utf-8") for section in output_dir.glob("*.md"))


@pytest.mark.parametrize(
    ("section", "field"),
    [
        ("paper", "title"),
        ("paper", "version"),
        ("protocol", "reference_film"),
        ("protocol", "film_count"),
    ],
)
def test_generate_variables_rejects_missing_required_fields(tmp_path: Path, section: str, field: str) -> None:
    document = {
        "paper": {"title": "Title", "subtitle": "Subtitle", "version": "0.1.0", "date": "2026-08-04"},
        "protocol": {"reference_film": "sable", "film_count": 27},
    }
    del document[section][field]
    config = tmp_path / "config.yaml"
    config.write_text(yaml.safe_dump(document), encoding="utf-8")
    with pytest.raises(ValueError, match=rf"{section}\.{field}"):
        generate_variables(config_path=config)


@pytest.mark.parametrize("value", [None, "", "   ", True])
def test_require_config_field_rejects_empty_values(value: object) -> None:
    with pytest.raises(ValueError, match="non-empty value"):
        require_config_field({"field": value}, "paper", "field")


def test_require_config_field_accepts_strings_and_ints() -> None:
    assert require_config_field({"title": " Title "}, "paper", "title") == "Title"
    assert require_config_field({"film_count": 27}, "protocol", "film_count") == "27"


def test_manuscript_date_comes_from_the_committed_config() -> None:
    """The date token is a committed value, not a clock read."""
    declared = load_manuscript_config()["paper"]["date"]
    assert generate_variables()["BOND_MANUSCRIPT_DATE"] == declared


def test_require_manuscript_date_accepts_the_live_config() -> None:
    require_manuscript_date(dict(load_manuscript_config()["paper"]))


@pytest.mark.parametrize(
    "paper",
    [{}, {"date": ""}, {"date": "   "}, {"date": None}, {"date": 20260804}],
)
def test_require_manuscript_date_rejects_missing_or_blank(paper: dict[str, object]) -> None:
    """Positive control: a missing date is an error, never a substituted 'today'."""
    with pytest.raises(ValueError, match="non-empty ISO date"):
        require_manuscript_date(paper)


@pytest.mark.parametrize(
    "value",
    ["2026-8-4", "04-08-2026", "2026-08-04T12:00:00+00:00", "yesterday"],
)
def test_require_manuscript_date_rejects_non_calendar_values(value: str) -> None:
    """A timestamp-shaped value is rejected: only a plain calendar date is committed."""
    with pytest.raises(ValueError, match="plain YYYY-MM-DD"):
        require_manuscript_date({"date": value})


@pytest.mark.parametrize("value", ["2026-02-30", "2026-13-01", "0000-00-00", "2023-02-29"])
def test_require_manuscript_date_rejects_impossible_calendar_dates(value: str) -> None:
    with pytest.raises(ValueError, match="plain YYYY-MM-DD"):
        require_manuscript_date({"date": value})


def test_require_manuscript_date_accepts_a_real_leap_day() -> None:
    assert require_manuscript_date({"date": "2024-02-29"}) == "2024-02-29"


def test_generate_variables_fails_on_a_config_without_a_date(tmp_path: Path) -> None:
    """The gate fires through the public entry point, not only on the helper."""
    config = tmp_path / "config.yaml"
    config.write_text('paper:\n  version: "9.9.9"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="non-empty ISO date"):
        generate_variables(config_path=config)


def test_load_manuscript_config_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_manuscript_config(tmp_path / "nope.yaml")


def test_load_manuscript_config_non_mapping(tmp_path: Path) -> None:
    config = tmp_path / "config.yaml"
    config.write_text("just a string\n", encoding="utf-8")
    with pytest.raises(ValueError, match="top-level mapping"):
        load_manuscript_config(config)


def test_generate_variables_paper_must_be_mapping(tmp_path: Path) -> None:
    config = tmp_path / "config.yaml"
    config.write_text("paper: [1, 2]\n", encoding="utf-8")
    with pytest.raises(ValueError, match="'paper' section"):
        generate_variables(config_path=config)


def test_generate_variables_require_outputs_gate() -> None:
    # The strict gate passes when the protocol surface is present (always here);
    # this pins the default so coordinators cannot silently drop it. The gate's
    # positive control — that it actually fires — is the next two tests.
    variables = generate_variables(require_outputs=True)
    assert int(variables["BOND_NUM_DATACLASSES"]) >= 11


def test_require_surface_accepts_the_live_surface() -> None:
    require_surface(dict(protocol_surface()))


@pytest.mark.parametrize("surface", [{}, {"dataclasses": ()}, {"dataclasses": []}])
def test_require_surface_rejects_empty_surface(surface: dict[str, object]) -> None:
    """Positive control: the empty-surface gate fires on a genuinely empty surface."""
    with pytest.raises(ValueError, match="protocol surface is empty"):
        require_surface(surface)


def test_generate_variables_rejects_non_mapping_protocol_section(tmp_path: Path) -> None:
    config = tmp_path / "config.yaml"
    config.write_text('paper:\n  version: "1.0"\nprotocol: [1, 2]\n', encoding="utf-8")
    with pytest.raises(ValueError, match="'protocol' section"):
        generate_variables(config_path=config)


def test_protocol_tokens_come_from_config_and_code() -> None:
    variables = generate_variables()
    assert variables["BOND_REFERENCE_FILM"] == "sable"
    assert variables["BOND_NUM_FILMS"] == "27"
    assert variables["BOND_SERIALIZATION_TAG"] == SERIALIZATION_TAG


def test_config_serialization_tag_matches_code() -> None:
    """The declared wire tag and the live constant must not drift apart."""
    protocol_config = load_manuscript_config()["protocol"]
    assert protocol_config["serialization_tag"] == SERIALIZATION_TAG


def test_coverage_floor_token_matches_the_enforced_gate() -> None:
    floor = read_coverage_floor()
    assert floor == 90
    pyproject = (PACKAGE_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert f"fail_under = {floor}" in pyproject
    assert generate_variables()["BOND_COVERAGE_FLOOR"] == str(floor)


def test_read_coverage_floor_custom_file(tmp_path: Path) -> None:
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text("[tool.coverage.report]\nfail_under = 77\n", encoding="utf-8")
    assert read_coverage_floor(pyproject) == 77
    assert generate_variables(pyproject_path=pyproject)["BOND_COVERAGE_FLOOR"] == "77"


def test_read_coverage_floor_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        read_coverage_floor(tmp_path / "nope.toml")


def test_read_coverage_floor_missing_declaration(tmp_path: Path) -> None:
    """A pyproject with no gate is an error, never a silently substituted default."""
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text("[tool.coverage.report]\nshow_missing = true\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no 'fail_under' coverage gate"):
        read_coverage_floor(pyproject)


def test_read_coverage_floor_ignores_decoy_tables(tmp_path: Path) -> None:
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text(
        "[tool.something]\nfail_under = 12\n\n"
        "[tool.coverage.run]\nfail_under = 13\n\n"
        "[tool.coverage.report]\nfail_under = 90\n",
        encoding="utf-8",
    )
    assert read_coverage_floor(pyproject) == 90


def test_read_coverage_floor_rejects_fail_under_outside_coverage_report(tmp_path: Path) -> None:
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text("[tool.coverage.run]\nfail_under = 90\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no 'fail_under' coverage gate"):
        read_coverage_floor(pyproject)


def test_read_coverage_floor_rejects_non_integer_value(tmp_path: Path) -> None:
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text('[tool.coverage.report]\nfail_under = "90"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="must be an integer"):
        read_coverage_floor(pyproject)


def test_read_coverage_floor_rejects_invalid_toml(tmp_path: Path) -> None:
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text("[tool.coverage.report\nfail_under = 90\n", encoding="utf-8")
    with pytest.raises(ValueError, match="not valid TOML"):
        read_coverage_floor(pyproject)


def test_resolve_manuscript_tree_strict_rejects_empty_section_set(tmp_path: Path) -> None:
    """An empty scan set would make the unresolved-token gate vacuous."""
    manuscript_dir = tmp_path / "ms"
    manuscript_dir.mkdir()
    (manuscript_dir / "SYNTAX.md").write_text("not a numbered section", encoding="utf-8")
    with pytest.raises(ValueError, match="no manuscript sections"):
        resolve_manuscript_tree(
            {"BOND_IDENTITY": "BOND-API"},
            manuscript_dir=manuscript_dir,
            output_dir=tmp_path / "out",
        )
    assert not (tmp_path / "out").exists()


def test_resolve_manuscript_tree_draft_tolerates_empty_section_set(tmp_path: Path) -> None:
    manuscript_dir = tmp_path / "ms"
    manuscript_dir.mkdir()
    _output_dir, resolved = resolve_manuscript_tree(
        {"BOND_IDENTITY": "BOND-API"},
        manuscript_dir=manuscript_dir,
        output_dir=tmp_path / "out",
        strict=False,
    )
    assert resolved == []


def test_resolve_manuscript_tree_substitutes(tmp_path: Path) -> None:
    manuscript_dir = tmp_path / "ms"
    manuscript_dir.mkdir()
    (manuscript_dir / "00_abstract.md").write_text(
        "Identity: {{BOND_IDENTITY}} version {{BOND_VERSION}}.",
        encoding="utf-8",
    )
    output_dir, resolved = resolve_manuscript_tree(
        {"BOND_IDENTITY": "BOND-API", "BOND_VERSION": "0.1.0"},
        manuscript_dir=manuscript_dir,
        output_dir=tmp_path / "out",
    )
    assert resolved == ["00_abstract.md"]
    assert (output_dir / "00_abstract.md").read_text(encoding="utf-8") == "Identity: BOND-API version 0.1.0."


def test_resolve_manuscript_tree_strict_rejects_unresolved(tmp_path: Path) -> None:
    manuscript_dir = tmp_path / "ms"
    manuscript_dir.mkdir()
    (manuscript_dir / "00_abstract.md").write_text(
        "{{BOND_IDENTITY}} and {{UNKNOWN_TOKEN}}",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="unresolved manuscript tokens"):
        resolve_manuscript_tree(
            {"BOND_IDENTITY": "BOND-API"},
            manuscript_dir=manuscript_dir,
            output_dir=tmp_path / "out",
        )


@pytest.mark.parametrize(
    "leftover",
    ["{{bad_token}}", "{{BOND_identity}}", "{{ token-name }}", "{{not a token}}"],
)
def test_resolve_manuscript_tree_strict_rejects_malformed_brace_tokens(tmp_path: Path, leftover: str) -> None:
    """Strict mode fails on any leftover brace expression, not only uppercase tokens."""
    manuscript_dir = tmp_path / "ms"
    manuscript_dir.mkdir()
    (manuscript_dir / "00_abstract.md").write_text(f"Known: {{{{KNOWN}}}} and {leftover}", encoding="utf-8")
    output_dir = tmp_path / "out"
    with pytest.raises(ValueError, match="unresolved manuscript tokens"):
        resolve_manuscript_tree(
            {"KNOWN": "yes"},
            manuscript_dir=manuscript_dir,
            output_dir=output_dir,
        )
    assert not output_dir.exists()


def test_resolve_manuscript_tree_strict_failure_leaves_output_unchanged(tmp_path: Path) -> None:
    manuscript_dir = tmp_path / "ms"
    manuscript_dir.mkdir()
    (manuscript_dir / "00_ok.md").write_text("{{KNOWN}}", encoding="utf-8")
    (manuscript_dir / "01_bad.md").write_text("{{MISSING}}", encoding="utf-8")
    output_dir = tmp_path / "out"
    output_dir.mkdir()
    sentinel = output_dir / "existing.md"
    sentinel.write_text("keep me", encoding="utf-8")

    with pytest.raises(ValueError, match="unresolved manuscript tokens"):
        resolve_manuscript_tree(
            {"KNOWN": "yes"},
            manuscript_dir=manuscript_dir,
            output_dir=output_dir,
        )

    assert sorted(path.name for path in output_dir.iterdir()) == ["existing.md"]
    assert sentinel.read_text(encoding="utf-8") == "keep me"


def test_resolve_manuscript_tree_replaces_stale_output_tree(tmp_path: Path) -> None:
    manuscript_dir = tmp_path / "ms"
    manuscript_dir.mkdir()
    (manuscript_dir / "00_fresh.md").write_text("{{KNOWN}}", encoding="utf-8")
    output_dir = tmp_path / "out"
    output_dir.mkdir()
    (output_dir / "99_stale.md").write_text("stale", encoding="utf-8")

    resolved_dir, resolved = resolve_manuscript_tree(
        {"KNOWN": "yes"},
        manuscript_dir=manuscript_dir,
        output_dir=output_dir,
    )

    assert resolved == ["00_fresh.md"]
    assert sorted(path.name for path in resolved_dir.iterdir()) == ["00_fresh.md"]


def test_resolve_manuscript_tree_cleans_staging_on_replace_failure(tmp_path: Path) -> None:
    manuscript_dir = tmp_path / "ms"
    manuscript_dir.mkdir()
    (manuscript_dir / "00_abstract.md").write_text("{{KNOWN}}", encoding="utf-8")
    output_dir = tmp_path / "out"
    output_dir.write_text("not a directory", encoding="utf-8")

    with pytest.raises(OSError):
        resolve_manuscript_tree(
            {"KNOWN": "yes"},
            manuscript_dir=manuscript_dir,
            output_dir=output_dir,
        )

    assert [path.name for path in tmp_path.iterdir() if path.name.startswith(".out.")] == []


def test_resolve_manuscript_tree_draft_writes_anyway(tmp_path: Path) -> None:
    manuscript_dir = tmp_path / "ms"
    manuscript_dir.mkdir()
    (manuscript_dir / "00_abstract.md").write_text(
        "{{BOND_IDENTITY}} and {{UNKNOWN_TOKEN}}",
        encoding="utf-8",
    )
    output_dir, _ = resolve_manuscript_tree(
        {"BOND_IDENTITY": "BOND-API"},
        manuscript_dir=manuscript_dir,
        output_dir=tmp_path / "out",
        strict=False,
    )
    text = (output_dir / "00_abstract.md").read_text(encoding="utf-8")
    assert "BOND-API" in text
    assert "{{UNKNOWN_TOKEN}}" in text


def test_resolve_default_manuscript_tree_has_no_leftovers(tmp_path: Path) -> None:
    variables = generate_variables()
    output_dir, resolved = resolve_manuscript_tree(variables, output_dir=tmp_path / "out")
    assert resolved
    for section in output_dir.glob("*.md"):
        assert "{{" not in section.read_text(encoding="utf-8")


def test_generate_variables_without_surface_gate() -> None:
    """``require_outputs=False`` skips the gate but still produces the full map."""
    variables = generate_variables(require_outputs=False)
    assert variables["BOND_IDENTITY"] == "BOND-API"
    assert set(variables) == set(generate_variables(require_outputs=True))
