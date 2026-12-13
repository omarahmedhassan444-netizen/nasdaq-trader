# Understanding the guide: why the rules are what they are

`PLAYBOOK.md` says **what** every rule is and where the tool applies it. This
file says **why**. It covers the idea under all four teachers (ICT 2022, TJR,
Justin Werlein, Powell Trades), the reason behind each rule, what changes on
a US stock, how these methods lose, and how to read a day as a story.

Read it before you judge a setup, explain why there was or was not a trade,
review a day or a week, or face a situation no rule covers.
`python3 nasdaq-playbook/playbook.py why WORD` prints the paragraphs about one
idea.

Every number below comes from the study guide the user sent (episode or day
in brackets) or from this tool's own code, backtest and journal. Not
financial advice.

## 0. How understanding may be used

**One rule above all: understanding may only make a decision more careful,
never less.**

- A setup that passes every rule can still be skipped when its story is
  wrong. Say why, and journal it as a skipped setup.
- A setup that fails a rule is never taken because it "looks right". The
  hard rules are never argued away by understanding:
  - paper until the edge gate opens;
  - the 5-minute heads-up;
  - study days;
  - the risk and the drawdown ladder;
  - two losses end the day;
  - flat before the close.

The reason is the guide's own. ICT says to demo first and find one setup a
week (Ep1). TJR says to demo until consistent (D27). Werlein says to test new
ideas at zero size. Powell says "slow is smooth, smooth is fast". A judgement
that adds risk is exactly what the journal cannot check.

`day.py` has no judgement: it applies the rules. The understanding lives in
the conversations where the user and Claude look at the day together. This
file is how each new conversation starts from the same understanding.

## 1. The one idea under all four teachers

**Price moves to where the orders are.** A large buyer cannot buy a large
size at once without sellers on the other side. The biggest pools of sellers
are resting stop orders:

- below an obvious low sit the sell stops of everyone who bought;
- below it also sit the sell orders of breakout traders who short the break.

So a large buyer often pushes price **under** a low first. The stops
trigger, and those sell orders become the buyer's fills. Then price rises,
because the selling is used up and the buying is not.

That is the "liquidity sweep". It is why the guide buys after a low is
taken, never before. Mirror it all for the sell side.

### Werlein's four reasons a market moves

Every trade must line up with at least one of them:

1. **Hunt liquidity:** run the stops at an old high or low.
2. **Generate liquidity:** build swings, ranges and relative equal
   highs/lows that pull in stops to be hunted later.
3. **Rebalance an inefficiency:** go back to a fair value gap, a price range
   that traded only one way.
4. **Rebalance to equilibrium:** go back to 50% of the dealing range.

A pattern with none of these behind it is a shape on a chart, and shapes
fail.

### What the teachers believe about why it works

- **ICT** calls the deliverer an "algorithm" that runs inside programmed
  boundaries until manual intervention (the FOMC).
- **TJR** explains it with counterparties: someone must take the other side
  of every trade (D8).
- **Powell** says price action is **partly random**.

You do not need to believe in an algorithm. Two facts are enough:

- stops cluster at obvious levels;
- one-sided moves leave gaps that are often revisited.

Treat both as **tendencies**, not laws. Powell's view is the practical one.
A tendency has a win rate well under 100%, so every rule about R:R, size and
"stack three confluences" exists to make money from a tendency without
needing it to be certain.

## 2. Every setup is a story with three acts

The guide's checklist is the story told in order. Each rule is a checkpoint.
If a checkpoint is missing, the story is missing a chapter, and the trade is
a guess.

### Act 1: where does price want to go? (the draw on liquidity)

- **The bias chain.** Weekly, then daily, then 4H/1H, then 15m (ICT Ep2;
  TJR D34; Werlein pillar 1).
- **Why the higher time frame overrules.** The largest money works on the
  largest frames. A 1-minute long against a daily that is falling to an old
  low is swimming against the main current. TJR's ladder says the same:
  - a 1m break of structure is only a 5m retracement;
  - a 5m break is a 15m retracement;
  - and so on up to the daily (D36).
- **The draw is a place, not a direction.** It is an old high, relative
  equal highs, an unfilled gap or a fair value gap. "Bullish" means "it has
  an untaken target above and nothing in the way".
- **"No daily bias" is a real answer** (ICT Ep40: no every-day bias). It
  means chop, and chop is skipped (TJR D44). On Friday 11 December, 13 of the
  20 stocks in play had a neutral daily. That alone explains most of a
  zero-ticket day.

### Act 2: the manipulation (the Judas swing, Power of 3)

- **Power of 3.** A candle opens, runs the wrong way first, then runs the
  real way, then closes: accumulation, manipulation, distribution (ICT Ep9).
- **Powell's numbers say how common this is:**
  - 95-97% of 4H candles print both wicks;
  - 90-95% of daily and 4H candles cross their open the wrong way before the
    real move.
- **Why "buy below the open" on a bullish day.** Above the open, the
  manipulation has not happened yet. A buyer there is the liquidity that
  will be taken.
