---
name: nasdaq-playbook
description: >-
  The study guide's rules (ICT 2022 Mentorship, TJR Boot Camp, Justin
  Werlein's Forever Model, Powell Trades) mapped onto US stocks, and today's
  rules in Cairo time (New York in brackets): a trade day or a study day
  (FOMC, CPI, PPI, NFP, holidays, early closes), the killzones, the news
  blackouts, the risk for one trade after the drawdown ladder, ICT's 20-item
  checklist with the tool's answers, Werlein's 4-question gate, and every rule
  by keyword. Use when the user asks "can I trade today", "is today a news
  day", "what are the rules", "the checklist", "the ICT model", "what does
  the guide say about SMT", "how much do I risk", or before a trade.
argument-hint: "[today | checklist | gate | rules WORD] [--date YYYY-MM-DD]"
---

# nasdaq-playbook

`PLAYBOOK.md` in this folder holds every rule, number and checklist item of
the study guide, mapped to what the tool does with it. Each rule is tagged:
**[TOOL]** the tool does it every day (the file is named), **[CHECK]** on the
pre-trade checklist, **[KNOW]** to study, **[STOCKS]** how a futures or forex
rule is applied to US stocks, **[N/A]** does not apply to stocks, and why.

`${CLAUDE_SKILL_DIR}` below is this skill's folder (where this SKILL.md lives).

```bash
python3 "${CLAUDE_SKILL_DIR}/playbook.py" today                    # trade or study day, windows, risk a trade
python3 "${CLAUDE_SKILL_DIR}/playbook.py" today --date 2026-12-11  # any day (a New York date)
python3 "${CLAUDE_SKILL_DIR}/playbook.py" checklist                # ICT's 20 items, the tool's answers marked
python3 "${CLAUDE_SKILL_DIR}/playbook.py" gate                     # Werlein's 4 questions before a trade
python3 "${CLAUDE_SKILL_DIR}/playbook.py" rules smt                # every rule that mentions a word
python3 "${CLAUDE_SKILL_DIR}/playbook.py" rules                    # the whole playbook
```

The journal, the news days and the backtest live in `nasdaq-data`:

```bash
python3 "${CLAUDE_SKILL_DIR}/../nasdaq-data/journal.py" ladder     # today's risk: full, half or a quarter
python3 "${CLAUDE_SKILL_DIR}/../nasdaq-data/journal.py" gate       # each model's paper record, PAPER or not
python3 "${CLAUDE_SKILL_DIR}/../nasdaq-data/journal.py" week       # the weekend review
python3 "${CLAUDE_SKILL_DIR}/../nasdaq-data/journal.py" note --emotion calm --cause "-" --improve "wait for the close"
python3 "${CLAUDE_SKILL_DIR}/../nasdaq-data/newsday.py" week       # this week's trade and study days
python3 "${CLAUDE_SKILL_DIR}/../nasdaq-data/modeltest.py" --top 300 --interval 1m   # the four models on past days
```

## The four models day.py trades

All four teach one engine: sweep resting liquidity, confirm a shift with a
displacement, enter on the retracement into the gap it left, stop beyond the
sweep, target the opposite liquidity. The tool trades them long only (a cash
account never sizes a short).

| Model | Window (Cairo, New York) | Trigger | Stop | Min R:R |
| --- | --- | --- | --- | --- |
| ICT 2022 | 16:30-18:00 (09:30-11:00), 20:30-22:30 (13:30-15:30) | a raid + MSS + FVG at or under 50% | under the swept low | 2 |
| TJR | the first 1.5 hours | a sweep + a 5m body-close BOS or iFVG + the retest | the sweep plus a buffer | 1.5 |
| Werlein | the AM | SMT with QQQ or SPY + CISD or iFVG | the protected swing | 2 |
| Powell 10 AM | 17:00-18:00 (10:00-11:00) | a push under 10:00, two 1m closes back above | the manipulation wick | 3 |

Every setup needs 3 confluences, the model's R:R, a stop wide enough that
costs eat at most 0.25R (ICT Ep24), a daily bias not against it and a clean
chart (the Rattlesnake Rule). Lunch, 19:00-20:00 Cairo (12:00-13:00 ET), has
no new entries; none after 22:30 Cairo (15:30 ET); flat by 22:50 Cairo
(15:50 ET). An hour earlier in the 6-hour weeks: the tool prints the right
clock.

## Trade days and study days

- FOMC, CPI, PPI and NFP days are STUDY days: the tool finds and journals the
  setups but prints no ticket (TJR D19, ICT Ep23 and Ep37, Powell).
- NFP week: Monday to Wednesday only; never the day before the jobs report.
- Other Red/Orange releases: no new entry from 5 minutes before to 30 after,
  at half size. Yellow is ignored.
- US bank holidays with the market open: no trading. The day before a
  holiday: half size. An early close: the AM only, half size.
- A blank day trades only stocks with their own catalyst, at half size.

## Risk and exits

- One trade risks `max_loss_per_trade_usd` times the drawdown ladder (half
  after a loss, a quarter after two in a row) times the day's news size.
  `playbook.py today` prints the number and compares it with the guide: ICT
  1% of the account at most (0.25-0.5% while learning), TJR 1-3%, Werlein
  1-2%. The tool never changes the user's numbers by itself.
- Half off at the first target with the stop to breakeven; at 50% of the way
  the stop moves 25% closer, at 75% to breakeven; out after 2 hours or at
  the flat-by time. Nothing is held overnight.
- Two losses end the day, 3 minutes between trades, the PM on paper when the
  AM won, one ticket at a time.

## The 5-minute rule

A limit ticket comes at least 5 minutes before it may fill (place it at the
time the ticket says). A touch of the entry before then is LATE: skip it,
never chase. Every action after the fill gets a 5-minute warning too.

## How to answer

Run `playbook.py today` before any trading talk, say whether it is a trade
day or a study day and why, and give the times as the tool prints them
("16:30 Cairo (09:30 ET)"). For a rule, run `rules WORD` and quote it with
its source (episode or day). Before a ticket, walk the user through
`checklist` and `gate`: four yes answers, or no trade.

Not financial advice. Every ticket is PAPER until the paper journal shows an
edge (`journal.py gate`); going live is the user's own decision in their own
config. Nothing here places an order: never connect to a broker, never ask
for logins, passwords, PINs or account details; every order is a ticket the
user types in by hand after an explicit yes. No options, margin borrowing,
short selling or leverage.
