---
name: nasdaq-broker
description: >-
  Order tickets for US day trades, entered by hand. Prints each order that
  passed /nasdaq-risk today as a step-by-step ticket for the user's own broker
  app: the model's BUY LIMIT with a bracket stop-loss and take-profit, placed
  only when the 5-minute heads-up is over (never chased), cancelled when the
  setup expires, TP1's partial sale with the stop to breakeven, the stop
  ladder, the 2-hour hold and the flat-by, every time in Cairo time with New
  York in brackets. PAPER or REAL MONEY by the config and each model's edge
  gate. Records the user's explicit yes or no for each ticket, what they did
  in the app, the fill and the exit. Never places an order, never connects to
  a broker, never asks for logins. Use when the user says "show the ticket",
  "yes", "no", "I placed it", "I got filled", "I'm out", "flatten NET", or
  after /nasdaq-risk.
argument-hint: "[show | approve --index N --reply yes | decline --index N | result --index N --status placed | cancel --index N | fill | flatten --symbol S | log]"
---

# nasdaq-broker

A ticket is what the user types into their own broker app, one field at a
time. Claude prints it; the user decides, enters it and reports back.

`${CLAUDE_SKILL_DIR}` below is this skill's folder (where this SKILL.md lives).

```bash
python3 "${CLAUDE_SKILL_DIR}/ticket.py" show                                      # every PASSed order, one ticket each
python3 "${CLAUDE_SKILL_DIR}/ticket.py" approve --index 1 --reply "yes"           # ONLY after the user typed yes for ticket 1
python3 "${CLAUDE_SKILL_DIR}/ticket.py" decline --index 1 --reply "no"
python3 "${CLAUDE_SKILL_DIR}/ticket.py" result --index 1 --status placed          # entered in the app (or skipped / failed)
python3 "${CLAUDE_SKILL_DIR}/ticket.py" result --index 1 --status placed --filled-qty 13 --filled-price 373.36
python3 "${CLAUDE_SKILL_DIR}/ticket.py" cancel --index 1          # you cancelled it in the app before it filled
python3 "${CLAUDE_SKILL_DIR}/ticket.py" fill --symbol NET --side sell --qty 6 --price 377.57   # TP1: half off
python3 "${CLAUDE_SKILL_DIR}/ticket.py" flatten --symbol NET                      # a sell ticket that closes it by the flat-by
python3 "${CLAUDE_SKILL_DIR}/ticket.py" log                                       # today's decisions
```

Every subcommand takes `--now` ("2026-12-07 09:54" New York, or
"... 16:54 Cairo") to replay a moment; all but `fill` (which takes `--date`)
also take `--today`.

## The yes

- One ticket, one yes. "yes" in the chat after the ticket for order 1 is a
  yes for order 1 only, never for a batch, never for a later order.
- No yes, no `approve`; `--reply` records the user's words exactly. Silence,
  "maybe" or "looks good" is not a yes: ask.
- `approve` refuses an order that did not PASS nasdaq-risk today or that
  changed since.
- A PAPER ticket says "do NOT enter it in your broker app"; the yes records a
  paper trade. The config's `paper` and the model's edge gate decide which it
  is: a model's tickets stay paper until its own journal has 30 filled trades
  over 10 sessions with a positive average after costs.

## The 5-minute rule and never chasing

The ticket says when to place the limit: when the heads-up is over, at least 5
minutes after the setup confirmed. If the price has already come back to the
limit by then, the setup is LATE: skip it. A limit waits for the price; it is
never moved to chase one. When the setup expires (the model's window, or the
start of a news blackout) the ticket says to cancel it, and nasdaq-alerts
warns 5 minutes before.

## Example: NET, 2026-12-07 16:54 Cairo (09:54 ET), the example config (paper)

