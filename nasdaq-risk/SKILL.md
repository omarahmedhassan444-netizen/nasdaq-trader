---
name: nasdaq-risk
description: >-
  Risk check for US orders, the study guide's way. Checks every proposed order
  in trader-us/orders.json before a ticket is printed: a BUY LIMIT at the
  model's entry (never a chase), the plan still good (its day, its window, the
  5-minute heads-up), the news rules (no ticket on a study day, none inside a
  blackout), a stop on every buy, the ticket's max loss at the guide's risk
  (fees and slippage in), the day's cap, the guide's caps (trades a day and a
  week, ICT once a week while learning, two losses end the day), today's FOCUS
  stocks, the entry window in Cairo time, settled cash (T+1), the PDT rule
  while the broker keeps it, the earnings blackout, the floors, and no options,
  margin or short selling. PASS or BLOCK with the reason. Use when the user
  says "check this order", "is this allowed", "risk check", "can I take this
  trade", or after /nasdaq-budget.
argument-hint: "[--orders trader-us/orders.json] [--earnings trader-us/earnings.json] [--now \"YYYY-MM-DD HH:MM\"]"
---

# nasdaq-risk

The risk check is the gate between a plan and a ticket. /nasdaq-broker prints
only an order that passed here, today, unchanged.

`${CLAUDE_SKILL_DIR}` below is this skill's folder (where this SKILL.md lives).

```bash
python3 "${CLAUDE_SKILL_DIR}/check.py"                              # trader-us/orders.json
python3 "${CLAUDE_SKILL_DIR}/check.py" --orders trader-us/orders.json --earnings trader-us/earnings.json
python3 "${CLAUDE_SKILL_DIR}/check.py" --no-write --json
```

Flags: `--config`, `--portfolio` (default `trader-us/portfolio.json`; without
one, a fresh account funded with the budget), `--prices`, `--state` (what
nasdaq-broker recorded today), `--journal` (the setup journal: the ladder and
the guide's caps), `--watchlist` (today's FOCUS stocks), `--now`, `--today`,
`--out`.

## The checks (each one can BLOCK)

The guide's rules:

- **Chase**: a buy that is not a LIMIT. The guide's setups enter with a BUY
  LIMIT at the model's entry, never a market or stop order that runs after
  the move (ICT checklist 15).
- **Expired**: the plan is for another day, or its limit was good until a
  time that has passed: cancel it, never chase. Before the plan's good-from
  time it passes with a note: place it then, not before (the heads-up).
- **News**: a study day (CPI, PPI, NFP, FOMC, a blank calendar, ...) takes no
  ticket; no new entry inside a news blackout (TJR D19).
- **Max loss**: shares x (entry - stop) plus costs, under this ticket's max
  loss: the guide's risk for the model (ICT 1% of the budget, TJR 3%, Werlein
  2%, Powell 1%, never over `max_loss_per_trade_usd`), times the drawdown
  ladder, the news size and the bias size, the same number nasdaq-budget
  sized it to. `"guide_risk": false` starts it from yours.
- **Daily loss**: the max losses at the stops of today's entries plus this
  one, under `max_daily_loss_usd` and, with the guide's risk, 3% of the
  budget (TJR D13).
- **Total drawdown** (real money, with `max_drawdown_usd`; the user's own
  limit, stricter than the guide): once the real-money P&L before today
  (from `drawdown_from` when set) is that many dollars under its peak, a
  real-money ticket is refused until the user reviews the trades and sets
  `drawdown_from`; before that, today's max losses plus this one must fit
  in what is left.
- **The guide's caps** (from the setup journal): 3 filled trades a week,
  ICT 2022 once a week while it is learning, two losses end the day, and a
  real-money PM ticket after the AM won is paper only (ICT Ep39).
- **Focus**: a stock that is not one of today's FOCUS stocks
  (`trader-us/watchlist.json`, from nasdaq-scanner inplay; TJR D4, D29). No
  focus list for today is a warning.

Your limits and the US rules:

- **Stop**: every buy has a stop under the entry (`require_stop`).
- **Counts**: `max_trades_per_day`, `max_orders_per_day`, and no duplicate
  (the same stock and side twice in a batch, or already entered today).
