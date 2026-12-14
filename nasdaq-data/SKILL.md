---
name: nasdaq-data
description: >-
  NASDAQ Data and the whole US trading day. Every nasdaq tool's US market
  data: TradingView prices (1-minute to weekly bars), quotes and
  fundamentals, the US session calendar in Cairo time (New York in
  brackets, NYSE holidays, early closes), the screener, SEC EDGAR and the
  Fed's, BEA's and Census Bureau's release calendars. Runs the whole day in
  one command (day.py: every day-tradable US stock, the news-day rules,
  the guide's risk, the FOCUS stock at 16:35 Cairo, the four models
  every minute, BUY LIMIT tickets with the 5-minute heads-up and a
  TradingView chart link, alerts, the journal), the models' backtest, the
  setup journal, the drawdown ladder and each model's edge gate. Use when
  the user asks "is the market open", "start my trading day", "run
  day.py", "is today a news day", "when is the next FOMC", "what did CPI
  come in at", "do the models work", "how is paper doing", "is real money
  unlocked", "get me AAPL's price", or when another nasdaq skill needs
  data and something looks wrong.
argument-hint: "[setup | status | chart TICKER | quote TICKER | universe | calendar] or day.py / newsday.py / official.py / journal.py / modeltest.py"
---

# nasdaq-data

Every other nasdaq skill imports `us_data.py` from this folder. All price
fetching goes through it, so there is one place that knows the US calendar,
New York time, Cairo time, both countries' daylight saving and the data's delay.

**Cairo time.** The user lives in Egypt. Every tool prints Cairo time first and
New York time in brackets: `16:35 Cairo (09:35 ET)`. Say times to the user the
same way, Cairo first. Cairo is 7 hours ahead of New York, but only 6 from the
second Sunday of March to Egypt's last Friday of April and from Egypt's last
Thursday of October to the first Sunday of November: never add 7 in your head,
copy the time the tool printed. `us_data.py calendar` lists the 6-hour weeks.
Typed times (`--now`, `--at`) are New York time unless they end in "Cairo":
`--now "2026-12-07 16:36 Cairo"`. The JSON files keep New York times.

`${CLAUDE_SKILL_DIR}` below is this skill's folder (where this SKILL.md lives).
Run everything from the nasdaq-trader folder: the user's own files (config,
plans, logs, journals) live in `trader-us/` there (set `NASDAQ_TRADER_DIR` to
put them elsewhere). This pack is its own project and touches nothing else.

```bash
python3 "${CLAUDE_SKILL_DIR}/us_data.py" setup                     # first time: trader-us/config.json (paper, safe limits)
python3 "${CLAUDE_SKILL_DIR}/us_data.py" status                    # open or closed in Cairo time, minutes left, the delay
python3 "${CLAUDE_SKILL_DIR}/us_data.py" chart NET --interval 5m --bars 60
python3 "${CLAUDE_SKILL_DIR}/us_data.py" chart AAPL NYSE:IBM --interval 1d --bars 30
python3 "${CLAUDE_SKILL_DIR}/us_data.py" quote NET                 # last price, pre-market, next earnings date
python3 "${CLAUDE_SKILL_DIR}/us_data.py" universe --top 40         # US stocks (NASDAQ, NYSE, NYSE American, Cboe), most traded first
python3 "${CLAUDE_SKILL_DIR}/us_data.py" calendar                  # holidays, early closes, the 6-hour weeks (open 15:30 Cairo)
```

Needs one package: `pip install websocket-client`. Everything else is the
standard library. Python 3.8 or newer.

## The whole day in one command (day.py)

```bash
python3 "${CLAUDE_SKILL_DIR}/day.py"                  # start before 16:30 Cairo (15:30 in the 6-hour weeks), leave it open
python3 "${CLAUDE_SKILL_DIR}/day.py" --study          # a study day on purpose: setups journaled, no tickets
python3 "${CLAUDE_SKILL_DIR}/day.py" --models tjr,ict2022   # only some of the four models
python3 "${CLAUDE_SKILL_DIR}/day.py" --offline DIR --now "2026-12-07 09:20"   # replay a saved day
```

Other flags: `--watch N` (stocks in play watched, 20), `--watch-rvol X` (1.5),
`--trades N` (filled trades a day), `--limit N` (the N most traded stocks),
`--models-journal PATH`, `--no-journal`, `--config`, `--notify` (on a replay).

