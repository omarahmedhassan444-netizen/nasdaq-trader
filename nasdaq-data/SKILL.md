---
name: nasdaq-data
description: >-
  NASDAQ Data and the whole US trading day. The one place every nasdaq tool
  gets its US market data from: TradingView real-time prices (1-minute to
  weekly bars), quotes and fundamentals, the US session calendar printed in
  Cairo time (New York in brackets, both daylight-saving rules built in, NYSE
  holidays, early closes), the screener and SEC EDGAR. Also runs the whole day
  in one command (day.py: every day-tradable US stock, the news-day rules,
  GET READY at 16:30 Cairo, the stocks in play at 16:35 Cairo, the study
  guide's four models watched every minute, limit tickets, alerts, the
  journal), the backtests, the journal and the edge gates. Use when the user
  asks "is the market open", "start my trading day", "run day.py", "is today
  a news day", "do the models work", "backtest it", "how is paper doing",
  "is real money unlocked", "get me AAPL's price", or when another nasdaq
  skill needs data and something looks wrong.
argument-hint: "[setup | status | chart TICKER | quote TICKER | universe | calendar] or day.py / newsday.py / journal.py / modeltest.py / backtest.py / paper.py"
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
Typed times (`--now`, `--at`, `--until`) are New York time unless they end in
"Cairo": `--now "2026-12-07 16:36 Cairo"`. The JSON files keep New York times.

`${CLAUDE_SKILL_DIR}` below is this skill's folder (where this SKILL.md lives).
Run everything from the nasdaq-trader folder: the user's own files (config,
plans, logs, journals) live in `trader-us/` there (set `NASDAQ_TRADER_DIR` to
put them elsewhere). This pack is its own project and touches nothing else.

```bash
python3 "${CLAUDE_SKILL_DIR}/us_data.py" setup                     # first time: trader-us/config.json (paper, safe limits)
python3 "${CLAUDE_SKILL_DIR}/us_data.py" status                    # open or closed in Cairo time, minutes left, the delay
python3 "${CLAUDE_SKILL_DIR}/us_data.py" chart MGNI --interval 5m --bars 60
python3 "${CLAUDE_SKILL_DIR}/us_data.py" chart AAPL NYSE:IBM --interval 1d --bars 30
python3 "${CLAUDE_SKILL_DIR}/us_data.py" quote MGNI                # last price, pre-market, next earnings date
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
python3 "${CLAUDE_SKILL_DIR}/day.py" --engine orb     # the older opening-range breakout day instead
```

The default engine, `models`, runs the study guide's four setups (ICT 2022,
TJR, Werlein, Powell's 10 AM model; `nasdaq-playbook/PLAYBOOK.md` has every
rule):

1. The day's rules (`newsday.py`): FOMC, CPI, PPI and NFP days are STUDY days
   (setups found and journaled, no ticket); other Red/Orange releases block
   new entries from 5 minutes before to 30 after, at half size; holidays,
   early closes and blank days as the guide says. Then the risk for one trade
   (`max_loss_per_trade_usd` x the drawdown ladder x the news size) and each
   model's edge gate.
2. The universe (`pool.py`): every common stock on NASDAQ, NYSE, NYSE
   American and Cboe at $5+ with $20M+ traded a day (about 1,750), today's
   halts and earnings dates. The market context: SPY, QQQ, DIA, IWM daily
   bias, the dollar index, NQ and ES overnight (`bias.py`).
3. 16:30 Cairo (09:30 ET): GET READY. 16:35 Cairo (09:35 ET): the watchlist,
   the 20 stocks with the highest opening-range RVOL (1.5x or more, no
   earnings, not halted), each with its daily bias, map and catalyst.
4. Every minute until 22:30 Cairo (15:30 ET): their 1-minute bars (and QQQ or
   SPY for SMT) through the four models (`models.py`, `ict.py`). A setup that
   passes every rule becomes a BUY LIMIT bracket ticket through nasdaq-budget,
   nasdaq-risk and nasdaq-broker, to place 5 minutes later (the heads-up).
   Caps: trades_per_day filled trades (1 by default), max_trades_per_day
   tickets, one live ticket at a time, two losses end the day, 3 minutes
   between trades, the PM on paper when the AM won.
5. Each ticket is managed with alerts (Mac and phone): place, cancel if
   unfilled, filled, half off at TP1 with the stop to breakeven, the stop up
   at 50% and 75% of the way, the 2-hour hold limit, flat by 22:50 Cairo
   (15:50 ET; 19:50 Cairo on an early-close day), each with its 5-minute
   warning.
6. After the close: every setup played out on the day's bars and journaled
   (`journal.py`), the opening-range rule's paper shadow, and the summary on
   the phone.

It never places an order. Every line is in Cairo time with New York in
brackets:

```
NASDAQ day.py  Mon 2026-12-07  16:20 Cairo (09:20 ET)  PAPER
Risk a trade today: $100.00 x0.5 = $50.00 (no open drawdown: full risk; news size x0.5).
17:40 Cairo  SETUP  JD TJR model 3 (sweep + BOS + FVG): entry $26.14, stop $26.06, target $26.32 (1:2.2), grade A.
TICKET  TJR model 3 (sweep + BOS + FVG): BUY LIMIT 464 JD at $26.14, bracket stop $26.06, take-profit $26.32
(the 16:55 Cairo (09:55 ET) swing high), 1:2.2. Place it at 17:45 Cairo (10:45 ET), not before (the 5-minute
heads-up), unless JD has come back to $26.14 by then: then skip it, never chase.
17:45 Cairo  ALERT  Place the BUY LIMIT 464 JD at $26.14 now: bracket stop $26.06, take-profit $26.32.
```