- **Size**: `max_position_pct` of the budget, `max_order_usd`,
  `min_order_usd`, reward:risk at least `min_reward_risk`.
- **Time**: no entries before `no_entries_before` (09:35 New York, 16:35
  Cairo) or after `no_entries_after` (15:30 New York, 22:30 Cairo); on a
  13:00 New York (20:00 Cairo) early close the window ends 3 hours earlier.
  The config keeps New York times; messages print Cairo first.
- **Cash (T+1)**: a cash account buys only with settled cash. Money from a
  sale settles the next business day; spending it on a trade that is sold
  the same day is a good-faith violation, blocked.
- **PDT**: FINRA ended the $25,000 pattern-day-trader rule on June 4, 2026,
  but brokers may keep it until October 20, 2027. With
  `broker_enforces_pdt` true and a margin account under $25,000: 3 day
  trades in 5 business days.
- **Earnings**: no day trade in a stock reporting today or before the next
  open (`earnings_blackout`, dates from nasdaq-scanner).
- **Floors**: `min_price` ($5), `min_dollar_volume` ($20M), `exchanges`.
- **Never**: options, margin borrowing, short selling, leverage, a ticker in
  `blocked`.

An exit (a sell that only reduces what you hold) is never blocked by these:
getting out must always be possible.

## Example: the NET order, 2026-12-07 16:54 Cairo (09:54 ET)

```
PASS  #1 buy NET 13 shares, entry
          place it at 16:58 Cairo (09:58 ET), not before (the 5-minute heads-up); skip it if NET is back at 373.36 by then
          entry 373.36 (the limit price), stop 369.99, target 385.85: risk 3.37 a share
          max loss $46.50 (limit $50), reward:risk 3.71 (min 1)
          today before this: 0 of 3 trades, $0 of $300 daily loss
        ~ no focus list for today: nasdaq-scanner scan.py inplay picks the one stock (two at most) to trade (TJR D4, D29)
        ~ earnings: no earnings date for NET in trader-us/earnings.json; check that it does not report today (nasdaq-scanner writes the dates)

1 passed, 0 blocked at Mon 2026-12-07 16:54 Cairo (09:54 ET). Cash after the passed orders: $20,146.32, settled $20,146.32 (paper, cash account).
Every order passed. nasdaq-broker prints each ticket; you enter it yourself in your broker app.
```

The same order at 17:30 Cairo (10:30 ET) is BLOCKED: "expired: the limit was
good until 17:28 Cairo (10:28 ET); cancel it, never chase". So is any market
or stop buy (chase).

## Steps

1. Run it after `/nasdaq-budget --write`. Give each verdict with its reason.
2. A BLOCK is final for that order. Do not loosen a limit to make it pass;
   the user changes their own config if they choose to.
3. A PASS goes to `/nasdaq-broker show`.

## What it never does

It never places an order, never edits the user's limits, and never passes an
order without a stop.

## Safety

- Not financial advice. This is software that reads public data and does arithmetic. A PASS is a
  rules check, not a recommendation. Most people who day trade lose money, and the guide's four
  models have too few filled trades in their backtest to show an edge: most of their setups never
  fill with the 5-minute heads-up.
- Paper trading by default (`"paper": true`), and each model's edge gate (`"require_paper_edge": true`)
  keeps its tickets paper until its own journal shows an edge. Going live is the user's own decision,
  in their own config.
- Nothing in this pack places an order or connects to a broker. Every order is a ticket the user
  enters by hand, and only after nasdaq-risk passed that exact order today and the user said an
  explicit yes to that one ticket in the chat. Never ask for logins, passwords, PINs, card or
  account details.
- Prices are TradingView's real-time US feed (Cboe One); if TradingView reports a delay, the tools
  say "N min late". Tell the user to check the live quote in their broker app before acting: a
  limit fills at its price or better, or not at all; a stop-loss can fill below its price in a
  fast move or a gap.
- The 5-minute rule: every action gets a warning at least 5 minutes before the user has to act. A
  setup that came without one is LATE: skip it, never chase. Never shorten the warning.
- No options, margin borrowing, short selling or leverage. US rules the risk check keeps: T+1
  settlement (a cash account buys only with settled cash), the PDT rule while the user's broker
  still applies it, and no day trade on an earnings day.
