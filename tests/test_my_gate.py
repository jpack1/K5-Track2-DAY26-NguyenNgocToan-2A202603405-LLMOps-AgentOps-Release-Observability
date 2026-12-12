"""Test biên tự viết cho gate.decide (CP3)."""

from lab.gate import QUALITY_CHECKS, decide


def test_small_drop_still_above_absolute_fails(policy, metrics):
    # score 0.95 -> 0.90 vẫn "cao" nhưng tụt 5 điểm > 2 điểm cho phép
    g = decide(metrics(score=0.95), metrics(score=0.90), policy)
    assert g["decision"] == "FAIL"
    assert [c["name"] for c in g["checks"] if not c["ok"]] == ["score_drop"]


def test_drop_exactly_at_threshold_passes(policy, metrics):
    g = decide(metrics(score=0.80), metrics(score=0.78), policy)
    assert g["decision"] == "PASS"


def test_inconclusive_beats_fail(policy, metrics):
    g = decide(metrics(), metrics(n=5, tool_error_rate=0.9, score=0.1), policy)
    assert g["decision"] == "INCONCLUSIVE"


def test_missing_or_none_metric_is_inconclusive(policy, metrics):
    cand = metrics()
    del cand["cost_per_item_usd"]
    assert decide(metrics(), cand, policy)["decision"] == "INCONCLUSIVE"
    assert decide(metrics(p95_latency_ms=None), metrics(), policy)["decision"] == "INCONCLUSIVE"


def test_low_judge_coverage_on_baseline_is_inconclusive(policy, metrics):
    g = decide(metrics(judge_coverage=0.5), metrics(), policy)
    assert g["decision"] == "INCONCLUSIVE" and any("baseline" in r for r in g["reasons"])


def test_zero_baseline_cost_is_inconclusive(policy, metrics):
    assert decide(metrics(cost_per_item_usd=0.0), metrics(), policy)["decision"] == "INCONCLUSIVE"


def test_all_five_checks_and_one_reason_per_failure(policy, metrics):
    g = decide(metrics(), metrics(json_valid_rate=0.5, tool_error_rate=0.5, score=0.1,
                                  p95_latency_ms=5000.0, cost_per_item_usd=0.01), policy)
    assert g["decision"] == "FAIL"
    assert [c["name"] for c in g["checks"]] == list(QUALITY_CHECKS)
    assert len(g["reasons"]) == 5
