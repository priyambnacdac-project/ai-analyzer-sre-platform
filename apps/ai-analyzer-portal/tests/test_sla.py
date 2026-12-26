import pytest

import sla


def test_error_budget_math():
    # 1000 requests, 5 errors, SLO 99.5% -> exactly 100% of the budget used, burn rate 1.0
    r = sla.evaluate(1000, 5, 990, 1000, 0.995, 0.95, 0.99)
    assert r["availability_sli"] == pytest.approx(0.995)
    assert r["error_budget"]["allowed_errors"] == pytest.approx(5)
    assert r["error_budget"]["consumed_pct"] == pytest.approx(100)
    assert r["error_budget"]["remaining_pct"] == pytest.approx(0)
    assert r["error_budget"]["burn_rate"] == pytest.approx(1.0)
    assert r["latency_sli"] == pytest.approx(0.99)
    assert r["latency_slo_met"] is True and r["sla_met"] is True


def test_breach():
    r = sla.evaluate(100, 10, 50, 100, 0.995, 0.95, 0.99)
    assert r["availability_slo_met"] is False and r["sla_met"] is False and r["latency_slo_met"] is False
    assert r["error_budget"]["remaining_pct"] < 0


def test_no_traffic():
    r = sla.evaluate(0, 0, 0, 0, 0.995, 0.95, 0.99)
    assert r["availability_sli"] is None and r["sla_met"] is None


def test_window_seconds():
    assert sla.window_seconds("15m") == 900 and sla.window_seconds("7d") == 604800
    with pytest.raises(ValueError):
        sla.window_seconds("1; drop")
