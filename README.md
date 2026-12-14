# NASDAQ Trader

14 Claude skills for day trading US stocks from Egypt: every day-tradable
stock on NASDAQ, NYSE, NYSE American and Cboe, watched live for the study
guide's four setups (ICT 2022 Mentorship, TJR Boot Camp, Justin Werlein's
Forever Model, Powell Trades' 10 AM model), and nothing else: the guide's news
days, risk, drawdown ladder, exits and journal built in. Also: real-time
charts, a Stocks in Play scanner with the guide's pre-open grade, news and SEC
filings, insider trades, earnings, the four models on any one stock with a
5-minute heads-up, the guide's exit plan (TP1, TP2, the stop ladder, the 2-hour
hold), a time machine that replays the models on a stock's past sessions, a
position sizer at the guide's risk, a risk check, order tickets you enter by
hand, a trade log, alerts on your phone, and the whole guide as a searchable
playbook.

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
you say "yes" to that one ticket. Paper trading is the default, and each
model's edge gate keeps its tickets paper until its own journal shows an edge.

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
python3 nasdaq-scanner/scan.py inplay --now "2026-12-07 16:40 Cairo"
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
overwrites yours. Set the budget and the max loss to your own: the guide's
risk then caps each ticket below yours where the guide asks for less (see
[Your risk, the guide's way](#your-risk-the-guides-way)).

Python 3.8 or newer. The network must reach `data.tradingview.com`,
`scanner.tradingview.com`, `news-headlines.tradingview.com`, `www.sec.gov`
and `data.sec.gov`; the news calendar `nfs.faireconomy.media` (or
`economic-calendar.tradingview.com`), the official calendars
`www.federalreserve.gov`, `www.bea.gov` and `www.census.gov`, the halts
`www.nasdaqtrader.com`, and `ntfy.sh` for phone alerts.

## The whole day in one command

```bash
python3 nasdaq-data/day.py
```

Start it before 16:30 Cairo (15:30 in the 6-hour weeks) and leave the window
open (on a Mac, launchd can start it at 15:00 Cairo every weekday). Keep the
Mac's lid open until the session ends, plugged in or above 50% battery:
asleep it reads no prices, so no ticket and no alert can come. On a Mac
day.py checks the charger and the lid when it starts, at GET READY and every
15 minutes, and rings your phone (POWER) when the lid is closed or the
battery is down to 50% off the charger (urgent at 20%); the first time the
Mac was asleep in a session it rings your phone too. What it does, in order:

1. **The day's rules.** The news calendar (Red and Orange US events only)
   decides a trade day or a study day: CPI, PPI, NFP and FOMC days, the Fed
   Chair's speech and testimony days (TJR D25), the day before CPI, PPI and
   NFP, NFP week after Wednesday, US bank holidays, the Friday before a
   Monday holiday and days with no Red or Orange news are STUDY days (the
   setups are found and journaled, no ticket). Other releases
   block entries from 5 minutes before to 30 after, at half size, and a
   resting limit is cancelled before the blackout starts. Besides Forex
   Factory it reads the official calendars themselves: the Federal Reserve
   (FOMC meetings, minutes, the Chair's speeches and testimony, its bank
   holidays), the BEA (GDP, PCE), the Census Bureau (retail sales,
   durable goods, housing) and the BLS (CPI, PPI, the jobs report, JOLTS),
   so a date Forex Factory does not cover yet is still checked. As each number comes out it is read against its forecast
   (TJR D19's fraction rule: worse than forecast is bad for the dollar and
   good for stocks): bad for the dollar is a confluence for a long, good for
   it is noted against the long (`"news_fraction": "strict"` makes it a
   block). All session it keeps reading: the Fed's own feed every 10
   minutes (a surprise statement, rate action or the Chair speaking blocks
   new entries for 30 minutes, like a Red release, and rings your phone),
   and the FOCUS stocks' headlines and SEC filings every 5 minutes (an
   important one, such as results, an offering, an FDA decision, a
   downgrade or a deal, rings your phone; in the session it holds new
   tickets on that stock for 30 minutes: price action over the headline).
2. **The risk.** Each model's risk a ticket, the guide's way (below), the
   drawdown ladder, the day's cap, and each model's edge gate.
3. **The universe.** Every common stock on NASDAQ, NYSE, NYSE American and
   Cboe at $5 or more with $20M or more traded a day (about 1,700 stocks),
   with today's trading halts and earnings dates.
4. **The context.** SPY, QQQ, DIA and IWM daily bias, the dollar index, and
   the NQ and ES futures overnight (an exhausted overnight skips the AM).
5. **GET READY** at 16:30 Cairo. At 16:35 Cairo the 20 stocks with the
   highest opening-range volume against their own average (1.5x or more,
   no earnings today, not halted) are in play. Each gets its daily bias, its
   map (old highs and lows, the opens, gaps, order blocks, and the same read
   on its 1H and 4H candles) and its index. The
   best with a bullish daily bias and no weekly trend against it (or a
   bearish one: a PAPER short, a long first at the same grade; a clean 1H
   chart first; a muddy 1H is skipped: ICT's Rattlesnake rule) is today's
   FOCUS, the only stock that can get a ticket (TJR D29: one chart, never
   thirty); the others are watched and journaled. Its daily, 1H and 15m
   chart links come with it (ICT's three panes), and its story, on the Mac
   and the phone (FOCUS): where it is going (the daily bias and its draw on
   liquidity), what it must take first (the stops under the opens a raid
   takes: no raid, no trade) and what would make it wrong (a daily close
   through its last daily swing). The setups come only from that story.
6. **Every minute** until 22:30 Cairo it reads their 1-minute bars (and QQQ
   or SPY for SMT) and runs the four models. A setup that passes every rule
   becomes a ticket: size, risk check, the BUY LIMIT to type in by hand 5
   minutes later. If the price comes back to the limit inside those 5
   minutes, the setup is LATE: skipped, never chased. The ticket says what it
   really risks: when your budget buys fewer shares than the max loss allows
   (a tight stop on a small budget), it says so, and that is the right size,
   never a reason to widen the stop. It adds the live bid and ask, for
   information: the spread in R of the stop, with a caution when it is wider
   than the slippage the costs assume. With a broker fee per order set, a
   ticket whose fees and costs pass 0.25R is skipped (ICT Ep24).
7. **The trade is managed the guide's way**, each step an alert on the Mac
   and the phone: place the limit, cancel it if unfilled, half off at the
   first target with the stop to breakeven, half the rest at the second, the
   stop up at 50% and 75% of the way, an ICT 2022 trade short of its first
   target sells half at the 19:00 Cairo lunch start (LUNCH), an ICT 2022 stop
   that trails under each order block that breaks an intermediate high
   (TRAIL), Powell's breakeven and Werlein's trail at an opposing SMT (the
   stock's higher high its index does not make), out when the setup's premise
   breaks or after 2 hours, flat by 22:50 Cairo. A setup that runs away
   without filling is MISSED and labelled a breakaway gap: never chased.
8. **After the close** every setup (taken, skipped and study) is played out
   on the day's bars and journaled per model, with ICT's measures, and the
   day's story comes in the summary: the chapters most often missing (the
   rules that stopped the setups) and how the ones that had the whole story
   ended. On the week's last session it then keeps the week's 1-minute
   candles of the 300 most traded stocks in `trader-us/bars` for the
   backtest (a few minutes; `--no-archive`, or `"keep_candles": false` in
   your config, skips it).

What it prints (a replay of 2026-12-07 with the example config, shortened):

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
TICKET  ICT 2022: liquidity raid: BUY LIMIT 13 NET at $373.36, bracket stop $369.99, take-profit $385.85 (yesterday's high), 1:3.7. TP1 $377.57 (the 16:41 Cairo (09:41 ET) swing high): sell 6 and move the stop to breakeven $373.36. ... Place it at 16:58 Cairo (09:58 ET), not before (the 5-minute heads-up), unless NET has come back to $373.36 by then: then skip it, never chase. Cancel it at 17:28 Cairo (10:28 ET) if it has not filled. At the stop you lose about $46.50; risk $50.00 = $100.00 (yours; the guide allows $250.00) x0.5 (the news size x0.5). ... Chart: https://www.tradingview.com/chart/?symbol=NYSE%3ANET&interval=1 (guide.pine Ticket box: 373.36/369.99/385.85/377.57)
16:57 Cairo  ALERT  NET came back to $373.36 during the 5-minute heads-up, before you could place the limit. Skip it: never chase.
17:03 Cairo  SETUP  NET Powell 10 AM: 10 AM open: entry $374.03, stop $372.36, target $385.85 (1:7.1), grade C. Building the ticket...
17:04 Cairo  ALERT  NET ran to $375.93 before the limit was filled: the move is gone. Skip it (or cancel the unfilled limit): never chase.
SUMMARY  Tickets: 2 (NET ICT 2022, NET Powell 10 AM). ... Your tickets: NET ICT 2022 late, NET Powell 10 AM missed. ... Paper mode.
```

Both of that morning's setups were right about the move and neither could be
taken: the first came back inside the heads-up, the second ran without
filling. That is the guide's rule working as written: no chase.

The models and the rules behind each line are in
[`nasdaq-playbook/PLAYBOOK.md`](nasdaq-playbook/PLAYBOOK.md). Why each rule
exists, what changes on a stock, how the methods lose and how to read a day
as a story are in
[`nasdaq-playbook/UNDERSTANDING.md`](nasdaq-playbook/UNDERSTANDING.md)
(`python3 nasdaq-playbook/playbook.py why WORD`).

```bash
python3 nasdaq-data/day.py --study           # a study day on purpose: setups, no tickets
python3 nasdaq-data/day.py --models ict2022,powell10
python3 nasdaq-data/day.py --offline tests/fixtures/day1m --now "2026-12-07 09:20"   # the replay above
```

## The study guide, as rules

The guide's educators teach on index futures and forex; this pack applies
the same price action to US stocks from a cash account: longs, and on a
bearish daily the shorts as PAPER tickets (a cash account cannot short; the
same four models run on the chart's mirror, so every rule is the same).

| Model | Window (Cairo, New York) | Trigger | Stop | Min R:R |
| --- | --- | --- | --- | --- |
| ICT 2022 | 16:30-18:00 (09:30-11:00), 20:30-22:30 (13:30-15:30) | a liquidity raid + MSS + FVG at or under 50% | under the swept low | 2 |
| TJR | the first 1.5 hours | a sweep + a 5-minute body-close BOS or iFVG + the retest | the sweep plus a buffer | 1.5 |
| Werlein | the AM | SMT with QQQ or SPY + CISD or iFVG | the protected swing | 2 |
| Powell 10 AM | 17:00-18:00 (10:00-11:00) | a push under 10:00, two 1-minute closes back above | the manipulation wick | 3 |

- Every setup needs 3 confluences, the model's R:R, a stop wide enough that
  the spread, slippage and fees cost at most 0.25R (ICT Ep24), a daily bias
  not against it, and a clean chart (ICT's Rattlesnake Rule).
- Risk: the guide's risk for the model (below), times the drawdown ladder
  (half after a loss until half of it is won back, a quarter after two in a
  row), times the day's news size. Two losses end the day, 3 minutes between
  trades, one filled trade a day by default (TJR D21), 3 a week (ICT's model
  once a week while it is learning), the PM on paper when the AM won.
- Each model has its own edge gate: its tickets stay PAPER until its own
  record shows 30 filled trades over 10 sessions with an average R after
  costs above zero by more than one standard error. ICT 2022 also needs 6
  profitable paper months in a row (ICT Ep13), and TJR 3 in a row averaging
  over +10R a month (TJR D27). After a big real-money win the next morning is
  paper, and so is the rest of a week that already made +5R (ICT Ep11, Ep13:
  `big_win_x`, `weekly_goal_r`). Powell's mechanical 10 AM open entry stays
  paper until each of the last 2 weeks had a clean, profitable one (his
  October 2026 update). The gate counts the long
  trades only, the ones you can place; the paper shorts keep a record of their
  own ("Paper shorts: ..." in the summary and in `journal.py show`).
- A paper short never blocks or shrinks a real-money long: a real-money
  ticket counts only the trades you can place against the day's and the
  week's caps, the two-losses rule, the cooling-off, the day's risk and the
  drawdown ladder. While everything is paper, every ticket counts.
- A paper short's costs are worked out on its real price (the models find it on
  the chart's mirror, whose prices are not what a broker charges on).

```bash
python3 nasdaq-playbook/playbook.py today       # trade or study day, windows in Cairo time, risk a trade
python3 nasdaq-playbook/playbook.py checklist   # ICT's 20 items, the tool's answers marked
python3 nasdaq-playbook/playbook.py gate        # Werlein's 4 questions before a trade
python3 nasdaq-playbook/playbook.py rules smt   # every rule that mentions a word
python3 nasdaq-playbook/playbook.py why sweep   # why: what UNDERSTANDING.md says about an idea
python3 nasdaq-data/newsday.py week             # this week's trade and study days (on a weekend: next week's)
python3 nasdaq-scanner/scan.py week             # the weekend prep: next week's news and where QQQ/SPY should expand
python3 nasdaq-data/journal.py ladder           # today's risk: full, half or a quarter
python3 nasdaq-data/journal.py gate             # each model's paper record
python3 nasdaq-data/journal.py week             # the weekend review, with what each rule saved or cost
python3 nasdaq-data/journal.py rules            # what each rule saved or cost, every session journaled
```

### Your risk, the guide's way

A ticket risks your `max_loss_per_trade_usd`, but never more than the guide
allows for its model, as a share of your budget:

| model | the guide's most | on real money, the first 30 trades | where it says so |
| --- | --- | --- | --- |
| ICT 2022 | 1% | 0.5% | Ep7, Ep41: 0.25-0.5% while developing, 1% max |
| TJR | 3% | 1% | D13, D46: 1-3%; D27: 1% going live |
| Werlein | 2% | 0.5% | $5-$10 to start, 1-2% max |
| Powell 10 AM | 1% | 0.5% | he gives no number: the guide's standard |

A day risks at most 3% of the budget (TJR D13) and your
`max_daily_loss_usd`. Then the ladder, the news size and the bias size cut it
further. Your own `max_drawdown_usd` (0, off, in the example config; the guide
sets no such limit, so it is yours and stricter) is a total-drawdown stop on
real money: once your real-money P&L in dollars is that far under its peak,
day.py sends no real-money ticket and the risk check refuses one until you
review your trades and set `drawdown_from` (YYYY-MM-DD) to start the count
again. Before that, what is left under it caps a real-money day's risk. It
counts your logged results (nasdaq-journal); a real ticket you have not
logged counts its playback when it lost, never when it won. On a $2,000 budget with a $50 max loss: ICT and Powell $20 a ticket,
Werlein $40, TJR $50, $60 a day. Every tool says where its number came from
("$20.00 (1% of $2,000.00: ICT ...)"). `"guide_risk": false` in your config
goes back to your own max loss for every ticket; nothing ever edits your
config for you.

**What a ticket really risks on $2,000.** The models' stops are tight: in
the backtest below, the median stop of a setup that passed every rule was
0.45% of the price. Risking $50 on a 0.45% stop takes a position of about
$11,000; $2,000 buys a position that risks about $9 on that stop. So on a
small budget the budget binds, not the max loss: the 8 tickets the backtest
sent at $2,000 risked between $1.52 and $8.61. That is the right size for
those stops. Never widen a stop to fill the max loss (ICT checklist 16:
the stop is where the setup is wrong), and margin is off on purpose. Every
ticket says when the budget binds and what it really risks.

### Choosing a broker: what to check

Nothing here connects to a broker: every ticket is typed in by hand, so any
US-market broker works. Before you pick one, check:

1. **A limit order with a bracket**: the take-profit limit and the stop-loss
   sent with the entry, one cancelling the other. Every ticket is one.
2. **Every fee, in dollars**: per share, per order, any minimum per order,
   platform or market-data fees, and what it costs to send dollars from
   Egypt, convert pounds and withdraw. Set them in `trader-us/config.json`
   (`commission_per_share`, `commission_per_order`; back it up first). On
   $2,000 a fee per order weighs most: a ticket risks $1.50 to $9, and $1
   on the buy and $1 on the sell is a quarter of that or more, so the tools
   skip a ticket whose costs pass 0.25R. On the 13 backtest sessions a $1
   fee per order would have skipped all 8 tickets; $0.50 let 4 through. So
   on $2,000 look for **no fee per order and no minimum per order** (a
   minimum is a fee per order at this size). `python3
   nasdaq-data/modeltest.py --offline trader-us/bars` then shows what a
   broker's fees would have done to the past tickets.
3. **A cash account** (`account_type`: cash): no borrowing, no
   pattern-day-trader count; it buys only with settled cash (T+1), which the
   risk check keeps.
4. **Real-time US quotes** in its app (NASDAQ and NYSE), not 15 minutes
   delayed: a limit placed on a delayed price is a guess.
5. **Open to residents of Egypt**, funded in a way you can use, and what
   protects your money if the broker fails (a US broker: SIPC; elsewhere,
   that country's scheme).
6. **Whole shares are enough** (`fractional`: false) and **short selling is
   not needed** (day.py's shorts are paper only).
7. **A paper account**, if it has one, to practise typing the bracket before
   real money; TradingView's paper trading works too.

## The rules on the candles (TradingView)

`nasdaq-playbook/guide.pine` is a TradingView indicator that draws the
guide's rules on the candles, with the tools' own settings, so you can see
on the chart why a ticket came (or why none did):

- **the windows**: the AM kill zone, Powell's 10 AM hour, Werlein's 09:45-09:50
  macro, lunch (no new entries), the ICT PM window, no new entries from 22:30
  Cairo, flat by 22:50 Cairo;
- **the news**: each release of the day with its blackout (5 minutes before
  to 30 after) shaded;
- **the opens**: the 04:00 pre-market open (a stock's midnight open), 08:30,
  09:30 and 10:00, each marked with what price has done there: gone under it
  (the buying condition), no wick under it yet (Powell's no-wick rule: no long
  above it), or untouched above (a magnet, a target);
- **the levels**: yesterday's high, low and close, the 3-day and last week's
  high and low, the pre-market high and low, the lunch low from 13:00 ET, the
  day's 50% (premium above, discount below);
- **the gaps**: fair value gaps with their 50% until a candle closes through
  them (then iFVG), today's opening gap and this week's;
- **the stops**: today's relative equal highs and lows, and every sweep of a
  key low or high;
- **your ticket**: the entry, stop, TP1, TP2 and target;
- **a table**: the time in Cairo (New York), the window, the news, the opens,
  Seek & Destroy, the dollar index, and a warning if the candles are not
  standard (Heikin Ashi and Renko move the opens) or the chart is set up wrong.

Add it once: on tradingview.com open any chart, open the Pine Editor at the
bottom, paste the whole file, Save, then "Add to chart". Use 1-minute candles
with extended hours on (Chart settings, Symbol). Three boxes in its settings
take what the tools print for you to paste: **News times** (`day.py` and
`/nasdaq-news` print the line, e.g. `14:00/30,14:30/30` on an FOMC day),
**Early close** (`day.py` prints `13:00` on an early-close day only) and
**Ticket** (every ticket ends with its line, e.g.
`373.36/369.99/385.85/377.57`).

Every ticket, plan and alert carries the stock's chart link
(`https://www.tradingview.com/chart/?symbol=NYSE%3ANET&interval=1`, on the
stock's own exchange); on your phone a tap on the alert opens it. The tool
still decides: the indicator shows the rules, it does not trade.

**The screen the guide uses** (set it up once; nothing here changes what the
tools do):

- **Three panes (ICT Ep18)**: the layout button at the top right, the
  three-chart layout with one tall chart on the right. Daily upper left, 1 hour
  lower left, 15 minutes on the right (drop the right one to 5 or 1 minute to
  enter). Click the link icon in each pane's top bar and link the symbol, so one
  ticker drives all three. Hold Shift while you drag a level to snap it to a
  candle's high, low, open or close.
- **No green and red (Werlein)**: right click the chart, Settings, Symbol. Up
  candles all white (body, border and wick); down candles black with the body
  off and gray borders and wicks. Settings, Canvas: background solid
  `#0A0A0A`. The colors take the emotion out of a candle; the indicator's own
  lines keep their colors.

## Do the models work? The backtest

```bash
python3 nasdaq-data/modeltest.py --top 300 --interval 1m
python3 nasdaq-data/modeltest.py --offline trader-us/bars      # every session day.py has kept (below)
```

The four models exactly as `day.py` runs them (20 stocks in play a day, the
FOCUS rule, the 5-minute heads-up, the costs rule, the caps), on 1-minute
bars of the 300 most traded US stocks, 13 sessions from 2026-11-19 to
2026-12-08, with fees and slippage, at $2,000 with a $50 max loss:

| | setups that passed every rule | how they ended | filled with the heads-up | placed instantly (against the rule) |
| --- | --- | --- | --- | --- |
| ICT 2022 | 30 | missed 19, late 8, no fill 2, loss 1 | 1: -1.17R | 9: -0.14R a trade |
| TJR | 11 | missed 7, no fill 3, invalid 1 | 1: +0.75R | 1: +0.75R |
| Werlein | 12 | late 8, missed 3, no fill 1 | none | 8: -0.40R a trade (-3.2R) |
| Powell 10 AM | 0 | | none | none |
| **day.py's tickets (trade days, FOCUS, the caps)** | **8 sent** | | **1 filled: -1.17R, -$7.55** | |

**There is no evidence of an edge.** Of 3,236 setups the models found, 53
passed every rule (1,045 had a stop too tight for a stock's costs, 706 had
no manipulation under the opens, 637 came outside their window). With the
5-minute heads-up only 2 of the 53 filled (-0.4R in all): 29 ran to the
target before the limit filled (MISSED: a missed trade costs nothing), 16
came back to the limit inside the heads-up (LATE: skipped, never chased), 6
never came back. Placed the moment they confirmed, which the guide's rule
forbids, 18 filled and lost 3.7R. 13 sessions are one market regime and
today's most traded stocks are a survivor list. That is why every model
starts on PAPER behind its own edge gate, and why the journal counts only
your own forward record.

**What each rule saved or cost.** The backtest (and `journal.py week` and
`journal.py rules` on your own sessions) plays out the setups one rule alone
stopped, as tickets: a would-be loss is money the rule saved, a would-be win
money it cost. On these 13 sessions the costs rule alone stopped 41 setups;
the 3 that would have filled all lost (-5.0R): on a stop that tight the costs
eat the trade. The daily bias rule alone stopped 256; 34 would have filled,
10 won and 24 lost (-2.5R). In all, the setups one rule alone stopped would
have made -7.1R. On the 5-minute test below the same report says +7.2R, the
bias rule +6.4R (26 would have filled, 14 won). Both bias results are inside
the noise (an average of -0.07R and +0.25R a trade, each give or take about
0.25R): nothing yet says the bias rule helps or hurts. The report says how
sure it is: under 10 filled trades "too few to tell"; an average within two
give-or-takes of nothing, where luck alone lands it 19 times in 20, "inside
the noise"; on both tests its verdict is "no verdict on the rules yet: keep
them all". That is what the report is for: watch it over weeks of your own
1-minute sessions, and change a rule only on weeks of it, never on a day
(TJR D41).

**5-minute bars, more sessions.** TradingView keeps about 12 sessions of
1-minute bars and 64 of 5-minute bars. On 5-minute bars (2026-09-14 to
2026-12-11, 55 sessions with stocks in play) the models see far fewer
setups: on the 13 sessions both cover, 639 setups and 10 passed, against
3,236 and 53 on 1-minute bars, and none of the 10 filled. Over the 55
sessions 29 passed every rule, 2 filled with the heads-up (-0.2R), and
placed instantly 14 filled and lost 6.6R. day.py's own rules would have sent
2 tickets in those 55 sessions, and neither filled. day.py runs on 1-minute
bars, as the guide's entries do; the 5-minute test is a longer, coarser look,
and it says the same: no edge shown, and few fills.

**The archive.** To test more than a dozen sessions of 1-minute bars, day.py
keeps each week's in `trader-us/bars` after the close on the week's last
session (gzipped, merged by the bar's time; `--no-archive` or
`"keep_candles": false` skips it). `--offline trader-us/bars` then tests every
session kept: weeks, then months, with each week's most traded stocks as
they were then. The edge gate's pace: at 2 fills in 13 sessions for all four
models, one model needs years to reach the gate's 30 fills;
`journal.py gate` prints each model's pace from your own journal, and the
bar stays where it is.

## The fourteen

| skill | what it does |
| --- | --- |
| `/nasdaq-data` | US data, the calendar in Cairo time, `day.py`, the news days, the setup journal, the backtest and the gates |
| `/nasdaq-scanner` | before the open the day, the market and the movers graded; at 16:35 Cairo the stocks in play and today's FOCUS; any stock's daily bias; the weekend prep |
| `/nasdaq-news` | headlines and SEC filings that are new since you last looked |
| `/nasdaq-entry` | the four models on one stock now: the BUY LIMIT, when to place it (the 5-minute heads-up), LATE, MISSED |
| `/nasdaq-exit` | the model's stop, TP1, TP2 and target, the stop ladder, the 2-hour hold, the flat-by; managing the open trade |
| `/nasdaq-timemachine` | the four models replayed on a stock's past sessions with ICT's study measures; the weekend review |
| `/nasdaq-budget` | shares at the guide's risk for the model, with the ladder and the news size, capped by position, order and cash |
| `/nasdaq-risk` | PASS or BLOCK: the guide's rules, the caps, the windows, T+1, PDT, earnings |
| `/nasdaq-broker` | the ticket you type into your broker app, and your yes |
| `/nasdaq-journal` | your closed trades: TJR's seven-part journal, P&L in R after costs, the week |
| `/nasdaq-alerts` | the market clock in Cairo time, price and time alerts, Mac and phone |
| `/nasdaq-analyst` | the quarters, the estimates, the surprises, the next report |
| `/nasdaq-insiders` | Form 4, Form 144 and 13D/13G: who bought, who sold, who plans to |
| `/nasdaq-playbook` | the study guide's rules on US stocks: today's rules, the checklist, the gate, any rule by keyword |

## How to use it

- "Start my trading day": run `day.py` in your own terminal before 16:30 Cairo.
- "Can I trade today?": `/nasdaq-playbook today`. "What does the guide say
  about order blocks?": `/nasdaq-playbook rules order block`.
- "Is the US market open?": `/nasdaq-alerts clock`.
- "What's moving before the open?": `/nasdaq-scanner premarket`. "What's in
  play?" after 16:35 Cairo: `/nasdaq-scanner inplay`. On the weekend, "what
  about next week?": `/nasdaq-scanner week`.
- One stock by hand: `/nasdaq-entry NET`, then `/nasdaq-exit`,
  `/nasdaq-budget`, `/nasdaq-risk`, `/nasdaq-broker`; `/nasdaq-timemachine
  NET` to study how the models did on it.
- "I got stopped out" / "log this trade": `/nasdaq-journal`. "How did I do
  this week?": `/nasdaq-journal week`.
- "Any news on my stocks?": `/nasdaq-news`. "Are insiders buying?":
  `/nasdaq-insiders`. "How were the earnings?": `/nasdaq-analyst`.
- Phone alerts: `python3 nasdaq-alerts/alerts.py notify-setup`, then
  subscribe to the topic in the free ntfy app. A tap on an alert opens the
  stock's TradingView chart.
- The rules on your chart: add `nasdaq-playbook/guide.pine` to TradingView
  once (see [The rules on the candles](#the-rules-on-the-candles-tradingview)).
- "When is the next FOMC?": `python3 nasdaq-data/official.py fomc`. "What
  did CPI come in at?": `python3 nasdaq-data/official.py actuals`.

## Keeping it up to date

```bash
python3 nasdaq-data/update.py
```

It downloads this repository and copies its own files only (the `nasdaq-*`
skills, `tests/`, `.claude-plugin/`, this README, the license, `CLAUDE.md`,
`PARTNER.md` and the model rules in `.claude/`): never `trader-us/`, never your own
`.claude/settings.local.json`, and nothing outside this folder. If you use the
skill in the Claude app, run `python3 nasdaq-data/make_skill.py` after an
update and upload the new `nasdaq-trader.skill` in its place.

## Claude's models

`CLAUDE.md` says which Claude model does which job, and nothing else is
allowed. That covers any Claude API call the tool makes and every Claude Code
subagent that works on the tool. Three files enforce it:

- `nasdaq-data/llm_route.py`: every API call names a task (news, a setup's
  grade, the pre-session brief) and the router picks the model and effort. A
  caller cannot choose a model, and a reply from any other model is dropped.
  Today the tool makes no API calls; its rules run in plain Python.
- `.claude/settings.json` and `.claude/hooks/model_guard.py` pin Claude Code's
  models when you open it in this folder, and block a subagent, cloud session
  or scheduled task on any other model. Claude Code uses them once you trust
  the folder; `/hooks` shows the guard.
- `.claude/agents/`: six subagents for building the tool, each on its model.

`tests/test_model_routing.py` fails if anything drifts from `CLAUDE.md`.

ChatGPT is our partner, by hand: a second opinion any time, and your help
desk when Claude is out of credits (the tool itself runs without any AI).
`PARTNER.md` is its brief: paste it into ChatGPT once
(`pbcopy < ~/nasdaq-trader/PARTNER.md` copies it). It sees only what you
paste, never changes the code or your settings, and Claude checks what it
proposes before anything changes.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

Offline, on real files from 2026-12-07 and 2026-12-08: the 1-minute,
5-minute, daily, extended-hours and QQQ bars of NET, MOD, TSLA and GDDY
(NET's ICT 2022 setup that morning is the example above), five more stocks'
5-minute bars, MGNI's SEC filings and Form 4/144 documents, headlines and
CareDx's fundamentals; excerpts of the Federal Reserve's, the BEA's and the
Census Bureau's calendars and of TradingView's released numbers from
2026-12-09, and of the BLS's release schedules from 2026-12-10. The Cairo and New York clock rules are checked against the time
zone database for every half hour from 2015 to 2030, and `guide.pine`'s
windows, waits and thresholds against the models' own settings.

## Fine print

- This is not financial advice. It is software that reads public data and does
  arithmetic. Most people who day trade lose money, and the guide's four
  models have too few filled trades to show an edge: with the 5-minute
  heads-up most of their setups never fill.
- The study guide's educators guarantee nothing: TJR LLC does not track
  student performance or guarantee profits, and Werlein said (in a video
  re-uploaded in February 2026) that he was not profitable live.
- Paper trading by default. Going live is your decision, in your own config,
  and the model's own edge gate has to be open too (`require_paper_edge`).
- No options, margin borrowing, short selling or leverage: day.py's shorts are
  PAPER tickets only, to practise the guide's other side in TradingView's paper trading.
- US rules the risk check keeps: a cash account buys only with settled cash
  (T+1); the $25,000 pattern-day-trader rule ended on June 4, 2026, but
  brokers may keep it until October 20, 2027 (`broker_enforces_pdt`); no day
  trade on an earnings day.
- A limit buy fills at its price or better, or not at all; a stop-loss
  becomes a market order when it triggers and can fill below its price. A
  gap or a halt can skip both.
- Egypt's clock rule built in: summer time (UTC+3) from the last Friday of
  April to the last Thursday of October, as since 2023. If Egypt changes it,
  `update.py` brings the fix.
- The SEC asks programs to name a contact: a generic name is sent unless you
  set `sec_user_agent`. Your email is never sent anywhere.

## Files

```
nasdaq-trader/
  CLAUDE.md                    the rules for Claude: which model does which job, and the ground rules
  PARTNER.md                   the brief for our partner, ChatGPT (paste it into ChatGPT)
  .claude/                     settings.json, hooks/model_guard.py and agents/: the model rules in Claude Code
  .claude-plugin/              plugin.json and marketplace.json: the nasdaq-trader plugin
  nasdaq-data/                 us_data.py, pool.py, day.py, update.py, make_skill.py (the Claude app skill),
                               llm_route.py (the one door to the Claude API, by task),
                               ict.py (price action), bias.py (the daily bias), models.py (the four models),
                               stock.py (one stock's day), newsday.py (news days), official.py (the Fed's,
                               the BEA's, the Census Bureau's and the BLS's calendars, the released numbers), journal.py
                               (the setup journal, the ladder, the gates, what each rule saved or cost),
                               modeltest.py (the backtest and its archive),
                               rule.py (the stocks in play), calendar.json, econ.json
  nasdaq-journal/              tradelog.py: your closed trades in trader-us/journal.csv
  nasdaq-playbook/             PLAYBOOK.md (every rule of the study guide), UNDERSTANDING.md (why the
                               rules are what they are), playbook.py and guide.pine (the rules on
                               TradingView candles)
  nasdaq-*/                    one folder per skill: SKILL.md and its tool
  tests/                       unittest suite + offline fixtures
  trader-us/                   your config, plans, orders, journals, state and bars/ (the backtest's
                               archive of candles) (git-ignored)
```
