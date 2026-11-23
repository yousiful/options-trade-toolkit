"""P/L at expiry for vertical spreads and iron condors."""

MULTIPLIER = 100

STRATEGIES = {
    # name: (number of strikes, debit or credit)
    "bull-call": (2, "debit"),
    "bear-put": (2, "debit"),
    "bull-put": (2, "credit"),
    "bear-call": (2, "credit"),
    "iron-condor": (4, "credit"),
}


def build_legs(strategy: str, strikes: list[float]) -> list[tuple[str, float, int]]:
    """Return legs as (kind, strike, qty). qty +1 is long, -1 is short."""
    if strategy not in STRATEGIES:
        raise ValueError(f"unknown strategy '{strategy}'. Choose from: {', '.join(STRATEGIES)}")
    need = STRATEGIES[strategy][0]
    if len(strikes) != need:
        raise ValueError(f"{strategy} needs {need} strikes, got {len(strikes)}")
    k = sorted(strikes)
    if len(set(k)) != len(k):
        raise ValueError("strikes must be different from each other")
    if strategy == "bull-call":
        return [("call", k[0], +1), ("call", k[1], -1)]
    if strategy == "bear-put":
        return [("put", k[1], +1), ("put", k[0], -1)]
    if strategy == "bull-put":
        return [("put", k[1], -1), ("put", k[0], +1)]
    if strategy == "bear-call":
        return [("call", k[0], -1), ("call", k[1], +1)]
    # iron condor: long put, short put, short call, long call
    return [("put", k[0], +1), ("put", k[1], -1), ("call", k[2], -1), ("call", k[3], +1)]


def net_premium(strategy: str, price: float) -> float:
    """Signed net premium per share: negative for debit paid, positive for credit received."""
    return -price if STRATEGIES[strategy][1] == "debit" else price


def pl_per_share(legs, net: float, S: float) -> float:
    total = net
    for kind, strike, qty in legs:
        intrinsic = max(S - strike, 0.0) if kind == "call" else max(strike - S, 0.0)
        total += qty * intrinsic
    return total


def analyze(strategy: str, strikes: list[float], price: float, contracts: int = 1) -> dict:
    """Max profit, max loss and breakevens at expiry, in dollars for the whole position."""
    if price < 0:
        raise ValueError("price must be zero or positive")
    if contracts < 1:
        raise ValueError("contracts must be at least 1")
    legs = build_legs(strategy, strikes)
    net = net_premium(strategy, price)
    ks = sorted(strikes)
    pts = [0.0] + ks + [ks[-1] * 2 + 1]  # P/L is piecewise linear between these points
    vals = [pl_per_share(legs, net, s) for s in pts]
    scale = MULTIPLIER * contracts
    breakevens = []
    for i in range(len(pts) - 1):
        a, b = vals[i], vals[i + 1]
        if a == 0 and pts[i] > 0:
            breakevens.append(pts[i])
        elif a * b < 0:
            breakevens.append(pts[i] + (pts[i + 1] - pts[i]) * (-a) / (b - a))
    return {
        "strategy": strategy,
        "legs": legs,
        "net_premium": net,
        "contracts": contracts,
        "max_profit": max(vals) * scale,
        "max_loss": min(vals) * scale,
        "breakevens": sorted(set(round(b, 4) for b in breakevens)),
    }


def payoff_chart(strategy: str, strikes: list[float], price: float, contracts: int = 1,
                 rows: int = 25, width: int = 28) -> str:
    """Plain text payoff chart. Price runs down the page, P/L runs left (loss) to right (profit)."""
    legs = build_legs(strategy, strikes)
    net = net_premium(strategy, price)
    ks = sorted(strikes)
    pad = max((ks[-1] - ks[0]) * 0.5, ks[0] * 0.02, 1.0)
    lo, hi = max(ks[0] - pad, 0.01), ks[-1] + pad
    scale = MULTIPLIER * contracts
    levels = [hi - (hi - lo) * i / (rows - 1) for i in range(rows)]
    pls = [pl_per_share(legs, net, s) * scale for s in levels]
    biggest = max(max(abs(p) for p in pls), 1e-9)
    lines = [f"{'Price':>9}  {'P/L at expiry':^{2 * width + 1}}  {'$ P/L':>9}"]
    for s, p in zip(levels, pls):
        n = int(round(abs(p) / biggest * width))
        if p >= 0:
            bar = " " * width + "|" + "#" * n + " " * (width - n)
        else:
            bar = " " * (width - n) + "-" * n + "|" + " " * width
        lines.append(f"{s:>9.2f}  {bar}  {p:>9,.0f}")
    strike_note = ", ".join(f"{k:g}" for k in ks)
    lines.append(f"{'':>9}  strikes: {strike_note}   (# profit, - loss)")
    return "\n".join(lines)