It trades only the study guide's four setups (ICT 2022, TJR's model 4,
Werlein's Forever Model, Powell's 10 AM model; `nasdaq-playbook/PLAYBOOK.md`
has every rule), long, with a BUY LIMIT the user places by hand:

1. The day's rules (`newsday.py`): CPI, PPI, NFP and FOMC days, the day before
   CPI, PPI and NFP, NFP week after Wednesday, US bank holidays, the Friday
   before a Monday holiday and days without Red/Orange news are STUDY days
   (setups found and journaled, no ticket). Other Red/Orange releases block
   new entries from 5 minutes before to 30 after, at half size; a resting
   limit is cancelled before the blackout starts. The official calendars
   (`official.py`: the Fed's FOMC page and calendar, the BEA, the Census
   Bureau) fill every day past the live calendar's two weeks. After each
   release day.py reads the number against its forecast (TJR D19's fraction
   rule): bad for USD = stocks up, a confluence for a long; good for USD =
   stocks down, shown against it. All session: the Fed's RSS every 10
   minutes (a statement, rate action or the Chair speaking that no calendar
   listed = a 30-minute blackout and a phone alert) and the FOCUS stocks'
   headlines and SEC filings every 5 minutes (an important item in the
   session = no new ticket on that stock for 30 minutes, and a phone alert).
