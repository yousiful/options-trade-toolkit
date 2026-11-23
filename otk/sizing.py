"""Position sizing from account size and a per-trade risk budget."""

import math

MULTIPLIER = 100  # shares per option contract


def max_loss_debit(debit: float) -> float:
    """Max loss per contract for a debit trade: the debit paid x 100."""
    return debit * MULTIPLIER


def max_loss_credit_spread(width: float, credit: float) -> float:
    """Max loss per contract for a credit spread: (width - credit) x 100."""
    return (width - credit) * MULTIPLIER


def size_position(account: float, risk_pct: float, max_loss_per_contract: float,
                  capital_per_contract: float | None = None,
                  max_position_pct: float = 10.0) -> dict:
    """How many contracts fit inside the risk budget, plus warnings."""
    if account <= 0:
        raise ValueError("account size must be positive")
    if risk_pct <= 0:
        raise ValueError("risk percent must be positive")
    if max_loss_per_contract <= 0:
        raise ValueError("max loss per contract must be positive")
    budget = account * risk_pct / 100.0
    contracts = int(math.floor(budget / max_loss_per_contract + 1e-9))
    at_risk = contracts * max_loss_per_contract
    capital = capital_per_contract if capital_per_contract is not None else max_loss_per_contract
    position_value = contracts * capital
    position_pct = position_value / account * 100.0
    warnings = []
    if contracts == 0:
        warnings.append(
            f"One contract risks ${max_loss_per_contract:,.2f}, more than the "
            f"${budget:,.2f} budget. Skip it or find a smaller structure."
        )
    if position_pct > max_position_pct:
        warnings.append(
            f"Position uses {position_pct:.1f}% of the account, above the "
            f"{max_position_pct:g}% limit."
        )
    return {
        "risk_budget": budget,
        "contracts": contracts,
        "dollars_at_risk": at_risk,
        "risk_pct_of_account": at_risk / account * 100.0,
        "position_value": position_value,
        "position_pct_of_account": position_pct,
        "warnings": warnings,
    }
