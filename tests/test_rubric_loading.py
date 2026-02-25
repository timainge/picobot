"""Tests for rubric YAML loading."""
from pathlib import Path

import yaml

RUBRICS_DIR = Path(__file__).parent.parent / "picobot" / "eval" / "rubrics"


def _load_rubric(filename: str) -> dict:
    path = RUBRICS_DIR / filename
    with open(path) as f:
        return yaml.safe_load(f)


def test_research_report_rubric():
    rubric = _load_rubric("research_report.yaml")
    assert rubric["family"] == "research_report"
    assert rubric["scoring"] == "binary"
    assert len(rubric["criteria"]) >= 2
    for c in rubric["criteria"]:
        assert "name" in c
        assert "levels" in c
        assert "pass" in c["levels"]
        assert "fail" in c["levels"]


def test_data_synthesis_rubric():
    rubric = _load_rubric("data_synthesis.yaml")
    assert rubric["family"] == "data_synthesis"
    assert rubric["scoring"] == "3-point"
    for c in rubric["criteria"]:
        assert 0 in c["levels"] or "0" in c["levels"]
        assert 1 in c["levels"] or "1" in c["levels"]
        assert 2 in c["levels"] or "2" in c["levels"]


def test_error_recovery_rubric():
    rubric = _load_rubric("error_recovery.yaml")
    assert rubric["family"] == "error_recovery"
    assert rubric["scoring"] == "binary"
    criteria_names = {c["name"] for c in rubric["criteria"]}
    assert "error_detection" in criteria_names
    assert "recovery_strategy" in criteria_names
    assert "goal_achievement" in criteria_names


def test_all_rubrics_have_required_fields():
    for f in RUBRICS_DIR.glob("*.yaml"):
        with open(f) as fh:
            rubric = yaml.safe_load(fh)
        assert "family" in rubric, f"Missing 'family' in {f.name}"
        assert "scoring" in rubric, f"Missing 'scoring' in {f.name}"
        assert "criteria" in rubric, f"Missing 'criteria' in {f.name}"
        assert rubric["scoring"] in ("binary", "3-point"), f"Invalid scoring in {f.name}"
        for c in rubric["criteria"]:
            assert "name" in c, f"Missing criterion name in {f.name}"
            assert "description" in c, f"Missing criterion description in {f.name}"
            assert "levels" in c, f"Missing criterion levels in {f.name}"


def test_all_criteria_have_weights():
    for f in RUBRICS_DIR.glob("*.yaml"):
        with open(f) as fh:
            rubric = yaml.safe_load(fh)
        for c in rubric["criteria"]:
            assert "weight" in c, f"Missing weight for {c['name']} in {f.name}"
            assert isinstance(c["weight"], (int, float)), f"Invalid weight type in {f.name}"
            assert c["weight"] > 0, f"Weight must be positive in {f.name}"
