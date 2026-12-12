---
name: nasdaq-trader
description: >-
  Day trading US stocks (NASDAQ, NYSE, NYSE American, Cboe) from Egypt, with
  every US market time in Cairo time (New York time in brackets). Use for
  anything about the US stock market or a US stock: is the market open, can I
  trade today (news days, the FOMC, the Fed's, BEA's and Census Bureau's
  releases), what is in play, the study guide's setups (ICT 2022, TJR,
  Werlein, Powell) and its rules, drawn on TradingView candles by its own
  indicator, an entry, stop and target for a ticker, the models replayed on
  its past sessions, position size at the guide's risk, a risk check, an
  order ticket to type into a broker by hand, the trade log, news, SEC
  filings, insider buying, earnings, the backtest, the journal and phone
  alerts. Real-time TradingView data and SEC EDGAR. Paper trading by
  default; it never places an order, never connects to a broker and never
  asks for a login.
license: MIT
---

# NASDAQ Trader

Fourteen tools in one skill, for day trading US stocks from Egypt. Each tool
has its own guide in this folder: read the guide before you run its tool.

## First, in every conversation

The tools write the user's files (config, plans, journals) into `trader-us/`
next to themselves, and this skill's own folder may be read-only. So work from
a copy in `~/nasdaq-trader`. `${CLAUDE_SKILL_DIR}` is the folder that holds
this SKILL.md (in the Claude app it is usually `/mnt/skills/user/nasdaq-trader`).

```bash
SRC="${CLAUDE_SKILL_DIR}"
[ -f ~/nasdaq-trader/nasdaq-data/us_data.py ] || { mkdir -p ~/nasdaq-trader && cp -r "$SRC"/. ~/nasdaq-trader/; }
cd ~/nasdaq-trader
python3 -c "import websocket" 2>/dev/null || pip install websocket-client || pip install --break-system-packages websocket-client
python3 nasdaq-data/us_data.py setup      # trader-us/config.json, once; never overwrites it
python3 nasdaq-data/us_data.py status     # open or closed, in Cairo time
```

If `~/nasdaq-trader` already holds the tools (the user's own copy on a
computer), it is used as it is, with the user's own settings and journals.
Every command in the guides runs from `~/nasdaq-trader`.

- **Network.** The tools need `data.tradingview.com`,
  `scanner.tradingview.com`, `news-headlines.tradingview.com`, `www.sec.gov`
  and `data.sec.gov`; the news calendar `nfs.faireconomy.media` or
  `economic-calendar.tradingview.com`, the official calendars
  `www.federalreserve.gov`, `www.bea.gov` and `www.census.gov`, the halts
  `www.nasdaqtrader.com`, and `ntfy.sh` for phone alerts. If one is blocked, name
  the host and stop: in the Claude app the user allows these domains for code
  execution in Settings, under Capabilities. Do not retry in a loop.
- **The user's numbers.** A conversation in the Claude app starts with the
  example settings: paper, $25,000 budget, $100 max loss a trade, $300 a day.
  If the user has told you their own budget and max loss (in this conversation
  or in what you remember about them), write them into `trader-us/config.json`
  (`budget`, `max_loss_per_trade_usd`, `max_daily_loss_usd`) before any size
  or risk check. Otherwise say that the example numbers are in use. Never set
  `"paper": false` on your own. The guide's risk caps each ticket under the
  user's own max loss (ICT 1% of the budget, TJR 3%, Werlein 2%, Powell 1%) and
  a day at 3%; `"guide_risk": false` turns that off, only if the user asks.

## Which guide

The guides are in this skill's folder, next to this SKILL.md.

| The user asks | Read |
| --- | --- |
| is the market open, the clock, set an alert, phone alerts | `nasdaq-alerts/GUIDE.md` |
| what is in play, pre-market movers, today's focus, a stock's daily bias | `nasdaq-scanner/GUIDE.md` |
| the guide's setups on one stock now, a watchlist | `nasdaq-entry/GUIDE.md` |
| the stop, TP1, the target and managing the trade | `nasdaq-exit/GUIDE.md` |
| the models on a stock's past sessions, the weekend review | `nasdaq-timemachine/GUIDE.md` |
| how many shares | `nasdaq-budget/GUIDE.md` |
| which broker, a broker's fees | `README.md` ("Choosing a broker: what to check") and `nasdaq-budget/GUIDE.md` |
| the risk check (limits, T+1, PDT, earnings) | `nasdaq-risk/GUIDE.md` |
| the ticket, yes or no to it, log a fill, flatten | `nasdaq-broker/GUIDE.md` |
| log a closed trade, my win rate, average R, the week | `nasdaq-journal/GUIDE.md` |
| news and SEC filings | `nasdaq-news/GUIDE.md` |
| earnings and fundamentals | `nasdaq-analyst/GUIDE.md` |
| insider buying and selling | `nasdaq-insiders/GUIDE.md` |
| start my day, status, charts, quotes, news days, the setup journal, the backtest, the gates | `nasdaq-data/GUIDE.md` |
| can I trade today, the guide's rules, the checklist, ICT / TJR / Werlein / Powell | `nasdaq-playbook/GUIDE.md` |
| the next FOMC, what CPI came in at, the Fed's calendar, the fraction rule | `nasdaq-data/GUIDE.md` (`official.py`) |
| the rules on my TradingView chart, the indicator, the chart link | `nasdaq-playbook/GUIDE.md` (`guide.pine`) |
| why a rule exists, why there was no trade, review my day or my week, a situation no rule covers | `nasdaq-playbook/UNDERSTANDING.md` |

