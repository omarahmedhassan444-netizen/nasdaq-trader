---
name: nasdaq-playbook
description: >-
  The study guide's rules (ICT 2022 Mentorship, TJR Boot Camp, Justin
  Werlein's Forever Model, Powell Trades) mapped onto US stocks, and today's
  rules in Cairo time (New York in brackets): a trade day or a study day
  (FOMC, CPI, PPI, NFP, holidays, early closes), the killzones, the news
  blackouts, the risk for one trade after the drawdown ladder, ICT's 20-item
  checklist with the tool's answers, Werlein's 4-question gate, every rule
  by keyword, and why each rule exists (UNDERSTANDING.md, to read a day as
  a story). guide.pine draws the rules on TradingView candles: the windows,
  the PO3 opens, the levels, the gaps, the news blackouts and the ticket. Use
  when the user asks "can I trade today", "is today a news day", "what are
  the rules", "the checklist", "the ICT model", "what does the guide say
  about SMT", "how much do I risk", "show the rules on my chart", "why
  was there no trade", "why does the guide do this", "review my day", or
  before a trade.
argument-hint: "[today | checklist | gate | rules WORD | why WORD] [--date YYYY-MM-DD]"
---

# nasdaq-playbook

`PLAYBOOK.md` in this folder holds every rule, number and checklist item of
the study guide, mapped to what the tool does with it. `UNDERSTANDING.md`
holds why: read it before you judge a setup, explain a trade or a day with
no trade, or review a day or a week. Each rule is tagged:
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
python3 "${CLAUDE_SKILL_DIR}/playbook.py" why sweep                # why: the paragraphs about one idea
python3 "${CLAUDE_SKILL_DIR}/playbook.py" why                      # the whole of UNDERSTANDING.md
```

## Understanding, not just rules

`${CLAUDE_SKILL_DIR}/UNDERSTANDING.md` explains the guide:

- the one idea under all four educators: price moves to where the orders
  are;
- every setup as a story in three acts: the draw, the manipulation, the
  proof and the delivery;
- why time, news, liquidity and each PD array matter;
- what really changes on a US stock;
- why the risk rules are what they are;
- where the four educators disagree;
- how these methods lose, and how to judge what no rule covers;
- how to read a day as a story, and the lessons of this tool's own days.

Read it before you judge a setup, explain why there was or was not a
trade, review a day or a week, or answer a situation no rule names. One
rule bounds it: **understanding may only make a decision more careful,
never less**. A setup that passes every rule can still be skipped when its
story is wrong (say why; journal it as skipped). A setup that fails a rule
is never taken because it "looks right". When a review teaches something
new, add it to section 13 of UNDERSTANDING.md.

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
sweep, target the opposite liquidity. The tool trades them long, and on a
bearish daily short on PAPER only (a cash account cannot short; the same
models run on the chart's mirror, so every rule is the same).

| Model | Window (Cairo, New York) | Trigger | Stop | Min R:R |
| --- | --- | --- | --- | --- |
| ICT 2022 | 16:30-18:00 (09:30-11:00), 20:30-22:30 (13:30-15:30) | a raid + MSS + FVG at or under 50% | under the swept low | 2 |
| TJR | the first 1.5 hours | a sweep + a 5m body-close BOS or iFVG + the retest | the sweep plus a buffer | 1.5 |
| Werlein | the AM | SMT with QQQ or SPY + CISD or iFVG | the protected swing | 2 |
| Powell 10 AM | 17:00-18:00 (10:00-11:00) | a push under 10:00, two 1m closes and the 10:05 5m close back above | the manipulation wick | 4 |

Every setup needs 3 confluences, the model's R:R, a stop wide enough that
costs eat at most 0.25R (ICT Ep24), a daily bias not against it (and no
falling weekly), a clean chart (the Rattlesnake Rule), a dollar index not
rising (flat needs the indexes risk-on), the manipulation under the 04:00
pre-market open, the 08:30 or the 10:00 open, no rally straight off the
04:00 or 10:00 open with no lower wick (Powell's no-wick rule), one of
Werlein's four reasons a market moves, no Seek & Destroy day, and after a
release TJR's fraction rule (bad for the dollar is a confluence; good for it
counts against). TJR also skips a long when the 4H's last break of
structure was down (D34). ICT 2022's entry must sit inside its opening range
(Ep10: the open plus its distance to the Judas low), its limit goes live by
17:45 Cairo (10:45 ET, Ep17), and it ignores the released numbers (Ep17).
Werlein's SMT must show on the 5- or 15-minute chart too, and his target
must not be past the all-time high. Powell's confirmations read the
5-minute candle (October 2026). The 1H and 4H charts (built from 16 sessions of
5-minute bars) add their swing highs and lows as liquidity and their
untouched bullish FVGs and order blocks as tap zones (ICT Ep12, Ep40).
Lunch, 19:00-20:00 Cairo (12:00-13:00 ET), has no new entries, and an open
ICT 2022 trade still short of TP1 sells half at 19:00 and goes to breakeven
(ICT Ep16, Ep31); on a mid-range day the final target is nearby session
liquidity (ICT Ep7); none after 22:30 Cairo (15:30 ET); flat by 22:50 Cairo
(15:50 ET).
An hour earlier in the 6-hour weeks: the tool prints the right clock.
`PLAYBOOK.md` Parts 6 and 7 list every rule of the consolidated reference and
of the episode-by-episode inspection, with its setting in `models_settings`.

## Trade days and study days

- FOMC, CPI, PPI and NFP days are STUDY days: the tool finds and journals the
  setups but prints no ticket (TJR D19, ICT Ep23 and Ep37, Powell).
- The Fed Chair's speech and testimony days are STUDY days too (TJR D25);
  the Vice Chair and the governors are a blackout around their minute.
- NFP week: Monday to Wednesday only; never the day before the jobs report.
- Other Red/Orange releases: no new entry from 5 minutes before to 30 after,
  at half size. Yellow is ignored; Gray is shown with no rule of its own.
- The calendar is Forex Factory's (or TradingView's) and the official ones:
  the Fed's FOMC page and calendar, the BEA, the Census Bureau and the BLS
  (`nasdaq-data/official.py`). After a release the tool reads the number
  against its forecast: TJR's fraction rule (D19).
- US bank holidays with the market open: no trading. The day before a
  holiday: half size. An early close: the AM only, half size.
- A blank day trades only stocks with their own catalyst, at half size.

## Risk and exits

- One trade risks `max_loss_per_trade_usd` times the drawdown ladder (half
  after a loss, a quarter after two in a row) times the day's news size.
  `playbook.py today` prints the number and compares it with the guide: ICT
  1% of the account at most (0.25-0.5% while learning), TJR 1-3%, Werlein
  1-2%. The tool never changes the user's numbers by itself.
- Each model is managed its own way: ICT 2022 half off at TP1 with the stop
  to breakeven, and the ladder (at 50% of the way the stop moves 25% closer,
  at 75% to breakeven); TJR half off at TP1, breakeven, out on an opposing
  15-minute BOS; Werlein breakeven at TP1, trail only behind fresh
  displacement; Powell one full target (no partials), breakeven once the
  leg's high breaks. All: out after 2 hours or at the flat-by time. Nothing
  is held overnight.
- Two losses end the day, 3 minutes between trades, the PM on paper when the
  AM won, one ticket at a time.

## The rules on the candles (guide.pine)

`guide.pine` in this folder is a TradingView indicator (Pine Script v6) that
draws the guide's rules with the tool's own settings:

- the windows (AM, Powell's 10:00-11:00, Werlein's 09:45-09:50 macro, lunch,
  the PM, no entries after 15:30 ET, flat by 15:50 ET) and each news blackout;
- the PO3 opens (04:00 pre-market, 08:30, 09:30, 10:00) with their state:
  manipulated under (the buying condition), no lower wick yet (no long above
  it), untouched above (a magnet);
- yesterday's high, low and close, the 3-day range, last week's high and low,
  the pre-market range, the lunch low, the day's 50% (premium and discount);
- fair value gaps with their 50% line until a close through them (iFVG),
  today's and this week's opening gaps, relative equal highs and lows, sweeps;
- the ticket (entry, stop, TP1, TP2, target) and a table: the time in Cairo
  (New York), the window, the news, the opens, Seek & Destroy, the dollar.

To add it: on tradingview.com open a chart, the Pine Editor, paste the whole
file, Save, "Add to chart"; 1-minute candles with extended hours on. Its
**News times** box takes the line `day.py` and `nasdaq-news` print (e.g.
`14:00/30,14:30/30`); its **Ticket** box the line each ticket ends with
(e.g. `373.36/369.99/385.85/377.57`). Every ticket, plan and alert carries
the stock's chart link. The tool decides; the indicator shows why. If
TradingView reports a compile error, ask the user to paste it.

## The 5-minute rule

A limit ticket comes at least 5 minutes before it may fill (place it at the
time the ticket says). A touch of the entry before then is LATE: skip it,
never chase. Every action after the fill gets a 5-minute warning too.

## How to answer

Run `playbook.py today` before any trading talk, say whether it is a trade
day or a study day and why, and give the times as the tool prints them
("16:30 Cairo (09:30 ET)"). For a rule, run `rules WORD` and quote it with
its source (episode or day); for why it exists, `why WORD`. To explain a
setup or a day, tell it as the story in UNDERSTANDING.md (the draw, the
manipulation, the proof, the delivery) and name the chapter that was
missing when there was no trade. Before a ticket, walk the user through
`checklist` and `gate`: four yes answers, or no trade.

Not financial advice. Every ticket is PAPER until the paper journal shows an
edge (`journal.py gate`); going live is the user's own decision in their own
config. Nothing here places an order: never connect to a broker, never ask
for logins, passwords, PINs or account details; every order is a ticket the
user types in by hand after an explicit yes. No options, margin borrowing,
short selling or leverage.
