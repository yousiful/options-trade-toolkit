"""Tests for otk. Run with `python -m pytest` or `python tests/test_otk.py`."""

import math
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from otk import gate, journal, pricing, sizing, spread  # noqa: E402

EXAMPLES = os.path.join(ROOT, "examples")


def approx(a, b, tol=1e-4):
    return abs(a - b) <= tol


# ---- pricing ----

def test_black_scholes_reference_values():
    call = pricing.price("call", 100, 100, 1, 0.05, 0.2)
    put = pricing.price("put", 100, 100, 1, 0.05, 0.2)
    assert approx(call, 10.4506), call
    assert approx(put, 5.5735), put


def test_put_call_parity():
    for S, K, T, r, sig, q in [(100, 100, 1, 0.05, 0.2, 0.0), (50, 60, 0.25, 0.03, 0.45, 0.01),
                               (230, 200, 2, 0.04, 0.3, 0.02)]:
        c = pricing.price("call", S, K, T, r, sig, q)
        p = pricing.price("put", S, K, T, r, sig, q)
        parity = S * math.exp(-q * T) - K * math.exp(-r * T)
        assert approx(c - p, parity, 1e-9), (c - p, parity)


def test_greeks_reference_values():
    g = pricing.greeks("call", 100, 100, 1, 0.05, 0.2)
    assert approx(g["delta"], 0.6368)
    assert approx(g["gamma"], 0.018762)
    assert approx(g["vega"], 0.37524)
    assert approx(g["theta"], -0.017573)
    assert approx(g["rho"], 0.532325)
    gp = pricing.greeks("put", 100, 100, 1, 0.05, 0.2)
    assert approx(gp["delta"], g["delta"] - 1, 1e-9)
    assert approx(gp["gamma"], g["gamma"], 1e-12)
    assert approx(gp["vega"], g["vega"], 1e-12)


def test_implied_vol_round_trip():
    for kind in ("call", "put"):
        mkt = pricing.price(kind, 100, 105, 0.5, 0.04, 0.33)
        iv = pricing.implied_vol(kind, mkt, 100, 105, 0.5, 0.04)
        assert approx(iv, 0.33, 1e-6), iv


def test_implied_vol_rejects_impossible_price():
    try:
        pricing.implied_vol("call", 500, 100, 100, 1, 0.05)
    except ValueError:
        return
    raise AssertionError("expected ValueError")


# ---- sizing ----

def test_size_basic():
    res = sizing.size_position(25000, 1, 250)
    assert res["contracts"] == 1
    assert approx(res["dollars_at_risk"], 250)
    res = sizing.size_position(50000, 1, 125)
    assert res["contracts"] == 4


def test_size_zero_contracts_warns():
    res = sizing.size_position(10000, 1, 350)
    assert res["contracts"] == 0
    assert res["warnings"]


def test_size_position_limit_warning():
    res = sizing.size_position(10000, 2, 100, capital_per_contract=1500, max_position_pct=10)
    assert res["contracts"] == 2
    assert any("account" in w for w in res["warnings"])


def test_max_loss_helpers():
    assert approx(sizing.max_loss_debit(2.5), 250)
    assert approx(sizing.max_loss_credit_spread(5, 1.5), 350)


# ---- spread ----

def test_bull_call_debit():
    r = spread.analyze("bull-call", [100, 105], 2.0)
    assert approx(r["max_profit"], 300)
    assert approx(r["max_loss"], -200)
    assert r["breakevens"] == [102.0]


def test_bear_put_debit():
    r = spread.analyze("bear-put", [95, 100], 2.0)
    assert approx(r["max_profit"], 300)
    assert approx(r["max_loss"], -200)
    assert r["breakevens"] == [98.0]


def test_credit_spreads():
    r = spread.analyze("bull-put", [95, 100], 1.5)
    assert approx(r["max_profit"], 150)
    assert approx(r["max_loss"], -350)
    assert r["breakevens"] == [98.5]
    r = spread.analyze("bear-call", [100, 105], 1.5, contracts=2)
    assert approx(r["max_profit"], 300)
    assert approx(r["max_loss"], -700)
    assert r["breakevens"] == [101.5]


def test_iron_condor():
    r = spread.analyze("iron-condor", [90, 95, 105, 110], 2.0)
    assert approx(r["max_profit"], 200)
    assert approx(r["max_loss"], -300)
    assert r["breakevens"] == [93.0, 107.0]