2. The risk (`journal.py`): a ticket risks `max_loss_per_trade_usd` but never
   more than the guide allows for its model (ICT 1% of the budget, TJR 3%,
   Werlein 2%, Powell 1%; on real money a model's first 30 trades less), a day
   at most 3% of the budget and `max_daily_loss_usd`; then the drawdown
   ladder, the news size and the bias size. `"guide_risk": false` starts from
   yours alone. The user's own `max_drawdown_usd` (off at 0; stricter than
   the guide): past it no real-money ticket comes (TOTAL DRAWDOWN STOP) until
   the user reviews the trades and sets `drawdown_from`; before it, what is
   left caps a real-money day's risk. Each model's edge gate keeps its tickets PAPER until its own
   journal shows an edge on its long trades (the paper shorts are never
   placed, so they neither open the gate nor count against a real-money
   long's caps).
3. The universe (`pool.py`): every common stock on NASDAQ, NYSE, NYSE
   American and Cboe at $5+ with $20M+ traded a day (about 1,700), today's
   halts and earnings dates. The market context: SPY, QQQ, DIA, IWM daily
   bias, the dollar index, NQ and ES overnight (`bias.py`).
4. 16:30 Cairo (09:30 ET): GET READY. 16:35 Cairo (09:35 ET): the 20 stocks
   in play (the highest opening-range RVOL, 1.5x or more, no earnings, not
   halted), each with its daily bias, map (its 1H and 4H charts included,
   from the 16 sessions of 5-minute bars) and index; the best graded with a
   bullish daily bias and no weekly trend against it (or a bearish one: a
   PAPER short, the models on the chart's mirror) is FOCUS, the only stock
   that can get a ticket (TJR D29; "focus": 2 allows D4's two). The others
   are journaled. Each FOCUS stock's story is printed and pushed (FOCUS):
   the daily bias and its draw, the stops under the opens a raid takes
   first, and the daily close that would make it wrong.
5. Every minute until 22:30 Cairo (15:30 ET): their 1-minute bars (and QQQ or
   SPY for SMT) through the four models (`models.py`, `ict.py`). A setup that
   passes every rule (3+ confluences, the model's reward to risk, its window,
   no lunch, no news blackout, the bias, a clean chart, costs under 0.25R)
   becomes a BUY LIMIT bracket ticket through nasdaq-budget, nasdaq-risk and
   nasdaq-broker (a paper short: a SELL SHORT LIMIT, sized by day.py at
   the same risk), to place 5 minutes later (the heads-up); if the price came
   back to the limit in those 5 minutes it is LATE: skipped, never chased.
   The ticket says when the budget binds (fewer shares than the max loss
   allows: what it really risks; never widen the stop), shows the live bid
   and ask in R of the stop (information only), and a broker fee per order
   (`commission_per_order`) that pushes the costs past 0.25R skips it.
   Caps: trades_per_day filled trades (1), max_trades_per_day tickets (3),
   3 filled trades a week (ICT's model 1 a week while learning), one live
   ticket at a time, two losses end the day, 3 minutes between trades, the PM
   on paper when the AM won.
6. Each ticket is managed with alerts (Mac and phone): place, cancel if
   unfilled, filled, half off at TP1 with the stop to breakeven, TP2, the stop
   up at 50% and 75% of the way, the premise broken, the 2-hour hold limit,
   flat by 22:50 Cairo (15:50 ET; 19:50 Cairo on an early-close day), each
   with its 5-minute warning.
7. After the close: every setup played out on the day's bars and journaled
   (`journal.py`), and the summary on the phone with the day's story (the
   chapters most often missing, how the complete setups ended). On the
   week's last session the week's candles go into the archive (below).

To explain a day (why a ticket came or none did), read
`nasdaq-playbook/UNDERSTANDING.md` sections 12-13 first and tell the day as
its story: the draw, the manipulation, the proof, the delivery, and which
chapter was missing.

It never places an order. Every line is in Cairo time with New York in
brackets. The replay of 2026-12-07 with the example config
(`tests/fixtures/day1m`), shortened:

```
NASDAQ day.py  Mon 2026-12-07  16:20 Cairo (09:20 ET)  PAPER
News: Mon 2026-12-07: TRADE (size x0.5)
Risk a ticket: ICT 2022 $100.00 (yours; the guide allows $250.00); TJR $100.00 (yours; the guide allows $750.00); Werlein Forever $100.00 (yours; the guide allows $500.00); Powell 10 AM $100.00 (yours; the guide allows $250.00).
Today x0.5: no open drawdown: full risk; news size x0.5.
16:35 Cairo  4 stocks had a complete opening range; 4 in play for the models (opening-range RVOL >= 1.5x, highest first):
  MOD    RVOL  12.03x  red   range  watch  daily bias neutral  no daily bias: chop (TJR D44; ICT Ep40)
  TSLA   RVOL   4.39x  red   range  watch  daily bias neutral  no daily bias: chop (TJR D44; ICT Ep40)
  GDDY   RVOL   1.97x  green range  watch  daily bias bearish  SHORT (paper) B: daily bias bearish, the weekly in a range
  NET    RVOL   1.61x  red   range  FOCUS  daily bias bullish  daily bias bullish, the weekly in a range
Focus: NET: the only stock that can get a ticket today (TJR D29: one chart; D4: two at most, never thirty). The others are watched and journaled, no tickets.
  chart NET    https://www.tradingview.com/chart/?symbol=NYSE%3ANET&interval=1
  (1-minute candles on TradingView. Add nasdaq-playbook/guide.pine once and the guide's windows, opens, levels and gaps are drawn on them. Its News times box for today: leave it empty, no Red or Orange release today)
16:53 Cairo  SETUP  NET ICT 2022: liquidity raid: entry $373.36, stop $369.99, target $385.85 (1:3.7), grade A. Building the ticket...
TICKET  ICT 2022: liquidity raid: BUY LIMIT 13 NET at $373.36, bracket stop $369.99, take-profit $385.85 (yesterday's high), 1:3.7. TP1 $377.57 ... Place it at 16:58 Cairo (09:58 ET), not before (the 5-minute heads-up), unless NET has come back to $373.36 by then: then skip it, never chase. Cancel it at 17:28 Cairo (10:28 ET) if it has not filled. At the stop you lose about $46.50; risk $50.00 = $100.00 (yours; the guide allows $250.00) x0.5 (the news size x0.5). ... Chart: https://www.tradingview.com/chart/?symbol=NYSE%3ANET&interval=1 (guide.pine Ticket box: 373.36/369.99/385.85/377.57)
16:57 Cairo  ALERT  NET came back to $373.36 during the 5-minute heads-up, before you could place the limit. Skip it: never chase.
17:03 Cairo  SETUP  NET Powell 10 AM: 10 AM open: entry $374.03, stop $372.36, target $385.85 (1:7.1), grade C. Building the ticket...
17:04 Cairo  ALERT  NET ran to $375.93 before the limit was filled: the move is gone. Skip it (or cancel the unfilled limit): never chase.
SUMMARY  Tickets: 2 (NET ICT 2022, NET Powell 10 AM). ... Your tickets: NET ICT 2022 late, NET Powell 10 AM missed. ... Paper mode.
```

## News days, the journal and the gates

```bash
python3 "${CLAUDE_SKILL_DIR}/newsday.py"              # today: trade or study, blackouts, size
python3 "${CLAUDE_SKILL_DIR}/newsday.py" week         # this week, day by day
python3 "${CLAUDE_SKILL_DIR}/newsday.py" refresh      # read the live calendar into trader-us/econ.json
python3 "${CLAUDE_SKILL_DIR}/official.py"             # the next official releases (the Fed, the BEA, the Census Bureau)
python3 "${CLAUDE_SKILL_DIR}/official.py" fomc        # the FOMC decision days, this year and next
python3 "${CLAUDE_SKILL_DIR}/official.py" actuals     # today's numbers against their forecasts, the fraction rule
python3 "${CLAUDE_SKILL_DIR}/official.py" fed         # the Fed's latest policy releases, speeches and testimony
python3 "${CLAUDE_SKILL_DIR}/journal.py"              # the last 20 setups and each model's record
python3 "${CLAUDE_SKILL_DIR}/journal.py" ladder       # today's risk: full, half or a quarter
python3 "${CLAUDE_SKILL_DIR}/journal.py" gate         # each model: PAPER until 30 fills over 10 sessions show an edge
python3 "${CLAUDE_SKILL_DIR}/journal.py" week         # the weekend review, with what each rule saved or cost
python3 "${CLAUDE_SKILL_DIR}/journal.py" rules        # what each rule saved or cost, every session journaled
python3 "${CLAUDE_SKILL_DIR}/journal.py" rate 8 --note "followed every rule"
python3 "${CLAUDE_SKILL_DIR}/journal.py" note --emotion calm --cause "-" --improve "wait for the close"
```

The calendar is Red and Orange US events only, live from Forex Factory or
TradingView when they can be reached, with the CPI, PPI, NFP and FOMC dates
shipped in `econ.json` so a day is never judged without them. A day the live
calendar does not cover trades at half size. Forex Factory's Gray
(non-economic) events are shown with no rule of their own (TJR D19 keeps
them); the Fed's holidays with the stock market open are bank holidays.

The official calendars (`official.py`, kept in `trader-us/official.json`,
read again after 20 hours): the Fed's FOMC page (every decision day, this year
and next, the projections meetings, a strategy meeting with no decision), the
Fed's calendar feed (the press conference, the minutes, the Chair's speeches
and testimony as Red; the Chair's name read from the Fed, never assumed), the
Fed's RSS (its new statements), the BEA (GDP, PCE), the Census Bureau
(retail sales, durable goods, housing) and the BLS (CPI, PPI and the jobs
report as Red, JOLTS and the Employment Cost Index as Orange: each release's
own schedule page, this year and next, and its calendar file; the BLS only
answers readers that name themselves, so the tool sends the name it sends the
SEC). Inside the live calendar's weeks its colour wins: an official date only
adds what it is missing. The user's own fills go in with
`/nasdaq-journal` (`nasdaq-journal/tradelog.py log`): they become their
setup's result, so the ladder, the caps and the gates count what they did.

## The backtest

```bash
python3 "${CLAUDE_SKILL_DIR}/modeltest.py" --top 300 --interval 1m   # the four models, as day.py runs them
python3 "${CLAUDE_SKILL_DIR}/modeltest.py" NET TSLA --interval 5m     # some stocks, ~60 sessions of 5-minute bars
python3 "${CLAUDE_SKILL_DIR}/modeltest.py" --save DIR                 # keep the bars for --offline DIR
python3 "${CLAUDE_SKILL_DIR}/modeltest.py" --offline trader-us/bars   # every session day.py has kept (the archive)
python3 "${CLAUDE_SKILL_DIR}/modeltest.py" --offline A,B --since 2026-12-01   # folders merged, from a day
python3 "${CLAUDE_SKILL_DIR}/modeltest.py" --archive trader-us/bars --archive-only   # keep this week's bars now
```

The archive: TradingView keeps 1-minute bars for about 12 sessions, so one
reading tests a dozen sessions. day.py adds each week's 1-minute bars of the
300 most traded stocks to `trader-us/bars` after the close on the week's
last session (or any session when the archive is a week behind), merged by
the bar's time and gzipped (about 1 GB a year; `--no-archive` or
`"keep_candles": false` skips it), so `--offline trader-us/bars` tests
weeks, then months. Each week's stocks are that week's most traded: no
survivor list.

The four models on 13 sessions (2026-11-19 to 2026-12-08, the 300 most
traded stocks, 1-minute bars, 20 in play a day, costs in, $2,000 and a $50
max loss), with today's code: 3,236 setups found, 53 passed every rule (8 of
them on study days). With the 5-minute heads-up only 2 filled (ICT -1.17R,
TJR +0.75R): 29 ran to the target before the limit filled (missed), 16 came
back during the heads-up (late, skipped), 6 never came back to the limit.
day.py's own tickets: 8 sent, 1 filled (-1.17R, -$7.55: the budget bought
23 shares, a $7.54 risk, not the $10 the guide allowed). Placed instantly,
with no heads-up (which the guide's rule forbids), 18 filled and lost 3.7R.
The setups one rule alone stopped would have made -7.1R (the costs -5.0R:
3 losers; the daily bias -2.5R); on 5-minute bars (55 sessions, 2026-09-25
to 2026-12-11) the same report says +7.2R (the bias +6.4R), so the bias
rule's effect is inside the noise either way (the report prints each
average with its give-or-take, and says "too few to tell" under 10 trades
and "inside the noise" within two give-or-takes of nothing): say so, and
never suggest dropping a rule on it. On 5-minute bars 29 passed, 2 filled (-0.2R), and
day.py would have sent 2 tickets, neither filled.
Two fills show nothing either way: there is no evidence of an edge yet. Say
so plainly, and that every ticket stays PAPER until a model's own journal
has 30+ filled trades over 10+ sessions with an average still positive after
one standard error off it.

