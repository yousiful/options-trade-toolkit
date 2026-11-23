"""Pre-trade checklist gate. Rules, proposed trade and current state are plain dicts from JSON."""


def check(rules: dict, trade: dict, state: dict) -> dict:
    """Return {"verdict": "PASS" | "BLOCK", "reasons": [...], "passed": [...]}."""
    reasons, passed = [], []

    def rule(ok: bool, ok_msg: str, bad_msg: str) -> None:
        (passed if ok else reasons).append(ok_msg if ok else bad_msg)

    max_risk_pct = rules.get("max_risk_pct")
    if max_risk_pct is not None:
        loss, account = trade.get("max_loss"), state.get("account_size")
        if loss is None or not account:
            reasons.append("Cannot check risk: trade needs max_loss and state needs account_size.")
        else:
            pct = loss / account * 100.0
            rule(pct <= max_risk_pct,
                 f"Risk is {pct:.2f}% of account, within the {max_risk_pct:g}% limit.",
                 f"Risk is {pct:.2f}% of account, over the {max_risk_pct:g}% limit.")

    max_open = rules.get("max_open_positions")
    if max_open is not None:
        open_n = state.get("open_positions", 0)
        rule(open_n < max_open,
             f"{open_n} open positions, limit is {max_open}.",
             f"Already at {open_n} open positions, limit is {max_open}.")

    earn_days = rules.get("block_if_earnings_within_days")
    if earn_days:
        d = trade.get("days_to_earnings")
        if d is None:
            passed.append("No earnings date inside the blocked window.")
        else:
            rule(d > earn_days,
                 f"Earnings in {d} days, outside the {earn_days} day window.",
                 f"Earnings in {d} days, inside the {earn_days} day window.")

    min_dte = rules.get("min_days_to_expiry")
    if min_dte is not None:
        dte = trade.get("days_to_expiry")
        if dte is None:
            reasons.append("Cannot check expiry: trade needs days_to_expiry.")
        else:
            rule(dte >= min_dte,
                 f"{dte} days to expiry, minimum is {min_dte}.",
                 f"Only {dte} days to expiry, minimum is {min_dte}.")

    max_streak = rules.get("max_loss_streak")
    if max_streak is not None:
        streak = state.get("loss_streak", 0)
        rule(streak < max_streak,
             f"Loss streak is {streak}, forced break at {max_streak}.",
             f"Loss streak is {streak}. Take a break before the next trade (limit {max_streak}).")

    daily_limit = rules.get("daily_loss_limit")
    if daily_limit is not None:
        pnl = state.get("daily_pnl", 0.0)
        rule(pnl > -daily_limit,
             f"Today's P/L is {pnl:,.2f}, daily loss limit is {daily_limit:,.2f}.",
             f"Today's P/L is {pnl:,.2f}, the daily loss limit of {daily_limit:,.2f} is hit.")

    return {"verdict": "BLOCK" if reasons else "PASS", "reasons": reasons, "passed": passed}