A guide that says `/nasdaq-entry NET` means: follow `nasdaq-entry/GUIDE.md`
for NET. One stock from idea to ticket goes entry, exit, budget, risk,
broker, in that order (timemachine to study it first); a closed trade goes
to the journal.

## The whole trading day

`nasdaq-data/day.py` runs the day by itself, but it must stay running from
before the open until the close (about seven hours). A conversation in the
Claude app cannot keep it running: for the full live day the user runs it on
their own computer (`README.md`, "Install"). Here, run the tools one at a time:
`nasdaq-playbook/playbook.py today`, `status` and `nasdaq-scanner/scan.py
premarket` before the open, `nasdaq-scanner/scan.py inplay` at 16:35 Cairo
(15:35 in the 6-hour weeks) for the stocks in play and the 1-2 FOCUS stocks,
then `nasdaq-entry/entry.py watch` on the focus and the steps above for a
setup that passes. Files in a Claude app conversation do not carry over to
the next one: the journal that opens a model's edge gate is the one kept by
`day.py` on the computer.

## Rules every answer keeps

- **Understand, then answer.** Before you judge a setup, explain a trade or
  a day without one, or review a day or a week, read
  `nasdaq-playbook/UNDERSTANDING.md` (`python3 nasdaq-playbook/playbook.py
  why WORD` for one idea). Tell the day as its story (the draw, the
  manipulation, the proof, the delivery) and name what was missing.
  Understanding may only make a decision more careful, never less: it can
  skip a setup that passes, never take one that fails.

- **Cairo time first.** Say every market time as the tools print it, like
  "16:35 Cairo (09:35 ET)". Cairo is 7 hours ahead of New York, 6 in the
  6-hour weeks (`us_data.py calendar` lists them). A time the user types is
  New York time unless it ends in "Cairo": `--now "2026-12-09 16:40 Cairo"`.
- **State the data delay** the tools report, and tell the user to check the
  live price in their broker app before acting.
- **Paper by default.** The guide's four models have too few filled trades
  to show an edge (13 sessions of 300 stocks: 53 setups passed every rule,
  2 filled with the 5-minute heads-up), so every model's tickets are PAPER
  until its own journal shows one (`nasdaq-data/journal.py gate`). Going live
  is the user's own decision, in their own config. Not financial advice.
- **Study days.** CPI, PPI, NFP and FOMC days, the Fed Chair's speech and
  testimony days, the day before CPI, PPI and NFP, NFP week after Wednesday,
  bank holidays and blank-calendar days are study days: setups, no tickets
  (`nasdaq-data/newsday.py`).
- **Nothing here places an order.** Never connect to a broker, never ask for
  logins, passwords, PINs, card or account details. Every order is a ticket
  the user types in by hand, only after `nasdaq-risk` passed that exact order
  today and the user said an explicit yes to that one ticket.
- **The 5-minute rule.** Every action gets a warning at least 5 minutes before
  the user has to act. A setup without one is LATE: skip it, never chase.
  Never shorten the warning.
- **The chart.** Give the chart link the tools print with each stock and
  ticket (TradingView, 1-minute candles). If the user wants the rules drawn
  on it, print `nasdaq-playbook/guide.pine` whole, for them to paste into
  TradingView's Pine Editor, with the News times and Ticket lines the tools
  printed for its two boxes.
- No options, margin borrowing, short selling or leverage. Flat by 22:50
  Cairo (15:50 ET): nothing is held overnight. On a bearish daily the tools
  show the guide's shorts (the same models on the chart's mirror) as PAPER
  tickets only, "SELL SHORT LIMIT": say so whenever you give one.