## Where the data comes from

| what | host |
| --- | --- |
| bars, quotes, fundamentals, session hours | `data.tradingview.com` (websocket) |
| the screener: the pool, pre-market gaps, earnings dates | `scanner.tradingview.com` |
| headlines per stock | `news-headlines.tradingview.com` |
| the economic calendar | `nfs.faireconomy.media`, `economic-calendar.tradingview.com` |
| the official calendars (`official.py`) | `www.federalreserve.gov`, `www.bea.gov`, `www.census.gov` |
| today's trading halts | `www.nasdaqtrader.com` |
| filings, Form 4, the ticker list | `www.sec.gov`, `data.sec.gov` |
| phone notifications (optional) | `ntfy.sh` |

TradingView sends US stocks real-time for free (Cboe One). Intraday volume is
Cboe's share only, so relative volume always compares intraday bars with
intraday bars. Every chart and quote carries the delay TradingView reports;
if it ever reports one, every tool says "N min late".

## Rules this module keeps

- A bare ticker is looked up on NASDAQ first, then on its US listing, and
  never accepted when TradingView's answer is a foreign stock (SAIL alone is
  India's NSE:SAIL; here it is SailPoint). Give `NYSE:IBM` for another exchange.
- One attempt per request, with a time limit. A failure names the host and
  the reason. A ticker that fails is listed by name, never dropped silently.
