---
name: nasdaq-journal
description: >-
  Trade Log for US day trades, the study guide's way. When a trade closes,
  logs your own fills (paper or real) to trader-us/journal.csv: TJR's
  seven-part journal (the stock, the session, the risk %, confluences and the
  daily bias, plan compliance, emotions and their root cause, improvements)
  with ICT Ep4's measures (setup to fill, the fill's time, how long you held,
  the most it went against you in R, internal and external liquidity
  reached), P&L in dollars and in R after costs, and partial exits (TP1, TP2,
  the rest). Your result becomes the setup's result in the setup journal, so
  the drawdown ladder, the caps, the edge gate and the weekend review count
  what you actually did. Prints the week: trades, win rate, average R, the
  largest loss, each model, the rules broken, the losing-week streak (TJR
  D41). Use when the user says "log this trade", "I got stopped out", "I hit
  TP1", "I sold half", "how did I do this week", "what's my win rate", or
  after a ticket from /nasdaq-broker closes.
argument-hint: "log --from-plan --exit PRICExN [--exit PRICE] [--fill-time HH:MM --exit-time HH:MM --low P --followed yes|no] | week [--date YYYY-MM-DD] | show"
---

# nasdaq-journal

The trade log is where a trade ends up once it is closed. Every trade gets one
row, written the same way, so the week can be read honestly. The guide asks
for it in three places: TJR's seven-part written journal (Day 46), ICT's study
journal measures (Episode 4, checklist item 20) and positive first-person
notes (Episode 27), and Werlein's rule to journal every setup, taken and
skipped. day.py already journals every setup the models find (taken and
skipped, played out on the day's bars); this skill adds YOUR fills: what you
actually got, sold and felt.

`${CLAUDE_SKILL_DIR}` below is this skill's folder (where this SKILL.md lives).

```bash
python3 "${CLAUDE_SKILL_DIR}/tradelog.py" log --from-plan --exit 100.50x4 --exit 101.20x2 --exit 99.00 \
    --fill-time 09:57 --exit-time 10:41 --low 98.60 --followed yes \
    --compliance "I placed the limit at 09:55 and moved the stop to breakeven at TP1" \
    --emotion calm --improve "I let the runner work" --note "I waited for my price and it came to me"
python3 "${CLAUDE_SKILL_DIR}/tradelog.py" log --ticker NET --model ict2022 --entry 99.00 --stop 98.00 \
    --target 102.00 --shares 9 --exit 98.00 --date 2026-12-07
python3 "${CLAUDE_SKILL_DIR}/tradelog.py" week                    # this week, Monday to Sunday
python3 "${CLAUDE_SKILL_DIR}/tradelog.py" week --date 2026-12-07 --json
python3 "${CLAUDE_SKILL_DIR}/tradelog.py" show --last 10
```

Times are New York ("09:57") or Cairo ("16:57 Cairo"); the log prints Cairo
first with New York in brackets. Other flags: `--tp1`, `--fees DOLLARS` (what
your broker charged; default: your config's fee_pct and commission),
`--high PRICE` (the highest price while you held it), `--reason
target|tp|be|stop|time|flat|invalid|manual`, `--cause` (the root cause),
`--paper` / `--real`, `--plan`, `--orders`, `--journal PATH` (default
`trader-us/journal.csv`), `--models-journal PATH`, `--no-models`, `--json`.

## What it reads and writes

| file | what |
| --- | --- |
| `trader-us/plan.json` | with `--from-plan`: the stock, model, setup, grade, confluences, entry, stop, TP1, TP2, target, the setup's time and the limit's window (nasdaq-exit, or day.py's ticket) |
| `trader-us/orders.json` | with `--from-plan` and no `--shares`: the share count nasdaq-budget sized |
| `trader-us/journal.csv` | one row per closed trade, appended; the header is written the first time |
| `trader-us/journal-models.json` | the setup journal: the trade's setup gets your result (the models' playback is kept as "played"); a trade day.py never saw is added as a ticket of its model |

## A row: the seven parts and ICT's measures

| part | columns |
| --- | --- |
| 1 the stock (one: your focus stock, TJR D4, D29) | `ticker`, `model`, `setup`, `grade` |
| 2 the session | `session` (AM or PM) |
| 3 the risk (1-3% max, TJR D13) | `risk_usd` (shares x (entry - stop)), `risk_pct` of your budget |
| 4 confluences and the daily bias | `confluences`, `bias` |
| 5 plan compliance, in sentences | `followed` (yes, no, partly), `compliance` |
| 6 emotions and the root cause (TJR D15) | `emotion`, `cause` |
| 7 improvements (audit wins as strictly as losses) | `improve` |
| ICT Ep4 | `setup_time`, `fill_time`, `mss_to_fill_min`, `exit_time`, `held_min`, `mae_r`, `irl` (TP1 reached), `erl` (the target reached) |
| ICT Ep27 | `note`: factual, positive, first person |
| the numbers | `date`, `account` (paper or real), `entry`, `stop`, `tp1`, `tp2`, `target`, `shares`, `exits`, `exit_price`, `fees_usd`, `pnl_usd`, `pnl_r`, `result`, `reason` |

## How the numbers work

- **Exits.** `--exit PRICExSHARES` once per sale (TP1 half, TP2 half of the
  rest, the runner); a last `--exit PRICE` takes the shares left. Every share
  has to come out: no overnight holds.
- **R after costs.** 1R is shares x (entry - the PLANNED stop). pnl_r is the
  dollars after fees over that. A clean stop-out is -1R; worse than -1.05R
  means the stop filled past its price or was not at the broker: a rule
  broken, not bad luck.
- **Win.** Above +0.05R. Under -0.05R is a loss; between is breakeven, not a win.
- **The setup journal.** Your result replaces the playback as the setup's
  result, so the next ticket's risk follows YOUR record: half risk after a
  loss until half of it is won back, a quarter after two in a row (ICT Ep41);
  two losses end the day; 3 filled trades a week; ICT 2022 once a week while
  it is learning. The log prints the next ticket's ladder.
- **The week** runs Monday to Sunday (New York dates), picked by `--date` or
  today.
- **Process against outcome** (Werlein's 2x2). Each logged trade is labeled
  from `--followed` and its result: good process + profit (sustainable),
  good process + loss (normal variance), bad process + loss (the expected
  consequence), bad process + profit (the most dangerous trap: a profit
  that builds false conviction). The week counts the four and calls out
  any profit from a broken plan.
- **The win audit** (TJR D21). Every logged win prints five questions to
  answer in writing: was the bias aligned, did price reach the PD array,
  was there a real shift (MSS/BOS), were the targets at liquidity, did the
  stop go to breakeven properly.

## Steps

1. When a trade is fully closed (target, stop, TP1 then breakeven, 2 hours,
   the invalid exit, flat by 15:50), read your fills from the broker app or
   nasdaq-broker's log. Use the real fills, never the planned prices.
2. If the plan is still in `trader-us/plan.json`, run `tradelog.py log
   --from-plan --exit ...`. Otherwise give `--ticker`, `--model`, `--entry`,
   `--stop`, `--shares` yourself.
3. Ask the user for what the log cannot know, and pass it: the fill and exit
   times, the lowest price while in the trade, whether they followed the plan
   (in sentences), how they felt and why, the one thing to improve, and a
   first-person note. Ask for the improvement on a win too.
4. Read the row back: the P&L in dollars and R, the seven parts, ICT's
   measures, and every "Rule:" line (worse than -1R, plan not followed, held
   past 2 hours, filled outside the limit's window, over the guide's risk).
5. Read back the next ticket's risk from the ladder.
6. At the weekend (or when asked) run `tradelog.py week`, then the models'
   side: `nasdaq-data/journal.py week` (it ends with what each rule saved or
   cost: the setups one rule alone stopped, played out as tickets; a
   would-be loss is money the rule saved; "too few to tell" and "inside the
   noise" mean no verdict yet; `journal.py rules` for every session) and
   `/nasdaq-timemachine review`. Change a rule only on weeks of
   that report, never on one day (TJR D41). Two
   or three losing weeks in a row are a losing streak (TJR D41): audit, make
   one small tweak, back to paper until it is fixed (TJR D27).
7. Grade the decision, not the P&L: `nasdaq-playbook/UNDERSTANDING.md`
   section 12 (a good decision with a bad outcome is the cost of business; a
   bad decision with a good outcome is the dangerous one). A lesson the week
   taught goes into its section 13.

## Example

```
$ tradelog.py log --from-plan --exit 100.50x4 --exit 101.20x2 --exit 99.00 --fill-time 09:57 --exit-time 10:41 \
    --low 98.60 --followed yes --compliance "I placed the limit at 09:55 and moved the stop to breakeven at TP1" \
    --emotion calm --improve "I let the runner work" --note "I waited for my price and it came to me"
Logged 2026-12-07 TEST ICT 2022: liquidity raid: 9 shares, entry 99.00, stop 98.00, exits 100.50x4 101.20x2 99.00x3 (average 100.1556)
  P&L $10.35 after $0.05 fees (+1.15R; +1.16R before costs), WIN, paper
  1 the stock    TEST
  2 the session  AM
  3 the risk     $9.00 at the stop, 0.45% of your budget
  ...
  ICT Ep4        filled 16:57 Cairo (09:57 ET); 7 min after the setup; held 44 min; 0.40R against you before it paid; TP1 (internal liquidity) reached; the target (external) not reached
Setup journal: added to the setup journal as a ticket of ICT 2022 (trader-us/journal-models.json).
Your next ticket: x1 of the guide's risk: no open drawdown: full risk (ICT Ep41).
```

## Rules

- Log every closed trade, the losers most of all.
- Use the real fills, not the plan's prices.
- The stop in the row is the one planned before the entry. Never rewrite it
  afterwards to make a loss look smaller in R.
- One row per trade: the same setup cannot be logged twice (fix a mistake by
  editing the files by hand).
- Your own trades: long only (a cash account). The models' journal
  (journal-models.json) also keeps day.py's paper shorts, with "side": "short":
  `journal.py show` and `week` give them a line of their own ("Paper
  shorts"), and the edge gate, the ladder and the caps of a real-money ticket
  leave them out.

## What it never does

It never places, edits or cancels an order, never reads or touches the broker,
never edits or deletes a row it already wrote, and never calls a good week a
sign of a good strategy.

## Safety

- Education and tooling, not financial advice. A good week is not a prediction of the next one.
- Paper trading by default. A paper result is not a live result: real fills, slippage and nerves
  are worse.
- Nothing in this pack places an order: you enter every ticket yourself, and only after your
  explicit yes for that one order. This log only records trades that already closed.
