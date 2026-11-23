"""Command line interface: otk price | size | spread | gate | journal."""

import argparse
import json
import sys

from . import gate, journal, pricing, sizing, spread

DISCLAIMER = "Educational calculator. Not financial advice."


def _money(x: float) -> str:
    return f"-${abs(x):,.2f}" if x < 0 else f"${x:,.2f}"


def cmd_price(a) -> int:
    T = a.days / 365.0 if a.days is not None else a.years
    r, q = a.rate / 100.0, a.div_yield / 100.0
    if a.price is not None:
        iv = pricing.implied_vol(a.type, a.price, a.spot, a.strike, T, r, q)
        print(f"Implied volatility: {iv * 100:.2f}%")
        sigma = iv
    else:
        if a.vol is None:
            print("error: give --vol, or --price to solve for implied volatility", file=sys.stderr)
            return 2
        sigma = a.vol / 100.0
    value = pricing.price(a.type, a.spot, a.strike, T, r, sigma, q)
    g = pricing.greeks(a.type, a.spot, a.strike, T, r, sigma, q)
    print(f"{a.type.capitalize()} price: {value:.4f} per share ({_money(value * 100)} per contract)")
    print(f"  delta {g['delta']:.4f}")
    print(f"  gamma {g['gamma']:.4f}")
    print(f"  theta {g['theta']:.4f} per day")
    print(f"  vega  {g['vega']:.4f} per 1 vol point")
    print(f"  rho   {g['rho']:.4f} per 1 rate point")
    return 0


def cmd_size(a) -> int:
    if a.max_loss is not None:
        loss = a.max_loss
    elif a.debit is not None:
        loss = sizing.max_loss_debit(a.debit)
    elif a.width is not None and a.credit is not None:
        loss = sizing.max_loss_credit_spread(a.width, a.credit)
    else:
        print("error: give --max-loss, --debit, or both --width and --credit", file=sys.stderr)
        return 2
    res = sizing.size_position(a.account, a.risk_pct, loss, a.cost, a.max_position_pct)
    print(f"Account:            {_money(a.account)}")
    print(f"Risk budget:        {_money(res['risk_budget'])} ({a.risk_pct:g}% per trade)")
    print(f"Max loss/contract:  {_money(loss)}")
    print(f"Contracts allowed:  {res['contracts']}")
    print(f"Dollars at risk:    {_money(res['dollars_at_risk'])} "
          f"({res['risk_pct_of_account']:.2f}% of account)")
    print(f"Position size:      {_money(res['position_value'])} "
          f"({res['position_pct_of_account']:.1f}% of account)")
    for w in res["warnings"]:
        print(f"WARNING: {w}")
    return 0


def cmd_spread(a) -> int:
    res = spread.analyze(a.strategy, a.strikes, a.price, a.contracts)
    kind = spread.STRATEGIES[a.strategy][1]
    print(f"{a.strategy} x{a.contracts}, strikes {', '.join(f'{k:g}' for k in sorted(a.strikes))}")
    print(f"Net {kind}: {a.price:.2f} per share ({_money(a.price * 100 * a.contracts)})")
    print(f"Max profit: {_money(res['max_profit'])}")
    print(f"Max loss:   {_money(res['max_loss'])}")
    print("Breakevens: " + ", ".join(f"{b:.2f}" for b in res["breakevens"]))
    if not a.no_chart:
        print()
        print(spread.payoff_chart(a.strategy, a.strikes, a.price, a.contracts))
    return 0


