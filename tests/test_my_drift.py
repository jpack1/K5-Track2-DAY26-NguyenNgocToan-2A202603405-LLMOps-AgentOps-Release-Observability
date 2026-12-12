"""Test tự viết cho psi (Bonus B2)."""

import math

from lab.drift import drift_level, psi


def test_identical_is_zero():
    e = {"a": 0.5, "b": 0.3, "c": 0.2}
    assert psi(e, e) == 0


def test_symmetric_and_known_value():
    e, a = {"a": 0.5, "b": 0.5}, {"a": 0.8, "b": 0.2}
    want = (0.8 - 0.5) * math.log(0.8 / 0.5) + (0.2 - 0.5) * math.log(0.2 / 0.5)
    assert math.isclose(psi(e, a), want) and math.isclose(psi(a, e), want)


def test_missing_category_uses_eps_and_union_of_keys():
    v = psi({"a": 1.0}, {"a": 0.5, "b": 0.5})
    assert v > 0.2 and drift_level(v) == "drift" and math.isfinite(v)
