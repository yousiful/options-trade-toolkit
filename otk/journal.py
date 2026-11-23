"""Trade journal stats from a CSV file."""

import csv
from collections import defaultdict

MULTIPLIER = 100
REQUIRED = ["date", "ticker", "strategy", "entry", "exit", "contracts", "fees"]


def load_trades(path: str) -> list[dict]:
    """Read trades from CSV.

    entry and exit are option prices per share. The optional column "side" is
    long (default) or short. Long P/L is (exit - entry), short P/L is (entry - exit).
    """
    trades = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"CSV is missing columns: {', '.join(missing)}")
        for n, row in enumerate(reader, start=2):
            try:
                entry, exit_, qty = float(row["entry"]), float(row["exit"]), int(row["contracts"])
                fees = float(row["fees"] or 0)
            except ValueError as e:
                raise ValueError(f"row {n}: bad number ({e})") from None
            side = (row.get("side") or "long").strip().lower()
            if side not in ("long", "short"):
                raise ValueError(f"row {n}: side must be long or short")
            per_share = (exit_ - entry) if side == "long" else (entry - exit_)
            trades.append({
                "date": row["date"].strip(),
                "ticker": row["ticker"].strip(),
                "strategy": row["strategy"].strip(),
                "pnl": per_share * qty * MULTIPLIER - fees,
                "notes": row.get("notes", ""),
            })
    trades.sort(key=lambda t: t["date"])
    return trades


def stats(trades: list[dict]) -> dict:
    if not trades:
        raise ValueError("no trades to analyze")
    pnls = [t["pnl"] for t in trades]
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p < 0]
    gross_win, gross_loss = sum(wins), -sum(losses)

    equity = peak = max_dd = 0.0
    streak = longest = 0
    for p in pnls:
        equity += p
        peak = max(peak, equity)
        max_dd = max(max_dd, peak - equity)
        streak = streak + 1 if p < 0 else 0
        longest = max(longest, streak)

    by_strategy = defaultdict(float)
    for t in trades:
        by_strategy[t["strategy"]] += t["pnl"]
    best = max(by_strategy.items(), key=lambda kv: kv[1])
    worst = min(by_strategy.items(), key=lambda kv: kv[1])

    return {
        "trades": len(trades),
        "total_pnl": sum(pnls),
        "win_rate": len(wins) / len(trades) * 100.0,
        "avg_win": gross_win / len(wins) if wins else 0.0,
        "avg_loss": -gross_loss / len(losses) if losses else 0.0,
        "profit_factor": gross_win / gross_loss if gross_loss else None,
        "expectancy": sum(pnls) / len(trades),
        "max_drawdown": max_dd,
        "longest_losing_streak": longest,
        "best_strategy": best,
        "worst_strategy": worst,
        "by_strategy": dict(by_strategy),
    }
