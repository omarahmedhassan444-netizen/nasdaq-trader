---
name: nasdaq-entry
description: >-
  Entry Timer for US stocks: the study guide's four setups (ICT 2022, TJR,
  Werlein's Forever Model, Powell's 10 AM model) on one stock, on real-time
  1-minute bars: longs, and on a bearish daily PAPER shorts (a SELL SHORT
  LIMIT; a cash account cannot short). Each valid setup is one limit at the model's
  entry with its bracket stop, TP1, TP2 and target, a "place at" time 5
  minutes after the setup (the heads-up) and a "cancel at" time, in Cairo time
  with New York in brackets. Says waiting, heads-up, PLACE NOW, live, filled,
  LATE, MISSED, no fill or done, names the rule that stopped every other setup,
  and writes trader-us/entry.json for /nasdaq-exit. Never places an order. Use
  when the user says "time my entry", "any setup on NET", "watch NET", "where
  do I put the limit", "has it filled", "check my watchlist", or after
  /nasdaq-scanner.
argument-hint: "[check | watch | watchlist] [TICKER] [--models ict2022,tjr,werlein,powell10]"
---

# nasdaq-entry

The Entry Timer shows what the study guide's four models see on one stock
today and what to do now. The entry is always a BUY LIMIT at the model's
price: the price comes to you, you never chase it. A setup is confirmed when
its bar closes; the limit goes in 5 minutes later (the heads-up), and only if
the price has not come back to it in those 5 minutes.

`${CLAUDE_SKILL_DIR}` below is this skill's folder (where this SKILL.md lives).

```bash
python3 "${CLAUDE_SKILL_DIR}/entry.py" check NET                  # every setup today and what to do now
python3 "${CLAUDE_SKILL_DIR}/entry.py" check NET --write          # also save the one to act on: trader-us/entry.json
python3 "${CLAUDE_SKILL_DIR}/entry.py" check NET --models tjr,powell10
python3 "${CLAUDE_SKILL_DIR}/entry.py" watch NET                  # every minute until flat by: setups, PLACE NOW, the fill
python3 "${CLAUDE_SKILL_DIR}/entry.py" watchlist                  # every stock in trader-us/watchlist.json
```

Other flags: `--interval 1m|5m` (1m), `--no-market` (skip the index and
futures context), `--json`, `--offline PATH` (a saved folder with 5m/, 1d/,
1m/, ext/ and index/; 1mo/ adds the all-time high, which a live reading
takes from TradingView's monthly candles), `--now "2026-12-07 09:54"` (New York) or
`--now "2026-12-07 16:54 Cairo"` to replay a day.

## The four models (nasdaq-data/models.py, the code day.py runs)

| model | window, Cairo (New York) | the setup | stop | R:R |
| --- | --- | --- | --- | --- |
| ICT 2022 | 16:30-18:00 (09:30-11:00), 20:30-22:30 (13:30-15:30) | a raid on sell stops, displacement through the last short-term high (MSS), the limit in its FVG at or under 50% of the leg | under the swept low | 1:2 |
| TJR | 16:30-18:00 (09:30-11:00) | a sweep, a 5-minute body-close break of structure or an iFVG, the order block or FVG in discount | the sweep plus 4 ticks | 1:1.5 |
| Werlein | 16:30-18:00 (09:30-11:00) | a sweep or a higher-time-frame FVG, SMT against QQQ or SPY, a CISD or iFVG, the limit on the retest | the protected swing | 1:2 |
| Powell 10 AM | 17:00-18:00 (10:00-11:00) | a push under the 10:00 open into a PD array, two 1-minute closes back over it, the limit at 0.50-0.79 of the leg; or the pullback: a 5-minute rejection block that swept the candle before it, at 0.50-0.79 on the 10:00 open or a 5-minute FVG (the Double-Tap: a second, deeper block at 0.62+ only after the first one's stop) | under the wick | 1:3 |

Every setup also needs 3 confluences, a bullish daily bias (no counter-daily
longs, no trade without a bias), a stop wide enough that fees and slippage
cost at most 0.25R (ICT Ep24), a clean chart (the Rattlesnake Rule), no lunch
(19:00-20:00 Cairo) and no news blackout. One that breaks a rule is listed
with the reason and never becomes a ticket. The grade (A+, A, B, C) counts the
extra confluences: the PO3 opens, SMT, an order block under the FVG, a macro.

## The statuses

- **waiting**: no valid setup yet.
- **heads-up**: a setup confirmed; place the limit at "place at", not before.
- **PLACE NOW**: the heads-up is over and the price did not come back to the
  entry: place the BUY LIMIT with its bracket from your computer (ICT Ep27).
- **live**: placed, not filled yet; cancel it at "cancel at" (30 minutes, never
  past the model's window or into a news blackout).
- **filled**: in the trade; /nasdaq-exit manages it.
- **LATE**: the price came back to the entry during the heads-up: skip it,
  never chase. **MISSED**: it ran to TP1 before the fill. **no fill**: the
  cancel time came first.
- **done**: out: win, loss, breakeven, premise broken, time (2 hours) or flat.
- **study**: a study day (FOMC, CPI, PPI, NFP, a blank calendar): watch and
  journal it, no ticket.

## Example: NET, 2026-12-07 16:54 Cairo (replayed)

```
NET  Mon 2026-12-07 16:54 Cairo (09:54 ET)  saved files
Today: a trade day, size x0.5.
Daily bias bullish: the last daily break of structure was UP through 338.07 on 2026-12-03 (TJR D34).
1. ICT 2022: liquidity raid (grade A), confirmed 16:53 Cairo (09:53 ET):
   BUY LIMIT NET $373.36, bracket stop $369.99, take-profit $385.85 (yesterday's high), 1:3.7.
   TP1 $377.57 (the 16:41 Cairo (09:41 ET) swing high): sell half, the stop to breakeven.
   Place at 16:58 Cairo (09:58 ET), cancel at 17:28 Cairo (10:28 ET). Costs at the worst 0.06R.
   Now: the heads-up: place the limit at 16:58 Cairo (09:58 ET), not before, unless the price comes back to $373.36 first.
```

At 16:57 Cairo NET came back to $373.36, inside the heads-up: LATE, skipped.
That is the guide's rule, not bad luck: a limit you place after the price is
already there is a chase.

## Steps

1. `check TICKER --write` after 16:35 Cairo (or `watch TICKER`). Give the user
   the limit, the stop, TP1, the target, "place at" and "cancel at" exactly as
   printed: Cairo first, New York in brackets.
2. Then `/nasdaq-exit` (the plan), `/nasdaq-budget` (the shares at the
   guide's risk), `/nasdaq-risk` (PASS or BLOCK) and `/nasdaq-broker` (the
   ticket and the yes). Or `day.py` does it all, with the caps on top.
3. LATE, MISSED or past "cancel at": say "skip it, never chase".

## What it never does

It never places an order, never trades the short side, never moves the
"place at" time earlier, and never shortens the 5-minute heads-up.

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