- **Why a rally straight off the open with no lower wick is not bought.**
  The manipulation is still owed (Powell's no-wick rule). That untouched
  open then becomes a target, 90-95% of the time.
- **Which opens, on a stock.** The opens are anchors in time:
  - **midnight New York:** the day's PO3 anchor;
  - **08:30:** the news embargo lifts, the "last ditch" anchor;
  - **10:00:** the 4H candle open, Powell's model.
  - On a stock the 04:00 pre-market open stands in for midnight, and the
    09:30 open is the real auction (section 7).
- **The first push at 09:30 is often false** (ICT Ep6). The opening auction
  clears the night's orders and the obvious stops first. That is why the
  tool waits for a raid instead of trading the open (Ep21: the 09:30 open is
  "purely an opening volatility event, never an automatic trigger").
- **The opening range: how far the setup can run without you** (ICT Ep10).
  The Judas swing's depth under the open measures the day's manipulation.
  The open plus that same distance marks how far the delivery can go
  before the cheap part of it is over.
  - Every valid entry forms inside that range.
  - Above it, a limit buys the delivery, not the discount, with a stop far
    below. That is chasing.
  - The Judas low is the session's lowest point so far. A later raid of a
    higher low happens inside a move that is already measured.
  - Example: NET on 2026-12-07. The 09:34 low of 365.26 came under the 08:30
    open of 370.90, so the range reaches 376.54. The 09:53 gap at 373.36
    sits inside it.

### Act 3: the proof, then the delivery

- **A sweep alone is only a possibility.** TJR: "sweep = potential, BOS =
  confirmation" (D8).
- **Sweep or run.** If price takes the low and keeps falling with force, it
  was a run, not a sweep, and the draw was lower (ICT Ep23). Sweeping
  relative equal lows is not a buy when the daily draws to a deeper FVG
  below (Ep39). The tool's "deeper draw" check blocks exactly this.
- **The proof is displacement.** An energetic move breaks the nearest
  short-term swing in the other direction and leaves a **fair value gap**
  behind it (ICT's MSS). TJR asks for a body close through the swing (BOS);
  Werlein asks for a body close through the start of the last opposing run
  (CISD).
  - An FVG is the fingerprint of urgency: one side overwhelmed the other so
    fast that a range traded in one direction only.
  - **No FVG, no trade** (Ep24). Without urgency, the break may just be
    noise hunting its own stops.
  - Ep24's loss-prevention example: price tapped a 15m discount FVG and
    swept lows, then melted through with zero displacement up. No trade was
    taken, and none was missed.
- **Entry: the retracement into the gap, in discount.** Three reasons not to
  chase the break:
  1. the stop would be far away, so the R:R breaks;
  2. the pullback tests the urgency: big players defend the price where
     they filled;
  3. buying below 50% of the leg is buying **cheap** compared with the move
     that just proved itself.
  - Premium and discount are this idea and nothing more. Shorts sell above
    50%; longs buy below it (Ep25).
- **Stop: beyond the swept low.** That low is where the story is proven
  wrong. If price goes back under it, "a big buyer filled there" is false.
  The stop marks an invalidation, not a dollar amount; the size comes from
  the stop (Ep41; `nasdaq-budget`).
- **Targets: the liquidity on the other side.** Old highs, relative equal
  highs, session highs, an unfilled gap. Price cycles from internal range
  liquidity (IRL: FVGs, internal swings) to external range liquidity (ERL:
  the range's highs and lows) and back.
  - TP1 sits at the nearest internal level because the story can fail
    halfway. Half off with the stop to breakeven turns a good read into a
    trade that cannot lose much.
- **Not every high is an equal draw.** Werlein ranks them:
  1. relative equal highs: everyone who sold the "double top" keeps a stop
     just above it;
  2. trendline liquidity;
  3. session highs.
- **An all-time high has nothing to its left.** No old buyers wait there to
  sell, and no stops of earlier shorts sit above it.
  - A target past it is a guess, so Werlein avoids those setups.
  - The all-time high itself is still a draw: the last buy stops sit just
    above it. Powell aims there only when nothing nearer pays.
- **The three prior days** (ICT Ep18). Yesterday's high and low are the
  obvious liquidity. The two days before still hold the stops of traders who
  entered then.
- **Candle Range Theory** (Werlein). Yesterday swept the low of the day
  before and closed back inside its range. That traps the sellers who sold
  the break.
  - The next day tends to draw to the swept candle's 50%, then its high.
  - A color flip (a down day, then an up day) is the stronger version:
    buyers closed the day.
- **When the story breaks mid-trade** (Werlein). The bullish gaps that form
  after your fill show buyers defending their price.
  - A 5-minute candle closing under one says the defense failed, and the
    draw has flipped lower.
  - Get out at that close, not at the stop. The stop is the worst case, not
    the plan.

## 3. Time: why when matters as much as where

**"Time first, PD array second"** (ICT Ep39). A move needs participants, and
participants arrive at set times:

- the open;
- a news release;
- the London-New York overlap for futures;
- the last hour, with its market-on-close orders.

The killzones are when the large orders are in the market. Outside them,
price drifts, and the same patterns fail more often.

**Lunch** (19:00-20:00 Cairo, 12:00-13:00 ET) is the clearest case. Desks are
away and volume dries up, so moves made on little volume trap people. No new
entries, unless a fast market falls straight into a discount FVG ("working
through lunch", Ep38).

**The PM session** (20:30-22:30 Cairo, 13:30-15:30 ET) has its own story:

- the lunch low is swept around 13:30-14:30 ET into a discount array;
- then the 15:00 ET "spool" (Ep30);
- on a consolidation day, the market-on-close stop run outside the range
  back to the daily 50% (Ep32).

The PM is paper when the AM already won (Caleb's model, Ep39). A good day is
protected, not stretched.

**Hold time is part of time.** 90 minutes to 2 hours at most, nothing held
overnight (Ep21). A trade that has not worked by then is no longer the trade
that was planned: its time window has passed.

**The last entry** (ICT Ep17). On the index, the morning's trade goes on by
10:40-10:45. After that most of the AM move has been delivered, and the
lunch lull is close: a new entry would only buy the leftovers. No ICT limit
goes live after 10:45.

**Summer** (Ep5). July and August are hit or miss: desks are on holiday, so
moves fade and chop more. Each setup in those months says so.

## 4. News: why some days are study days

A big release (CPI, PPI, NFP, FOMC) brings new information. Price reprices
at once and ignores the technical map:

- it whipsaws both ways and takes stops on both sides;
- spreads widen;
- fills slip.

ICT's "programmed boundaries" hold **until manual intervention**, and the
FOMC is that intervention. The model's premise is suspended, so these are
study days: the tool finds and journals the setups and prints no ticket
(TJR D19; ICT Ep23 and Ep37; Powell).

### The reasons around the release

- **The day before:** pre-release days are compressed and then broken by
  the number (Ep29, Powell's red flags).
- **NFP week after Wednesday** (Ep36, Ep37): positioning for the jobs report
  distorts the end of the week.
- **Blank days:** no driver, no participation, so no delivery (Ep40: trade
  killzones only on news-driver days).
- **Red/Orange releases:** no entry from 5 minutes before to 30 minutes
  after, and half size that day. Wait 15-30 minutes, and skip if violent
  wicks printed (TJR D19).

### TJR's fraction rule

A stock index is priced against the dollar:

- news **good for the dollar** (actual better than forecast) presses stocks
  down;
- news **bad for the dollar** lifts them.

So after a release the tool counts "bad for the dollar" as a confluence for
a long, and "good for it" against.

**Price overrides the headline** (TJR D35). The number is context; the
candles decide.

**ICT reads only the clock** (Ep17). For him a release is a time event.
- It injects volatility at its minute, and the algorithm uses that to run
  the liquidity it was already drawing to.
- The number does not choose the direction; the draw does.
- So the fraction rule applies to TJR, Werlein and Powell, never to ICT.

**The Fed Chair's days** (TJR D25). A Chair's speech or testimony can
reverse the day at any minute.
- Winning on one is luck, and luck teaches bad habits. No trading.
- The Vice Chair and the governors move the market around their minute
  only: a blackout.

### The dollar (DXY)

- a rising dollar means risk off, and index futures are pressed down;
- a falling dollar means risk on.

A long on a stock while the dollar rises is a long against the macro tide.
The tool requires the dollar not rising; flat needs the indexes risk-on.

## 5. Liquidity in detail

- **Relative equal highs and lows are engineered liquidity** (reason 2).
  - To a retail trader, two equal highs look like a "double top", so they
    put their stops just above.
  - That makes the level a magnet. ICT's "smooth criminal highs" are equal
    highs too clean to be an accident.
- **Inducement** is the obvious early swing that lures traders in, so their
  stops become the fuel.
- **Three Drives and Werlein's three-tap sweep:** each test of a level adds
  stops beyond it.
- **Exhaustion** (ICT Ep26). Three pushes under yesterday's low, and no
  5-minute candle closes under it. The sellers had three chances and could
  not hold price down.
  - On a bearish day this allows a counter-trend long.
  - It goes at half size, and only as far as today's buy-side, because the
    daily still points down.
- **Ep36's double sweep of the 9:30 bottom-pickers:** price sweeps the low,
  bounces a little, then flushes the early longs again with no bearish FVG.
  Then the real move starts.
  - Lesson: the first sweep is not always the one.
  - The real one is followed by displacement and an FVG.
- **Session highs and lows** are where intraday stops sit:
  - for futures: Asia, London, and the New York pre-open;
  - for a stock: the pre-market high and low, yesterday's high and low, and
    last week's.
- **Seek & Destroy.** If the session runs both the pre-market high and its
  low before the raid, stops were hunted both ways. Nobody is in control,
  and there is no clean delivery. The tool stands aside.

### SMT

Two closely correlated markets should make the same highs and lows. When one
makes a lower low and the other refuses:

- the weaker one's low was a stop raid;
- the stronger one is being accumulated.

Buy the stronger, sell the weaker (Werlein; ICT Ep29). SMT also marks the
protected swing where the stop goes.

**On stocks SMT is weaker than on futures.** NQ and ES are near-identical
baskets, so a crack between them means something. A single stock has its own
news (earnings, an upgrade, an FDA date) that can pull it away from QQQ or
SPY for reasons that have nothing to do with liquidity.

So for a stock, SMT against its index is **one confluence, never the
trade** (ICT Ep7: never trade SMT alone). Powell's red flag is the same idea
from the other side: when QQQ and SPY themselves disagree into 10:00, the
market has no single story, and the tool takes no new AM trade from 10:00.

**The time frame of the split** (Werlein).
- On a 1-minute chart a stock and its index split all the time: it is one
  candle's noise.
- A split that also shows on the 5- or 15-minute chart is a real
  disagreement between large orders.
- Werlein reads SMT there, and the tool asks for that on his setups.

**SMT inside a trade.** Suppose the stock makes a higher high its index does
not make, or the index takes its high while the stock fails. The move has
lost its partner.
- Werlein's one exception to hands-off management: trim half, with the stop
  to breakeven.
- Powell: near the target, close the whole trade; earlier, move the stop to
  breakeven.

## 6. The PD arrays: what each one is, and why price respects it

A PD array is a price where orders are likely to rest. Each one is a reason;
stacking reasons at the same price is what "confluence" means.

### Fair value gap (FVG)

- **What it is:** three candles where the first and third do not overlap.
  The middle candle moved so fast that the range between them traded one way
  only.
- **Why price comes back:** the orders that could not fill there are still
  wanted, and the market returns to offer fair value.
- **How it is judged:**
  - it need not fill completely (Ep38);
  - its 50% (consequent encroachment) is its most sensitive point (Powell);
  - judge it by bodies: a wick into it is a test, a body close through it is
    a failure.
- **Two FVGs in one leg:** enter at the nearer one, but place the stop to
  survive a wick into the deeper one (Ep21).
- **Stacked 1H FVGs (Powell):** the nearer one is usually the manipulation;
  wait for the deeper, discount one.
- **Parent and child:** a 15m FVG is the parent; a 5m FVG inside it only
  refines the entry (Ep18).

### Inverse FVG (iFVG)

An FVG that a candle closes straight through. The side that should have
defended it failed, so order flow flipped (TJR's #2 confluence; Werlein's
confirmation). Powell's warning is the strongest form: if a 15m FVG is
disrespected and then regained, the market has no direction. Close the
laptop.

### Order block (OB)

- **What it is:** the last opposing candles before the displacement, for
  example the down-close candles at the bottom of a rally. That is where the
  large buyer was filling while price was being pushed down.
- **Why it works:** when price returns, they defend that price.
- **Validity:**
  - ICT's four levels give a scale of how deep a return may go (Ep19).
  - TJR allows one OB per trend and puts it first among retracements:
    OB, then FVG, then equilibrium (D20).
  - Powell counts an OB only if it swept liquidity or tapped a
    higher-time-frame array. An OB that did neither is just a candle.

### Breakers and rejection blocks

- **A breaker** is an order block that failed. Price broke through it, so
  the people trapped there want out at breakeven, and the level flips its
  role (Ep37, Ep39).
- **A rejection block** (Powell) is a large wick with a close in the other
  direction: an attempt that the market refused.
  - It needs a sweep, and ideally an HTF array; a 5m one is stronger than
    a 1m one.
  - Once an HTF rejection block has been mitigated, it is spent.

### Opening gaps

A gap is "missing data": no trade happened in that range, and the market
tends to go back for it.

- **New-week gaps (NWOGs):** Powell says about 90% fill the same week, and
  their 50% line bounces "to the tick". An unfilled gap above is one of the
  strongest draws.
- **On stocks:** a stock is closed overnight, so it gaps far more often than
  index futures, which trade almost around the clock. Gaps matter more on
  stocks, not less.

### Equilibrium, OTE and the Fib

The Fib is not magic. It is a ruler for "is this entry cheap compared with
the leg that proved itself?"

- **50% is the minimum** discount.
- **0.62-0.79 (OTE)** is deep enough to be cheap and shallow enough that the
  leg is not broken.
- **Beyond 0.79** the move has probably failed. Breaking the leg's origin
  (1.00) ends it (Powell's matrix).

**Anchor on the leg that still owes something.** That is the point of
Powell's unbalanced-leg rule. Once a pullback retraces 50% of a leg, the leg
is rebalanced: its origin no longer marks an imbalance. Move 1.00 forward to
the newest unbalanced leg. An anchor on a dead origin puts the 50% line in
the wrong place: 20 points too low in Walkthrough A, 25 too high in B.

Other anchoring rules:

- anchor body to body in normal markets, wick to wick on FOMC/NFP spikes
  (Ep23);
- anchor the second stage of a two-stage move (Ep35);
- anchor the impulsive leg in your trade's own direction (Ep34).

### Confluence

Each array nudges the odds. Three that overlap at one price are three
independent reasons for orders to rest there. Powell's minimum of three
stacked confluences, and TJR's Model 4 as the beginner's model (sweep + BOS
+ OB/FVG + discount), follow from that. The more reasons, the fewer
setups, and the better each one.

## 7. What really changes on a US stock

The guide teaches index futures and forex. A stock is a different animal in
ways that change the substance, not only the names.

1. **A stock needs participants of its own.** The idea "big players hunt
   liquidity" only applies where big players are active.
   - A quiet stock on no news has nobody hunting anything. Its "sweeps" are
     random prints.
   - That is why the tool only watches **stocks in play** (a gap, relative
     volume, a catalyst) and grades them on their daily bias before the
     open (TJR D44).
2. **The 09:30 open is a real auction.** Most of a stock's volume trades in
   the regular session, and a large part of its daily range is made in the
   first hour.
   - So the open is the stock's main time anchor; the 04:00 pre-market open
     stands in for midnight.
   - A stock that does not trade in its first 15 minutes has no opening
     auction to read (`OPEN_LATE_MIN`, from Friday's lesson).
3. **Pre-market is thin.** A pre-market "high" made of three trades is not a
   pool of stops: nobody's stops are there. The tool needs at least 5
   pre-market bars and 1,000 shares before it treats the range as liquidity
   (`PM_MIN_BARS`, `PM_MIN_VOLUME`, Friday's lesson).
4. **Costs are much bigger relative to the stop.**
   - On futures a 9-point ES stop costs a few dollars in fees. On a stock,
     a 1-minute structure can give a stop of a few cents on a $100 share,
     so fees and the spread can eat half the risk before the trade starts.
   - ICT says every trade starts underwater (Ep24). The tool turns that into
     a hard limit: costs may eat at most 0.25R.
   - **This is the largest filter in the backtest:** 1,045 of 3,236 setups
     had a stop too tight for a stock's costs. It was also 9 of GL's 20
     setups on Friday. Of the setups it alone stopped, the 3 that would have
     filled all lost (5.0R in all): the rule kept the tool out of them.
   - Understanding it: the guide's 1-minute structure is often too small for
     the price of the share. The setups that survive are on stocks that move
     a lot compared with their price, and those are the stocks in play.
5. **A stock has its own news.** Earnings, guidance, an FDA date, a
   downgrade, an offering. These are binary events the index does not have,
   and they can decouple the stock from QQQ/SPY (section 5).
   - The risk check keeps earnings days in view.
   - A stock already moving on a fresh binary headline is a gamble, not a
     setup.
6. **Stock-only mechanics:**
   - trading halts (LULD), and the tool reads the halt list;
   - T+1 settlement in a cash account;
   - the pattern-day-trader rule;
   - the short-sale restriction. Shorts are paper only here anyway.
7. **Futures still set the tide.** The tool reads NQ/ES for:
   - the overnight run: a large overnight expansion means skip the AM
     (Ep9); a strong run before 07:00 ET means expect a deeper pullback
     (Ep35);
   - the index's correlation (Powell's red flag);
   - the dollar.

   A single stock long while the index sweeps toward a lower target is a
   long against the tide.

## 8. Why the risk rules are what they are

### Expectancy

The average result is: win rate × average win − loss rate × average loss.

- At 1:4, a 25% win rate breaks even before costs.
- At 1:1, you must win well over 50% after costs, which a partly random
  market will not give reliably.
- That is Powell's whole argument against 1:1 scalps, and why each model has
  a minimum R:R: 2 for ICT and Werlein, 1.5 for TJR, 4 for Powell.
- Powell's published numbers are the extreme case: 60-65% wins at 1:7, a
  5.88 profit factor. They are his own claims, unverified.

### Size comes from the stop, never from conviction

The dollar risk is fixed. The stop is set by the story. The share count is
dollar risk ÷ (entry − stop). A wider story means fewer shares, not more
risk (Ep41).

### The drawdown ladder (Ep41)

Full risk, then half after a loss until half of it is recovered, then a
quarter after the second loss in a row. Why:

- losses cluster when your read of the market is off;
- drawdowns are asymmetric: −50% needs +100% to recover.

So cutting size while you are wrong protects the money and the mind. Three
straight losses under the ladder cost only 1.75%.

### Two losses end the day

After two failures, the day's read is probably wrong. ICT's bias-flip signs
may be showing (Ep38), and emotion is now in the room (Werlein: stop after
two losses; Powell: two to three). The three minutes between trades
(Werlein) stops the instant flip into a revenge trade.

### Few trades

The edge, if there is one, lives only in A+ conditions. Every extra trade is
a more marginal trade, with lower expectancy.

- Werlein: "95% of desk time is doing nothing".
- Paladin: about 8 trades a month (TJR D44).
- Powell: about 3 trades a week.
- TJR: one trade a day for beginners (D21, D29).
- A day with no ticket is the system working, not failing.

### The 5-minute rule (this tool's own)

A person in Cairo types every ticket by hand. A limit that would fill before
they can place it is LATE: skipped, never chased. Chasing means a worse entry
than planned, and a worse entry breaks the R:R that justified the trade.

The backtest adds a deeper reason, **adverse selection**:

- Placed the instant they confirmed, 18 setups filled and lost 3.7R in all.
- With the heads-up, 29 ran to the target without coming back (MISSED, which
  costs nothing), and 16 came back too fast (LATE).

A limit fills most easily when the move is weak, because a strong
displacement often never comes back. The trades a resting limit catches
first are disproportionately the failures. That is 13 sessions of evidence
only, but it fits the guide: wait for proof, never chase.

### Paper first, and the edge gate

Every teacher says demo first:

- ICT: Ep1 and Ep19 (trade one micro, not for clout);
- TJR: D11 and D27;
- Werlein: Week 1 is 100% paper;
- Powell: roadmap step 2.

None of their results are independently verified:

- TJR LLC says it does not track student results;
- the guide itself notes Werlein admitted he had not been making money from
  live trading (February 2026).

So the tool asks the only honest question: **do these models make money on
US stocks, with this tool's execution and this user's fills?**

A model's tickets stay paper until it has 30 filled trades over 10 sessions
and an average R minus its standard error above zero (`journal.py gate`).

**The month rules say the same thing in calendar time.**
- ICT Ep13: six profitable demo months in a row, and a written plan, before
  live money.
- TJR D27: three demo months over +10% a month, at one trade a day.
- Why: one good month can be luck. Six in a row, or three over a bar,
  rarely are.
- So ICT 2022 stays on paper until 6 paper months in a row made money, and
  TJR until 3 in a row averaged over +10R.

**Don't push your edge** (ICT Ep11) and **the weekly objective** (Ep13).
- A big win invites the next click: the feeling of being right is the
  danger.
- After a big real win, the next morning is paper.
- Once the week has made its +5R objective, the rest of the week is paper.

**Strategy against mechanism** (Powell, October 2026).
- The idea is stable: a raid, displacement, then an entry in discount.
- An exact trigger can go through a bad patch when the market's behavior
  shifts. Powell keeps the strategy and changes the trigger: his 10 AM open
  limit waits for 2 clean weeks, while his 5-minute rejection blocks keep
  trading.
- 1-minute entries are too noisy for a developing trader, so his
  confirmations read the 5-minute candle.
Only longs count; paper shorts are kept apart. The backtest so far sent 14
tickets in 13 sessions and none filled, so there is **no evidence of an
edge** yet, only a careful method waiting for data.

## 9. The four teachers: one engine, four temperaments

| | What they add | Their temperament | When their model fits a stock |
| --- | --- | --- | --- |
| **ICT 2022** | the full theory: time and price, PO3, the map of arrays, the checklist | the most patient: one setup a week while learning | a clean raid under the opens into a daily or 15m array, then an MSS with an FVG, entry below 50% |
| **TJR** | the simplest structure (a body-close BOS), five ranked building blocks, four ranked models, the most psychology | the coach: discipline, one pair, one trade, journal everything | a stock trending cleanly with its daily; a sweep, then a body-close BOS, then a retest in discount |
| **Werlein** | SMT and CISD: confirmation before entry; "a model inside a model" | the observer: react, don't predict; "I don't know" is an answer | a stock that refuses to make the low its index makes, at a level, then a CISD |
| **Powell** | rejection blocks, the 10:00 model, the unbalanced-leg Fib, the red-flag list | the sniper: about 3 trades a week, R:R 1:4 and up | 10:00 manipulates into an array with no opposing wick, then two 1m closes and the 10:05 5m close back across |

### Where they disagree, and how the tool settles it

- **Limit entry or wait for a reaction?**
  - TJR never blind-limits: he waits for a candle reaction or an LTF BOS
    (D16).
  - ICT and Powell place limits at the zone.
  - The tool uses limits, because a person typing tickets cannot react in
    seconds. It places them only after the shift is proven, with the
    heads-up. The stop is what protects a limit that fails.
- **Partials or one target?**
  - ICT, TJR and Werlein scale out.
  - Powell takes one full target.
  - Each model keeps its own management, so each model's journal tests its
    own teacher honestly.
- **How much confirmation?** Model 1 (sweep + BOS) is TJR's riskiest; Model
  4 is the safest. Werlein adds SMT; Powell adds an HTF array. When two
  models agree at the same price, the story is stronger. When one model says
  go and another's rule says no (for example, ICT likes a long below 50%,
  but Powell sees a rally off 10:00 with no lower wick), **the more careful
  answer wins** (section 0).

## 10. How these methods lose

Know the failure modes, so that a loss can be read as one of them.

- **A run mistaken for a sweep.** The draw was lower (Ep39). The tell is
  that the "sweep" has no displacement back up, and there is a deeper daily
  array below.
- **Hindsight.** Every chart, after the fact, is full of FVGs, order blocks
  and swept highs. ICT concepts are easy to see backwards and hard to trade
  forwards. That is why:
  - the tool requires the whole sequence, in order, in its window, on closed
    candles only (TJR D2: never judge a forming candle);
  - the backtest uses only bars that had closed at each moment.
  - In a review, ask: "**could this have been known at 16:45 Cairo?**", not
    "does it fit now?"
- **Attachment to the narrative.** ICT asks for one working bias, not
  flipped on noise (Ep18), but abandoned when four signs line up (Ep38):
  1. the draw was missed with zero setups;
  2. an opposing daily FVG held;
  3. opposing SMT printed at 9:30;
  4. the 15m shifted and left a 15m FVG.

  Holding on after those four is hoping, not trading.
- **Failed order flow.** Several sweeps of the sell side with no expansion,
  and price piercing the supporting order block: trim at once (Ep39). The
  intermediate high made by rebalancing an FVG breaks: the thesis is broken
  (Ep12).
- **Too many rules for too little data.** Every rule cuts setups. With 14
  tickets in 13 sessions, the journal needs months to say anything. That is
  the price of being careful, not a reason to loosen rules early. TJR: never
  abandon a proven strategy; make surgical micro-tweaks after 2-3 losing
  weeks, not after 2 losing days (D41).
- **The human failures:**
  - chasing a move that left (FOMO);
  - revenge after a loss;
  - doubling size on a streak: "winning streaks are the danger zone"
    (Werlein; TJR D25);
  - trading tired or upset: the reference says never trade emotionally
    compromised or sleep-deprived, and Werlein sleeps 8-9 hours.

  The rules (heads-up, cool-off, the ladder, two losses) exist because these
  happen to everyone.

## 11. Judgement where the rules are silent

When something happens that no rule names, reason from the story. These
questions come straight from the sections above:

1. **Whose liquidity was just taken, and who is now trapped?**
2. **Was there urgency** (a displacement that left an FVG), or only drift?
3. **Is the entry cheap** compared with the leg that proved itself (below
   50%, ideally in the OTE)?
4. **What exactly proves it wrong, and is the stop there?**
5. **What sits between the entry and the target?** An opposing FVG, an order
   block, an untouched open, yesterday's high. Each is a place it can stop.
6. **Is it the right time?** The window, not lunch, no release soon, enough
   time to reach TP1 before 22:30 Cairo.
7. **Werlein's gate:**
   - Do I have conviction?
   - Have I seen this work repeatedly?
   - Am I trading my edge or chasing opportunity?
   - Am I building or breaking habits?

### Reasons to skip a setup that passes every rule

Each of these goes in the journal as a skipped setup:

- a release in the next 30 minutes;
- a binary headline on the stock right now;
- a halt earlier in the session;
- spreads visibly wide;
- the index whipsawing both ways;
- the setup passes only by a hair (costs at 0.24R, R:R at 2.01);
- the stock spent the morning in a tight range (a consolidation day, Ep32);
- the raid took both sides of the range (Seek & Destroy);
- the ticket would go to a person who is tired, on a phone, or not at the
  computer. Never execute or manage a trade from a phone (Ep27).

## 12. Reading a day as a story

Use this order in every review, and before the open when the user asks
"what do you see today?".

### Before the open (by 16:00 Cairo, 09:00 ET)

1. **What kind of day is it?** Run `playbook.py today` and check:
   - trade day or study day;
   - NFP week, FOMC week, the day before a holiday;
   - which releases are on, and when.
2. **What is the tide?**
   - the weekly expansion;
   - the dollar;
   - NQ/ES overnight: exhausted, or a strong run before 07:00 ET?
3. **Where is each focus stock's draw?** Its daily old highs, gaps and FVGs,
   and whether anything stands in the way. No draw means no bias, and no
   bias means no trade.
4. **What would the manipulation look like?**
   - Which sell stops would a buyer use: the pre-market low, yesterday's
     low, equal lows?
   - Are they under the 04:00 and 09:30 opens?
5. **What would make the idea wrong?** Name it before the open, so it cannot
   be argued away later.

### During the session

Is the story arriving in order?

1. a raid, in the window, into an array;
2. displacement with an FVG;
3. a retracement into discount, with time for the heads-up.

When a chapter is skipped or comes in the wrong order, the right answer is
"no trade". Say which chapter was missing.

### After the close: grade the decision, not the P&L

| | good outcome | bad outcome |
| --- | --- | --- |
| **good decision** (the rules and the story agreed) | earned | the cost of business: expected at a sub-100% win rate |
| **bad decision** (a rule bent, or the story missing) | the dangerous one: luck teaches bad habits | the lesson is cheap if journaled |

Then answer four questions:

1. **Was the bias right?** Did price reach the draw today, or by later in
   the week?
2. **Was the manipulation where it was expected?**
3. **Did a setup form, and what blocked it?** Check the setup journal and
   each reason: costs, deeper draw, no time, late.
4. **Was each block right in hindsight?** A block that saved a loss is the
   rule paying for itself. A block on a would-be winner is the rule's cost.
   Count both. Only that count, over weeks, says whether a rule is worth
   keeping, and changing it is the user's decision.

Then write the journal the TJR way (D46):

- the stock;
- the session;
- the risk;
- the confluences and the full HTF structure;
- plan compliance, in sentences;
- emotions and their root cause;
- one improvement.

Audit wins as strictly as losses. Log skipped setups too (D45; Werlein).

The trade log does part of this for you:
- It labels each logged trade with the table above (Werlein's 2x2) and
  counts the four boxes each week.
- A profit from a broken plan is called out as the most dangerous trap.
  Werlein's example: a friend made $300,000 in a year and lost it all in a
  week.
- Every logged win gets TJR D21's five questions: bias, PD array, the
  shift, targets at liquidity, the stop to breakeven.
- Each trade also keeps its hindsight range (ICT Ep4): the most it could
  have made from the fill to the close. Set against the R taken, it shows
  whether the exits leave too much behind or protect the right amount.

## 13. Lessons from this tool's own days

This section grows with the journal. Each entry is what the market taught,
not what the rules say.

- **Backtest, 13 sessions (2026-11-19 to 12-08), 1-minute bars, $2,000:**
  - 3,236 setups; 53 passed every rule; 2 filled with the heads-up (-0.4R).
  - day.py's own rules sent 8 tickets; 1 filled (-1.17R, -$7.55).
  - Costs were the biggest blocker (1,045 of 3,236), then no manipulation
    under the opens (706).
  - Instant entries: 18 filled and lost 3.7R: adverse selection (section 8).
  - **What the rules saved is not settled yet.** The setups one rule alone
    stopped, played out as tickets, would have made -7.1R: the costs rule
    kept the tool out of 3 losers (-5.0R, -1.66R each: on a stop that tight
    the costs eat the trade), the daily bias rule out of 24 losers and 10
    winners (-2.5R). On 5-minute bars over 55 sessions the same report says
    +7.2R, the bias rule +6.4R (14 winners, 12 losers). Both bias results
    are inside the noise (-0.07R and +0.25R a trade, each give or take
    about 0.25R), and the report says so itself: "no verdict on the rules
    yet: keep them all". The bias rule stays: it is the guide's first
    question, and a backtest this small cannot overturn it. The live
    journal's own rule report, week after week, is where an answer can come
    from.
  - **The budget, not the max loss, sets the size.** The median stop that
    passed was 0.45% of the price, so $2,000 risks about $9 on it, not $50.
    The 8 tickets risked $1.52 to $8.61. That is right for the stops; a
    wider stop to fill the max loss would be a different, worse trade.
  - On 5-minute bars (55 sessions to 12-11) the models see about a fifth of
    the setups: most of the sweeps, gaps and shifts they read are smaller
    than a 5-minute candle. 29 passed, 2 filled (-0.2R). No edge shown
    either way, and no reason to leave the 1-minute chart.
  - 13 sessions are one market regime, and today's most traded stocks are a
    survivor list. Nothing here proves or disproves an edge. The archive
    (`trader-us/bars`) makes the next test longer, week by week.
- **The 12-12 rules on the same 13 sessions (v2.6):**
  - 47 setups passed every rule (53 before); 9 tickets, none filled (before:
    8 tickets, 1 filled at -1.17R).
  - That one losing ticket, PDD's ICT 2022 long on 11-20, sat above ICT's
    opening range (Ep10). The new rule blocks it.
  - The new rules were the first one broken on:
    - 264 setups for Werlein's 1-minute-only SMT;
    - 76 for ICT's opening range;
    - 31 for the 10:45 last entry.
  - The all-time high broke on 24 setups, always alongside another rule.
  - What each new rule stopped alone is too small to judge: 1 would-be
    fill, a loss.
  - The rules stay because the guide gives them, not because 13 sessions
    proved them.
- **The journal's first sessions (2026-12-09 and 12-11, paper):** 500
  setups, 3 passed every rule: one LATE, one MISSED, one INVALID exit
  (-1.0R). The 4 blocked setups that would have filled (costs 1, the bias 2,
  the dollar 1) all lost, -4.5R in all: the rules were right those days.
  Thursday 12-10 (CPI, a study day) was lost to a sleeping Mac: 1% battery,
  lid closed, 0 of 1,766 stocks read. A study day takes no trade, but its
  setups are evidence too: keep the lid open, and the Mac plugged in or
  above 50% battery (day.py rings the phone when it is down to 50%).
- **Friday 2026-12-11** (Waller speaking at 21:00 Cairo, half size): 0
  tickets. Why:
  - 13 of the 20 stocks in play had no daily bias: chop, correctly skipped.
  - The focus, GL, was a paper short graded A. It had 20 setups and none
    passed: 9 on costs, 5 on a deeper draw, 2 on no time.
  - Rebuilt with the fixes, GL's Powell short passes but would be LATE.
    SUN's Powell long would fill and lose 1.15R.
  - What the day taught:
    - **a quiet stock's pre-market is not liquidity.** A few prints made
      false levels; now the range needs 5 bars and 1,000 shares;
    - **a stock with no early trades has no opening auction to read**;
    - **a ticker's exchange matters for the data** (SUN is on NYSE
      American).
  - A zero-ticket day was the method doing its job.
