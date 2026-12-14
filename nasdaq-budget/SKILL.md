---
name: nasdaq-budget
description: >-
  Budget and position sizer for US day trades, at the study guide's risk.
  Sizes the BUY LIMIT in trader-us/plan.json (a setup of the four models) so a
  stop-out loses no more than this ticket's max loss, fees and slippage
  included: your max loss a trade, capped by the guide's risk for the model
  (ICT 1% of the budget, TJR 3%, Werlein 2%, Powell 1%), times the drawdown
  ladder, the day's news size and the bias size, exactly as day.py does. Then
  the position cap, the max order and the cash (settled cash in a cash
  account), the smallest limit winning. Refuses a study day. Writes the
  proposed bracket order with TP1's split to trader-us/orders.json for
  /nasdaq-risk. Use when the user says "how many shares", "size it", "what can
  I afford", "how much do I risk", or after /nasdaq-exit.
argument-hint: "[--plan trader-us/plan.json] [--budget USD] [--write] | --weights AAPL=40,MSFT=20"
---

# nasdaq-budget

Size comes from the stop, not from a feeling. This ticket's max loss divided
by the risk a share (with costs) gives the shares; the other limits can only
make it smaller.

`${CLAUDE_SKILL_DIR}` below is this skill's folder (where this SKILL.md lives).

```bash
python3 "${CLAUDE_SKILL_DIR}/size.py" --write                    # from trader-us/plan.json
python3 "${CLAUDE_SKILL_DIR}/size.py" --budget 10000 --write
python3 "${CLAUDE_SKILL_DIR}/size.py" --targets "${CLAUDE_SKILL_DIR}/targets.example.json" --budget 5000
```

Flags: `--plan`, `--config` (default `trader-us/config.json`), `--journal`
(the setup journal the ladder reads), `--prices`, `--portfolio`, `--now`,
`--json`, and for weights mode `--weights`, `--targets`, `--top N`,
`--whole-shares`, `--cents`.

## This ticket's max loss (the same as day.py's)