```
ORDER 1 of 1, PAPER: practice only, do NOT enter it in your broker app
  BUY 13 NET, LIMIT 373.36, good for today
  stop-loss 369.99
  take-profit 385.85
  max loss about $46.50 if the stop fills at 369.99 (it can fill worse in a fast market)
  why: ICT 2022: liquidity raid on NET: 13 shares, bound by the guide's $50 max loss for this ticket (13 x 3.37 = $46.50 at the stop)
  READY: nasdaq-risk PASS, waiting for your yes
  note: no focus list for today: nasdaq-scanner scan.py inplay picks the one stock (two at most) to trade (TJR D4, D29)
  note: earnings: no earnings date for NET in trader-us/earnings.json; check that it does not report today (nasdaq-scanner writes the dates)
  chart: https://www.tradingview.com/chart/?symbol=NYSE%3ANET&interval=1 (1-minute candles; with nasdaq-playbook/guide.pine on it you see the guide's windows, opens, levels and gaps; its Ticket box: 373.36/369.99/385.85/377.57)
  To enter it yourself:
    1. Wait for 16:58 Cairo (09:58 ET): place it then, not before (the 5-minute heads-up). If NET has already come back to 373.36 by then, skip it: never chase.
    2. Check the live price in your broker app first, and never chase: a limit waits for the price to come to it.
    3. In your broker app, on your computer (not your phone: ICT Ep27): BUY 13 shares of NET, a LIMIT order at 373.36, good for today (day order).
    4. Attach the exits as a bracket (one-cancels-other) if your broker app offers it: stop-loss SELL STOP 13 NET at 369.99, take-profit SELL LIMIT 13 NET at 385.85. If it has no bracket, enter both sells the moment the buy fills, and cancel the other when one fills. A hard stop, never a mental one (ICT checklist 16).
    5. If it has not filled by 17:28 Cairo (10:28 ET), CANCEL it (and its bracket): the setup is over, never chase. nasdaq-alerts warns you 5 minutes before.
    6. TP1 377.57 (the 16:41 Cairo (09:41 ET) swing high): sell 6 of 13 and move the stop-loss of the 7 left up to breakeven 373.36 (ICT Ep14); change the bracket's take-profit to 7 shares.
    7. Halfway to the target (379.60): move the stop-loss up to 370.83, 25% closer; at 75% (382.73) to breakeven 373.36 (ICT Ep41). Skip these once TP1 has put it at breakeven.
    8. This model's management: still open at the 19:00 Cairo (12:00 ET) lunch start, in profit and short of TP1: sell half there and move the stop to breakeven (ICT Ep16, Ep31).
    9. This model's management: out if lows keep being swept with no expansion and a close pierces the order block 370.87-373.45 (ICT Ep39).
    10. Sell what is left 120 minutes after the fill if it is still open (ICT Ep21: 90 minutes to 2 hours, never more).
    11. Flat by 22:50 Cairo (15:50 ET): sell whatever is still open (the warning comes 5+ minutes before).
  Reply "yes" to take this one trade, or "no" to skip it. Nothing is sent anywhere:
  record it as a paper trade.
```

That morning NET came back to 373.36 at 09:57 New York, inside the heads-up:
the trade was LATE, and the right answer was to skip it.

## Steps

1. `show`. Paste the ticket to the user as printed (its times are Cairo time
   for that day, New York in brackets: never convert them yourself). Its
   `chart:` line opens the stock's 1-minute chart on TradingView, on its own
   exchange; with `nasdaq-playbook/guide.pine` on the chart, the Ticket box
   line draws the entry, stop, TP1, TP2 and target on the candles.
2. Wait for "yes" or "no" for that ticket. Then `approve --index N --reply`
   with the user's words, or `decline --index N`.
3. After the user acts in the app: `result --index N --status placed`
   (with `--filled-qty` and `--filled-price` once it fills), `fill` for each
   sale (TP1, the rest), and `flatten --symbol SYMBOL` at the flat-by warning
   if anything is still open.
4. The fills feed `trader-us/portfolio.json`, which the next risk check reads
   (settled cash, today's losses, the trade count).
5. When the trade is closed, `/nasdaq-journal log` writes it to the trade log
   and the setup journal, so the drawdown ladder, the caps and the edge gate
   count what the user actually did.

## What it never does

It never places, changes or cancels an order anywhere, never connects to a
broker or an API, and never asks for a login, password, PIN, card number,
account number or 2FA code. If the user offers one, tell them not to share it.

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
