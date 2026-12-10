---
name: nasdaq-scanner
description: >-
  Chart Scanner for US stocks, the study guide's way. Before the open: the
  day's news verdict (trade or study), the market's daily bias and the dollar,
  and the pre-market movers in the pool (every day-tradable US common stock
  over $5 trading $20 million a day) graded on their daily bias (TJR D44: A,
  B or skip). At 16:35 Cairo (09:35 New York): the stocks in play, the exact
  list day.py watches (opening-range relative volume 1.5x+, green or red, no
  earnings, no halt), each graded, and today's FOCUS: the one chart that can
  get a ticket (TJR D29), with the map to mark. Also one stock's bias and map,
  and the weekend prep (next week's news days and whether QQQ and SPY should
  expand higher or lower). Real-time TradingView data; failed tickers listed by name;
  writes trader-us/watchlist.json. Use when the user says "scan the market",
  "what's in play", "pre-market movers", "what's gapping", "what's my focus
  today", "daily bias of NET", "weekend prep", "what about next week", or
  "run the scanner".
argument-hint: "[premarket | inplay | bias TICKER | week | universe] [--now \"YYYY-MM-DD HH:MM\"]"
---

# nasdaq-scanner

A scan narrows the market to the charts the guide's four models watch. It
is never a list of stocks to buy: only a setup of the four models
(/nasdaq-entry, or day.py) makes a ticket.

`${CLAUDE_SKILL_DIR}` below is this skill's folder (where this SKILL.md lives).
Run from the nasdaq-trader folder; files go to `trader-us/`. Output is in
Cairo time, New York in brackets; pass the times to the user the same way.

```bash
python3 "${CLAUDE_SKILL_DIR}/scan.py" premarket            # 15:00 to 16:25 Cairo: the day, the market, the movers graded
python3 "${CLAUDE_SKILL_DIR}/scan.py" inplay               # after 16:35 Cairo: the stocks in play and today's FOCUS
python3 "${CLAUDE_SKILL_DIR}/scan.py" bias NET             # one stock: its daily bias, pre-open grade and map
python3 "${CLAUDE_SKILL_DIR}/scan.py" week                 # on a weekend: the coming week's news and expansion
python3 "${CLAUDE_SKILL_DIR}/scan.py" universe             # the pool -> trader-us/universe.txt
```

Flags: `--limit N` (the pool, 2000), `--symbols A,B` (inplay), `--watch N`
(20), `--min-rvol X` (1.5), `--maps N` (2), `--offline PATH`, `--now
"2026-12-07 09:36"` (New York) or `--now "2026-12-07 16:36 Cairo"` to replay a
day, `--json`, `--no-write`.

## The modes

- **premarket** (the ICT checklist's steps 6-10, TJR D44): the news verdict
  (FOMC, CPI, PPI and NFP days and a blank calendar are study days; other
  releases black out 5 minutes before to 30 after, at half size); SPY, QQQ,
  DIA and IWM's daily bias, the dollar index (risk on or off) and NQ/ES
  overnight; the pool in one screener request; the stocks gapping 2%+ either
  way on 50,000+ pre-market shares, each graded on its daily bias at the
  pre-market price: A = bullish daily with the weekly rising, B = bullish
  daily in a weekly range, skip = chop, a falling weekly or a bearish daily
  (a bearish daily is graded for the PAPER short at 09:35, by inplay). Writes every next earnings date to `trader-us/earnings.json`
  (a stock that reports today is left out).
- **inplay**, after the first bar (16:30 to 16:35 Cairo) closes: every stock
  in the pool ranked by its opening range's volume against its own last 14
  sessions; the 20 highest at 1.5x or more, green or red (a red opening range
  is often the raid the models buy: ICT's Judas swing), without earnings today
  or a halt. Each gets its daily bias and grade at the 09:30 open (a muddy 1H
  chart is graded skip: ICT Ep19's Rattlesnake rule); a bearish daily grades
  the PAPER short the same way ("SHORT (paper)"; a cash account cannot short);
  the best grade (A before B, a clean 1H chart before a choppy one, a long
  before a short, then the higher RVOL) is today's
  FOCUS: the only stock that gets tickets (`/nasdaq-risk` blocks the rest;
  config `"models_settings": {"focus": 2}` allows TJR D4's two). For each FOCUS
  stock: the map (yesterday's, last week's and the 3-day highs and lows, the
  pre-market high, low and open, the 08:30 open, the opening gaps, the draws
  on liquidity). Before 16:35 Cairo it refuses: the range is not closed.
- **bias TICKER**: one stock's daily bias with its reasons, the pre-open grade
  and the map.
- **week** (ICT's checklist step 3, TJR D43's Sunday routine): on a Saturday,
  a Sunday or a Friday after the close, the coming week (`--week DATE` for
  another): each day's news verdict; for QQQ and SPY (`--symbols`), whether
  the week should EXPAND higher or lower (the daily bias with the weekly line
  chart; never where it closes) and toward which draw (last week's high or
  low, an untaken weekly high or low, a new-week opening gap nobody has traded
  back to its 50%); May's seasonal; the Sunday routine. Writes
  `trader-us/week.json`. day.py prints the same weekly line every morning.
- **universe**: the pool, one `SYMBOL|Name` a line, most traded first.

## Steps

1. Before 16:30 Cairo: `scan.py premarket`. Give the day's verdict first (a
   study day means no ticket at all), then the movers with their grades.
   Movers are candidates, not picks.
2. After 16:35 Cairo: `scan.py inplay`. Give the FOCUS stocks and their map,
   then the rest of the list (watched and journaled, no tickets). Then
   `/nasdaq-entry TICKER` for a FOCUS stock, or let day.py run the day.
3. A skip grade is not a ticket: the guide says no counter-daily longs and no
   trade without a daily bias.

## Example: 2026-12-07 16:36 Cairo (replayed)

```
Stocks in play, Mon 2026-12-07 16:36 Cairo (09:36 ET).
The day: TRADE (size x0.5)
4 of 4 stocks had a complete opening range; 4 in play for the models (opening-range RVOL >= 1.5x its 14-session average, the 20 highest, green or red).
  MOD    RVOL  12.03x  red   range  watch  daily bias neutral  skip no daily bias: chop (TJR D44; ICT Ep40)
  TSLA   RVOL   4.39x  red   range  watch  daily bias neutral  skip no daily bias: chop (TJR D44; ICT Ep40)
  GDDY   RVOL   1.97x  green range  watch  daily bias bearish  skip daily bias bearish: a long is counter-daily (TJR D44)
  NET    RVOL   1.61x  red   range  FOCUS  daily bias bullish  B    daily bias bullish, the weekly in a range
Focus: NET: the only stock that can get a ticket today (TJR D29: one chart; D4: two at most, never thirty).
```

The highest relative volume is not the focus: MOD and TSLA had no daily bias
and GDDY's was bearish, so NET, fourth by volume, was the one chart to trade.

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
