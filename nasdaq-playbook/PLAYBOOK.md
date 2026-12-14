# The Playbook: the study guide's rules on US stocks

Every rule, number and checklist item of the study guide ("Complete Master Study Guide: ICT 2022
Mentorship, TJR Boot Camp, Justin Werlein & Powell Trades"), mapped to what this tool does with it.
This file says WHAT each rule is; `UNDERSTANDING.md` next to it says WHY (the idea under all four
educators, what changes on a stock, how the methods lose, how to read and review a day):
`python3 nasdaq-playbook/playbook.py why WORD`.

Times are Cairo time with New York (ET) in brackets, for the usual 7-hour gap. In the "6-hour weeks"
(mid-March to late April and late October to early November, when only one of the two cities has
moved its clocks) every Cairo time is one hour earlier; the tool always prints the right one
(`python3 nasdaq-data/us_data.py calendar` lists those weeks).

Tags:

- **[TOOL]** the tool does it for you, every day (the file that does it is named);
- **[CHECK]** on your pre-trade checklist (`python3 nasdaq-playbook/playbook.py checklist`): you confirm it;
- **[KNOW]** knowledge to study (`python3 nasdaq-playbook/playbook.py rules WORD` finds it);
- **[STOCKS]** the guide teaches it on futures or forex; this is how it is applied to US stocks;
- **[N/A]** does not apply to US stocks, and why.

The guide's educators teach on index futures (NQ, ES, YM) and forex. This tool trades US stocks from a
cash account: longs, and on a bearish daily the guide's shorts as PAPER tickets (a cash account cannot
short; models.context_short runs the same four models on the chart's mirror, so every rule, distance and R
is the same; "shorts": "off" in models_settings leaves them out). The price-action rules are the same on a stock's
chart; what changes is listed under [STOCKS]. Not financial advice. Nothing here guarantees a profit:
TJR LLC does not track student performance or guarantee profits, Werlein admitted (in a video re-uploaded
in February 2026) that he was not profitable live, and this tool's own backtest is in
`trader-us/modeltest.json` (run `python3 nasdaq-data/modeltest.py`).

---

## Part 1: the core engine (all four educators)

All four teach the same engine: **sweep resting liquidity, confirm a directional shift, enter on an
inefficiency or a rejection, target the opposing liquidity.** [TOOL] `nasdaq-data/models.py` runs it in
four versions; `nasdaq-data/ict.py` holds the parts (swings, sweeps, displacement, FVGs, order
blocks, CISD, breakers, rejection blocks, Fibonacci, SMT, opening gaps).

### The core diagram (5-minute candles), tested in `tests/test_ict.py`

| New York | Cairo | What happens | Level |
|---|---|---|---|
| 9:45 | 16:45 | **Liquidity sweep**: a wick under the prior swing low triggers the sell stops; the candle closes back inside the range | 5,998.00 |
| 9:50 | 16:50 | **Structure shift**: a displacement candle closes above the recent swing high | 6,000.75 |
| 9:55 | 16:55 | **Gap confirmed**: a three-candle FVG between the 9:45 candle's high and the 9:55 candle's low | 5,999.75 to 6,001.00 |
| 10:00 | 17:00 | **Entry retrace**: price pulls back into the gap rather than being chased | 5,999.75 to 6,001.00 |

[TOOL] `ict.sweep_or_run`, `ict.breaks`, `ict.fvgs` find exactly these on any stock; the test replays
the diagram's own prices.

### Side by side

| | TJR Boot Camp | ICT Mentorship 2022 | Justin Werlein | Powell Trades |
|---|---|---|---|---|
| Core model | Sweep + 5m/1m BOS or iFVG + FVG/OB | Sweep + displacement MSS + FVG | HTF POI/sweep + SMT + CISD + iFVG | 10 AM / midnight open + dynamic Fib + rejection block |
| HTF context | 1H/4H + session H/L | Weekly / daily / 1H / 15m | Weekly / daily / 1H / 15m | Daily / 4H / 1H / 15m + NWOG |
| Execution TF | 5m confirmation, 1m entry (FX 15m/5m; SPX 5m/1m) | 1m, 2m or 3m (5m secondary) | 5m, 3m or 1m (15s/5s nested) | 5m (preferred) or 1m |
| Key times (NY) | London & NY open (first 1.5 hours of NYSE) | 8:30-11:00 AM primary; PM 1:30-4:00 | NY AM (9:30, 9:45-9:50, 10:00) | 8:30 news & 10:00 open |
| Entry trigger | Retrace into FVG/OB/50% after BOS/iFVG | Limit inside the displacement FVG (premium/discount) | CISD close or retest of the CISD/iFVG | Limit at the start of a 5m/1m rejection block or a key open |
| Stop | Beyond the swept high/low + spread buffer | Beyond the FVG candle or the swept swing | The protected SMT swing | Beyond the RB wick, the 50% PD midpoint, past 0.62, or R:R-anchored |
| Target / R:R | Opposing building blocks; TP1 >= 1:1; 3-4 TPs | The closest "low-hanging fruit" across 50% | Opposing liquidity / -2.0 to -2.5 std dev (>= 1:2) | Internal/external liquidity or an un-wicked key open (1:4 to 1:8+) |
| Frequency | 1 trade a day for beginners | 1 a week while learning; max 2 AM / 2 PM | Low (A+ only; stop after 2 losses) | Very low (~3 a week; max 2-3 losses a day) |

How the tool runs each one on stocks [TOOL] `models.py`:

| | `tjr` | `ict2022` | `werlein` | `powell10` |
|---|---|---|---|---|
| Sweep | the map's lows, today's swing lows, the opening-range low; a wick under and a close back within 2 candles | same | the stock holds its low while its index (QQQ or SPY) takes its own (SMT) | the first push under the 10:00 open into a PD array |
| Shift | a 5-minute BODY close above the last swing high (BOS, D6) or a 5-minute iFVG | a close above the nearest short-term high with displacement (MSS; the 15-minute swing in a noisy range) | a displacement close through the CISD (or an iFVG) | two 1-minute closes AND the 10:05 5-minute close back above 10:00 |
| Entry | limit in the OB, else the FVG, at or under 50% (D20, D26); a pure 50% entry only after a body close back above it and a fresh 1-minute BOS (D48) | limit at the FVG's top, at or under the leg's 50% (the second stage of a two-stage impulse; a post-news FVG at or under its 50%) | limit on the retest of the CISD | limit on the retest of 10:00, or at the opening edge of a 1m/5m bullish rejection block that swept liquidity; or the no-wick fade |
| Stop | under the sweep + 2 ticks (D38); the OB/FVG when the sweep ruins R:R | under the swept low | the protected swing | under the manipulation wick |
| Minimum R:R | 1:1.5 (TP1 >= 1:1, D37) | 1:2 (TP1 >= 0.8R) | 1:2 (TP1 >= 1:2) | 1:4 (Powell: 1:4 to 1:6, rejects 1:1) |
| Window | 16:30-18:00 Cairo (09:30-11:00 ET, D29: the first 1.5 hours) | 16:30-18:00 and 20:30-22:30 Cairo (09:30-11:00, 13:30-15:30 ET) | 16:30-18:00 Cairo (NY AM) | 17:00-18:00 Cairo (10:00-11:00 ET) |
| Targets | TP1 internal liquidity (half off), then the 5-minute levels (D37) | TP1 the closest internal liquidity above the leg's 50% (half off); the final target EXTERNAL liquidity, else -1 std dev | the propulsion candle's high first; -2.0 std dev of the manipulation leg when closer; runners to external liquidity | ONE full target at external liquidity (no partials); the untouched 10:00 open (no-wick rule) |
| Management | breakeven after TP1; out on an opposing 15-minute BOS | the ladder (50%: the stop 25% closer; 75%: breakeven); out when the premise breaks (Ep12, Ep39) | breakeven at TP1; trail only behind fresh displacement | breakeven once the leg's high breaks; then trail behind displacement |