- Price steps: $0.01, and $0.0001 under $1. Limits, targets and the stop
  ladder are rounded onto that grid (targets down, so they fill).
- The SEC asks automated clients to name themselves: a generic name is sent
  unless `sec_user_agent` is set in the config. The user's email is never sent.

## Steps

1. "Is the market open" / "when does it open": run `status`, say it in one
   line in Cairo time with the minutes left and the delay.
2. "Start my day": tell the user to run `day.py` in their own terminal before
   the open (16:30 Cairo, or 15:30 in the 6-hour weeks: `status` says which)
   and leave it open (on the Mac, launchd can start it), with the Mac's lid
   open, plugged in or above 50% battery (day.py rings the phone when its lid
   is closed, its battery is down to 50% off the charger, or it slept);
   explain that tickets are PAPER until a model's
   gate opens (the gate counts the long trades only: the paper shorts have a
   record of their own and never block a real-money long).
3. "Can I trade today": run `newsday.py` (or `nasdaq-playbook/playbook.py
   today`) and say trade or study day and why, in Cairo time. "When is the
   next FOMC" or "what came out today": `official.py fomc` or `official.py
   actuals` (each number against its forecast and what the fraction rule
   says; price action still overrides the headline).
4. "Do the models work": read `trader-us/modeltest.json` (or run
   `modeltest.py`) and `journal.py gate`. Report the totals plainly,
   including the losses and how few trades there are.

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
- If a website is blocked, name the exact host and stop. Do not retry in a loop.
