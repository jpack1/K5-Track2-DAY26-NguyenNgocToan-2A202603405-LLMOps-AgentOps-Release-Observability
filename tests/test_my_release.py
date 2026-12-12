"""Test biên tự viết cho release.decide_and_record (CP4)."""

import json

import pytest

from lab.release import AUDIT_FIELDS
from test_public import _run

OVR = {"name": "emergency-promotion-v1", "reason": "sales ép lên tối nay", "ticket": "INC-1"}


def _audit(tmp_path):
    p = tmp_path / "audit.jsonl"
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()] if p.exists() else []


def test_inconclusive_pauses_without_touching_production(tmp_path, policy):
    reg, rec = _run(tmp_path, policy, "INCONCLUSIVE")
    assert rec["action"] == "paused" and reg.labels["production"] == 1
    assert rec["production_version_after"] == 1 and rec["override"] is None


def test_valid_override_promotes_failed_candidate(tmp_path, policy):
    reg, rec = _run(tmp_path, policy, "FAIL", override=OVR)
    assert rec["action"] == "override-promoted" and reg.labels["production"] == 2
    assert rec["override"] == OVR and rec["decision"] == "FAIL"


@pytest.mark.parametrize("bad", [
    {**OVR, "name": "yolo"},
    {**OVR, "reason": ""},
    {**OVR, "reason": "   "},
    {"name": "emergency-promotion-v1", "reason": "x"},  # thiếu ticket
])
def test_invalid_override_raises_and_writes_nothing(tmp_path, policy, bad):
    with pytest.raises(ValueError):
        _run(tmp_path, policy, "INCONCLUSIVE", override=bad)
    assert _audit(tmp_path) == []


def test_record_has_all_audit_fields(tmp_path, policy):
    _, rec = _run(tmp_path, policy, "PASS")
    assert set(AUDIT_FIELDS) <= set(rec)
    assert rec["release_id"] == "rel-test" and rec["stage"] == "production"
    assert _audit(tmp_path) == [rec]
