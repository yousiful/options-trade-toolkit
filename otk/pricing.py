"""Black-Scholes pricing, greeks and implied volatility for European options."""

import math

SQRT_2PI = math.sqrt(2.0 * math.pi)


def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def norm_pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / SQRT_2PI


def _check(kind: str, S: float, K: float, T: float, sigma: float) -> None:
    if kind not in ("call", "put"):
        raise ValueError("kind must be 'call' or 'put'")
    if S <= 0 or K <= 0:
        raise ValueError("spot and strike must be positive")
    if T < 0 or sigma < 0:
        raise ValueError("time and volatility cannot be negative")


def _d1_d2(S, K, T, r, sigma, q=0.0):
    sd = sigma * math.sqrt(T)
    d1 = (math.log(S / K) + (r - q + 0.5 * sigma * sigma) * T) / sd
    return d1, d1 - sd


def price(kind: str, S: float, K: float, T: float, r: float, sigma: float, q: float = 0.0) -> float:
    """Black-Scholes price. T in years, r/sigma/q as decimals (0.05 = 5%)."""
    _check(kind, S, K, T, sigma)
    if T == 0 or sigma == 0:
        # No time or no volatility left: discounted intrinsic value of the forward.
        fwd = S * math.exp(-q * T) - K * math.exp(-r * T)
        return max(fwd if kind == "call" else -fwd, 0.0)
    d1, d2 = _d1_d2(S, K, T, r, sigma, q)
    if kind == "call":
        return S * math.exp(-q * T) * norm_cdf(d1) - K * math.exp(-r * T) * norm_cdf(d2)
    return K * math.exp(-r * T) * norm_cdf(-d2) - S * math.exp(-q * T) * norm_cdf(-d1)


def greeks(kind: str, S: float, K: float, T: float, r: float, sigma: float, q: float = 0.0) -> dict:
    """Delta, gamma, theta (per calendar day), vega (per 1 vol point), rho (per 1 rate point)."""
    _check(kind, S, K, T, sigma)
    if T == 0 or sigma == 0:
        raise ValueError("greeks need time > 0 and volatility > 0")
    d1, d2 = _d1_d2(S, K, T, r, sigma, q)
    eq, er = math.exp(-q * T), math.exp(-r * T)
    pdf = norm_pdf(d1)
    gamma = eq * pdf / (S * sigma * math.sqrt(T))
    vega = S * eq * pdf * math.sqrt(T)
    decay = -S * eq * pdf * sigma / (2 * math.sqrt(T))
    if kind == "call":
        delta = eq * norm_cdf(d1)
        theta = decay - r * K * er * norm_cdf(d2) + q * S * eq * norm_cdf(d1)
        rho = K * T * er * norm_cdf(d2)
    else:
        delta = -eq * norm_cdf(-d1)
        theta = decay + r * K * er * norm_cdf(-d2) - q * S * eq * norm_cdf(-d1)
        rho = -K * T * er * norm_cdf(-d2)
    return {
        "delta": delta,
        "gamma": gamma,
        "theta": theta / 365.0,
        "vega": vega / 100.0,
        "rho": rho / 100.0,
    }


def implied_vol(kind: str, market_price: float, S: float, K: float, T: float, r: float,
                q: float = 0.0, lo: float = 1e-4, hi: float = 5.0, tol: float = 1e-8,
                max_iter: int = 200) -> float:
    """Solve for volatility with bisection. Raises ValueError if no solution exists in [lo, hi]."""
    _check(kind, S, K, T, 0.0)
    if T <= 0:
        raise ValueError("time to expiry must be positive")
    p_lo = price(kind, S, K, T, r, lo, q)
    p_hi = price(kind, S, K, T, r, hi, q)
    if market_price < p_lo - tol or market_price > p_hi + tol:
        raise ValueError(
            f"price {market_price:.4f} is outside the range this model can produce "
            f"({p_lo:.4f} to {p_hi:.4f}) for vol between {lo:.2%} and {hi:.0%}"
        )
    for _ in range(max_iter):
        mid = 0.5 * (lo + hi)
        diff = price(kind, S, K, T, r, mid, q) - market_price
        if abs(diff) < tol or (hi - lo) < 1e-12:
            return mid
        if diff > 0:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)