def _load_json(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def cmd_gate(a) -> int:
    res = gate.check(_load_json(a.rules), _load_json(a.trade), _load_json(a.state))
    print(res["verdict"])
    for line in res["reasons"]:
        print(f"  [x] {line}")
    for line in res["passed"]:
        print(f"  [ok] {line}")
    return 1 if res["verdict"] == "BLOCK" else 0


def cmd_journal(a) -> int:
    s = journal.stats(journal.load_trades(a.csv))
    pf = "n/a (no losing trades)" if s["profit_factor"] is None else f"{s['profit_factor']:.2f}"
    print(f"Trades:                {s['trades']}")
    print(f"Total P/L:             {_money(s['total_pnl'])}")
    print(f"Win rate:              {s['win_rate']:.1f}%")
    print(f"Average win:           {_money(s['avg_win'])}")
    print(f"Average loss:          {_money(s['avg_loss'])}")
    print(f"Profit factor:         {pf}")
    print(f"Expectancy per trade:  {_money(s['expectancy'])}")
    print(f"Max drawdown:          {_money(-s['max_drawdown'])}")
    print(f"Longest losing streak: {s['longest_losing_streak']}")
    print(f"Best strategy:         {s['best_strategy'][0]} ({_money(s['best_strategy'][1])})")
    print(f"Worst strategy:        {s['worst_strategy'][0]} ({_money(s['worst_strategy'][1])})")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="otk", description=f"Options Trade Toolkit. {DISCLAIMER}")
    sub = p.add_subparsers(dest="command", required=True)

    pr = sub.add_parser("price", help="Black-Scholes price, greeks, implied volatility")
    pr.add_argument("--type", choices=["call", "put"], required=True)
    pr.add_argument("--spot", type=float, required=True, help="underlying price")
    pr.add_argument("--strike", type=float, required=True)
    t = pr.add_mutually_exclusive_group(required=True)
    t.add_argument("--days", type=float, help="calendar days to expiry")
    t.add_argument("--years", type=float, help="years to expiry")
    pr.add_argument("--rate", type=float, default=0.0, help="risk-free rate in percent (default 0)")
    pr.add_argument("--div-yield", type=float, default=0.0, help="dividend yield in percent")
    pr.add_argument("--vol", type=float, help="volatility in percent, for example 20")
    pr.add_argument("--price", type=float, help="market price per share, solves implied volatility")
    pr.set_defaults(func=cmd_price)

    sz = sub.add_parser("size", help="position sizing from a per-trade risk budget")
    sz.add_argument("--account", type=float, required=True, help="account size in dollars")
    sz.add_argument("--risk-pct", type=float, required=True, help="max risk per trade, percent")
    sz.add_argument("--max-loss", type=float, help="max loss per contract in dollars")
    sz.add_argument("--debit", type=float, help="debit paid per share (max loss = debit x 100)")
    sz.add_argument("--width", type=float, help="spread width in dollars")
    sz.add_argument("--credit", type=float, help="credit received per share (with --width)")
    sz.add_argument("--cost", type=float, help="capital tied up per contract (default: max loss)")
    sz.add_argument("--max-position-pct", type=float, default=10.0,
                    help="warn if one position exceeds this percent of the account (default 10)")
    sz.set_defaults(func=cmd_size)

    sp = sub.add_parser("spread", help="expiry P/L for verticals and iron condors")
    sp.add_argument("strategy", choices=list(spread.STRATEGIES))
    sp.add_argument("strikes", type=float, nargs="+",
                    help="2 strikes for verticals, 4 for iron condor (put long, put short, call short, call long)")
    sp.add_argument("--price", type=float, required=True,
                    help="net debit (bull-call, bear-put) or net credit (others), per share")
    sp.add_argument("--contracts", type=int, default=1)
    sp.add_argument("--no-chart", action="store_true")
    sp.set_defaults(func=cmd_spread)

    g = sub.add_parser("gate", help="pre-trade checklist, exit code 1 on BLOCK")
    g.add_argument("--rules", required=True, help="rules JSON file")
    g.add_argument("--trade", required=True, help="proposed trade JSON file")
    g.add_argument("--state", required=True, help="current state JSON file")
    g.set_defaults(func=cmd_gate)

    j = sub.add_parser("journal", help="stats from a trades CSV")
    j.add_argument("csv", help="path to the trades CSV")
    j.set_defaults(func=cmd_journal)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, OSError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