1. **The model's risk**: your `max_loss_per_trade_usd`, capped by the guide's
   most for the model as a share of the budget: ICT 1% (Ep7, Ep41), TJR 3%
   (D13), Werlein 2%, Powell 1% (the guide's standard). A model's first 30
   real-money trades use the learning size: ICT 0.5%, TJR 1%, Werlein 0.5%,
   Powell 0.5%. `"guide_risk": false` in the config starts from yours alone.
2. **The drawdown ladder** (ICT Ep41), trade by trade over your tickets,
   today's included: half after a loss until half of it is won back, a
   quarter after two losses in a row.
3. **The news size**: x0.5 on a news day or an unchecked calendar (TJR D39).
4. **The bias size**: x0.5 for a long against a bearish daily bias, where the
   model's settings allow one (ICT Ep7); otherwise a bearish or neutral daily
   bias gets no ticket at all (TJR D44, ICT Ep40).

A study day gets no size at all: a CPI, PPI, NFP or FOMC day, the day before
one, NFP week after Wednesday, a US bank holiday, a blank calendar
(`nasdaq-data/newsday.py` says which, and why).
With the example config on 2026-12-07 (an unchecked calendar): "This ticket
may lose $50 = $100.00 (yours; the guide allows $250.00) x0.5 (the news size
x0.5)". On a $2,000 budget with a $50 max loss the guide caps ICT and Powell
at $20, Werlein at $40 and TJR at $50, and a day at 3% ($60).

## The config

`trader-us/config.json` holds the user's limits. If it is missing, make it
with `python3 nasdaq-data/us_data.py setup` (a copy of
`config.example.json`; it never overwrites one) and set the budget and the max
loss with the user. Every number in it is a starting value:

- `budget` (25,000) and `cash_buffer_pct` (10): what the tools may use.
- `max_loss_per_trade_usd` (100), `max_daily_loss_usd` (300),
  `max_trades_per_day` (3), `trades_per_day` (1 filled trade: TJR D21).
- `max_drawdown_usd` (0: off) and `drawdown_from` (YYYY-MM-DD): the user's
  own total-drawdown stop on real money, stricter than the guide. Once the
  real-money P&L is that many dollars under its peak, no real-money ticket
  until the user reviews the trades and sets `drawdown_from`; before that,
  what is left caps a real-money day's risk (`journal.py` drawdown).
- `max_position_pct` (50), `max_order_usd`, `min_order_usd`.
- `fee_pct` (0.003% a side), `commission_per_share`, `slippage_pct` (0.05% a
  side: the bid/ask and a fast fill), all added to the max loss at the stop.
- `commission_per_order` (0): a broker's flat fee an order, in dollars. It is
  paid on the buy and the sell whatever the shares, so it comes off the max
  loss before the shares are counted ($50 with a $1 fee leaves $48 for the
  stop), and day.py skips a ticket whose fees and costs pass 0.25R. On
  $2,000 that is most tickets: on the backtest's 13 sessions a $1 fee per
  order would have skipped all 8, $0.50 let 4 through. Choosing a broker:
  `README.md`, "Choosing a broker: what to check"; set the fees only when
  the user gives their broker's, with the config backed up first.
- When the budget binds, not the max loss (a tight stop needs more shares
  than the budget buys), the plan says so and what it really risks: that is
  the right size for the stop. Never widen the stop to use the rest.
- `fractional` (false: whole shares); `account_type` (cash: only settled
  cash buys; US trades settle T+1).

## Example: NET, 2026-12-07, the example config

```
NET buy, ICT 2022: liquidity raid, BUY LIMIT 373.36, place it at 16:58 Cairo (09:58 ET) (not before: the 5-minute heads-up)
Stop 369.99: under the swept low. Target 385.85: yesterday's high.
This ticket may lose $50 = $100.00 (yours; the guide allows $250.00) x0.5 (the news size x0.5): the guide's risk, as day.py sets it for its own tickets. News: the live calendar does not cover this day: ...
Sized at the limit 373.36 (the model's entry). Risk 3.37 a share (entry 373.36 minus stop 369.99). Reward:risk 3.71.

Limits (whole shares; the smallest one wins):
  max loss      $50 max loss / 3.5773 risk a share (with 0.21 costs)        13 shares  <- binds
  position cap  50% of $25,000 = $12,500 / 373.36                           33 shares
  max order     $12,500 / 373.36                                            33 shares
  cash          budget $25,000 minus the $2,500 cash buffer = $22,500 / 373.36  60 shares

Size: 13 shares of NET = $4,853.68 at 373.36. Max loss at the stop, with costs: $46.50.
TP1 377.57: sell 6 of 13 and move the stop to breakeven 373.36 (ICT Ep14).
A stop is an order, not a promise: in a fast market it can fill below 369.99.

Proposed order (you enter it yourself in your broker app; nothing has been placed):
  buy 13 NET, limit 373.36, day, take-profit 385.85, stop-loss 369.99
Cancel it at 17:28 Cairo (10:28 ET) if it has not filled.
Flat by 22:50 Cairo (15:50 ET): sell anything still open then (nasdaq-alerts warns you 5+ minutes before).
```

The $100 max loss of the example config, under the guide's $250 for ICT (1% of
$25,000), halved because the calendar was not checked that day: $50, 13 shares.
day.py's own tickets come with their max loss already set ("This ticket may
lose $50, as day.py set it"), and size.py uses it as it is.

## Steps

1. `size.py --write` after `/nasdaq-exit plan --write`. With no budget it
   stops and says so: pass `--budget`, or run `us_data.py setup` and set yours.
2. Tell the user the max-loss line first (where the number comes from), then
   the shares, the dollars, which limit binds and the max loss with costs.
3. Then `/nasdaq-risk`.

Weights mode (`targets.example.json`: AAPL 40, MSFT 20, NVDA 20, AMZN 20) is
a split of a budget for a buy-and-hold list, not a recommendation of those
stocks.

## What it never does

It never places an order, never sizes past this ticket's max loss, never
sizes a study day, and never uses margin, options or leverage. It never
edits the user's config.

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
