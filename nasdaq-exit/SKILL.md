---
name: nasdaq-exit
description: >-
  Exit Planner for US day trades, the study guide's way. From a setup of the
  four models (trader-us/entry.json, from /nasdaq-entry) it writes the whole
  plan before the entry: the BUY LIMIT and its place-at and cancel-at times,
  the model's own stop (under the swept low, the protected swing, the wick),
  TP1 (half off, the stop to breakeven), TP2, the target, the risk ladder
  (25% closer halfway, breakeven at 75%), the premise-broken exit, the 2-hour
  hold limit and flat by 22:50 Cairo (15:50 New York). manage replays it on
  today's bars: filled or not, LATE, MISSED, where the stop belongs now.
  Writes trader-us/plan.json for /nasdaq-budget, /nasdaq-risk and
  /nasdaq-alerts. Use when the user says "where's my stop", "plan the exit",
  "when do I take profit", "move my stop?", "how is my trade doing", "when do
  I get out", or after /nasdaq-entry.
argument-hint: "[plan | show | manage] [--from trader-us/entry.json] [--now \"YYYY-MM-DD HH:MM\"]"
---

# nasdaq-exit

Every trade is planned before it is placed: where it is wrong (the stop),
where it pays (TP1, TP2, the target), how the stop follows it, and when it is
over no matter what. The exits are the model's own, never a number picked
after the fact.

`${CLAUDE_SKILL_DIR}` below is this skill's folder (where this SKILL.md lives).

```bash
python3 "${CLAUDE_SKILL_DIR}/exit.py" plan                      # from trader-us/entry.json (entry.py check --write)
python3 "${CLAUDE_SKILL_DIR}/exit.py" plan --write              # save trader-us/plan.json
python3 "${CLAUDE_SKILL_DIR}/exit.py" show                      # the current plan
python3 "${CLAUDE_SKILL_DIR}/exit.py" manage                    # the plan on today's bars: what to do now
python3 "${CLAUDE_SKILL_DIR}/exit.py" manage --offline data/ --now "2026-12-07 10:30"
```

`plan --force` plans a setup that is over (to study it); a study day's setup
gets no plan without it. Output is Cairo time, New York in brackets; the
plan file keeps New York times.

## The plan

- **Before the fill**: place the BUY LIMIT at "place at", 5 minutes after the
  setup (the heads-up), never before; skip it if the price came back to the
  entry first (LATE) or ran to TP1 (MISSED: labelled a breakaway gap, and
  when the index pulled back while the stock held, an SMT breakaway); cancel
  it at "cancel at".
- **The stop**: under the swept low (ICT; TJR adds a 4-tick buffer), the
  protected SMT swing (Werlein), under the manipulation wick (Powell; for
  its pullback entry beyond the rejection block's wick, or past 0.62 in a
  fast market; the 10 AM ticket also shows his stops 2 and 4 to pick by
  hand). A hard stop in the bracket, never a mental one (ICT checklist 16).
- **TP1**: internal liquidity: sell half and move the stop to breakeven (ICT
  Ep14). **TP2**: the next pool: half of what is left (TJR D37).
  **The target**: external liquidity (ICT Ep6), Werlein's -2.0 to -2.5
  standard deviation (past -2.5 the exit is -2.5 with -2.0 as TP2; expect a
  reversion to the leg's 50%), Powell's untouched open: the take-profit sells
  the rest.
  Targets sit on the price grid at or under the level, so they fill when the
  level trades.
- **The ladder** (ICT Ep41): halfway to the target the stop moves 25% closer;
  at 75% to breakeven. Skipped once TP1 put it at breakeven.
- **The trail** (ICT Ep10, Ep13; ICT 2022): at breakeven, each close through
  an intermediate swing high (lower highs on both sides) moves the stop a tick
  under the order block that broke it (TRAIL).
- **The opposing SMT**: the stock makes a higher high that its index does not
  make, or the index takes its high while the stock makes a lower one, while
  in profit. Powell moves the stop to breakeven, and closes the trade at once
  when it comes 75% or more of the way to the target (never risk the
  reversal over the last points). Werlein's one exception to hands-off
  management: before TP1 he sells half at the close and moves the stop to
  breakeven or better ("conflicting SMT"); after TP1 he trails it under the
  lowest low between the two highs (once a trade). It needs the index's bars
  (`manage` reads them).
- **Premise broken**: a close under an intermediate low that formed by
  rebalancing a bullish FVG: sell the rest (ICT Ep12, Ep39). On Werlein's
  trades also a 5-minute close under a bullish 5-minute FVG that formed
  after the fill: the draw flipped lower, out at that close, not at the
  stop (`fvg_exit_models`).
- **Time**: out after 2 hours in the trade (ICT Ep21) and flat by 22:50 Cairo
  (15:50 ET; 19:50 Cairo on a 13:00 early close): nothing overnight.

## Example: NET, ICT 2022, 2026-12-07

```
NET, ICT 2022: liquidity raid (grade A), 2026-12-07.
Entry: BUY LIMIT at $373.36. Place it at 16:58 Cairo (09:58 ET), not before (the 5-minute heads-up), unless the price has come back to it by then (then skip it, never chase); cancel it at 17:28 Cairo (10:28 ET) if it has not filled.
Stop: $369.99 (under the swept low): risk $3.37 a share. A hard stop in the bracket (ICT checklist 16).
TP1: $377.57 (the 16:41 Cairo (09:41 ET) swing high), 1:1.2: sell 50% and move the stop to breakeven $373.36 (ICT Ep14).
Target: $385.85 (yesterday's high), 1:3.7: the take-profit sells the rest.
The ladder: at $379.60 (halfway) move the stop up to $370.83; at $382.73 (75%) to breakeven (ICT Ep41).
Time: sell the rest after 120 minutes in the trade (ICT Ep21) and by 22:50 Cairo (15:50 ET) at the latest, nothing overnight.
```

`manage` at 17:30 Cairo that day: "16:57 Cairo (09:57 ET) NET came back to
$373.36 during the 5-minute heads-up, before you could place the limit. Skip
it: never chase." and "Now: LATE".

## Steps

1. `plan --write` right after `/nasdaq-entry ... --write`. Give the user every
   line in order, Cairo time first.
2. Then `/nasdaq-budget` sizes it at the guide's risk, `/nasdaq-risk` checks
   it, `/nasdaq-broker` prints the ticket, `/nasdaq-alerts add --from-plan`
   rings each step.
3. While the trade is open: `manage` says where the stop belongs now. Once
   it is closed, `/nasdaq-journal` logs your real fills.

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
