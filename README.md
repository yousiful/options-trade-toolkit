# Options Trade Toolkit

Size the trade, model the payoff, run a pre-trade checklist, review your journal. Five small options calculators in plain Python, with no dependencies.

![Hero](docs/hero.svg)

```bash
python otk.py price --type call --spot 100 --strike 100 --days 365 --rate 5 --vol 20
python otk.py size --account 25000 --risk-pct 1 --debit 2.50
python otk.py spread iron-condor 90 95 105 110 --price 2.00
python otk.py gate --rules rules.example.json --trade examples/trade.example.json --state examples/state.example.json
python otk.py journal examples/journal.example.csv
```

---

## Not financial advice

This is an educational toolkit. The calculators show you math. They do not recommend any trade, and nothing here is advice.

- Options can lose 100% of what you put in. Some positions can lose more than you put in.
- Black-Scholes is a simplified model. Real prices, fills, and early assignment will differ.
- You are responsible for your own trades and your own results.
- There are no broker connections, no order placement, and no API keys anywhere in this repo. It never touches your account.
- The example journal and sample numbers are made up.

---

## Why this exists

Most blown-up accounts do not come from a bad idea. They come from a position that was too big, a trade placed right before earnings, or a fourth trade in a row taken while angry after three losses.

Those are rule problems, not analysis problems. This toolkit turns the rules into things you can run before you click: how many contracts fit your risk budget, what the payoff looks like, and a gate that says PASS or BLOCK and exits with code 1 when you are about to break your own rules.

---

## How it works

Five subcommands, one CLI. Each one is also an importable function in the `otk` package.

| Command | What it does |
|---|---|
| `price` | Black-Scholes price and greeks for a European call or put, plus an implied volatility solver |
| `size` | Contracts allowed for a given account size and risk per trade, with a warning when one position is too large |
| `spread` | Expiry P/L for vertical spreads and iron condors: max profit, max loss, breakevens, and a text payoff chart |
| `gate` | Pre-trade checklist from a JSON rules file. Prints PASS or BLOCK with reasons |
| `journal` | Stats from a trades CSV: win rate, profit factor, expectancy, drawdown, losing streaks |

---

## Install

Python 3.10 or later. Standard library only.

```bash
git clone https://github.com/yousiful/options-trade-toolkit.git
cd options-trade-toolkit
python otk.py --help
```

---

## Usage

### price

```bash
python otk.py price --type call --spot 100 --strike 100 --days 365 --rate 5 --vol 20
```

```
Call price: 10.4506 per share ($1,045.06 per contract)
  delta 0.6368
  gamma 0.0188
  theta -0.0176 per day
  vega  0.3752 per 1 vol point
  rho   0.5323 per 1 rate point
```

Rate, dividend yield, and volatility are entered in percent. Time is `--days` (calendar days, divided by 365) or `--years`.

To solve for implied volatility, pass the market price instead of `--vol`:

```bash
python otk.py price --type call --spot 100 --strike 105 --days 30 --price 1.20
```

The solver uses bisection between 0.01% and 500% volatility. If the price is outside what the model can produce, it tells you instead of guessing.

### size

```bash
python otk.py size --account 25000 --risk-pct 1 --width 5 --credit 1.50
```

Give it one of:

- `--max-loss 350` for max loss per contract in dollars
- `--debit 2.50` for a debit trade (max loss is debit x 100)
- `--width 5 --credit 1.50` for a credit spread (max loss is width minus credit, x 100)

It rounds contracts down, so you never exceed your risk budget. If one contract already risks more than the budget, it says so and returns 0. Use `--cost` for the capital tied up per contract and `--max-position-pct` (default 10) to set when the position-size warning fires.

### spread

```bash
python otk.py spread iron-condor 90 95 105 110 --price 2.00
```

Strategies: `bull-call`, `bear-put`, `bull-put`, `bear-call`, `iron-condor`. Pass the strikes in any order. For an iron condor that is long put, short put, short call, long call once sorted. `--price` is the net debit for `bull-call` and `bear-put`, and the net credit for the rest, per share. Add `--contracts 2` to scale and `--no-chart` to skip the chart.

```
iron-condor x1, strikes 90, 95, 105, 110
Net credit: 2.00 per share ($200.00)
Max profit: $200.00
Max loss:   -$300.00
Breakevens: 93.00, 107.00
```

### gate

```bash
python otk.py gate --rules rules.example.json --trade examples/trade.example.json --state examples/state.example.json
```

![Gate output](docs/terminal-example.svg)

Three JSON files:

- **Rules** (`rules.example.json`): the limits you set for yourself.
- **Trade**: the trade you are thinking about. Fields: `max_loss` (dollars), `days_to_expiry`, `days_to_earnings` (or null).
- **State**: where you are right now. Fields: `account_size`, `open_positions`, `loss_streak`, `daily_pnl`.

