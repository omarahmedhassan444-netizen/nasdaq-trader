# NASDAQ Trader

13 Claude skills for day trading US stocks from Egypt: every day-tradable
stock on NASDAQ, NYSE, NYSE American and Cboe, watched live for the study
guide's four setups (ICT 2022 Mentorship, TJR Boot Camp, Justin Werlein's
Forever Model, Powell Trades' 10 AM model), with the guide's news days, risk
ladder, exits and journal built in. Also: real-time charts, a Stocks in Play
scanner, news and SEC filings, insider trades, earnings, an entry timer with a
5-minute warning, an exit planner, a time machine that replays 10,000
sessions, a risk check, a position sizer, order tickets you enter by hand,
alerts on your phone, and the whole guide as a searchable playbook.

**Every time is Cairo time.** The US market runs on New York time; every tool
prints Cairo time first and New York in brackets: `16:35 Cairo (09:35 ET)`.
The tools know both countries' clock changes, so you never do the arithmetic
(see [Your day in Cairo time](#your-day-in-cairo-time)).

**Its own project.** It shares no files, folders or settings with any other
tool. Your files go to `trader-us/` in the folder you run it from.

**Real-time data, free.** TradingView sends US stocks real-time without a
login (the Cboe One feed). Every chart and quote still carries the delay
TradingView reports; if it ever reports one, every tool says "N min late".
The price in your broker app is the one that fills: check it before you act.

**Nothing here places an order.** It never connects to a broker and never
asks for a login, password, PIN, card or account number. Every order is a
ticket you type into your own broker app, after `/nasdaq-risk` passes it and
you say "yes" to that one ticket. Paper trading is the default, and a paper
edge gate keeps it that way until the paper journal shows an edge.

**Every action gets a 5-minute warning.** GET READY at 16:30 Cairo before the
16:35 picks; a limit ticket comes 5 minutes before you may place it; a warning
5 minutes before each cancel, before the 2-hour hold limit and before the
22:50 flat-by; alerts when the stop moves up. A setup that came without a
heads-up is LATE: skip it, never chase.

## Your day in Cairo time

| | New York (ET) | Cairo, most of the year | Cairo, the 6-hour weeks |
| --- | --- | --- | --- |
| pre-market opens | 04:00 | 11:00 | 10:00 |
| start `day.py` by | 09:25 | 16:25 | 15:25 |
| the open, GET READY | 09:30 | **16:30** | **15:30** |
| the stocks in play are picked | 09:35 | **16:35** | **15:35** |
| the AM window: ICT, TJR (first 1.5 hours), Werlein | 09:30-11:00 | **16:30-18:00** | **15:30-17:00** |
| Powell's 10 AM model | 10:00-11:00 | **17:00-18:00** | **16:00-17:00** |
| lunch: no new entries | 12:00-13:00 | 19:00-20:00 | 18:00-19:00 |
| the ICT PM window | 13:30-15:30 | **20:30-22:30** | **19:30-21:30** |
| no new entries after | 15:30 | **22:30** | **21:30** |
| flat by: sell what is still open | 15:50 | **22:50** | **21:50** |
| the close | 16:00 | 23:00 | 22:00 |
| early-close days: the close (AM only, flat by 12:50 ET) | 13:00 | 20:00 | (none fall then) |

Cairo is 7 hours ahead of New York, except in two short stretches when one
country has changed its clocks and the other has not: from the US change
(second Sunday of March) to Egypt's (last Friday of April), and from Egypt's
return (last Thursday of October) to the US return (first Sunday of
November). In 2027: March 15 to April 29, and October 29 to November 5.
`python3 nasdaq-data/us_data.py calendar` lists them for this year and next.

When you type a time, New York time is the default (the market's rules are
written in it); add the word Cairo to give Cairo time:

```bash
python3 nasdaq-alerts/alerts.py add --at "22:45 Cairo" --label "check the trade"
python3 nasdaq-scanner/scan.py sip --now "2026-12-07 16:40 Cairo"
```

## Install

As a plugin, in Claude Code:

```
/plugin marketplace add omarahmedhassan444-netizen/nasdaq-trader
/plugin install nasdaq-trader@nasdaq-trader
```

In the Claude app (and Claude Code on the web): download `nasdaq-trader.skill`
(make it with `python3 nasdaq-data/make_skill.py`), then in the app open
Settings, Capabilities, Skills and upload it. It is the whole pack as one skill:
ask "is the US market open?" or "what's in play?" and Claude runs the tools.
Allow the domains below for code execution in the same settings. A chat cannot
keep `day.py` running for the whole session: for the live day, run it on your
computer.

Or clone it and run it from its folder:

```bash
git clone https://github.com/omarahmedhassan444-netizen/nasdaq-trader.git
cd nasdaq-trader
pip install websocket-client
```

Then once, from the folder you will run it in (your files go to `trader-us/`
there; set `NASDAQ_TRADER_DIR` to put them elsewhere):

```bash
python3 nasdaq-data/us_data.py setup
```

It makes `trader-us/config.json` from `nasdaq-budget/config.example.json`
(paper, $25,000 budget, $100 max loss a trade, $300 a day) and never
overwrites yours. Set the budget and the max loss to your own.

Python 3.8 or newer. The network must reach `data.tradingview.com`,
`scanner.tradingview.com`, `news-headlines.tradingview.com`, `www.sec.gov`
and `data.sec.gov` (and `ntfy.sh` for phone alerts).

## The whole day in one command

```bash
python3 nasdaq-data/day.py
```

Start it before 16:30 Cairo (15:30 in the 6-hour weeks) and leave the window
open (on a Mac, launchd can start it at 15:00 Cairo every weekday). What it
does, in order:

1. **The day's rules.** The news calendar (Red and Orange US events only)
   decides a trade day or a study day: FOMC, CPI, PPI and NFP days are STUDY
   days (the setups are found and journaled, no ticket). Other releases block
   entries from 5 minutes before to 30 after, at half size. It prints the
   risk for one trade after the drawdown ladder and each model's edge gate.
2. **The universe.** Every common stock on NASDAQ, NYSE, NYSE American and
   Cboe at $5 or more with $20M or more traded a day (about 1,750 stocks),
   with today's trading halts and earnings dates.
3. **The context.** SPY, QQQ, DIA and IWM daily bias, the dollar index, and
   the NQ and ES futures overnight.
4. **GET READY** at 16:30 Cairo. At 16:35 Cairo the 20 stocks with the
   highest opening-range volume against their own average (1.5x or more,
   no earnings today, not halted) become the watchlist. Each gets its daily
   bias, its map (old highs and lows, gaps, order blocks) and its catalyst.
5. **Every minute** until 22:30 Cairo it reads their 1-minute bars (and QQQ
   or SPY for SMT) and runs the four models. A setup that passes every rule
   becomes a ticket: size, risk check, the ticket to type in by hand.
6. **The trade is managed the guide's way**, each step an alert on the Mac
   and the phone: place the limit, cancel it if unfilled, half off at the
   first target with the stop to breakeven, the stop up at 50% and 75% of
   the way, out after 2 hours, flat by 22:50 Cairo.
7. **After the close** every setup (taken, skipped and study) is played out
   on the day's bars and journaled per model, with ICT's measures.

What it prints (a replay of 2026-12-07 with the example config):

```
NASDAQ day.py  Mon 2026-12-07  16:20 Cairo (09:20 ET)  PAPER
Risk a trade today: $100.00 x0.5 = $50.00 (no open drawdown: full risk; news size x0.5).
Edge gate TJR: shut, PAPER: 0 filled trades over 0 sessions (needs 30 over 10).
16:30 Cairo  GET READY  At 16:35 Cairo (09:35 ET) the stocks in play are picked and the models start watching them.
16:35 Cairo  5 stocks had a complete opening range; 4 in play for the models (opening-range RVOL >= 1.5x, highest first):
17:40 Cairo  SETUP  JD TJR model 3 (sweep + BOS + FVG): entry $26.14, stop $26.06, target $26.32 (1:2.2), grade A.
TICKET  TJR model 3 (sweep + BOS + FVG): BUY LIMIT 464 JD at $26.14, bracket stop $26.06, take-profit $26.32
(the 16:55 Cairo (09:55 ET) swing high), 1:2.2. Place it at 17:45 Cairo (10:45 ET), not before (the 5-minute
heads-up), unless JD has come back to $26.14 by then: then skip it, never chase. Cancel it at 18:00 Cairo
(11:00 ET) if it has not filled.
17:45 Cairo  ALERT  Place the BUY LIMIT 464 JD at $26.14 now: bracket stop $26.06, take-profit $26.32.
18:20 Cairo  ALERT  JD hit the stop $26.06: you are out (the bracket's stop sells it).
22:20 Cairo  SETUP  MGNI ICT 2022 liquidity raid: entry $29.85, stop $29.56, target $30.84 (1:3.4), grade A+.
No ticket: 1 trade today already (trades_per_day; TJR D21: 1 a day).
```

The models and the rules behind each line are in
[`nasdaq-playbook/PLAYBOOK.md`](nasdaq-playbook/PLAYBOOK.md). The older rule,
the Stocks in Play opening-range breakout with a buy stop, still runs as a
paper shadow every day and as its own engine:

```bash
python3 nasdaq-data/day.py --engine orb      # the opening-range breakout day
python3 nasdaq-data/day.py --study           # a study day on purpose: setups, no tickets
```

## The study guide, as rules

The guide's educators teach on index futures and forex; this pack applies
the same price action to US stocks, long only, from a cash account.

| Model | Window (Cairo, New York) | Trigger | Stop | Min R:R |
| --- | --- | --- | --- | --- |
| ICT 2022 | 16:30-18:00 (09:30-11:00), 20:30-22:30 (13:30-15:30) | a liquidity raid + MSS + FVG at or under 50% | under the swept low | 2 |
| TJR | the first 1.5 hours | a sweep + a 5-minute body-close BOS or iFVG + the retest | the sweep plus a buffer | 1.5 |
| Werlein | the AM | SMT with QQQ or SPY + CISD or iFVG | the protected swing | 2 |
| Powell 10 AM | 17:00-18:00 (10:00-11:00) | a push under 10:00, two 1-minute closes back above | the manipulation wick | 3 |

- Every setup needs 3 confluences, the model's R:R, a stop wide enough that
  the spread, slippage and fees cost at most 0.25R (ICT Ep24), a daily bias
  not against it, and a clean chart (ICT's Rattlesnake Rule).
- Risk: your max loss a trade, times the drawdown ladder (half after a
  loss, a quarter after two in a row), times the day's news size. Two
  losses end the day, 3 minutes between trades, one filled trade a day by
  default (TJR D21), the PM on paper when the AM won.
- Each model has its own edge gate: its tickets stay PAPER until its own
  record shows 30 filled trades over 10 sessions with an average R after
  costs above zero by more than one standard error.

```bash
python3 nasdaq-playbook/playbook.py today       # trade or study day, windows in Cairo time, risk a trade
python3 nasdaq-playbook/playbook.py checklist   # ICT's 20 items, the tool's answers marked
python3 nasdaq-playbook/playbook.py gate        # Werlein's 4 questions before a trade
python3 nasdaq-playbook/playbook.py rules smt   # every rule that mentions a word
python3 nasdaq-data/newsday.py week             # this week's trade and study days
python3 nasdaq-data/journal.py ladder           # today's risk: full, half or a quarter
python3 nasdaq-data/journal.py gate             # each model's paper record
python3 nasdaq-data/journal.py week             # the weekend review
```

**Your risk against the guide.** ICT risks 1% of the account at most (0.25%
to 0.5% while learning), TJR 1-3%, Werlein 1-2%. A $50 max loss on a $2,000
budget is 2.5%. `playbook.py today` prints this comparison every day; the
tool never changes your numbers by itself (set `max_loss_per_trade_usd` to
20 for 1%).

## Do the models work? The backtest

```bash
python3 nasdaq-data/modeltest.py --top 300 --interval 1m
```

The four models exactly as `day.py` runs them (the 20-stock watchlist, the
5-minute heads-up, the costs rule, the caps), on 1-minute bars of the 300
most traded US stocks, 13 sessions from 2026-11-19 to 2026-12-08, with fees
and slippage:

| | setups that passed the rules | filled (with the heads-up) | win rate | average R | total R |
| --- | --- | --- | --- | --- | --- |
| ICT 2022 | 27 | 3 | 33% | +0.24R | +0.73R |
| TJR | 16 | 5 | 60% | +0.50R | +2.51R |
| Werlein | 30 | 2 | 50% | +0.55R | +1.09R |
| Powell 10 AM | 0 | 0 | | | |
| **day.py's tickets (trade days, the caps)** | | **3** | **33%** | **+0.17R** (SE 1.36) | **+0.51R** |

**Three trades mean nothing yet.** The average is well within one standard
error of zero, 13 sessions are one market regime, and today's most traded
stocks are a survivor list. A run that left out the stocks with a red
opening range showed +0.37R on 6 tickets: a few stocks more or less change
the answer. Most setups never fill in time: 31 of the 73 came back to the
entry during the 5-minute heads-up (LATE, skipped; 23 of them Werlein's) and
29 ran to the target before the limit filled. Of the 6,045 setups the models
found, 4,864 had a stop too tight for a stock's costs. That is why every
model starts on PAPER behind its own gate.

## Does the opening-range rule work? Its backtest

```bash
python3 nasdaq-data/backtest.py
```

The opening-range rule (`nasdaq-data/rule.py`, `day.py --engine orb`) on the
300 most traded NASDAQ stocks, 64 sessions from 2026-09-08 to 2026-12-07, with fees (0.003% a side)
and slippage (0.05% a side):

| version | filled trades | worst-case fill | on bar closes |
| --- | --- | --- | --- |
| **the rule: top 20, RVOL >= 1x, 5-minute range, 3R target** | 887 | **-0.063R** (win 41.9%) | -0.054R (win 42.2%) |
| top 5, RVOL >= 2x | 228 | -0.124R | -0.106R |
| no target, hold to 22:50 Cairo | 887 | -0.053R | -0.053R |
| 15-minute range | 819 | -0.113R | -0.108R |

**It lost money after costs.** No version tried made money: on 15-minute bars
the answer flipped with the fill assumption (+0.19R to -0.85R a trade), so the
rule was tested on 5-minute bars; daily bars of the same pool lost on average
both overnight and open-to-close. These are months of 5-minute bars, one
market regime, and today's most traded stocks (survivorship). That is why
paper is the default and why the gate exists:

```bash
python3 nasdaq-data/paper.py score     # the paper record against the backtest
python3 nasdaq-data/paper.py gate      # LOCKED until 30+ trades over 10+ sessions, positive after one standard error
```

## The thirteen

| skill | what it does |
| --- | --- |
| `/nasdaq-data` | US data, the calendar in Cairo time, `day.py`, the news days, the journal, the backtests and the gates |
| `/nasdaq-scanner` | pre-market movers, the Stocks in Play at 16:35 Cairo, daily setups |
| `/nasdaq-news` | headlines and SEC filings that are new since you last looked |
| `/nasdaq-entry` | the buy stop: in play or not, PLACE THE BUY STOP, TRIGGERED, LATE |
| `/nasdaq-exit` | the stop, the 3R target and the 22:50 Cairo flat-by |
| `/nasdaq-timemachine` | 10,000 replays of the rest of the session from the stock's own bars |
| `/nasdaq-budget` | shares from your max loss, capped by position, order and cash |
| `/nasdaq-risk` | PASS or BLOCK: stop, losses, time window, T+1, PDT, earnings |
| `/nasdaq-broker` | the ticket you type into your broker app, and your yes |
| `/nasdaq-alerts` | the market clock in Cairo time, price and time alerts, Mac and phone |
| `/nasdaq-analyst` | the quarters, the estimates, the surprises, the next report |
| `/nasdaq-insiders` | Form 4, Form 144 and 13D/13G: who bought, who sold, who plans to |
| `/nasdaq-playbook` | the study guide's rules on US stocks: today's rules, the checklist, the gate, any rule by keyword |

## How to use it

- "Start my trading day": run `day.py` in your own terminal before 16:30 Cairo.
- "Can I trade today?": `/nasdaq-playbook today`. "What does the guide say
  about order blocks?": `/nasdaq-playbook rules order block`.
- "Is the US market open?": `/nasdaq-alerts clock`.
- "What's in play?" after 16:35 Cairo: `/nasdaq-scanner sip`.
- One stock by hand: `/nasdaq-entry MGNI`, then `/nasdaq-exit`,
  `/nasdaq-timemachine`, `/nasdaq-budget`, `/nasdaq-risk`, `/nasdaq-broker`.
- "Any news on my stocks?": `/nasdaq-news`. "Are insiders buying?":
  `/nasdaq-insiders`. "How were the earnings?": `/nasdaq-analyst`.
- Phone alerts: `python3 nasdaq-alerts/alerts.py notify-setup`, then
  subscribe to the topic in the free ntfy app.

## Keeping it up to date

```bash
python3 nasdaq-data/update.py
```

It downloads this repository and copies its own files only (the `nasdaq-*`
skills, `tests/`, `.claude-plugin/`, this README, the license): never
`trader-us/`, and nothing outside this folder. If you use the skill in the
Claude app, run `python3 nasdaq-data/make_skill.py` after an update and upload
the new `nasdaq-trader.skill` in its place.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

Offline, on real files from 2026-12-07 and 2026-12-08: five stocks' bars
(MGNI was the top stock in play that day), MGNI's SEC filings and Form 4/144
documents, headlines and CareDx's fundamentals. The Cairo and New York clock
rules are checked against the time zone database for every half hour from
2015 to 2030.

## Fine print

- This is not financial advice. It is software that reads public data and does
  arithmetic. Most people who day trade lose money; the opening-range rule
  lost money after costs in its backtest, and the guide's models have too
  few trades to show an edge yet.
- The study guide's educators guarantee nothing: TJR LLC does not track
  student performance or guarantee profits, and Werlein said (in a video
  re-uploaded in February 2026) that he was not profitable live.
- Paper trading by default. Going live is your decision, in your own config,
  and the edge gate has to be open too (`require_paper_edge`).
- No options, margin borrowing, short selling or leverage.
- US rules the risk check keeps: a cash account buys only with settled cash
  (T+1); the $25,000 pattern-day-trader rule ended on June 4, 2026, but
  brokers may keep it until October 20, 2027 (`broker_enforces_pdt`); no day
  trade on an earnings day.
- A limit buy fills at its price or better, or not at all; a buy stop becomes a
  market order when it triggers and can fill above its price; a stop-loss can
  fill below. A gap or a halt can skip all of them.
- Egypt's clock rule built in: summer time (UTC+3) from the last Friday of
  April to the last Thursday of October, as since 2023. If Egypt changes it,
  `update.py` brings the fix.
- The SEC asks programs to name a contact: a generic name is sent unless you
  set `sec_user_agent`. Your email is never sent anywhere.

## Files

```
nasdaq-trader/
  .claude-plugin/              plugin.json and marketplace.json: the nasdaq-trader plugin
  nasdaq-data/                 us_data.py, pool.py, day.py, update.py, make_skill.py (the Claude app skill),
                               ict.py (price action), bias.py (the daily bias), models.py (the four models),
                               newsday.py (news days), journal.py (journal, ladder, gates), modeltest.py,
                               rule.py, backtest.py, paper.py (the opening-range rule), calendar.json, econ.json
  nasdaq-playbook/             PLAYBOOK.md (every rule of the study guide) and playbook.py
  nasdaq-*/                    one folder per skill: SKILL.md and its tool
  tests/                       unittest suite + offline fixtures
  trader-us/                   your config, plans, orders, journals, state (git-ignored)
```