## News days, the journal and the gates

```bash
python3 "${CLAUDE_SKILL_DIR}/newsday.py"              # today: trade or study, blackouts, size
python3 "${CLAUDE_SKILL_DIR}/newsday.py" week         # this week, day by day
python3 "${CLAUDE_SKILL_DIR}/newsday.py" refresh      # read the live calendar into trader-us/econ.json
python3 "${CLAUDE_SKILL_DIR}/journal.py"              # the last 20 setups and each model's record
python3 "${CLAUDE_SKILL_DIR}/journal.py" ladder       # today's risk: full, half or a quarter
python3 "${CLAUDE_SKILL_DIR}/journal.py" gate         # each model: PAPER until 30 fills over 10 sessions show an edge
python3 "${CLAUDE_SKILL_DIR}/journal.py" week         # the weekend review
python3 "${CLAUDE_SKILL_DIR}/journal.py" note --emotion calm --cause "-" --improve "wait for the close"
```

The calendar is Red and Orange US events only, live from Forex Factory or
TradingView when they can be reached, with the CPI, PPI, NFP and FOMC dates
shipped in `econ.json` so a day is never judged without them. A day the live
calendar does not cover trades at half size.

## The backtests

```bash
python3 "${CLAUDE_SKILL_DIR}/modeltest.py" --top 300 --interval 1m   # the four models, as day.py runs them
python3 "${CLAUDE_SKILL_DIR}/backtest.py"           # the opening-range rule on ~64 past sessions, 300 stocks
python3 "${CLAUDE_SKILL_DIR}/paper.py" score        # the opening-range paper record against its backtest
python3 "${CLAUDE_SKILL_DIR}/paper.py" gate         # LOCKED or EDGE SHOWN (exit 0 = real money allowed)
```

The four models on 13 sessions (2026-11-19 to 2026-12-08, the 300 most
traded stocks, 1-minute bars, costs in): 73 setups passed every rule, and
day.py's tickets filled 3 times, 1 win, +0.17R a trade (standard error
1.36), +0.51R in all. Three trades show nothing yet: 31 setups came back to
the entry during the 5-minute heads-up (LATE) and 29 ran to the target
before the limit filled. Say so plainly.

The opening-range rule (64 sessions, 2026-09-08 to 2026-12-07, 887 filled
trades) LOST money after costs: -0.063R a trade with the worst-case fill,
-0.054R on bar closes. With `require_paper_edge` on (the default) every
ticket stays PAPER until its own record has 30+ filled trades over 10+
sessions with an average still positive after one standard error off it.

## Where the data comes from

| what | host |
| --- | --- |
| bars, quotes, fundamentals, session hours | `data.tradingview.com` (websocket) |
| the screener: the pool, pre-market gaps, earnings dates | `scanner.tradingview.com` |
| headlines per stock | `news-headlines.tradingview.com` |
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
- Price steps: $0.01, and $0.0001 under $1.
- The SEC asks automated clients to name themselves: a generic name is sent
  unless `sec_user_agent` is set in the config. The user's email is never sent.

## Steps

1. "Is the market open" / "when does it open": run `status`, say it in one
   line in Cairo time with the minutes left and the delay.
2. "Start my day": tell the user to run `day.py` in their own terminal before
   the open (16:30 Cairo, or 15:30 in the 6-hour weeks: `status` says which)
   and leave it open; explain that tickets are PAPER until the gate opens.
3. "Can I trade today": run `newsday.py` (or `nasdaq-playbook/playbook.py
   today`) and say trade or study day and why, in Cairo time.
4. "Do the models work": read `trader-us/modeltest.json` (or run
   `modeltest.py`) and `journal.py gate`; for the opening-range rule,
   `backtest.py` and `paper.py score`. Report the totals plainly, including
   the losses and how few trades there are.

## Safety

- Not financial advice. This is software that reads public data and does arithmetic. A PASS is a
  rules check, not a recommendation. Most people who day trade lose money; the opening-range rule
  lost money after costs in its backtest (-0.06R a trade), and the guide's four models have too few
  trades to show an edge.
- Paper trading by default (`"paper": true`), and the edge gate (`"require_paper_edge": true`) keeps
  every ticket paper until the paper journal shows an edge. Going live is the user's own decision,
  in their own config.
- Nothing in this pack places an order or connects to a broker. Every order is a ticket the user
  enters by hand, and only after nasdaq-risk passed that exact order today and the user said an
  explicit yes to that one ticket in the chat. Never ask for logins, passwords, PINs, card or
  account details.
- Prices are TradingView's real-time US feed (Cboe One); if TradingView reports a delay, the tools
  say "N min late". Tell the user to check the live quote in their broker app before acting: a
  limit fills at its price or better or not at all; a buy stop becomes a market order and can fill
  above its price in a fast move.
- The 5-minute rule: every action gets a warning at least 5 minutes before the user has to act. A
  trigger that came without one is LATE: skip it. Never shorten the warning.
- No options, margin borrowing, short selling or leverage. US rules the risk check keeps: T+1
  settlement (a cash account buys only with settled cash), the PDT rule while the user's broker
  still applies it, and no day trade on an earnings day.
- If a website is blocked, name the exact host and stop. Do not retry in a loop.
