---
name: nasdaq-timemachine
description: >-
  Time Machine for US day trades, the study guide's way: runs the four models
  (ICT 2022, TJR, Werlein, Powell 10 AM) on one stock's past sessions exactly
  as day.py runs them (the daily bias, the day's map, that day's news rules,
  QQQ/SPY for SMT), plays every setup out with the 5-minute heads-up (LATE and
  MISSED are skipped, never chased), the guide's exits and costs, and prints
  ICT Ep4's study measures with a first-person note for each one, then each
  model's record on that stock. Also the weekend "static review" of the
  journal (TJR D42): 1-2 setups a day, the week per model, the losing-week
  check and TJR's seven-part journal. Use when the user says "backtest NET",
  "how did the models do on this stock", "replay the setups", "study
  examples", "weekend review", "review my week", or after /nasdaq-exit.
argument-hint: "[run TICKER | run --plan | review] [--interval 1m|5m] [--days N] [--models ict2022,tjr,werlein,powell10] [--week YYYY-MM-DD]"
---

# nasdaq-timemachine

The Time Machine is a study tool: past prices only, never a forecast. ICT Ep4
asks for backtesting examples to train the eye; TJR D42 asks for a static
review every weekend. This skill does both.

`${CLAUDE_SKILL_DIR}` below is this skill's folder (where this SKILL.md lives).

```bash
python3 "${CLAUDE_SKILL_DIR}/timemachine.py" run NET                  # every session NET has 1-minute bars for (~12)
python3 "${CLAUDE_SKILL_DIR}/timemachine.py" run NET --interval 5m    # 5-minute bars: ~60 sessions, coarser entries
python3 "${CLAUDE_SKILL_DIR}/timemachine.py" run --plan               # the stock and model of trader-us/plan.json
python3 "${CLAUDE_SKILL_DIR}/timemachine.py" run NET --models ict2022,powell10 --all
python3 "${CLAUDE_SKILL_DIR}/timemachine.py" review                   # last week's journal (TJR D42)
python3 "${CLAUDE_SKILL_DIR}/timemachine.py" review --week 2026-12-07 --write
```

`run` flags: `--plan` (`--plan-path`), `--interval 1m|5m`, `--days N` (only
the last N sessions), `--models`, `--all` (also the setups that broke a
rule), `--offline DIR` (a saved folder: `modeltest.py --save` writes one),
`--now`, `--config`, `--write PATH` (default `trader-us/timemachine.json`) or
`--no-write`. `review` flags: `--week` (any day of the week; default the week
just ended), `--per-day N` (1-2), `--journal`, `--write [PATH]` (default
`trader-us/review-<Monday>.md`), `--now`. Every time prints in Cairo time with
New York in brackets.

## run: the models on one stock's past

For each session:

1. Was the stock in play (its opening range's relative volume against its own
   14 sessions, as day.py ranks it at 09:35) and its pre-open grade (TJR D44:
   A, B or skip; on a bearish daily the paper short's, "short: B, paper")?
   In play with an A or B is FOCUS: the stock day.py would have traded.
2. The four models on its bars, exactly as day.py runs them, and every setup
   played out the way a ticket is (a paper short on the chart's mirror, the
   same rules): the limit goes live after the 5-minute
   heads-up (LATE when the price came back inside it, MISSED when it ran to
   the target without filling), TP1 half off with the stop to breakeven, TP2,
   the stop ladder, the premise-broken exit, the 2-hour hold, flat by 15:50
   New York, fees both sides and the slippage of a stop or market exit.
3. For each setup that passed every rule, ICT Ep4's five measures: the
   minutes from the structure shift to the fill, the fill's clock time, how
   long it ran, the most it went against you before it paid (in R), and
   whether it reached the internal (TP1) and external (target) liquidity;
   and a factual, positive, first-person note (ICT Ep27, checklist 20).
4. Each model's record on this stock: all sessions, and the FOCUS days only.

## Example: NET, 2026-12-07 (the saved 1-minute bars)

```
Time machine: NET, 1 sessions of 1m bars (2026-12-07 to 2026-12-07), saved files (tests/fixtures/day1m); models: ICT 2022, Powell 10 AM.
Each setup played out with the 5-minute heads-up, the guide's exits and costs; ICT Ep4's measures for the ones that filled.

Mon 2026-12-07  in play, RVOL 1.6x; daily bias bullish, pre-open grade B: FOCUS for day.py. 5 setups, 2 passed the rules.
  16:53 Cairo (09:53 ET) ICT 2022  LATE
    ICT 2022, liquidity raid (grade A): liquidity raid: the 16:44 Cairo (09:44 ET) swing low. I planned a BUY LIMIT at $373.36, the stop $369.99, the target $385.85 (1:3.7). The price came back to it during my 5-minute heads-up, so I let it go: I never chase.
  17:03 Cairo (10:03 ET) Powell 10 AM  MISSED
    Powell 10 AM, 10 AM open (grade C): the 17:00 Cairo (10:00 ET) open 374.02: the first push under it took 372.38 (manipulation). I planned a BUY LIMIT at $374.03, the stop $372.36, the target $385.85 (1:7.1). The price ran to the first target without filling my limit: a missed trade costs nothing.

NET's record here (setups that passed every rule):
  ICT 2022         1 passed the rules (late 1); none filled.
                   on the days day.py would have had NET as FOCUS: 1 passed the rules (late 1); none filled.
  Powell 10 AM     1 passed the rules (missed 1); none filled.
                   on the days day.py would have had NET as FOCUS: 1 passed the rules (missed 1); none filled.
Rules that stopped the rest: outside the model's window 3.
```

## review: the weekend static review (TJR D42)

No bar replay: 1-2 setups for each day of the week from the setup journal
(`trader-us/journal-models.json`, which day.py writes after each close), your
own tickets first, then the best grade that passed every rule; each with its
confluences, ICT Ep4's measures and the first-person note. Then the week's
numbers per model, TJR D41's streak check (two losing days are not a losing
streak; two or three losing weeks are: audit, make small surgical changes,
never abandon a proven model), your notes and habit rating (`journal.py note`
and `rate`), and TJR D46's seven-part journal to finish in writing.

## Reading it

- A dozen sessions of 1-minute bars is a small sample. Most setups end LATE
  or MISSED: the heads-up costs fills, and that is the guide's rule, kept.
- The edge gate (`nasdaq-data/journal.py gate`) counts only the forward
  record in the journal, never these replays, and only its long trades (the
  paper shorts have a record of their own).

## What it never does

It never calls a trade good or bad, never changes the plan, and never places
an order. Replays cannot see earnings, news or halts the bars do not show.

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