Every model also needs [TOOL]: at least 3 confluences (Powell); a stop wide enough that spread,
slippage and fees cost at most 0.25R (ICT Ep24: every trade starts underwater; a stock's costs are
larger than a future's, so a 2-tick stop on a stock is not tradable); the daily bias not against
it (and not a falling weekly; TJR also the last daily BOS up); a clean chart (the Rattlesnake Rule);
the time windows; the news blackouts; no violent wicks after a release this session (TJR); the dollar
index not rising (and, with `dxy_filter` "strict", the default, falling or the indexes risk-on); the
raid under the 04:00 pre-market open (a stock's midnight open), the 08:30 open or from 10:00 the 10:00
open (ICT 2022, Powell); no rally straight off the 04:00 or 10:00 open with no lower wick (Powell's
no-wick rule); at least one of Werlein's four reasons a market moves; not a Seek & Destroy day; after
a strong run before 07:00, SMT and an entry in the OTE (Ep35); no swept equal lows that only point at a
deeper daily FVG (Ep39); no bias flip earlier in the day (Ep38); after a Red or Orange release, TJR's
fraction rule (D19) read on the official numbers (official.py: a number worse than forecast is bad for
the dollar, so stocks up: a confluence; better than forecast is good for the dollar: context against
the long, or a block with `"news_fraction": "strict"`); the news read all session (day.py: the Fed's RSS
every 10 minutes, a statement, rate action or the Chair speaking that no calendar listed blocks new entries
for 30 minutes like a Red release; the FOCUS stocks' headlines and SEC filings every 5 minutes, an important
one in the session holds new tickets on that stock for 30 minutes, TJR D19: price action over the headline).
Part 6 lists every rule of the consolidated reference and where it lives; Part 7 every rule of the direct
inspection of each episode (ICT Ep10's opening range, the 10:45 last entry, the three prior days, the
all-time high, Werlein's 5-minute SMT, CRT and conflicting-SMT trim, Powell's 5-minute mechanism, the
real-money month rules and Werlein's process-and-outcome 2x2).

On the chart [TOOL] `nasdaq-playbook/guide.pine`: a TradingView indicator that draws these rules on
the candles with the same numbers as the tool: the windows (AM, Powell's 10:00-11:00, Werlein's
09:45-09:50 macro, lunch, PM, no entries after 15:30, flat by 15:50), the PO3 opens (the 04:00
pre-market open, 08:30, 09:30, 10:00) with their state (manipulated, no lower wick, untouched magnet),
PDH/PDL/PDC, the 3-day range, PWH/PWL, the pre-market high/low, the lunch low, relative equal highs
and lows, sweeps, FVGs with their 50% line (iFVG once a candle closes through), the new-day and
new-week gaps, the news blackouts and the dollar index. Every run prints the chart link of each stock
(1-minute candles) and the line to paste into the indicator's News times box (on a 13:00 early-close day also its Early close box line); every ticket prints its
Ticket box line (entry/stop/target/TP1/TP2). The tool decides; the indicator only shows you why.
README, "The rules on the candles", says how to add it.

The higher time frames [TOOL] `bias.htf`: every stock's 1H and 4H candles, built from its 5-minute bars of the
16 sessions before today (closed candles only, anchored at the 09:30 open as TradingView draws a stock's 1H and
4H). Their untouched swing highs and lows and equal highs/lows are liquidity (raid levels and targets), their
untouched bullish FVGs, order blocks, rejection blocks and breakers are tap zones (ICT Ep24's second trigger,
Powell's stacked-FVG rule on each), an entry inside one is ICT Ep12's chain (the "chain" confluence), and the
4H's last break of structure against a bullish daily skips a TJR long (D34) and is context for the others.

---

## Part 2: ICT 2022 Mentorship (episodes 1-41)

Michael J. Huddleston: an algorithm reprices markets to hunt stop liquidity (buy stops above old
highs, sell stops below old lows) and to rebalance FVGs. Built for US index futures (NQ, ES, YM;
micros MNQ, MES, MYM), later forex (avoiding JPY).

### Ep1 Introduction
- A stripped-down intraday model: no signal services, no lagging indicators. [TOOL] the models use price only.
- Yearning, learning, earning. [KNOW]
- Start on a demo/paper account. [TOOL] paper is the default; each model stays PAPER until its own record proves an edge (journal.py gate).
- Use micros (MNQ, MES) without full E-mini margin. [STOCKS] shares are sized to your max loss (nasdaq-budget); there is no contract size.
- Aim for one high-probability setup a week. [CHECK] [TOOL] one filled trade a day at most (trades_per_day 1); the A+ grade marks the best.
- A 3-4 month curriculum with a March break. [KNOW]

### Ep2 Elements
- Contract math: 1 handle = 4 ticks; ES $12.50/tick ($50/handle); MES $5/handle; NQ $5/tick ($20/handle); MNQ $0.50/tick ($2/handle). [STOCKS] a stock's tick is $0.01 ($0.0001 under $1); the risk per share x shares is your dollar risk (size.py).
- Top-down bias:
  - Weekly (weekend prep): will the week expand higher or lower (not where it closes), from seasonals, macro (the Fed, earnings) and the nearest draw on liquidity. [TOOL] bias.py: weekly closes making higher highs/lows or lower; FOMC weeks noted (newsday.py); a stock that reports earnings today or before the next open is left out of the day (`earnings_blackout`); May's bearish seasonal is on the ticket (Ep21). [TOOL] the weekend prep: `scan.py week` (on a weekend, the coming week): each day's news verdict, and for QQQ and SPY whether the week should expand higher or lower (the daily bias with the weekly line chart; never where it closes) toward the nearest draw (last week's high or low, an untaken weekly high or low, an unfilled new-week opening gap by its 50%); day.py prints the same weekly read every morning. [KNOW] the other seasonals (the guide names only May).
  - Daily (the primary anchor): old swing highs (buy stops), old swing lows (sell stops), unfilled FVGs. [TOOL] bias.draws and bias.day_map.
  - 1H/15m: midnight New York is the start of the day; overnight consolidations; relative equal highs/lows. [STOCKS] a stock trades from 04:00 ET (11:00 Cairo): the pre-market open stands in for the midnight open; the pre-market high/low are the overnight range (bias.premarket). Equal highs/lows: ict.equal_levels. The 1H chart (bias.htf): its swing highs/lows, equal highs/lows and arrays are on the map.
- Inducement: before a drop, price dips under a minor low to trap breakout shorts, then rallies above relative equal highs to trigger buy stops (reverse for longs). [KNOW] [TOOL] the models only enter after the stops are taken (the sweep).
- Execution: 1m/2m/3m during 8:30-11:00 AM NY. [TOOL] 1-minute bars, 16:30-18:00 Cairo (09:30-11:00 ET). [STOCKS] stocks open at 09:30, so 08:30-09:30 is pre-market (read for the map, not traded).
- Premium/Discount: the dealing range's low to high gives the 50% equilibrium. Shorts in premium targeting discount; longs the reverse. [TOOL] every long's limit is at or under the leg's 50% (ict.premium_discount; the "discount" confluence), every paper short's at or above it ("premium").
- Entry: after a sweep, a break of a short-term swing that leaves an FVG; enter on the retrace into the FVG (buy into a down-candle; never chase); stop under the FVG candle or the swept low; target the low-hanging fruit (the closest opposing high/imbalance across 50%). [TOOL] models.ict2022; never chase = a touch during the 5-minute heads-up is LATE and skipped.

### Ep3
- An MSS means an intraday draw to opposing liquidity, not a multi-day reversal; valid only after a stop hunt; price need only trade through the short-term swing (energetic displacement refined in Ep6). [TOOL] MSS only after a raid; displacement required (ict.displaced: a body 1.5x the recent median).
- 3-candle swing: the center candle's high above both neighbours (reverse for a low). [TOOL] ict.swings(n=1).
- Order block = CISD: a run of consecutive down-close candles inside sell-side liquidity (bullish) or up-close candles inside buy-side (bearish). The key level is the open of the first candle of the run; once violated, delivery flips. [TOOL] ict.order_block, ict.cisd.
- IRL: short-term highs/lows/FVGs inside the dealing range. [TOOL] TP1 = the nearest internal liquidity (models.pick_targets).
- Set TradingView to NY time; mark session highs/lows: Asia 7-9 PM (02:00-04:00 Cairo); London 2-5 AM (09:00-12:00 Cairo); NY 7-10 AM (14:00-17:00 Cairo); the pre-equities high/low before 9:30. [TOOL] the tool prints Cairo first, ET in brackets; NQ/ES London and Asia ranges (bias.market); the stock's pre-market high/low (PMH/PML); guide.pine draws the pre-market high/low on the chart and shows Cairo and New York time in its table. [STOCKS] a stock has no Asia/London session; its pre-market is its overnight.
- Avoid 12-1 PM lunch (19:00-20:00 Cairo). [TOOL] no entries 12:00-13:00 ET.
- PM setups 1:30-4:00 (often 2-3 PM). [TOOL] ICT's PM window 20:30-22:30 Cairo (13:30-15:30 ET; entries stop at 15:30, flat by 15:50).
- Two-FVG entry: with two bullish FVGs stacked in a leg, let price dip into the lower one and enter as it returns into the upper one. [KNOW] [TOOL] the models take the closest gap that reaches the discount.
- Deer-track backtesting: log annotated examples daily. [TOOL] journal.py logs every setup, taken or not; modeltest.py backtests.

### Ep4
- Start on the 15m chart with a vertical line at 8:30 AM (15:30 Cairo; the bellwether) to find the range, 50% and liquidity. [TOOL] the 08:30 open is on each stock's map (O0830); guide.pine draws the 08:30 line on the chart. [CHECK]
- Journal per example: (1) time from MSS to FVG fill, (2) entry-to-target duration, (3) entry fill clock time, (4) max drawdown before expansion, (5) IRL and ERL exits. [TOOL] journal.py: wait_min, held_min, fill_hm, mae_r, tp1_hit/target (journal.py week prints them).

### Ep5
- Use CME/Barchart volume/OI to trade the front month. [N/A] stocks have no contract months.
- Phases: morning 8:30-12:00, lunch 12:00-1:30, afternoon 1:30-4:00. [TOOL] AM window, lunch (no entries), PM window.
- Before 8:30 mark the obvious 15m swing high/low. [TOOL] the pre-market high/low.
- Three Drives: three pushes toward an old high/low build stop liquidity before a reversal. [TOOL] ict.three_drives (a Werlein confluence: three taps of the low).
- Displacement ("Elephant in a Pool"): an unmistakable energetic expansion leaving an FVG, not a slow poke. [TOOL] a slow poke is no trade (models.ict2022).

### Ep6
- Smart money (time first, then liquidity) vs retail (indicators, stops beyond obvious highs/lows). [KNOW] [TOOL] time windows are checked first (confirm_ok).
- FVG anatomy ("Paint Roller"): bearish = candle 1 low (upper edge) to candle 3 high (lower edge); limit 1 tick above the C3 high; stop above the C1 or C2 high. Bullish = C1 high (lower edge) to C3 low (upper edge). [TOOL] ict.fvgs; the long limit is 1 tick under the gap's top (C3's low).
- Displacement filter: the leg from displacement high to low after a raid; the FVG must be inside that leg, else no trade. [TOOL] gaps are searched from the raid onward only.
- Scan 15m, 5m, 4m, 3m, 2m, 1m until a clean FVG appears. [TOOL] ICT 2022 runs the cascade 5m, 4m, 3m, 2m, 1m on the displacement leg (models.leg_fvgs) and takes the highest time frame that shows a gap first; the 15-minute gap is the parent (an extra).
- The 9:30 first burst often runs opposite to the true direction. [TOOL] the models need a raid and a shift; the opening range low is a raid level.
- Take the first partial at IRL and target ERL. Don't move stops early; trail only once an intermediate swing breaks. [TOOL] half off at TP1 (IRL), the rest to the target (ERL: the final target is always external liquidity); on ICT 2022 tickets the stop moves only by the ladder and after TP1.

### Ep7
- On NQ daily, once a daily MSS + FVG point to an old high/low, stay committed; accept counter-trend days. [TOOL] the daily bias (bias.py) holds for the day.
- Learners risk 0.25-0.5% (<1%). Cut size counter-trend. [TOOL] see the risk section: your $50 is 2.5% of $2,000 (the tool tells you); counter-trend longs are skipped (or half size with counter_trend "half").
- Near 50% of a large daily range: intraday "surgical strikes" at nearby session liquidity. [TOOL] the "mid-range" flag (bias.three_day); on that day the final target of ICT 2022, Werlein and Powell is nearby session liquidity only (yesterday's high, the pre-market high, the 1H chart's highs, today's highs and untouched opens), never last week's high, the 3-day high, a daily draw or a gap (models.static_above surgical).
- SMT: NQ/ES sweep a low while YM doesn't print a lower low = confirmation; never trade SMT alone. [STOCKS] the stock against its index (QQQ for NASDAQ stocks, SPY for the rest): models.smt_with_index; SMT is one confluence, never a trade by itself.
- Cross-index timing: when ES taps its 2m FVG, enter NQ at that minute. [KNOW]
- George Angell leader contracts: advanced only. [KNOW]

### Ep8
- Forex.com feed; avoid JPY ("double returns"). [N/A] forex.
- Killzones: London 2-5 AM (09:00-12:00 Cairo), NY 7-10 AM (14:00-17:00 Cairo). [STOCKS] the stock market's own killzone is its open: 16:30-18:00 Cairo (09:30-11:00 ET).
- Expansion with no liquidity to the left: project -1 std dev from the pre-breakout leg. [TOOL] pick_targets falls back to -1 std dev of the leg.
- Check 6E vs 6J futures before trading crosses. [N/A] forex.

### Ep9
- PO3/AMD: accumulation, manipulation (Judas swing), distribution. On bullish days a Judas swing goes below the 00:00 open (often the London low of day) or the 8:30 open, into a 15m/HTF level. [TOOL] [STOCKS] an ICT 2022 AM raid must come under the 04:00 pre-market open (a stock's midnight open) or the 08:30 open, from 10:00 under the 10:00 open (models.manipulation); "entry under both opens" is a confluence; Powell's 10:00 model is the PO3 of the 10:00 open.
- An indecisive daily candle means a short retracement before continuation. [TOOL] bias.three_day flags it.
- A large overnight run means skip NY AM; wait for PM to raid the morning consolidation. [TOOL] NQ overnight over 2.8% (ES 2.2%) = skip the AM (bias.market: "overnight exhaustion").

### Ep10
- Calendar in NY time; Red and Orange only. [TOOL] newsday.py reads Forex Factory's US Red/Orange events, and official.py the Fed's, the BEA's and the Census Bureau's own calendars for every day past Forex Factory's two weeks.
- 8:30 smokescreen: false swings before the news, real displacement after. [TOOL] noted on 08:30 news days.
- 3-step bias: (1) framework (a sweep, an FVG tap or an MSS), (2) the next DOL (never pick tops/bottoms), (3) premium/discount. [TOOL] bias.bias scores the framework, the draw and the zone.
- Dual mindset: a bearish daily bias treats up-candles as sells; expect intraday Judas swings above the open. [TOOL] a bearish daily bias skips longs and grades the paper short instead (pool.in_play_info_short): the models then sell the up-moves into premium.

### Ep11
- On US bank holidays CME index futures halt at 1:00 PM ET (20:00 Cairo) and reopen at 6:00 PM ET (01:00 Cairo), not 2:00 PM (corrected by the 12-12 inspection); on early-close days they stop at 1:15 PM ET. [STOCKS] the stock market is closed on NYSE holidays (the calendar) and closes at 1:00 PM ET on its early-close days (us_data's calendar; no new entries and flat before it); it is open on Columbus Day and Veterans Day, which the tool makes study days (TJR D38).
- Bodies over wicks. [TOOL] BOS needs a body close (D6); the CISD and MSS are closes.
- Short-term vs intermediate swings on the 3m chart. [TOOL] ict.tiers.

### Ep12
- Swing tiers: STH/STL = 3-candle swing; ITH/ITL = flanked by lower STHs (higher STLs) or formed by rebalancing an FVG and rejecting; LTH/LTL = flanked by lower ITHs (higher ITLs) at an HTF PD array. [TOOL] ict.tiers.
- In a bearish trend up-close candles cap rallies and an ITH that rebalanced a bearish FVG must not break; a bullish trend the reverse; a break invalidates the premise. [TOOL] a long is closed when a candle closes under the intermediate low that rebalanced an FVG (models.walk: "invalid", the alert says sell the rest).
- Chain: daily DOL, 1H OB, 15m/LTF. [TOOL] the daily draw (bias.draws); the 1H and 4H charts (bias.htf): their untouched bullish order blocks and FVGs are tap zones, and a limit inside one is the "chain" confluence; the entry on the 1-minute chart.

### Ep13
- A high-probability bullish OB: (1) a down-close candle before an energetic up-displacement, (2) an FVG, (3) a narrative to buy-side liquidity. [TOOL] "the FVG overlaps the order block" confluence.
- 9:30 Judas lower into a discount 1H OB + LTF FVG + cross-index strength (ES leading NQ). [TOOL] SMT with the index.
- Pre-define entry, invalidation, risk, partials and targets. [TOOL] every ticket carries them.
- Trail behind OBs; pyramid only in decreasing sizes. [TOOL] ICT's mechanical trail is the ladder (checklist 19: 50%: the stop 25% closer; 75%: breakeven) and breakeven at TP1. [TOOL] beyond that, ICT 2022's trail under the order blocks (`ob_trail_models`): at breakeven, each time a close breaks an intermediate swing high (lower highs on both sides), the stop goes a tick under the order block that broke it (the TRAIL alert). The tool sends one bracket and never pyramids.

### Ep14 (live MNQ, 12 micros)
- A bullish MSS, the limit filled at the FVG low, targets 14,160, 14,180, 14,220. Ignore floating P&L; expect bull-flag pauses; check MES sympathy; take 50% (6) off above the first buy-side and move the stop to breakeven. [TOOL] half off at TP1 and the stop to breakeven (the TP1 alert).

### Ep15
- 1m Nasdaq tape before the March 2022 break; separate unfilled breakaway gaps from retracement entry gaps. [TOOL] a setup that runs to its first target without filling is MISSED and labelled a breakaway gap (never chased), with the index check of the breakaway-gap rule below; the journal and the weekend review keep the label. [KNOW] the 2022 tape.

### Ep16
- AM 8:30-12:00; lunch 12:00-1:00 (no new entries; passive profit-taking only); PM 1:00-4:00. [TOOL] lunch has no new entries; an ICT 2022 trade still open at 12:00 (19:00 Cairo), in profit and short of TP1, sells half there and moves the stop to breakeven (the LUNCH alert; `lunch_partial_models`).
- Multiple setups: each new displacement breaking a short-term swing makes a fresh 1m FVG while the HTF draw holds. [TOOL] the models look again after a setup expires.
- Reject 5-candle MT4 fractals. [TOOL] swings are 3-candle.
- Body-to-body Fib from the fulcrum point (ignore wicks); best when it overlaps an HTF PD array under relative equal lows. [KNOW] [TOOL] ict.fib.
- PM reversal and Friday short-covering (discount to premium). [TOOL] a Friday PM long after the AM took sell-side is the "friday" confluence (models.ict2022), and ICT's TGIF (models.tgif_extra).
- An old high acts as support only when aligned with a higher draw + an overlapping imbalance. Mitigation blocks. [TOOL] a daily FVG holding a broken old high is a tap zone only while a draw sits above ("fvg+old high"); ict.mitigation_block (a breaker without the stop run: a higher low, then the close through the high) makes untouched daily mitigation blocks tap zones.
- Decreasing pyramid (5, 3, 2; never 1, 2, 4, 8). [KNOW]
- Positive first-person backtest notes. [TOOL] journal.py note.

### Ep17
- EUR/USD: swept relative equal highs + untouched equal lows; cascade 1H, 15m, 5m, 4m. [N/A] forex; the cascade is [KNOW].
- Bearish: shorts above the 00:00 open inside a 1H imbalance. [TOOL] the paper short: an entry above the 04:00 pre-market open (a stock's midnight open) is its PO3 confluence, a limit inside a 1H bearish FVG or order block ICT Ep12's chain.
- News after 10 AM (CAD, crude) extends the forex NY window. [N/A] a forex window (7-10 AM NY); the stock AM window stays 09:30-11:00 and [TOOL] the blackout follows each release.
- Projections activate only after the referenced low breaks. [TOOL] Werlein's -2.0/-2.5 projections are measured only once the CISD broke its level (models.werlein); ICT's -1 projection only from a leg that made the MSS.

### Ep18
- Three-pane layout: daily, 1H, 15m. [TOOL] day.py prints the three TradingView links for each FOCUS chart. [CHECK] lay them out.
- The 15m FVG is the parent; 5m FVGs are subordinate. [TOOL] an entry FVG inside a 15-minute bullish FVG is a confluence (models.parent_fvg); ICT Ep24's second trigger taps today's 15-minute FVGs.
- One working bias; don't flip on noise. [TOOL] one daily bias a day.
- Control dollar risk by sizing. [TOOL] nasdaq-budget sizes to your max loss.
- Review screenshots against D/W every weekend. [TOOL] journal.py week. [CHECK]

### Ep19
- Midnight open: the daily PO3 anchor (the exact 00:00 candle open). [STOCKS] the 04:00 pre-market open (PMO) and the 09:30 open.
- 8:30 open: the news embargo lift and the "last ditch" PO3; below both on a bullish day = deep discount. [TOOL] O0830 on the map; "entry under the opens" confluence.
- Bearish OB levels from easiest to least likely: (1) low, (2) body open, (3) mean threshold (50% of the body), (4) high (should hold). [TOOL] ict.order_block gives low, open, mean, high.
- Purge and Revert: sweeping sell stops below a short-term low at or below 50% of the daily range points back to the highest high of the last 3 days. [TOOL] bias.three_day "purge and revert"; the 3-day high is a target.
- Rattlesnake Rule: back away from messy charts. [TOOL] models.chop_check (efficiency and overlap) on the 1-minute chart; bias.chop on the 1H: a muddy 1H is graded skip and the focus picks a clean 1H first.
- Don't over-leverage demo; trade 1 micro realistically. [TOOL] paper tickets are sized exactly like real ones.

### Ep20
- DXY teeter-totter. [TOOL] the dollar index's 5-day state (rising, falling, flat; bias.market) gates every long (models.dxy_check: `dxy_filter`).
- London Open 2-5 AM: sweep the old weekly high, 15m, a 2m low break, a limit at the 2m FVG, the first partial at 50% of the leg. [N/A] forex session.

### Ep21
- A rising DXY = risk-off (bearish FX and indices); May bearish seasonal. [TOOL] no long while the dollar rises; a falling dollar is the "risk-on" confluence; in May every ticket notes the bearish seasonal (context, never a block: the guide pairs it with the dollar). [KNOW] the other seasonals.
- Compressed PO3: price never rallies above 00:00 or 8:30: take smaller continuation FVGs or stand aside. [TOOL] mirrored for longs: price that never trades under the 04:00 and the 08:30 open is flagged an ultra-heavy trend day on the ticket (models.ultra_heavy, context). [KNOW] the continuation entries.
- 9:30 is only a volatility event, never an automatic trigger. [TOOL] no model trades the open by itself.
- Two-FVG risk: enter the closest FVG; size the stop to tolerate a wick into the deeper one. [TOOL] the closest gap in discount is taken and the stop sits under the swept low, below every gap of the leg.
- No overnight/weekend holds; 90 min-2 hours max. [TOOL] flat by 22:50 Cairo (15:50 ET); the 2-hour hold limit (max_hold_min 120).
- Time and price separation before breakeven. [TOOL] on ICT 2022 tickets the stop moves at 50% (25% closer) and 75% (breakeven) of the way, or after TP1.

### Ep22
- ES tape 8:30-11:00. Fib levels: 0, 0.5, 1, OTE 0.62/0.705/0.79, std dev -0.5/-1/-2. [TOOL] ict.FIB_LEVELS, ict.STD_DEV; the OTE confluence.

### Ep23
- Sweep = a shallow poke and reversal; run = an energetic expansion through liquidity. [TOOL] ict.sweep_or_run: only a sweep counts.
- FOMC (2:00/2:30): don't trade live (pre-2:00 = gambler setups). Stages: knee-jerk, whipsaw, repricing ~2:30 into a discount FVG, real expansion. [TOOL] FOMC days are study days.
- A short's FVG target can be the HTF long entry. [KNOW]
- Fib body-to-body normally; wick-to-wick on FOMC/NFP. [TOOL] models.proj_leg (FOMC and NFP days are study days, so the wicks matter in the replays).

### Ep24
- The only two triggers: (1) Liquidity raid: sweep old highs/relative equal highs, the nearest short-term low, a displacement close below, enter the FVG in that leg; (2) Old FVG: rally into an old HTF bearish FVG (piercing the lower edge is enough), same steps. [TOOL] ict2022's raids (mirrored for longs); open daily gaps are on the map.
- A tap and sweep with zero displacement = no trade. [TOOL]
- Every trade starts underwater by commission/spread; journal that you'll take losses. [TOOL] costs both sides in every R; the max_cost_r rule; the stop alert says losses are part of it.

### Ep25
- Daily Rebalance: after a wide bearish day (Monday), mark the low of 2 days ago (Friday); Tuesday may rally to it, printing a doji, before dumping under Monday's low. [TOOL] bias.three_day "daily rebalance".
- Buy-side liquidity must be swept first for the bearish setup. [TOOL] (mirrored: sell-side first for longs).
- Shade the displacement leg's 50%; scan 5m to 1m; shorts fill at or above 50%, longs at or below. [TOOL]
- Stop 1-2 ticks beyond the FVG-forming candle (or the swing on micros); no trailing until a meaningful swing breaks. [TOOL] 2 ticks under the swept low (buffer_ticks).
- The day starts at midnight NY; Asia-night traders: JPY/AUD/NZD on 1m-5m. [N/A]

### Ep26
- ES counter-bias long: sweep equal lows inside an FVG; down-close candles act as bullish OBs; partials at short-term buy-side. [KNOW] (counter-bias longs are skipped by default.)

### Ep27
- Counter-trend after a multi-day drop sweeps and reclaims equal lows: Friday squeeze to equal highs (12,553.25 NQ). 9:30 sweeps the London lows; lunch pullback below 50% into a 5m/2m FVG + bullish OB ~2:00 PM; partials above 50%. [KNOW]
- Never trade from a phone. [TOOL] GET READY and every PLACE NOW alert say it. [CHECK] the phone gets the alerts; place orders from the computer.
- RAS backtesting. [KNOW]

### Ep28
- A silent 2m36s ES execution: a calm entry, breakeven only after structure. [KNOW]

### Ep29
- Pre-Fed narrow-range day. [TOOL] the day before an FOMC decision is flagged.
- NQ prints two lower lows (including below the 10 AM low) while ES refuses: long ES. [TOOL] buy the stronger (the stock holding while its index breaks).
- A bearish 1m FVG below 50% fails. A close-proximity entry is fine with bias + SMT. [TOOL] a paper short's limit is only at or above the leg's 50% (premium), a long's at or under it; the FVG edge is the close-proximity entry.

### Ep30
- Bottom-up 1m to daily. Price stops 1 tick short of the AM high, dumps at 2:00 to sweep lunch equal lows into a 1m/15m discount FVG + OTE, then runs at 3:00 through daily buy-side 12,553.25. [KNOW]

### Ep31
- Join mid-delivery via continuation FVGs. A 15m bearish OB, a 5m/1m FVG + a completed swing high, short on the close, stop above the FVG high. Trail faster in high volatility. [KNOW] Partials before lunch: [TOOL] the LUNCH partial (see Ep16).

### Ep32
- A bearish outside day stopping 1 handle short of an old low (3855) means a choppy consolidation day next; mid-range odds 50/50. [TOOL] bias.three_day "outside day", "mid-range".
- MOC 3:00-4:00 (22:00-23:00 Cairo): a stop run outside the daily range, a 1m MSS + FVG back to the 50% daily midpoint into 4:00. [KNOW] entries stop at 15:30 ET; flat by 15:50.

### Ep33
- Wait for a decisive 15m swing low break in noise; never short broken lows without an FVG; 1m ranges >= 50% premium on urgent runs; 1:30-3:00 PM Friday reversal. [KNOW] [TOOL] the paper shorts sell only a retracement into an FVG or order block at or above 50% of the leg, never a broken low.

### Ep34
- Sunday Opening Gap (6 PM NY): extend it all week (especially FOMC weeks); true gaps are magnets. [STOCKS] the new-week opening gap (Friday's close to Monday's open) and the last day's gap, from daily bars: ict.opening_gaps; their 50% (CE) is on the map; FOMC weeks are noted.
- Anchor the Fib on the impulsive leg in the trade's direction. [TOOL]

### Ep35
- A daily candle through a bearish OB's mean threshold means strength. [TOOL] bias.ob_through: yesterday's close through the 50% of the bodies of a recent daily bearish order block that worked and had held adds +0.5 to the daily bias (strength); through a bullish one's, -0.5 (weakness, the paper short's strength).
- Anchor the second stage of a two-stage range. [TOOL] Powell's 50% reset protocol (ict.unbalanced_leg).
- TradingView Compare SMT: plot source Low for bullish, High for bearish. [TOOL] smt(use="wick"/"body").
- A strong move before 7 AM means a deeper pullback + 8:30-9:30 SMT. [TOOL] NQ/ES before 07:00 ET (bias.market "pre7"): an AM long then needs SMT with its index, and after a run up an entry in the OTE, 62% or deeper (models.pre7_check).
- HRLR = fading stacked bullish OBs. [KNOW]
- Before Monday holidays trade Friday AM only and take Monday off. [TOOL] newsday: Friday before a Monday holiday = AM only, half size.

### Ep36
- Roll ~2 weeks before expiry (M to U). [N/A]
- A double sweep of 9:30 bottom-pickers with no bearish FVG. [TOOL] an ICT 2022 confluence ("a double sweep").
- Finish NFP-week trading by Wednesday. [TOOL] Thursday and Friday of NFP weeks are study days.

### Ep37
- Bullish breaker: low, high, lower low; the intermediate high extended; reclaimed + overlapping a daily FVG. [TOOL] ict.breaker.
- Halt trading Wednesday of NFP weeks; NFP Friday as a 1m/5m study only. [TOOL] (the tool follows Ep36: trade through Wednesday, with a caution; then study.)
- Conditional bias. [KNOW]
- Log FVG dwell time, duration and positive notes; review weekly/monthly. [TOOL] journal.py.

### Ep38
- Abandon a bias when the draw is missed with zero setups + an opposing daily FVG holds + an opposing 9:30 SMT + a 15m shift with a 15m FVG. [TOOL] models.bias_flip: once all four are there (and no valid setup came first), no long is valid for the rest of the day.
- FVGs needn't fully fill (unlike Chris Lori's liquidity voids). [TOOL] the limit sits at the gap's edge.
- The 1m-5m model = scalping; day trading = 15m/5m around midnight PO3. [KNOW]
- Fast-market lunch: retracing into a discount FVG going into lunch. [TOOL] when today's range is a daily ATR or more (`fast_market_atr`), ICT 2022 works 11:00-13:30 ET through lunch (`fast_lunch`).
- Four entries inside a discount FVG: (1) an OTE limit 62-79%, (2) Turtle Soup, (3) an FVG edge limit below 50%, (4) a buy stop above the prior swing high (least preferred). [TOOL] (3) is the default; (1) is a confluence; (4) is never used: every ticket is a limit, so nothing is chased. [CHECK] (2) Turtle Soup (a buy limit just under a short-term low inside a confirmed discount FVG, filled by the raid of its sell stops) is yours to place by hand: the tool's one limit per setup sits at the gap's edge.
- Roll on Barchart the day next-quarter OI passes. [N/A]

### Ep39
- Time first, PD array second; normal ranges obey programmed boundaries until intervention (FOMC). Equal lows are not automatic reversals (a 4070 breach to the daily FVG at 4040). [TOOL] a sweep of relative equal lows with an unfilled daily bullish FVG within a daily ATR below is no trade (models.deeper_draw).
- Bearish breaker: a raid above highs, a break of the prior low, a return to the lowest down-close candle before the stop-run high (needs a downside DOL). [TOOL] ict.breaker (both sides).
- Failed order flow: multiple sell-side sweeps with no expansion + piercing a supporting bearish OB = trim. [TOOL] mirrored for longs: two new lows after the fill with no displacement and a close under the supporting order block's mean = out (models.walk, ICT 2022).
- Caleb's 5-point ES model: (1) 8:30: sell above / buy below the midnight open; take 5 handles ($250 a mini) and stop; (2) 9:30 only if 8:30 was missed or stopped; (3) 1:30 PM / 3-4 PM MOC; demo the PM if the AM won; (4) full size only on Medium/High news days. [TOOL] (2) the open; (3) PM tickets are PAPER when the AM won; (4) blank days are study days (half size with "blank_day": "catalyst"). [STOCKS] (1) stocks don't trade at 08:30 for most retail brokers' tickets.

### Ep40
- Realistic bias: (1) weekly expansion, (2) top-down DOL W, D, 4H, 1H, 15m, 5m-1m, (3) Forex Factory Red/Orange (ignore Yellow), (4) killzones only on news days. [TOOL] bias.py (weekly, daily, and the 4H and 1H from bias.htf), the 15-minute chart from the 1-minute bars, newsday.py.
- Ignore FOMC whipsaw wicks when anchoring. [TOOL] the daily dealing range reads FOMC days by their bodies (bias.bias whipsaw; newsday.fomc_days).
- London Close 10-11 AM: take ~80% off FX (12 PM on USD/CAD oil days); London forms the HOD/LOD ~70% of the time. [N/A] forex.
- Risk-on via USD/CAD; SMT EUR/GBP and AUD/NZD to buy the leader. [N/A] forex. On elongated post-news FVGs short only in the premium half: [TOOL] mirrored for longs: a gap made in the 30 minutes after a release gets its limit at or under its 50% (models.post_news); a paper short's at or above it, as taught.

### Ep41
- The gold standard: FVG + OB + OTE (62-79%) after closing a 15m FVG + MSS in 1:30-4:00 PM after a 1:00 PM lunch low. [TOOL] the grade rises with each confluence (A+ = 6+).
- Sizing with a hard stop: $10,000 x 1% = $100 / a 9-point ES stop = $11.11 a point: too small for ES ($50 a point), so MES ($5 a point): 2 micros ($90 risk). A 25.5-point target = $255 (>2.5R). [TOOL] size.py does this for shares: max loss / (risk a share + costs), whole shares, under every other limit.
- 1% a day x 20 days = ~22% a month (or one 5% trade a week). Commit 6-12 months. [KNOW]

### ICT's risk ladder [TOOL] `journal.py ladder`
- Base risk 1.0% max (0.25-0.5% while developing; less counter-trend). Your setting: max_loss_per_trade_usd; the tool prints its percent of your budget every day.
- After the 1st loss, 0.5% until 50% of the loss is recovered. [TOOL] x0.5 until half the loss is won back.
- After the 2nd consecutive loss, 0.25% (three straight losses = 1.75%). [TOOL] x0.25.
- At 50% of the way to the target, reduce the stop distance by 25%. [TOOL] the ladder alert at 50% (ICT 2022 tickets: `ladder_models`).
- At 75%, move the stop to breakeven. [TOOL] the ladder alert at 75% (ICT 2022 tickets). The other models manage their own way (Part 6, 9. Risk).

### ICT's New York schedule, in Cairo time [TOOL]
| New York | Cairo | What | The tool |
|---|---|---|---|
| 00:00 | 07:00 | Midnight: the PO3 anchor | [STOCKS] the 04:00 pre-market open (11:00 Cairo) |
| 2-5 AM | 09:00-12:00 | London (FX; London makes the HOD/LOD ~70%) | [N/A] for stocks; NQ/ES London range read |
| 7-10 AM | 14:00-17:00 | NY FX | [N/A] |
| 8:30-11:00 | 15:30-18:00 | Index AM (8:30 embargo + 9:30 open) | the day.py run starts 15:00 Cairo; models 16:30-18:00 |
| 10-11 AM | 17:00-18:00 | London Close (~80% off FX) | Powell's 10 AM window |
| 12-1 PM | 19:00-20:00 | Lunch: no new entries | no entries; an open ICT 2022 trade short of TP1 sells half at 19:00 |
| 1:30-4:00 PM | 20:30-23:00 | Index PM (2:00 lunch sweep; 3-4 PM MOC) | ICT's PM window to 22:30; flat by 22:50 |

### ICT's 20-item checklist (`playbook.py checklist` prints it with today's answers)
1. NY time zone; Forex.com feed; no JPY; front month on Barchart; roll when OI exceeds. [TOOL] Cairo and NY times; [N/A] the rest.
2. Red/Orange only; ignore Yellow; skip blank days; stop by Wednesday on NFP weeks; Friday AM only before Monday holidays. [TOOL] newsday.py (blank days are study days by default; "blank_day": "catalyst" trades stocks with their own catalyst at half size).
3. Weekly expansion bias + seasonals (never predict the close); DXY risk-on/off. [TOOL] bias.py, the dollar index.
4. Daily swings, equal highs/lows, unfilled FVGs, breakers; daily OBs with 4 levels. [TOOL] bias.day_map, ict.
5. The Sunday 6 PM gap extended all week. [STOCKS] the new-week opening gap from daily bars.
6. 3-day context (Daily Rebalance, Purge & Revert), Outside Day/Consolidation, mid-range chop, Rattlesnake. [TOOL] bias.three_day: Ep32's outside day (closed bearish within 0.15 daily ATR above an untaken old daily low, or the mirror) is the caution and a consolidation day; any other outside day is shown, never a block; chop_check (the last 30 minutes of the 1-minute chart and today's 15-minute FVGs); the 1H chart's chop (bias.chop: net progress and overlap of the last 14 1H candles): a muddy 1H is graded skip, and the focus picks a clean 1H first.
7. Overnight exhaustion: skip the AM; a pre-7 AM run: a deeper pullback + 9:30 SMT. [TOOL] bias.market.
8. Mark midnight, 8:30 and the 15m bellwether line. [TOOL] PMO, O0830 on the map; guide.pine draws both on the chart.
9. Session pools: Asia, London, pre-9:30 swings, equal highs/lows, Three Drives, 15m parent FVGs. [TOOL] the map, ict.
10. SMT compare: ES/NQ/YM, EUR/GBP, 6E/6J; plot source Low/High. [STOCKS] stock vs QQQ/SPY.
11. Killzones and news rules; never trade FOMC/NFP live while learning. [TOOL]
12. Two triggers + PM/MOC variants. [TOOL] raids; old daily, 4H, 1H and 15-minute gaps; the PM lunch-low raid 13:30-14:30 (20:30-21:30 Cairo, `pm_raid`); the MOC variant.
13. Energetic MSS + FVG + SMT; the stronger asset for longs; the flip/abandon rule. [TOOL] (models.bias_flip).
14. Cascade 5m to 1m; Fib on the impulsive leg (2nd stage; ignore FOMC wicks); shorts >= 50%, longs <= 50%; the gold standard. [TOOL] all of it.
15. Limit at the FVG edge (1 tick past C3), OTE, Turtle Soup; close proximity OK; Two-FVG; heavy-day continuation or flat. [TOOL] the FVG edge limit (the gap's nearest edge: the close-proximity entry), the OTE confluence, the two-FVG stop; [CHECK] Turtle Soup: it buys the raid itself, before the shift; every model here waits for the shift first (the safer reading of the same idea), so it stays a by-hand entry.
16. Exact size + hard stop; no mental stops; no phone; 0.25-0.5% learning (1% max); micros when minis exceed risk. [TOOL] exact shares and a bracket stop; the no-phone reminder on GET READY and PLACE NOW; [CHECK] no phone.
17. Drawdown ladder; caps 1-2 AM / 1-2 PM (demo the PM if the AM won); 90 min-2 hr holds; no overnight/weekend. [TOOL]
18. Partials at IRL (or 5 ES handles); runner to ERL/projection (body-to-body normal, wick-to-wick FOMC/NFP, -1 SD); FX ~80% off 10-11; pyramid decreasing. [TOOL] half at TP1, the rest at the target.
19. Mechanical trailing (50%/75%); ignore floating P&L; exit early if a rebalanced ITH/ITL breaks or repeated sweeps stall and the supporting OB fails. [TOOL] the ladder and both early exits (models.walk).
20. Journal MSS-to-fill time, entry time, duration, max drawdown, IRL/ERL exits; positive first-person notes; weekend review. [TOOL] journal.py.

---

## Part 3: TJR Boot Camp (days 1-54)

Launched May 26, 2023 (a Day 55 epilogue before Boot Camp 2.0). Lessons alternate technical and
psychology until Day 32, in 3-part cycles. He discovered sweeps on GBP/JPY ("London fakeouts" faded
with a 15-pip stop). TJR LLC doesn't track student performance or guarantee profits. 2025-26
additions: the iFVG as the #2 confluence, breaker blocks, SMT. [KNOW]

### The five ranked confluences [TOOL] models.tjr
1. Liquidity (reversal and target).
2. iFVG (reversal: a candle closes completely through a trending FVG). [TOOL] ict.inversions.
3. FVG (continuation).
4. Equilibrium (the Gann box 50%: below = discount buys, above = premium shorts).
5. BOS (confirmation: a full body close beyond the most recent swing).

### The days
- D1: a two-way contract; a 1-2 year timeline; cut 1 hour a day of social media; motto "We can do all things". Homework: a notebook, 1 hour a day. [KNOW]
- D2: OHLC on 5m SPX500; "wicks don't lie"; judge closed candles only; no multi-candle patterns; single-candle only (doji, long-legged, cross/inverse cross/dragonfly, hammer/inverted hammer, a strong full-body close). Homework: 10 doji/rejection screenshots. [TOOL] closed bars only (live: only bars that have closed); ict.candle_kind.
- D3: 21 days = a habit, 60 = a routine, motivation dies on days 7-8; one uncomfortable habit; 1% better. [KNOW]
- D4: uptrend HH/HL, downtrend LL/LH, consolidation; the HTF overrules (W, D, 4H, 1H, 15m, 5m, 1m); LTF sweeps join HTF extensions; the line-chart hack; 1-2 pairs max. Homework: forecast W/D/intraday. [TOOL] bias.py uses weekly closes (the line chart); the daily bias overrules. [STOCKS] "1-2 pairs": the tool watches up to 20 stocks in play but sends one ticket at a time.
- D5: 3 ten-year goals, 30 steps, daily vocalization. [KNOW]
- D6: the 2-candle high/low rule. BOS checklist: (1) identify the trend, (2) in an uptrend watch the most recent low, (3) in a downtrend the most recent high, (4) a bearish BOS = a full body close below the recent low's wick, (5) a bullish BOS = a full body close above the recent high's wick. Wicks never count (wick-only = a sweep). Homework: 10 BOS + 10 fakeouts. [TOOL] ict.breaks (body closes only).
- D7: modular mixing; don't compete. [KNOW]
- D8: liquidity = resting stops/limits; counterparty mechanics; sweep = potential, BOS = confirmation. [TOOL]
- D9: only 100-200 of ~20k persist; one detox day off a week. [KNOW]
- D10: stops + breakout orders sit together; sweeps take both; fractal. Homework: 5 sweeps x 3 TFs. [KNOW]
- D11: losses (-$9k, $10k to $112k lost); stay neutral; demo until profitable; a robotic EA; annual %; days off when compromised; ban "can't". [TOOL] demo until profitable = the per-model edge gate.
- D12: Sweep + BOS + HTF trend (model 1). [TOOL]
- D13: a 1-3% daily risk cap (1% = 100 losses to blow up); treat small accounts like $200k; year 1-2 losses = tuition. Homework: a lot-size calculator. [TOOL] max_daily_loss_usd; size.py is the calculator.
- D14: FVG = imbalance = liquidity void; retracement/continuation. [KNOW]
- D15: the root-cause pyramid; never list strategy as the top problem; broke = 9-to-5, demo. [KNOW] [TOOL] journal.py note --cause.
- D16: FVGs are continuation only. Bullish: C1 top wick to C3 bottom wick; bearish the reverse. Overlapping wicks = invalid. Never blind-limit; wait for a reaction or an LTF BOS. [TOOL] gaps need no overlap; every limit comes after a BOS/iFVG.
- D17: approach charts intending not to trade; 30-minute blackout breathing. [CHECK]
- D18: Sweep + BOS + FVG + LTF (5m); unfilled wicks. [TOOL]
- D19: Forex Factory: uncheck Yellow; keep Red/Orange/Gray; only your currencies. Banned: CPI, PPI, FOMC, NFP. On other Red/Orange wait 15-30 minutes; skip if huge wicks. The fraction rule: good for the base = pair up; good for the quote = pair down; good for USD = SPX500 down; bad for USD = SPX500 up. [TOOL] banned days = study days; 30 minutes after other releases (news_wait_min); USD events only; Yellow ignored; Gray (Forex Factory's non-economic events) shown with no rule of its own; violent wicks after a release in the session (3x the candles before it) end that session (models.violent_check). The fraction rule: official.py reads each Red/Orange number against its forecast (TradingView) after the release; better for the dollar = good for USD = stocks down, worse = bad for USD = stocks up (an unemployment rate or jobless claims under the forecast is the better number); see Part 6, 7. Time.
- D20: OB = the opposing move that swept liquidity before the BOS; 1 OB per trend; retracement priority OB, FVG, equilibrium. [TOOL] models.tjr picks the OB first.
- D21: emotionless on wins; 1 trade a day; audit wins. [TOOL] trades_per_day 1.
- D22: the OB is the whole leg; match the stop to the OB timeframe or scale down; a 1:12 example. [KNOW]
- D24: Sweep + BOS + OB + FVG + HTF + LTF confirmation. [TOOL] model 4.
- D25: winning streaks blow up accounts; highest odds at the open. [CHECK] [TOOL] the window starts at the open.
- D26: the discount/premium validator. [TOOL]
- D27: the live transition with a $100 account at 1% ($1); back to demo after heavy losses. [TOOL] two losing days do not stop you, but the ladder cuts risk.
- D28: the Gann box at 0/0.5/1; drag to new extremes. [TOOL] the leg's 50%.
- D29: a 4-part plan: (1) pre-designated risk (1 trade a day; 2 max for pros splitting the risk); (2) session: the first 1.5 hours after the NYSE open, avoid Asia, a news cutoff; (3) the single-pair rule; (4) confluences + daily bias. [TOOL] (1), (2) (TJR's window is 16:30-18:00 Cairo) and (4). [TOOL] (3): the stocks in play change every day, so the tool keeps ONE focus chart a day (`focus` 1: the single-chart rule; the best pre-open grade, a clean 1H chart before a choppy one: ICT Ep19's Rattlesnake rule, then the opening-range RVOL) and one ticket at a time; `"focus": 2` in `models_settings` allows D4's "1-2 max".
- D30: execution models: M1 Sweep + BOS (riskiest), M2 + OB, M3 + FVG, M4 + OB/FVG + 50% EQ (safest for beginners). [TOOL] the variant names the model; model 1 alone is never sent (it lacks a retracement zone).
- D31: hard work. D32: M1/M2 drills. D33: M3/M4 drills; delete blown-through FVGs; a 7-confluence stack. [TOOL] blown-through (inverted) gaps are dropped.
- D34: most of SPX's daily candle prints at the open. Bias: (1) weekly line chart, (2) daily BOS anchor, (3) 4H/1H blocks, (4) 15m/5m execution. Skip, or use conservative TPs, if the 4H conflicts with the daily. [TOOL] bias.py; a TJR long needs the last daily BOS up; a bullish daily inside a falling weekly is skipped; a 4H whose last break of structure was down skips a TJR long (bias.htf, models.h4_down: the stricter "skip"), lowers the pre-open grade from A to B and is context on the other models' tickets; the 4H/1H blocks are tap zones and targets.
- D35: price action overrides fundamentals; FX 15m/5m; SPX500 5m/1m. [TOOL] 5m confirmation, 1m entries.
- D36: the retracement ladder 1m BOS -> 5m retrace, 5m -> 15m, 15m -> 1H, 1H -> 4H, 4H -> D, D -> W. No reaction = ignore. Gold 1:4.79 TP1, 1:13.5 final. [KNOW]
- D37: priority bias > execution > SL > TP. Target opposing blocks on the execution TF or one higher (never 1m micro levels). TP1 >= 1:1; 3-4 TPs; close at breakeven if stalled. [TOOL] TP1 at least 1:1 for TJR; TP1, TP2 and the target from the map, the 5-minute swing highs and the 5-minute opposing FVGs; out on an opposing 15-minute BOS; the 2-hour limit.
- D38: stop beyond the sweep (exception: the OB/FVG if the sweep ruins R:R) + a spread buffer >= 0.5 pt (~4 ticks SPX); half size pre-holiday; a strict ban on US bank holidays (even FX). [TOOL] all three.
- D39: lot calculators; check the contract size; 3 tiers: normal 1x, de-risk 0.5x (news/holidays), confident 2x (forbidden for beginners). [TOOL] de-risk x0.5 on news/holiday days; never 2x.
- D41: 2 losing days isn't a streak (2-3 losing weeks is); micro-tweaks, never abandon; 100% accountability. [KNOW]
- D42: no bar replay; weekend static review (1-2 setups a day) + demo forward testing. [TOOL] journal.py week; paper.
- D43: the Sunday routine: the FF weekly map (skip Wednesday CPI, Thursday PPI/Claims) + M, W, D, 4H markup. [TOOL] `newsday.py week`.
- D44: grade 30 minutes before the open; skip chop, conflicting HTFs and counter-daily LTF; the best traders take most days off (~8 trades a month). [TOOL] grades A+ to C; chop and counter-daily skipped.
- D45: no missing link; one move; log skipped setups. [TOOL] every skipped setup is journaled with its reason.
- D46: the journal: pair (1), session (NY/London; cut Asia), risk % (1-3% max), confluences + HTF structure, plan compliance, emotions + root cause, improvements. [TOOL] journal.py rows + `journal.py note --emotion --cause --followed --improve`.
- D47: a CPI 27-point pre-market candle -> a dead range. The GJ strategy: Asian/London H/L sweep -> BOS + OB. [KNOW]
- D48: mock-trade banned days. Pure equilibrium trades need a body close back above 50% + a fresh BOS. No retracement trades except weekly retraces where daily + LTF align. Skip if the OB was never tapped. [TOOL] study days = mock trades; a TJR "50% in discount" entry only after a dip under 50%, a body close back above it and a fresh 1-minute BOS (models.pure_eq).
- D49: the -$9k SPX recap. [KNOW]
- D50: avoid Wednesday GBP CPI; wait past 10 AM Thursday on home sales. [TOOL] blackouts after each release.
- D51: yearly perspective; losses end work 1.5 hours early; 30-minute meditation; a screen-time audit. [CHECK]
- D52: cut a counter-daily short to 1/10 size; exit on a 15m BOS after 2.5 hours of chop (+$199.09). [TOOL] counter-daily skipped (with `counter_trend` "half" TJR takes it at 1/10: `tjr_counter_size`); out on an opposing 15-minute BOS; the 2-hour limit.
- D53: GJ: a daily OB + London/Asian high sweep -> a 1m bearish BOS -> TP1 at the OB, 50% off (+$19k) + breakeven. [TOOL] half off at TP1, breakeven.
- D54: 0 trades, 100% compliance (SPX ripped 6 pts in 2 minutes with no pullback; a gold short against bias cancelled; an Asian GJ short skipped). [TOOL] no pullback = MISSED, never chased.

---

## Part 4: Justin Werlein's Forever Model

In February 2026 a re-uploaded deleted video showed him admitting he wasn't profitable live: treat the
model as an ICT-derived template to backtest independently. [TOOL] modeltest.py, the edge gate.

- The 4 reasons markets move: hunt liquidity, generate liquidity, rebalance FVGs, rebalance to 50%. [TOOL] every setup names the reasons it rides ("Why it moves" on the ticket); a setup with none is no trade (models.drivers_of).
- NQ & ES (MNQ/MES) in NY AM; live CME data (else 10-15 minutes delayed); keyboard shortcuts; 95% of the time doing nothing. [STOCKS] US stocks are real-time on TradingView; the NQ/ES futures it reads for context are 10 minutes late (said in every run).

### Pillar 1: HTF context, a sweep or a POI rejection
- Mark W/D/4H/1H/15m external/internal liquidity, the prior week's high/low, Asia high/low, London high/low, the prior NY high/low, HTF FVGs and 50%. [TOOL] the day map (PWH/PWL, PDH/PDL, PMH/PML, gaps and their CE, the 4H and 1H swings, equal levels and FVGs: bias.htf); guide.pine draws the daily and session levels on the chart.
- Wait for a sweep with a lack of displacement, or an HTF FVG rejection. [TOOL]
- After a 60+ point overnight move, expect a morning rebalance/manipulation leg. [TOOL] NQ/ES overnight range flags.
- Hold a loose bias; let the first 5 minutes of NY confirm. [TOOL] the stocks in play are picked at 09:35, after the first 5 minutes.

### Pillar 2: SMT NQ vs ES (including hidden SMT on bodies)
- Short the weaker asset, long the stronger. [STOCKS] long the stock when it is stronger than its index.
- It marks the protected swing (the stop). [TOOL]
- Breakaway gaps: ES taps its FVG + LTF SMT while NQ misses: NQ leaves without filling. [TOOL] for a stock: a MISSED setup is labelled a breakaway gap; when the index pulled back at least twice as far as the stock between the setup and the run, the label says so (SMT: the stronger one leaves without filling). Never chased.

### Pillar 3: CISD + iFVG + displacement + wick CE
- CISD: the body open of the first candle in the final run of down-closes (longs); price must close through it with displacement. [TOOL] ict.cisd.
- iFVG: an opposing FVG closed through (a fast V-inversion is strongest). [TOOL]
- CE: 50% of a rejection wick; bodies holding the CE keep the swing protected. [TOOL] a Werlein setup needs the bodies after the protected low to hold the CE of its wick.
- Three-tap sweep: an internal low swept 3x without displacement, then iFVG + CISD. [TOOL] a confluence.
- Cross-check the CISD on 1m/5m/15m. [TOOL] "the CISD holds on the 5-minute chart too".

### Pillar 4: targets
- Opposing internal liquidity/session highs/lows (partials) and external (runners). [TOOL]
- 50%/opposing FVGs. [TOOL]
- Std dev -2.0 to -2.5 anchored to the manipulation leg before the CISD (exit there; expect reversion to 50%). [TOOL] -2.0.
- A propulsion block / big candle low. [TOOL] the high of the shift's biggest impulsive candle is the first partial when it pays (Werlein's TP1 is at least 1:2).

### Times, fractals, profiles
- 9:30 (16:30 Cairo: wait for the sweep), 9:45-9:50 (16:45-16:50 Cairo: the first macro), 10:00 (17:00 Cairo: the 4H open, OHLC manipulation wick). [TOOL] the AM window.
- Fractal "model inside a model": external 1H/15m, a retrace into a 15m CISD/FVG, nested 5m/1m/15s/5s (the 2nd aligned entry has higher probability). [KNOW]
- Profiles: AMD; Seek & Destroy (London sweeps both Asia high/low; NY sweeps London); TGIF Friday retracements. [TOOL] [STOCKS] a session that ran both the pre-market high and low before the raid is Seek & Destroy: no trade (models.seek_destroy, `seek_destroy`); TGIF is a confluence on Fridays after the week took last week's low.
- A 3-minute cooling-off: no instant direction flip after closing. [TOOL] no new ticket for 3 minutes after a trade ends.
- Enter on the CISD close or a limit retest of the CISD/iFVG/FVG; stop at the protected SMT swing; breakeven at TP1; trail behind fresh displacement/internal SMT; min 1:2; scale 10-30 point moves via size. [TOOL] the limit retest; breakeven at TP1; then the stop trails under each fresh displacement candle's origin; 1:2 minimum (TP1 too).

### Risk
- The TradingView TP/SL tool; learning 1-2% max; stop after 2 losses a day; start on micros ($5-$10 risk); the prop-eval 10% rule (10% of the drawdown per A+ trade); test new ideas at zero size. [TOOL] 2 losses end the day; new models start at zero size (paper).

### Mindset [KNOW]
- Paid for decisions; identity (rules over money; "money is fairy dust").
- Arriving vs striving; observer (react, don't predict; "I don't know: risk-off").
- Banker; Pictionary; two wolves; red vs green room.
- Winning streaks = danger; avoid emotional trigger environments; the best loser wins.

### The pre-trade gate [CHECK] `playbook.py gate`
1. Conviction?
2. Seen it work repeatedly?
3. Edge or chasing?
4. Building or breaking habits?

### Routine [CHECK]
- 8-9 hours of sleep; wake 60-90 minutes before the market (the run starts 15:00 Cairo, 90 minutes early).
- Journal taken AND skipped setups (TradePath/Notion/OneNote). [TOOL] journal.py.
- Record sessions and review at 2x. [KNOW]
- Sunday stats + a 1-10 habit rating. [TOOL] `journal.py week`, `journal.py rate N`.

### Roadmap [TOOL] `journal.py week` shows where you are
- Week 1: 100% paper.
- Week 2: 1 prop account on micros ($5-$10 risk, 1-2% max, stop after 2 losses a day).
- Weeks 3-4: 90%+ rule-following.
- Months 1-3: 100 journaled trades.
- Months 4-14: scale on conviction.
- Years 2+: longevity.

---

## Part 5: Powell Trades

Pure price action on NQ (ES for correlation/SMT); no indicators; ~3 trades a week; R:R 1:4-1:8+;
at least 3 stacked confluences. [TOOL] min_confluences 3 for every model; Powell's own R:R minimum 1:4 with one full target.

### Rejection blocks [TOOL] ict.rejection_block
- A bearish RB = a fat upper wick closing bearish; a bullish RB = a fat lower wick closing bullish.
- Quality: minimum = sweeps liquidity + a directional close; high conviction = also taps an HTF PD array (OB, FVG, key open, Fib, opening gap).
- iFVGs for structure only. A 5m RB beats a 1m RB. A slightly lower win rate but a much higher R:R.
- A limit at the start (the opening edge) of the RB as the candle closes. [TOOL] the no-wick model's entry.
- Hybrid: take the raw limit; if stopped and a deeper RB prints, take it within the 2-loss daily cap. [TOOL] the 2-loss cap; the Double-Tap (the pullback variant's second block, 0.62 or deeper, only after the first's stop).
- An RB is valid only when it swept liquidity. [TOOL] an RB that swept nothing is journaled, never ticketed.
- Ignore a mitigated HTF RB. [TOOL] the map keeps only daily RBs no candle has traded into since.

### The 10:00 AM model (the 4H open; the 95-97% double-wick rule) [TOOL] models.powell10
- Mark the DOL; mark the 10:00 open (17:00 Cairo) on 1H/4H, then down to 5m/1m. [TOOL] the 10:00 open is on the map; guide.pine draws it with its state (manipulated, no lower wick, untouched).
- The first push manipulates into a PD array leaving no opposing wick (a 2-point wick = no manipulation). [TOOL] a push smaller than 0.1% (3 ticks) is not one.
- Confirm distribution back across 10:00 with two consecutive 1m closes and/or the 10:05 5m candle closing across 10:00 (a 5m OB/CISD). [TOOL] both: two 1-minute closes AND a 5-minute close above 10:00.
- Enter a limit on the retest of 10:00 (overlapping OB/FVG/BPR/0.50-0.79 Fib) or via a 5m/1m RB trigger. [TOOL]
- Exception: an ultra-strong external bullish DOL can whip down after the first push up. [KNOW]

### The no-wick target rule (midnight / 10:00 opens, 90-95%) [TOOL]
- A rally straight off the open with almost no lower wick invalidates longs; fade it and target the untouched open. [TOOL] models.no_wick: no long above an open that price rallied straight off with no lower wick (the untouched open is a magnet below); on the mirror, no paper short under an open that price fell straight from with no upper wick.

### The 8:30 exception
- Check the data high/low only on 8:30 news days; otherwise show up at 10:00 and log off if nothing sets up. [TOOL] on an 8:30 news day the 08:30 data candle's high and low join the targets and the raid levels (DH0830/DL0830); Powell's window ends 11:00 ET (18:00 Cairo).

### The unbalanced-leg Fib [TOOL] ict.unbalanced_leg (tested on walkthroughs A and B)
- Levels: 0.00 = the far end; 0.50 EQ; 0.62 the OTE start (shield stops past 0.62 when entering at 0.50); 0.79 the deepest (skip past 0.79); 1.00 = the leg's origin.
- Protocol: (1) confirm an HTF PD array tap or sweep first; (2) wait for the first opposing candle close before anchoring (extend 0.00 on new extremes if 50% wasn't hit); (3) the 50% reset: once any internal swing retraces 50%, that origin is dead; move 1.00 to the newest unbalanced leg.

### Walkthrough A (bullish, NQ 5m) [TOOL] tests/test_ict.py
A PDL sweep into a daily bullish RB at 21,000 targeting equal highs at 21,198. A rally to 21,080 then a
bearish close: 50% = 21,040. A dip to 21,055 (31.25%) then 21,100, keep the origin: 50% = 21,050,
0.62 = 21,038, 0.79 = 21,021. A pullback to 21,040 (60%) then 21,140: reset to 21,040-21,140: 50% =
21,090, 0.62 = 21,078, 0.79 = 21,061. The first RB at 21,090 stops out (-12). Then 21,078 (0.62 + the
10:00 open) prints a 5m bullish RB: enter 21,078, stop 21,063 (15), breakeven once 21,140 breaks,
target 21,198 (120 = 1:8).

### Walkthrough B (bearish) [TOOL] tests/test_ict.py
The 10:00 open at 21,400 is manipulated up to 21,500 into a 1H bearish RB; the NWOG at 21,250. Leg 1
21,500 to 21,440 (50% 21,470) bounces to 21,475 (58.3%): dead. Leg 2 21,475 to 21,415 (50% 21,445)
bounces to 21,450: dead. Leg 3 21,450 to 21,350 through the 10:00 open (a 5m BPR) closes bullish. A
wrong macro anchor 21,500 to 21,350 gives 50% at 21,425. Correct: 50% = 21,400, 0.62 = 21,412, 0.79
= 21,429. A short limit at 21,400, stop 21,425 (25), breakeven when 21,350 breaks, target the NWOG
21,250 (150 = 1:6).

### The anchor matrix [TOOL] ict.unbalanced_leg
- The impulse still printing: wait for an opposing close.
- A pullback under 50% with a new extreme: keep 1.00, extend 0.00.
- A pullback >= 50% with a new extreme: reset 1.00 to the end of the pullback, 0.00 to the new extreme.
- A pullback hits 0.50-0.79 on a PD array: a valid entry (double-tap 0.62 if 0.50 stops).
- Past 0.79 or breaking 1.00: invalid.

### NWOGs [STOCKS] ict.opening_gaps (from daily bars; LuxAlgo shows the last 3)
- The 50% line bounces to the tick; ~90% fill the same week, ~100% eventually; prefer that price doesn't tap the NWOG before your 10 AM entry. [TOOL] the gap's 50% (CE) is a map level and a tap zone (ICT 2022's second trigger); an unfilled gap is a draw above; "not tapped before 10:00" is a Powell confluence.

### Supporting arrays
- A valid OB needs a sweep or an HTF tap. [TOOL]
- BPR = an overlapping 5m FVG + 5m iFVG. [TOOL] ict.bpr; "the 10 AM open sits in a BPR" is a Powell confluence.
- 50% is the most sensitive point. [TOOL] "the limit sits at or under the FVG's 50%" is a confluence.
- On stacked 1H FVGs wait for the upper one for shorts. [TOOL] mirrored for longs: of two stacked 1H (also 4H, daily and 15-minute) bullish FVGs the upper (nearer) one is ignored, the deeper one is the tap zone; a paper short waits for the upper one, as taught.
- Unicorns abandoned. [TOOL] skipped by design: Powell abandoned them, so the tool has no unicorn entry.

### No-trade red flags [TOOL] unless marked
1. The prior Asia/London expanded 600-700+ points. [TOOL] NQ overnight over 2.8%.
2. Poor NQ/ES correlation at 10 AM. [TOOL] [STOCKS] QQQ against SPY into 10:00: under `min_index_corr` no AM trade from 10:00, and an earlier ticket goes to breakeven at 10:00 (or its unfilled limit is cancelled).
3. Pre-CPI/PPI/NFP. [TOOL] the day before CPI, PPI or NFP is a study day.
4. The AM session on FOMC PM days. [TOOL] FOMC days are study days.

Also close the laptop: 15m FVGs disrespected and regained [TOOL chop_check]; pure accumulation [TOOL chop_check];
No-News Mondays [TOOL newsday, "no_news_monday": "skip"]; pre-news London [N/A]; the day before NFP
[TOOL]; NY lunch [TOOL].

### Stop methods
1. Beyond the full RB wick (default). [TOOL] the no-wick model.
2. Covering the 50% PD midpoint (10-15 points). [TOOL] shown on the 10 AM ticket as an alternative (the 50% of the 5-minute FVG the open sits in), for you to choose by hand.
3. Past 0.62 + a 5m FVG (25-27 points at 0.50 entries). [TOOL] the pullback entry's stop in a fast market when the block sits under 0.62 (models.powell_stop); the 10 AM entry's stop under the manipulation wick already sits past 0.62 and 0.79.
4. R:R-anchored (a 100-point DOL with a 20-point stop = 1:5). [TOOL] shown on the 10 AM ticket (the stop that makes the target 1:5).
- Trail behind fresh displacement; breakeven at the first internal high/low or opposing SMT. [TOOL] Powell tickets: breakeven once the leg's high (the first internal high) breaks, then the stop trails under each fresh displacement's origin.

### Stats and caps
- ~3 trades a week; a 2-3 losses a day cap; rejects 1:1. [TOOL] 2 losses end the day; 1:4 minimum.
- R:R: core 1:4-1:6; 1:5 consistency; 1:10-1:20 uncapped; 1:3 conservative. [TOOL] one full target at 1:4 or more (`min_rr`); [KNOW] the uncapped runs.
- November 2025: a 60-65% win rate, 1:7 average ($660/$95), PF 5.88. [KNOW] his claim, not verified here.
- Skip FX props; futures evals (Apex) only at 80-90% off (~$20 + ~$75 activation; a 50k needs $4,000 for payout #1, then $2,000 per max payout). [N/A]

### The beginner roadmap ("Slow is smooth, smooth is fast")
1. Preserve capital; pay $0. [TOOL] paper by default.
2. Tape-read on demo without clicking for weeks. [TOOL] study days; paper tickets.
3. One cheap $25-35 50k eval with 3-5 micros (never 1), passing in 1 month. [N/A]
4. Scale only after proof. [TOOL] the edge gate (on the long trades you can place; the paper shorts keep a record of their own and never block a real-money long).
5. Journal emotional reactions on wins and losses. [TOOL] journal.py note --emotion.

---

## Part 6: the consolidated reference (sent 2026-12-09), rule by rule

Your second message, "here is some more precise information", gathered every mechanic of the four
educators into one reference. Each rule is listed here with its tag; [TOOL] names the code that does
it. The defaults are the strict reading; `models_settings` in your config can relax a few of them
(named in brackets), and the tool never changes your config itself.

### 1. How the market works
- ICT: the algorithm delivers price to hunt stops and rebalance inefficiencies; daily ranges stay inside programmed boundaries until manual intervention (FOMC). [TOOL] every long needs a raid of resting sell stops or a tap of a higher-time-frame gap, and enters in an inefficiency; FOMC days are study days, and their whipsaw wicks are left out of the daily range (bias.bodies_on).
- Werlein's four reasons a market moves (hunt liquidity, generate liquidity, rebalance an inefficiency, rebalance to equilibrium): every trade aligns with at least one, or the pattern fails. [TOOL] models.drivers_of names them on every setup ("Why it moves" on the ticket); a setup with none is no trade.
- TJR: counterparty mechanics, B-booking. [KNOW] who takes the other side of your order is your broker's business; nothing for the tool to check.
- Powell: partial randomness; stack at least 3 confluences; skip low-probability sessions; asymmetric R:R 1:4 to 1:8+, never 1:1 scalps. [TOOL] `min_confluences` 3; the red flags and study days; Powell's own minimum 1:4 (`min_rr`).
- Instruments: ES/NQ/MES/MNQ specs; YM for SMT; live CME data on TradingView (else 10-15 minutes late); roll on open interest; Forex.com, no JPY; MT4/5 contract sizes. [N/A] stocks have no contracts, rolls or lots. [STOCKS] SMT is the stock against QQQ or SPY, and QQQ against SPY (the ES/NQ/YM comparison); US stock quotes on TradingView are real time (Cboe One); the NQ/ES futures read for context are 10 minutes late, and every run says so.

### 2. Candles
- TJR's closed-candle law: never decide on a forming candle. [TOOL] the models read closed bars only; 5-minute candles are built from complete sets of 1-minute bars (models.bars5, mtf_cisd).
- PO3: bullish OLHC, bearish OHLC. [TOOL] the manipulation under the open before a long (models.manipulation) is the L of OLHC.
- Powell's wick statistics: 95-97% of 4H candles print both wicks; 90-95% of daily/4H candles manipulate across their open before the true move; a 2-point NQ wick is no manipulation. [TOOL] the 10:00 (4-hour) open's first push must go under it by more than `min_wick` (3 ticks or 0.1% of the price: a stock's "2 points"); [KNOW] the statistics.
- ICT: bodies tell the truth, wicks do the damage; FVG holds judged by bodies; projections body to body. [TOOL] a gap dies on a CLOSE through it (models.alive); a BOS needs a body close; projections body to body, wick to wick on FOMC/NFP (models.proj_leg).
- TJR's single candles (doji, long-legged, cross, inverse cross, dragonfly, hammer, inverted hammer, strong full-body close) as context, never a standalone entry against the trend. [TOOL] ict.candle_kind names the confirming candle on every ticket ("Context: the confirming candle: ..."); it never makes a setup.
- Powell's rejection block: a large wick closing directionally, valid only when it sweeps liquidity, ideally tapping an HTF PD array. [TOOL] ict.rejection_block; Powell's RB entry needs the sweep; the PD array under the push is required; a 5-minute RB is a confluence.
- Werlein's CE of a wick: 50% of the manipulation wick; while later bodies hold it the low stays protected. [TOOL] models.werlein.
- ICT's daily warnings: an indecisive daily doji (a pullback before continuation, or a hidden daily rebalance); an outside day that stops just short of an old low means a consolidation day next. [TOOL] bias.three_day flags both; on a consolidation day the MSS must break the 15-minute swing and the MOC variant applies.

### 3. Structure
- ICT's 3-candle swing (no 5-candle fractals); TJR's 2-candle swing. [TOOL] ict.swings(n=1); ict.two_candle_swings for TJR's highs, lows, targets and 15-minute exit.
- STH/ITH/LTH; an ITH/ITL formed by rebalancing an FVG must not break. [TOOL] ict.tiers; models.walk closes the long on a close under such a low (ICT Ep12).
- TJR's trends (HH/HL, LH/LL), consolidation (stand aside), the line chart on the HTF, the retracement ladder (1m BOS = 5m retracement ... daily BOS = weekly retracement), extensions with the daily trend. [TOOL] bias.py: weekly closes (the line chart), the daily BOS, the 4H's last BOS (bias.htf: against the daily it skips a TJR long, D34); a neutral daily (consolidation) is no trade. [KNOW] the retracement ladder.
- TJR's BOS: a full body close past the most recent swing's wick; wick only = a sweep. [TOOL] ict.breaks.
- ICT's MSS: after a sweep or an old HTF FVG tap; energetic displacement through the nearest 3-candle swing (the 15-minute swing in noisy ranges); an FVG inside the leg (no FVG, no trade). [TOOL] models.ict2022 (models.swing15_high on consolidation days).
- CISD (ICT, Werlein): the last run of opposing candles; the open of its first body; a decisive close across; cross-check 1m/5m/15m. [TOOL] ict.cisd; "the CISD holds on the 5-minute chart too" is a Werlein confluence.

### 4. Liquidity and SMT
- BSL/SSL; relative equal highs/lows; session highs/lows. [TOOL] the map (PDH/PDL, PWH/PWL, PMH/PML, the 3-day range), today's swings, relative equal lows and highs, the opening range, the lunch low.
- Sweep vs run (Ep23): a shallow poke back into the range without displacement vs an energetic run through. [TOOL] ict.sweep_or_run: only a sweep counts (`max_poke_atr`).
- Equal lows swept are not an automatic buy when the daily draws to a deeper FVG below (Ep39). [TOOL] models.deeper_draw.
- ERL vs IRL; price cycles between them. [TOOL] TP1 and TP2 at internal liquidity (today's swing highs, the opposing bearish FVGs), the final target at external liquidity (the map's highs, unfilled daily gaps and new-week gaps, today's high, relative equal highs, untouched opens) for ICT, Werlein and Powell; TJR's own targets are the 5-minute levels (D37).
- Traps: inducement [KNOW] (the models only buy after the stops are taken); three drives [TOOL] a confluence and the "generate liquidity" reason; Werlein's three-tap sweep [TOOL] a Werlein confluence; ICT Ep36's double sweep of the 9:30 bottom-pickers [TOOL] an ICT 2022 confluence.
- SMT: buy the stronger; hidden SMT on bodies (Werlein); plot source Low/High; never alone; it marks the protected stop swing and spots breakaway gaps. [TOOL] the stock against its index (wicks; bodies for Werlein), QQQ against SPY (index SMT); always a confluence, never a trade; Werlein's stop is the protected swing. [KNOW] breakaway gaps.
- Powell's poor-correlation red flag (ES melts down while NQ chops at 10:00). [TOOL] QQQ against SPY into 10:00 under `min_index_corr`: no AM trade from 10:00; an earlier ticket goes to breakeven at 10:00, or its unfilled limit is cancelled (alerts: "QQQ and SPY moved apart").
- DXY: rising = risk-off, falling = risk-on; the buying condition is DXY bearish / risk-on. [TOOL] models.dxy_check: no long while the dollar rises; with `dxy_filter` "strict" (the default) a flat dollar needs the indexes risk-on ("skip": only a rising dollar blocks; "off"). A falling dollar is the "risk-on" confluence.

### 5. PD arrays
- FVG: bullish C1 high to C3 low; touching or overlapping wicks = no gap; it need not fill completely. [TOOL] ict.fvgs; the limit sits at the gap's edge.
- ICT's two-FVG rule. [TOOL] the closest gap in discount is taken; the stop under the swept low tolerates a wick into the deeper one.
- Powell's stacked HTF FVGs: ignore the one nearer the price, wait for the deeper (discount) one. [TOOL] of two stacked bullish FVGs (1H and 4H: within that chart's ATR; daily: within a daily ATR; 15-minute: within 4 candles) the upper is ignored and the deeper is the tap zone.
- Parent vs subordinate: the 15m FVG is the parent, a 5m FVG inside it the refinement. [TOOL] models.parent_fvg (a confluence).
- The elongated post-news FVG (Ep40): longs only in its discount half. [TOOL] models.post_news: the limit at or under its 50%.
- Powell's 50% rule. [TOOL] "the limit sits at or under the FVG's 50%" is a confluence.
- iFVG: TJR's #2; Werlein with the CISD; Powell: a 15m FVG inverted and then regained means close the laptop. [TOOL] ict.inversions; models.chop_check.
- Powell's BPR (a 5m FVG overlapping a 5m iFVG), strongest with the 10:00 open and the Fib. [TOOL] models.bpr_at (a Powell confluence).
- OB: ICT's down-close candles in sell-side liquidity before a displacement that leaves an FVG, with 4 levels; TJR's whole opposing leg, one OB per trend, his #1 retracement before the FVG and 50%; Powell: a valid OB sweeps liquidity or taps an HTF PD array. [TOOL] ict.order_block (high, body open, mean, low; the mean is ICT Ep39's support line); TJR tries the OB first, then the FVG, then 50%; daily OBs are tap zones only while untouched.
- Breakers and mitigation blocks; an old high is support only with an active buy-side draw and an overlapping FVG. [TOOL] ict.breaker and ict.mitigation_block; untouched daily breakers and mitigation blocks are tap zones; a daily FVG holding a broken old high is a tap zone only while a draw sits above (never an old high by itself).
- Powell's rejection blocks: wick, confirming close, sweep, HTF PD array; 5m beats 1m; ignore a mitigated HTF RB. [TOOL] all four; daily RBs that swept a low stay tap zones until a candle trades into them.
- Opening gaps: the Sunday 6 PM gap kept all week; NWOGs (the last 3) are the strongest draw, their 50% line bounces to the tick, ~90% fill the same week; prefer the price not to tap the NWOG before the 10 AM entry. [STOCKS] a stock's new-week gap is Friday's close to Monday's open (ict.opening_gaps, the last 3). [TOOL] unfilled gaps are draws above and tap zones below (their 50% line); "not tapped before 10:00" is a Powell confluence. [KNOW] the fill statistics.
- Werlein's propulsion block: the big impulsive candle whose high is the first partial. [TOOL] models.werlein. Powell skips unicorns. [KNOW] the tool has no unicorn entry.

### 6. Fibonacci
- Buy only under 50% of the impulsive leg; on a two-stage impulse anchor the second stage; ignore FOMC whipsaw wicks. [TOOL] every model's limit is at or under its leg's 50%; ICT 2022 resets to the second stage (ict.unbalanced_leg); FOMC wicks are cut to their bodies.
- TJR: 0 / 0.5 / 1; drag the far anchor to a new extreme; a pure 50% entry needs a body close back above 50% and a fresh BOS. [TOOL] models.tjr; models.pure_eq.
- ICT: 0, 0.5, 1, OTE 0.62/0.705/0.79, extensions -0.5/-1/-2; projections off a broken fulcrum body to body, wick to wick on FOMC/NFP; -1.0 SD out of a consolidation with no liquidity to the left. [TOOL] ict.FIB_LEVELS, the OTE confluence, models.proj_leg, the -1 SD fallback target.
- Werlein: the SD anchored to the manipulation leg before the CISD; -2.0 to -2.5 SD the terminus; exit there; expect reversion to at least 50%. [TOOL] when the external target lies past -2.5 SD, the exit is the -2.5 SD and the -2.0 SD is TP2 (with a TP1 to scale from; without one, -2.0 is the exit); when -2.0 pays and comes first it is the target. The names say to expect a reversion to at least the leg's 50% (no new long there).
- Powell's unbalanced leg: anchor after an HTF tap or sweep and the first opposing close; extend 0.00 on a new extreme under 50%; a 50%+ pullback kills the origin; 0.50 minimum, 0.62 the OTE start (shield the stop past 0.62 when entering at 0.50), 0.79 the deepest, past 0.79 skip. [TOOL] ict.unbalanced_leg; the 10 AM limit waits for 0.50-0.79 and is cancelled past 0.79. The tool's Powell stop is under the whole manipulation wick (stop method 1), past 0.62 and 0.79, so the shield is built in. [TOOL] the pullback entry: a 5-minute bullish rejection block that swept the candle before it, at 0.50-0.79 of the leg on the 10 AM open or a 5-minute FVG; the Double-Tap is the second and last block, at 0.62 or deeper, only after the first one's stop traded (the bias is not flipped); Powell lets it follow the first tap's loss as a second trade. Your rule: the tool finds it and shows it, but it counts against your one filled trade a day like any other trade, so after a filled first tap it is never a ticket (see "Your own rules").

### 7. Time (New York; the tool prints Cairo first)
- TradingView and Forex Factory on New York time; the algorithmic day starts at 00:00. [TOOL] every time is Cairo with New York in brackets. [STOCKS] a stock's day starts at its 04:00 pre-market open (11:00 Cairo).
- 00:00, the midnight open: the PO3 anchor; buy below it when bullish; an untouched, un-wicked midnight open is a magnet. [TOOL] [STOCKS] the 04:00 pre-market open: ICT 2022's AM raids must come under it or the 08:30 open; Powell's no-wick rule; untouched since its candle (the pre-market included) it is a target.
- 02:00-05:00 London; 07:00-10:00 the NY FX killzone. [N/A] forex sessions; NQ/ES London ranges are read for overnight exhaustion. A strong run before 07:00: a deeper pullback and the 9:30 SMT (Ep35). [TOOL] models.pre7_check.
- 08:30: the news embargo lift, the last-ditch PO3 anchor, the 15m bellwether line; refusing to cross both midnight and 8:30 is an ultra-heavy trend; Powell checks the data high/low only on 8:30 news days. [TOOL] the 08:30 open (manipulation and the PO3 confluence), the bellwether confluence (a 15-minute close back above it), models.ultra_heavy (on the ticket), the data candle's high and low on 8:30 news days.
- 09:30: the first push often runs opposite the true direction; TJR trades the first 1.5 hours. [TOOL] the opening-range low is a raid level; no model buys the open by itself; TJR's window ends 11:00.
- 09:45-09:50, the first macro (Werlein). [TOOL] a confluence.
- 10:00, the 4H open: Powell's model (mark it; the first push manipulates into a PD array with no opposing wick; 2 closes on 1m and the 10:05 5m close back across; a limit or RB entry on the retest); an untouched 10:00 open is a magnet. [TOOL] models.powell10; models.no_wick; untouched 10:00 opens are targets.
- 10:00-11:00, the London close (FX ~80% off). [N/A] forex.
- 12:00-13:00 lunch: no new entries unless a fast market retraces straight into a discount FVG (Ep38). [TOOL] `fast_lunch`, `fast_market_atr`; an open ICT 2022 trade short of TP1 secures its partial at 12:00 (Ep16, Ep31).
- 13:30-16:00 PM: the bullish continuation sweeps the lunch lows (~13:30-14:30) into a discount FVG/OB, then the 15:00 spool (Ep30); on consolidation days the 15:00-16:00 MOC stop run outside the range back to the daily 50% (Ep32). [TOOL] ICT's PM raid window (`pm_raid` 13:30-14:30, 20:30-21:30 Cairo), the PM variant and the gold standard; the MOC variant targets the 50% of the day's range. [KNOW] the 15:00 spool is when the PM move often expands: after your entry, inside the 2-hour limit; entries stop at 15:30 and you are flat by 15:50, so the last of the MOC run is not traded.
- Profiles: daily rebalance (Ep25), Purge and Revert (Ep19), Seek & Destroy, TGIF, overnight exhaustion. [TOOL] bias.three_day; the Purge and Revert and TGIF confluences; Seek & Destroy is no trade (`seek_destroy`); overnight exhaustion skips the AM (all four models).
- News: Red/Orange/Gray. [TOOL] newsday.py (Forex Factory's USD Red/Orange events, Gray shown, the shipped CPI/PPI/NFP/FOMC dates) and official.py (the Fed's FOMC page, calendar and RSS, the BEA, the Census Bureau, the BLS: every FOMC decision this year and next, the Chair, GDP, PCE, retail sales, durable goods, housing, and the BLS's own schedules of CPI, PPI, the jobs report, JOLTS and the Employment Cost Index, this year and next). TJR's fraction rule (SPX500 is the quote side via the DXY: better-than-forecast USD data = stocks down, worse = up). [TOOL] official.py reads each Red/Orange number against its forecast once it is out (day.py checks once a minute after each release); the Red numbers decide, the Orange ones only before a Red one is out, and numbers that disagree are "mixed" (no push). Bad for USD = a confluence for a long (`news_usd`); good for USD = context against it, or a block with `"news_fraction": "strict"` in `models_settings` (`"off"` ignores the rule). Price action overrides the headline: wait 15-30 minutes; violent wicks = skip the session. [TOOL] `news_wait_min` after each release; models.violent_check (`violent_wick_x`).
- No-trade days: ahead of CPI/PPI/FOMC/NFP; Powell: the pre-release session and the AM on FOMC PM days; ICT: NFP week ends Wednesday, NFP/FOMC are study only; bank holidays; Friday PM before Monday holidays; No-News Mondays; Rattlesnake chop. [TOOL] newsday.verdict and models.chop_check, all of them.

### 8. Buying (longs): every condition, in the order the tool checks them
1. The higher time frame bullish: TJR's daily bullish BOS; the weekly expanding up; a daily draw above. [TOOL] models.bias_check (a falling weekly blocks; TJR needs the last daily BOS up).
2. DXY bearish / risk-on. [TOOL] models.dxy_check.
3. Never buy a rally straight off the midnight open or the 10:00 open with no lower wick (Powell). [TOOL] models.no_wick (`no_wick_rule`).
4. In a window; manipulation under the midnight open and/or the 8:30 / 10:00 open. [TOOL] models.confirm_ok, models.manipulation.
5. A sell-side raid lacking displacement, or a tap of an HTF bullish FVG/OB/breaker/daily RB/50% NWOG; SMT: buy the stronger. [TOOL] models.raids (taps included), the SMT confluences.
6. The shift: ICT's MSS + FVG in the leg (5m to 1m); TJR's BOS body close or iFVG; Werlein's CISD + iFVG with the wick's CE holding; Powell's 2 x 1m closes + the 10:05 5m close, or a bullish RB. [TOOL] the four models.
7. Discount: at or under 50% of the active leg (OTE 0.62-0.79 with an FVG/OB/BPR/10:00 open); TJR's pure 50% after a body close back above it. [TOOL]
8. Execution: a limit in the FVG/OTE/OB/10:00 open, or at the opening edge of a 5m/1m RB. [TOOL] every ticket is a limit placed 5 minutes after the setup (never chased). Werlein's and TJR's close entries: [TOOL] taken as a limit on the retest (the tool never buys at market). Turtle soup inside a confirmed discount FVG (Ep38): [CHECK] yours to place by hand.
9. Stops: ICT under the swept low (or C1/C2 of the gap); TJR under the swept low minus a spread buffer; Werlein under the protected SMT swing; Powell beyond the whole RB wick. [TOOL] `buffer_ticks` 2, `tjr_buffer_ticks` 4. Powell's other stops (the 50% PD midpoint, past 0.62, R:R-anchored): [KNOW].
10. Targets: TP1 the closest internal liquidity ABOVE the leg's 50% (an opposing FVG, an internal swing high; at least 1:1 for TJR, 1:2 for Werlein); runners to untouched buy-side (equal highs, PDH/PWH, session highs, unfilled gaps), -1 to -2.5 SD, un-wicked midnight/10:00 opens. [TOOL] models.pick_targets (`tp1_min_r`, `min_rr`).
11. Then the day's caps (day.py): one focus stock or two, a ticket at a time, the daily and weekly caps, two losses end the day, 3 minutes between trades. [TOOL]

### 9. Risk
- ICT: exact futures sizing with a hard stop, never a mental one. [TOOL] nasdaq-budget sizes whole shares to the ticket's max loss; every ticket is a bracket with its stop. TJR's three tiers (normal 1x, de-risk 0.5x on news and holidays, confident 2x banned for beginners). [TOOL] x0.5 on news and pre-holiday days; never 2x.
- Risk per trade and day: ICT 0.25-0.5% learning, 1% max, less counter-trend; TJR 1-3% a day, 1/10th counter-bias; Werlein 1-2% learning (10% of a prop drawdown); Powell 3-5 micros on a 50k evaluation. [TOOL] the guide's risk per model ("guide_risk"), `max_daily_loss_usd`; counter-trend longs skipped, or with `counter_trend` "half" ICT at half and TJR at 1/10th (`tjr_counter_size`). [N/A] prop evaluations and micros.
- Loss protection: ICT's ladder (1% -> 0.5% after a loss until half is recovered -> 0.25% after the second); TJR one trade a day, stop at the daily cap; Werlein two losses a day and 3 minutes of cooling off; Powell 2-3 losses a day. [TOOL] journal.py ladder, the caps, day.py. Powell's Double-Tap: [TOOL] (see 6): two taps at most.
- Trailing: ICT 50% of the way: the stop 25% closer, 75%: breakeven [TOOL] ICT 2022 tickets (`ladder_models`), and the partial secured at lunch (`lunch_partial_models`); TJR breakeven after TP1, out on an opposing 15m BOS or 2+ hours of chop [TOOL]; Werlein breakeven at TP1, trail only behind fresh displacement or internal SMT [TOOL] (a higher high the index does not make: the stop under the lows between the two highs); Powell trails behind a strong displacement swing, breakeven at the first internal high or an opposing SMT [TOOL] breakeven when the leg's high breaks or at the opposing SMT, then the trail.
- Scaling: ICT pyramids in decreasing sizes only [TOOL] one bracket, no pyramids; TJR 3-4 TPs, 50% at TP1 [TOOL] TP1, TP2, the target; Werlein partials at internal highs, runners to ERL or the SD [TOOL]; Powell one full target at 1:4-1:6, 1:5 for consistency [TOOL] no partials.
- Holding and frequency: ICT 90 minutes to 2 hours, nothing overnight, 2 AM / 2 PM at most; TJR the first 1.5 hours; Werlein NY AM only, A+ only, log taken AND skipped setups; Powell ~3 trades a week. [TOOL] `max_hold_min` 120, flat by 15:50, the windows, `max_trades_per_week` 3, every setup journaled with its reason. Werlein's A+ only: [CHECK] set `min_grade` "A+" in `models_settings` for it (the default sends every grade, because the other three do not ask for A+ only).
- Early invalidation: a broken ITH/ITL that rebalanced an FVG (Ep12); repeated swept lows with no expansion piercing a supporting OB (Ep39); a 15m FVG disrespected and regained (Powell); Rattlesnake chop; the bias flip (Ep38). [TOOL] all five.
- Discipline: never from a phone (ICT Ep27) [CHECK] the ticket and every PLACE NOW alert say place it from your computer; never emotionally compromised or sleep-deprived [TOOL] GET READY says it (rested and calm, or a study day) [CHECK] Werlein's routine and gate; ignore the floating P&L [TOOL] the fill alert says it.

## Part 7: the direct inspection of every episode (sent 2026-12-12), rule by rule

Your third message, the "Complete Missing-Information Master Addendum", came from watching every remaining
episode directly: ICT 41 of 41, TJR 53 of 55 (Day 5's captions are off, Day 49 is no longer public: its -$9k
SPX recap is known from Day 48 Pt. 2), Powell 11 of about 15 public videos, Werlein's 16 core videos. Each
rule is listed with its tag; [TOOL] names the code that does it. Settings it added (all in `models_settings`,
except the last two, which sit at the top of your config): `numbers_blind_models` (ICT Ep17), `last_entry`
(ICT Ep17), `powell_1m_entries` (Powell, October 2026), `werlein_smt_tf` (5), `fvg_exit_models` (Werlein),
`big_win_x` (2) and `weekly_goal_r` (+5R) (ICT Ep11, Ep13).

### ICT 2022: words and platform
- BISI (a bullish FVG: buy-side imbalance, sell-side inefficiency) and SIBI (bearish); three roles: the entry after an MSS, support or resistance, and the stop's anchor beyond its candle 1. [TOOL] the FVG is the entry, a close through it ends it (models.alive), the stop goes under the swept low. [KNOW] the names.
- CE = 50% of an FVG or a wick; MT = 50% of an order block's BODY. [TOOL] Werlein's wick CE (models.werlein), ICT Ep35's order block mean threshold (models: the OB stop), the FVG's 50% drawn by guide.pine.
- A volume imbalance: a gap between two bodies whose wicks overlap; an opening gap: no trading at all. [KNOW] the tool reads FVGs and the opening gaps (today's and the week's), not volume imbalances.
- Slippage: market orders in a fast market fill worse, the reason never to chase a break. [TOOL] the entry and targets are limits; only a stop or a market exit pays `slippage_pct`; a setup that runs without filling is MISSED, never chased.
- TradingView's orange "D" is delayed data. [TOOL] every tool says "N min late" when TradingView reports a delay; US stocks are real time.
- Paper and live screens look different on some platforms. [CHECK] know which account you are in: every ticket says PAPER or REAL.
- 3:00 PM MOC came from the 3:00 PM bond close. [KNOW]
- The Silver Bullet (FVGs inside fixed hours) is the 2023 Mentorship, not 2022. [KNOW] the tool runs the 2022 model: any valid raid + MSS + FVG inside the window.

### ICT 2022: episodes
- Ep1: 25 handles a week, no home runs; regulated products only (CFDs are illegal for US residents); entries forgive, bias carries the weight; a multi-asset broker; bar replay has no intra-bar ticks; making money is more dangerous than losing it. [STOCKS] the weekly objective is +5R (`weekly_goal_r`, ICT Ep13); the tool trades listed US stocks only. [TOOL] the archive and the time machine replay real 1-minute candles. [TOOL] after a big win the next morning is paper (Ep11) and the week stops at its objective (Ep13). [KNOW] the rest.
- Ep4: scan from the 5-minute chart down; no FVG after the break = no trade; the four backtest fields (MSS to fill, entry to target, heat, the range in hindsight). [TOOL] `fvg_cascade` 5, 4, 3, 2, 1; no FVG, no setup; the journal keeps the setup-to-fill minutes, the minutes held, the heat (MAE) and now the hindsight range (`hindsight_r`: the most the trade could have made from the fill to flat by; journal.py ict_measures prints its median against the R taken).
- Ep5: contract codes H/M/U/Z and the roll. [N/A] stocks have no contract months. No Asian range on the indexes. [TOOL] none is used. Swing color is irrelevant. [TOOL] ict.swings reads highs and lows only. Three drives to an old high need not pierce it. [TOOL] the "drives" confluence. 1:30 PM macro, 3:40, 3:50 and 4:00 PM MOC bursts. [TOOL] the PM window from 13:30 (20:30 Cairo) and the PM raid window; flat by 15:50 (22:50 Cairo), before the last burst. The three daily profiles and the measured move. [KNOW] Two PM entries (a sweep after 1:30, or a displacement + FVG). [TOOL] ICT 2022 in the PM window. July and August are hit-or-miss. [TOOL] every setup in those months says so ("context"); the messy-chart check skips the chop. One good AM trade: no live PM. [TOOL] day.py keeps the PM on paper when the AM won.
- Ep9: ICT checks 4:30 PM as the range's close. [STOCKS] a stock's regular close is 4:00 PM ET (23:00 Cairo); the tool reads that close. FVGs hold while bodies respect them (wicks may color outside). [TOOL] a gap dies on a close, never on a wick (models.alive). Missed the fill: a limit 1 tick under the short-term low inside the FVG. [KNOW] the tool never re-enters a missed setup; the next valid setup is a new one. The overnight-run rule is for the indexes. [TOOL] the overnight exhaustion check.
- Ep10: the opening range: the open plus (minus) its distance to the Judas swing; outside it, no chasing. [TOOL] models.opening_range: the distance from the open (the 08:30 open first, Ep11) down to the session's Judas low so far, added above the open; an ICT entry above that top is "chasing" (rule `opening_range`), and a gap inside the range is preferred. Stop at the FIRST time frame with a clean FVG. [TOOL] the cascade stops there. The breaker's lower half tightens a stop. [KNOW] Price pumps into premium before an 8:30 release on a bearish day; distribution into 3:30-3:45 PM. [KNOW] Margin hikes signal volatility. [N/A] futures margin; a cash account has none. The 15-minute chart if only one. [KNOW] Record the session if you cannot watch it. [TOOL] the candle archive (trader-us/bars) and the time machine replay it.
- Ep11: CORRECTED: on US bank holidays CME index futures halt at 1:00 PM ET and reopen at 6:00 PM ET (not 2:00 PM); early closes stop at 1:15 PM ET. [STOCKS] see Part 2, Ep11. The open-ended gap exit through daily lows. [N/A] an overnight hold; the tool is flat by 15:50. The midnight open frames the day, the 8:30 open the morning. [TOOL] the 08:30 open frames ICT's opening range first. Larry Williams' halos (1, 2, 3 = ST, IT, LT). [TOOL] ict.tiers. Don't push your edge: no live trading the morning after a big win. [TOOL] journal.edge_rest: after a real win of at least `big_win_x` (2) times the model's minimum R:R, the next morning's tickets are PAPER; day.py prints "DON'T PUSH YOUR EDGE".
- Ep12: a rebalancing ITH lower than the surrounding STHs = weakness: short inside the 1H order block without waiting for a break. [KNOW] the tool always waits for the shift (on the paper short too). The -1.5 SD anchored from the ITH that began the failed retracement to the LTL. [KNOW] the tool projects -1 SD for ICT. A 5-day forecasting horizon. [KNOW] the tool reads the bias each morning from the daily chart. Down-close candles support a bullish swing (the one exception: a sweep of a short-term low just under them). [KNOW] Trade only when one side is effortless. [TOOL] a neutral or conflicting bias is no trade (`neutral_bias` "skip").
- Ep13: 20% a month; 6 profitable demo months in a row and a written plan before live money. [TOOL] journal.month_rule: ICT 2022 stays paper until 6 profitable paper months in a row (journal.gate shows "months"); every ticket is the written plan. No engulfing needed for an order block (down-close candles, an FVG, a narrative). [TOOL] the order block confluence. The first stop under the OB's mean threshold; trail only under new supporting order blocks. [TOOL] `ob_trail_models`. Near the target the retrace is shallow (the nearest FVG). [KNOW] Pyramid 3, 2, 1. [KNOW] the tool sends one bracket. One trade a week once the objective is met. [TOOL] past `weekly_goal_r` (+5R) of real filled trades the week's tickets are PAPER.
- Ep15: a 9:30 sweep under a fresh 1-minute FVG does not kill it. [TOOL] a gap dies on a close, not a wick. FOMC mornings only if flat early. [TOOL] stricter: an FOMC day is a no-trading day (a study day). A secondary FVG after the expansion should hold. [TOOL] Werlein's disrespect exit; ICT 2022 has Ep12's intermediate-low exit (add "ict2022" to `fvg_exit_models` to apply the disrespect exit too). A tight stop at 9:30 gets wicked. [KNOW] never trade without a hard stop: every ticket is a bracket.
- Ep17: big figures (00, 20, 50, 80), the forex midnight/8:30 choice, "fluffing" exits 3-5 pips, the forex window to 10:00 extended by 10:00-10:30 news. [N/A] forex. [STOCKS] a take-profit is a sell limit on the price grid at or under the level, so it fills when the level trades. The index window: new trades by 10:40-10:45. [TOOL] `last_entry` {"ict2022": "10:45"}: no ICT limit goes live after 10:45 (rule `last_entry`). ICT ignores the numbers, only the release's time. [TOOL] `numbers_blind_models` ["ict2022"]: the numbers add no confluence and no block to ICT (TJR's fraction rule still runs for TJR, Werlein and Powell). Order blocks on bodies. [KNOW]
- Ep18: the three-pane TradingView layout (Daily, 1H, 15m), linked, Shift to snap. [CHECK] README, "The screen the guide uses". The prior 3 days' highs and lows. [TOOL] the map holds the highs and lows 2 and 3 sessions back (D2H, D2L, D3H, D3L in bias.day_map: raid levels and targets; guide.pine draws them). The 15m parent FVG at the lowest up-close candle negates the upper OB candles; no imbalance, no order block. [TOOL] the parent-FVG confluence; the order block counts only with its FVG. [KNOW] the charter rule. Cancel an unfilled NY limit by 11:30 (never GTC). [TOOL] stricter: a limit lives 30 minutes (`expire_min`) and never past the window (11:00). Gold. [N/A] Never a new trade from a phone; no CBDR or Asian range. [TOOL] the PLACE alert says it; neither range is used. Bear footprints in snow. [KNOW]
- Ep20: displace away from the FVG before setting the limit. [TOOL] the limit goes live only after the shift closed (the MSS) and a 5-minute heads-up; a touch sooner is LATE. Size by percent, 1% max, 0.25-0.5% while developing. [TOOL] `guide_risk` caps ICT at 1% of your budget ($20 of $2,000) and its first 30 real trades at 0.5% ($10). [CHECK] 0.25% ($5) is your choice: the tool never changes your config.
- Ep22: above any old high is short-term premium. [KNOW] A gap + FVG: bodies stay inside. [KNOW] The 5m order block's 50% on the 1-minute chart. [KNOW] Fibs body to body; ES in a pane with source High for bearish SMT. [TOOL] projections body to body (models.proj_leg); SMT on wicks. Front-run the exit slightly. [TOOL] take-profits are floored to the tick grid at or under the level. [KNOW] a wider front-run.
- Ep26: three pushes under yesterday's low with no follow-through: a counter-trend long to intraday buy-side. [TOOL] models.exhaustion: on a bearish daily, three pushes under PDL with no 5-minute close under it allow an ICT long at HALF size (Ep7) toward today's high. The higher candle's open of a 2-candle order block; the "caffeine bar"; institutions run retail FVG shorts. [KNOW]
- Ep28 (silent, frame by frame): buy the relative-strength leader of NQ and ES; a 1-minute FVG entry; buy-side at the lunch hour is the target; "What TIME is it?". [TOOL] SMT: buy the stronger (the stock against its index); ICT's lunch partial at 12:00. [KNOW] the add-on (the tool never adds).

### TJR Boot Camp
- The forex strategy: the 30-minute highs and lows of the session before, a 5-minute sweep, a BOS, a second confirmation (FVG, OB or a lower BOS), opposing session levels as targets. [STOCKS] the session before New York is a stock's pre-market: its high and low are raid levels and targets (the map's PMH, PML); [TOOL] models.tjr is the same five steps.
- D12: mark prominent highs and lows (trend origins, double tops and bottoms, daily BOS swings); liquidity is where the big players close. [TOOL] the map's levels; a sweep alone is never an entry. Homework: 5 sweeps with their confirmation. [KNOW]
- D14: an FVG is a void (no opposing orders); institutions reload there; sweeps give direction, FVGs the retracement. [TOOL] TJR's FVG entries need a 1-minute reaction first (D16). One hard task, one rest day a week. [KNOW]
- D17: the dopamine of placing the bet; wait 1-2 extra candles even when every box is ticked; skip any trade while news is active; never trade with friends; the dark-room drill. [TOOL] the 5-minute heads-up (`lead_min`) before a limit goes live; the news blackouts. [KNOW] the rest.
- D18: never trade before the open. [TOOL] the models start at 09:30. Delete a blown-through FVG at once. [TOOL] a close through a gap ends it (models.alive). Shrink a 4H FVG to the unfilled sliver a 1H wick left. [KNOW] the tool uses the whole 1H and 4H gap. Opposing FVG targets: its start, 50% or end. [TOOL] the start (models.opposing_fvgs); [KNOW] the other two. A doji inside a refined FVG, then a 15m + 1H BOS. [KNOW]
- D21: screenshot a running trade = close it; hide the dollar balance; hold floating profit under the plan; measure in percent. [KNOW] [TOOL] the alerts and the journal speak in R and prices. The post-win audit (bias aligned, PD array hit, MSS/BOS, TPs at liquidity, the stop to breakeven). [TOOL] tradelog asks the five questions on every logged win.
- D23: 100 small lessons over years; speak to him as a friend. [KNOW]
- D24: box an order block as the whole opposing leg (beginner) or wick tip to body base (TJR). [KNOW] Opposing order blocks as take-profits. [KNOW] Double confirmation when the BOS happens inside the OB. [KNOW]
- D25: one trade a day at the open (price and time); expect a loss on a streak; the confidence tightrope; the demo-to-live overleverage trap. [TOOL] `trades_per_day` 1; the AM window; a model's first 30 real trades risk 1% (the learning size). The Fed Chair's speech and testimony days: no trading. [TOOL] newsday.chair_talks: a Fed Chair speech or testimony day is a study day (the Vice Chair and the governors stay a blackout at their minute).
- D26: buy at a discount (the Doritos); an order block is entered the instant it is hit, an FVG waits for a reaction; 50% + FVG is his favorite. [TOOL] TJR's order block first, its FVG with a 1-minute reaction, strictly in discount.
- D27: the 4-stage ladder: 3 demo months over +10% a month (1 trade a day at 1%), then 3 months on $100 live at $1 a trade, then funded or personal, then payouts. [TOOL] journal.month_rule: TJR stays paper until 3 profitable paper months in a row averaging over +10R a month; once open, the gate's text gives his next stage. [CHECK] his $100 stage: on your $2,000 that is a choice of size, never changed by the tool. [N/A] funded accounts. Trading should be boring. [KNOW]
- D55, D5, D49: no new rules (D5: 3 ten-year goals x 10 steps, said aloud daily). [KNOW]
- Boot Camp 2.0: iFVGs, breakers and SMT joined his five confluences. [TOOL] TJR's iFVG trigger; SMT with the index. Half size without the third confluence lost -$13k: wait for all three. [TOOL] `min_confluences` 3, never half-size instead. The 4-pip forex stop. [STOCKS] `tjr_buffer_ticks` 4 (D38). The Wyckoff spring. [KNOW] No charting while in a trade; delete the apps if tilting; recaps aloud; the best loss is a fully aligned one. [KNOW] [TOOL] the alerts manage the trade; the journal's 2x2 calls a rule-following loss normal variance. GBP holidays. [N/A] 10:00 AM high-impact USD news: wait until after it, take the day off if messy. [TOOL] the blackout around 10:00 and the violent-wick check. 8:30 ADP, GDP and claims are fine at the 9:30 open; NFP Friday is not. [TOOL] an 8:30 release's blackout ends before the open; CPI, PPI, NFP and FOMC days are no-trading days (TJR D19). Monthly, weekly and daily accumulation. [KNOW]

### Justin Werlein
- Draw on liquidity, strongest first: relative equal highs/lows, trendline liquidity, session highs/lows. [TOOL] a final target at relative equal highs is the "dol" confluence on a Werlein setup. [KNOW] trendlines (not drawn by the tool).
- The -2.0 to -2.5 SD only if it pays 2R, else the next liquidity. [TOOL] models.werlein.
- No mid-trade management except a conflicting SMT: trim or close. [TOOL] at an opposing SMT (the stock's higher high the index does not make, or the index taking its high while the stock makes a lower one) before TP1, half is sold at market and the stop goes to breakeven or under the lows between the highs (the "conflicting SMT" alert; `smt_trim` in the result); after TP1 the stop trails there.
- 1H order blocks and breakers as POIs; an iFVG retest instead of the CISD. [TOOL] the 1H/4H tap zones (bias.htf); the iFVG trigger.
- SMT on 15m or 5m plus displacement can skip the MSS into the first FVG. [KNOW] the tool's CISD close is that displacement. 1-minute SMTs fake traders out. [TOOL] `werlein_smt_tf` 5: on 1-minute data the split must show on the 5- or 15-minute chart too (models.tf_smt), else the setup is journaled with the rule `smt_tf`.
- An internal SMT inside the FVG retest strengthens the long. [KNOW] the tool exits on closes under levels, never on a wick that the index does not confirm.
- Bearish FVGs holding keep the draw lower; one disrespected flips it. Already in a trade: out when an FVG that should hold breaks, not at the stop. [TOOL] `fvg_exit_models` ["werlein"]: a 5-minute body close under a bullish 5-minute FVG that formed after the fill ends the trade ("invalid"). Both sides' FVGs breaking back and forth: step aside. [TOOL] the messy-chart (Rattlesnake) check and Powell's disrespected-and-regained 15m FVG. The wick does the damage, the body shows the narrative. [TOOL] closes decide. The low-resistance liquidity run. [KNOW]
- Trade School Ep1: the 2x2 (good process + profit, good process + loss = variance, bad process + loss, bad process + profit = the most dangerous trap). [TOOL] tradelog labels every logged trade from --followed and the result, and the week counts the four. The glass of water; the planted seed; gamers adapt faster than athletes. [KNOW]
- Ep2: TradingView colors (white up, black down with gray borders, background #0A0A0A). [CHECK] README. Why futures (taxes). [N/A] Never frame setups at all-time highs with no left-side reference. [TOOL] the all-time high (TradingView's monthly candles, stock.extremes) is on the map: a target for every model (Powell, ICT: the last buy stops), and a Werlein setup whose target is past it is journaled with the rule `ath`. Square inside square. [TOOL] the CISD read on 5m and 15m too (mtf).
- Candle Range Theory: candle 1, candle 2 sweeps its low and closes back inside, candle 3 draws to candle 1's 50% then its high; candle 2's wick CE is a PD array; Daily, 4H, 1H; the 10:00 close locks it. [TOOL] models.crt_daily: a locked daily CRT (yesterday swept the day before's low and closed inside its range, today not under the sweep) is the "crt" confluence, and candle 1's 50% a partial target. [STOCKS] the 4H/1H CRT at 10:00 is a futures candle (06:00-10:00, 09:00-10:00); a stock's hour candles start at 09:30, so it is [KNOW].
- MMXM: original consolidation, engineered curve, smart money reversal, return delivery; nestled liquidity; an unrecognizable HTF model = cut size; two entries; the -2 to -2.5 SD. [KNOW] [TOOL] the SD band. [CHECK] cut size yourself when the higher time frame makes no sense (or skip).
- The rubber band in an HTF range. [KNOW] Right even when wrong: 50-80% off at 1:2-1:3 and breakeven. [TOOL] Werlein's TP1 at 2R or more, half off, the stop to breakeven. The first 1.5-2 hours of New York; inaction is defense; a life win after the session; forgive daily. [TOOL] the AM window 09:30-11:00. [KNOW]

### Powell Trades
- The 50% of a 5m/15m iFVG or FVG is a precise reaction level; the first lower-time-frame FVG inside a rejection block. [KNOW] guide.pine draws each FVG's 50%.
- Engineered liquidity (deliberate near-equal highs or lows) is the biggest upgrade to A+. [TOOL] models.equal_taken: a push that swept relative equal lows is the "equal" confluence.
- The 8:30 data candle's high and low on news days. [TOOL] the map's DH0830/DL0830. The true week open (Sunday 6 PM NY). [STOCKS] a stock's week starts Monday at 04:00; the tool uses the new-week opening gap.
- The 1:7 live trade: skip a leg that missed the 4H FVG and left equal lows; trail to 5 points after a fresh low; a big 5m wick off a 4H gap is fine; no-news days take relative equal highs, not the all-time high; an opposing SMT near the target: trail or close; three items on the chart. [TOOL] the equal-lows confluence; Powell's breakeven and trail; one full target at the nearest external level that pays 1:4 (the all-time high only when nothing nearer pays); an opposing SMT at 75% or more of the way closes the trade on the spot, earlier it moves the stop to breakeven. [KNOW] the three items.
- October 2026: strategy never changes, the entry mechanism adapts; the mechanical 10 AM open needs 1-2 clean weeks before it is trusted again; 5-minute rejection blocks held up. [TOOL] journal.mechanism_ok: the 10 AM open variant stays PAPER until each of the last 2 whole weeks had a played 10 AM setup with a net positive R; the rejection blocks read the 5-minute chart.
- Developing traders: no 1-minute entries (5m, 3m or 15m). [TOOL] `powell_1m_entries` false: Powell's rejection blocks and no-wick fades confirm on the 5-minute candle. The 25% retracement floor on runaway trends; too premium to buy and too bullish to short: close the laptop. [TOOL] stricter: 10:00 must sit at 0.50-0.79 of the leg; no long in premium.
- The weekly candle with no bottom wick and an untouched open: expect a return. [KNOW]
- A 15-minute and a 5-minute rejection block together. [TOOL] the "rb15" confluence.
- Breakeven gets ticked because the entry was a strong level; confirmation bias; the 90/10 rule; journal before, during and after; never take signals from live streamers. [KNOW] [TOOL] the trade log's plan, emotion and compliance fields.
- Apex rules, eval bans, live flipping. [N/A] prop firms. The 5 traits. [KNOW]

---

## Your settings against the guide

| Setting | Yours | The guide | What the tools use ("guide_risk" on, the default) |
|---|---|---|---|
| max_loss_per_trade_usd | $50 on $2,000 = 2.5% | ICT 1% max (0.25-0.5% learning); TJR 1-3%; Werlein 1-2% | ICT and Powell $20 (1%), Werlein $40 (2%), TJR $50 (yours: under 3%) |
| max_daily_loss_usd | $150 | TJR 1-3% a day | $60 (3%: TJR D13) |
| trades_per_day | 1 | TJR D21; ICT 1 a week while learning | 1 a day, 3 a week, ICT 2022 once a week while learning |
| paper | true | everyone: demo first; ICT 6 profitable demo months in a row (Ep13); TJR 3 months over +10% (D27) | paper, and each model's edge gate with its month rule (ICT 6 months, TJR 3 averaging over +10R) |

### Your own rules (stricter than the guide; yours, not the educators')

These are personal risk restrictions you set on 2026-12-14. They sit on top of the methodology above
and never loosen it; every protection the guide asks for still runs.

- **One filled trade a day at most, the Double-Tap included.** [TOOL] day.py `MAX_FILLED_A_DAY` 1:
  neither `trades_per_day` nor `--trades` raises it, and Powell's Double-Tap (Part 6, 6.) counts
  like any other trade, so after a filled first tap there is no second ticket that day. [TOOL]
  nasdaq-risk check.py holds the tickets you type to the same cap (`ONE_TRADE_A_DAY`): it blocks an
  entry when today already has a buy filled (the partial fills of one trade are one trade), a filled
  ticket in the setup journal (day.py's or your trade log's, paper or real: a paper ticket that
  filled uses up the day too, your choice of 2026-12-14), an entry placed and not cancelled (a
  live limit could fill beside it), or an entry passed earlier in the same batch. A placed entry you
  cancel before it fills (`ticket.py cancel`) is not a trade. Exits are never blocked.
- **A loss is the whole trade's result after every cost.** [TOOL] journal.lost: a finished trade
  whose R after fees, spread and commissions is under zero is a loss for every loss protection (the
  two-losses rule, the drawdown ladder, back to paper), however it left: a stop, a gap through a
  stop at breakeven, the rest after partials, or a breakeven exit that only paid its fees. No
  tolerance band. [TOOL] journal.r_of: the R is kept at full precision through the save and the
  reload (`r_full`, `outcome`; a real trade's from its net dollars over its risk), every counter,
  the ladder and the paper-or-real gates read it, and rounding is for the screen only. An older
  entry is never rewritten: its R comes back from its dollars only when both its P&L and a risk
  above zero were saved, otherwise it stands as saved (approximate). The status (`loss`, `be`, `tp1 + be`, ...) still says how the trade left;
  `outcome` and the R say what it cost.
- **Exit alerts tell the real fill.** [TOOL] the STOP, out at breakeven, TARGET, time, flat and
  premise-broken alerts give the price the exit filled at and the whole trade's R after costs; a
  gap through a stop at breakeven is a STOP alert with its fill, never "out at breakeven".

The tool prints this comparison every morning (`playbook.py today`). It never edits your config:
the guide's risk caps each ticket below your max loss where the guide asks for less, and
`"guide_risk": false` in your config turns that off.

## Sources (as given in the guide)

ICT's 2022 Mentorship playlist; TJR's 18-minute video and "How To Start Day Trading In 2026";
Justin Werlein's videos; Powell Trades' videos (YouTube).