def test_spread_input_validation():
    for bad in (lambda: spread.analyze("bull-call", [100], 1.0),
                lambda: spread.analyze("bull-call", [100, 100], 1.0),
                lambda: spread.analyze("butterfly", [1, 2], 1.0)):
        try:
            bad()
        except ValueError:
            continue
        raise AssertionError("expected ValueError")


def test_chart_renders():
    text = spread.payoff_chart("iron-condor", [90, 95, 105, 110], 2.0)
    assert "#" in text and "-" in text and "strikes: 90, 95, 105, 110" in text


# ---- gate ----

RULES = {"max_risk_pct": 2, "max_open_positions": 5, "block_if_earnings_within_days": 7,
         "min_days_to_expiry": 14, "max_loss_streak": 3, "daily_loss_limit": 500}
GOOD_TRADE = {"max_loss": 300, "days_to_expiry": 30, "days_to_earnings": None}
GOOD_STATE = {"account_size": 25000, "open_positions": 2, "loss_streak": 0, "daily_pnl": 0}


def test_gate_pass():
    res = gate.check(RULES, GOOD_TRADE, GOOD_STATE)
    assert res["verdict"] == "PASS" and not res["reasons"]


def test_gate_blocks_each_rule():
    cases = [
        ({"max_loss": 1000}, {}),
        ({}, {"open_positions": 5}),
        ({"days_to_earnings": 3}, {}),
        ({"days_to_expiry": 5}, {}),
        ({}, {"loss_streak": 3}),
        ({}, {"daily_pnl": -500}),
    ]
    for trade_patch, state_patch in cases:
        res = gate.check(RULES, {**GOOD_TRADE, **trade_patch}, {**GOOD_STATE, **state_patch})
        assert res["verdict"] == "BLOCK", (trade_patch, state_patch)
        assert len(res["reasons"]) == 1


def test_gate_exit_codes():
    cmd = [sys.executable, os.path.join(ROOT, "otk.py"), "gate",
           "--rules", os.path.join(ROOT, "rules.example.json"),
           "--state", os.path.join(EXAMPLES, "state.example.json")]
    blocked = subprocess.run(cmd + ["--trade", os.path.join(EXAMPLES, "trade.example.json")],
                             capture_output=True, text=True)
    assert blocked.returncode == 1 and blocked.stdout.startswith("BLOCK")


# ---- journal ----

def test_journal_stats_hand_checked(tmp_path=None):
    import tempfile
    d = tmp_path or tempfile.mkdtemp()
    path = os.path.join(str(d), "t.csv")
    with open(path, "w", encoding="utf-8") as f:
        f.write("date,ticker,strategy,entry,exit,contracts,fees,notes\n"
                "2026-01-01,SPY,a,1.00,2.00,1,0,\n"    # +100
                "2026-01-02,SPY,b,2.00,1.00,1,0,\n"    # -100
                "2026-01-03,SPY,b,2.00,1.50,2,0,\n"    # -100
                "2026-01-04,SPY,a,1.00,1.50,1,0,\n"    # +50
                "2026-01-05,SPY,b,1.00,1.20,1,0,\n")   # +20
    s = journal.stats(journal.load_trades(path))
    assert s["trades"] == 5
    assert approx(s["win_rate"], 60.0)
    assert approx(s["avg_win"], 170 / 3)
    assert approx(s["avg_loss"], -100.0)
    assert approx(s["profit_factor"], 170 / 200)
    assert approx(s["expectancy"], -30 / 5)
    assert approx(s["max_drawdown"], 200.0)
    assert s["longest_losing_streak"] == 2
    assert s["best_strategy"][0] == "a" and approx(s["best_strategy"][1], 150)
    assert s["worst_strategy"][0] == "b" and approx(s["worst_strategy"][1], -180)


def test_journal_example_file():
    s = journal.stats(journal.load_trades(os.path.join(EXAMPLES, "journal.example.csv")))
    assert s["trades"] == 20


def test_journal_short_side():
    import tempfile
    path = os.path.join(tempfile.mkdtemp(), "s.csv")
    with open(path, "w", encoding="utf-8") as f:
        f.write("date,ticker,strategy,entry,exit,contracts,fees,notes,side\n"
                "2026-01-01,AAPL,bull-put,1.00,0.20,1,1,,short\n")
    t = journal.load_trades(path)
    assert approx(t[0]["pnl"], 79.0)


if __name__ == "__main__":
    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS {name}")
            except Exception as e:  # noqa: BLE001
                failed += 1
                print(f"FAIL {name}: {e!r}")
    sys.exit(1 if failed else 0)