| Rule | Blocks when |
|---|---|
| `max_risk_pct` | trade `max_loss` is more than this percent of `account_size` |
| `max_open_positions` | open positions are at or over the limit |
| `block_if_earnings_within_days` | earnings are within this many days. Set to 0 to turn off |
| `min_days_to_expiry` | the trade expires sooner than this |
| `max_loss_streak` | the current losing streak has reached this length |
| `daily_loss_limit` | today's loss has reached this dollar amount |

Leave a rule out of the rules file to skip it. The exit code is 0 on PASS and 1 on BLOCK, so you can script it:

```bash
python otk.py gate --rules rules.json --trade trade.json --state state.json && echo "clear to place"
```

### journal

```bash
python otk.py journal examples/journal.example.csv
```

CSV columns: `date, ticker, strategy, entry, exit, contracts, fees, notes`. `entry` and `exit` are option prices per share. P/L is `(exit - entry) x contracts x 100 - fees`.

For trades where you sold first (credit spreads, condors), add an optional `side` column set to `short`. Then P/L is `(entry - exit) x contracts x 100 - fees`. Leave it out and every row is treated as long.

```
Trades:                20
Total P/L:             $712.10
Win rate:              60.0%
Average win:           $173.56
Average loss:          -$171.32
Profit factor:         1.52
Expectancy per trade:  $35.61
Max drawdown:          -$440.20
Longest losing streak: 3
Best strategy:         iron-condor ($624.40)
Worst strategy:        long-put (-$757.80)
```

These numbers come from the fake trades in `examples/journal.example.csv`. They mean nothing about real trading.

### Use it as a library

```python
from otk import pricing, sizing

pricing.price("call", S=100, K=100, T=1, r=0.05, sigma=0.2)   # 10.4506
sizing.size_position(account=25000, risk_pct=1, max_loss_per_contract=250)
```

In the library, rates and volatility are decimals (0.05 for 5%).

---

## Running the tests

```bash
python -m pytest
# or without pytest:
python tests/test_otk.py
```

The tests check prices against known Black-Scholes values (S=100, K=100, T=1, r=5%, vol 20% gives a call of 10.4506 and a put of 5.5735), put-call parity, greeks, the implied volatility round trip, spread math, every gate rule, and hand-checked journal stats. No network, no credentials.

---

## FAQ

**Does this connect to my broker?**
No. There is no broker code, no order placement, and no API keys. You type numbers in and read numbers out.

**Why Black-Scholes?**
It is the standard starting point and it fits in a few lines of standard library Python. It prices European options. US equity options can be exercised early, so treat results as an estimate, especially for deep in-the-money puts and options on dividend payers.

**How is theta calculated?**
Per calendar day (annual theta divided by 365). Vega is per 1 point of volatility and rho is per 1 point of interest rate.

**What does the spread payoff chart show?**
Profit or loss at expiry only. It ignores what the spread is worth before expiry.

**Can I add my own gate rules?**
Yes. `otk/gate.py` is one short function. Add a check, add the key to your rules file, and open a pull request if it is useful to others.

---

## Built by the team at KenjiAI

We build software and run ads for businesses. The same discipline in this toolkit (written rules, position sizing, kill switches) runs our ad accounts.

- **Learn more:** [kenjiai.com](https://kenjiai.com/?utm_source=github&utm_medium=readme&utm_campaign=options-trade-toolkit)
- **Book a call:** [go.mediatraffics.com/leads](https://go.mediatraffics.com/leads?utm_source=github&utm_medium=readme&utm_campaign=options-trade-toolkit)

---

## More free tools from us

- **[Kenji Free Websites](https://github.com/yousiful/kenji-free-websites)**: build free sites for local businesses with no website and earn monthly as a Kenji affiliate. Guide in 7 languages.
- **[Kenji Clip Engine](https://github.com/yousiful/kenji-clip-engine)**: turn any YouTube video into captioned vertical clips and post them everywhere through Kenji.
- **[No-Website Finder](https://github.com/yousiful/no-website-finder)**: find local businesses on Google Maps with no website and push them into Kenji to pitch.
- **[Meta Ads Kill Switch](https://github.com/yousiful/meta-ads-kill-switch)**: auto-pause any Meta ad that hits your spend limit with zero results.
- **[Reel Editing Toolkit](https://github.com/yousiful/reel-editing-toolkit)**: our full animated reel pipeline.
- **[GHL Client Onboarding](https://github.com/yousiful/ghl-client-onboarding)**: intake form, onboarding checklist and a read-only GHL sub-account audit.
- **[AI Voice Agent Playbook](https://github.com/yousiful/ai-voice-agent-playbook)**: prompt templates and a linter for AI setter, closer and receptionist agents.
- **[Voice AI White Label Kit](https://github.com/yousiful/voice-ai-whitelabel-kit)**: agreement template and rebilling margin calculator.
- **[GHL Failed Payment Recovery](https://github.com/yousiful/ghl-failed-payment-recovery)**: win back failed payments in GoHighLevel.

## Feedback and bugs

Something broke, or you want a feature? **[Open an issue](https://github.com/yousiful/options-trade-toolkit/issues/new/choose)**. We read every one and fix what we can. If this saved you time, a star helps other people find it.

MIT License.
