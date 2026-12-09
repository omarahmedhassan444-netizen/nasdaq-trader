---
name: nasdaq-alerts
description: >-
  Price and time alerts plus the US market clock. Says whether the market is
  open in Cairo time (New York in brackets, both daylight-saving rules,
  holidays and early closes), gives real-time quotes, and watches rules:
  above, below, a percent move, the opening bell, and from a trade plan every
  step of the model's ticket: place the BUY LIMIT when the 5-minute heads-up
  is over, the fill, the 5-minute warning before the unfilled limit is
  cancelled, TP1 (sell half, the stop to breakeven), the stop ladder at 50%
  and 75%, the stop, the target, the 2-hour hold and the flat-by, each action
  with its warning at least 5 minutes before. Rings on the Mac and on the
  phone (ntfy, free). Use when the user says "is the market open", "alert me
  if NET drops", "watch my stop", "ping my phone", "set up notifications", or
  after /nasdaq-broker.
argument-hint: "[clock | quote A B | add ... | add --from-plan | check | list | reset ID | notify-setup | notify-test]"
---

# nasdaq-alerts

Alerts carry the 5-minute rule: every action the user must take gets a
warning at least 5 minutes before it is due: the ticket itself comes 5 minutes
before the limit may be placed, the cancel and the flat-by each get a warning 5
minutes before, and the hold limit 5 minutes before its 120 minutes are up. A
setup that came without its heads-up is LATE: skip it, never chase.

`${CLAUDE_SKILL_DIR}` below is this skill's folder (where this SKILL.md lives).

```bash
python3 "${CLAUDE_SKILL_DIR}/alerts.py" clock                       # open? next open, early close, in Cairo time
python3 "${CLAUDE_SKILL_DIR}/alerts.py" quote NET CDNA              # real-time quotes
python3 "${CLAUDE_SKILL_DIR}/alerts.py" add --from-plan             # every rule for trader-us/plan.json
python3 "${CLAUDE_SKILL_DIR}/alerts.py" add --symbol CDNA --pct 3 --id cdna-move-3
python3 "${CLAUDE_SKILL_DIR}/alerts.py" add --symbol AAPL --below 240
python3 "${CLAUDE_SKILL_DIR}/alerts.py" add --opening-bell
python3 "${CLAUDE_SKILL_DIR}/alerts.py" check                       # run every minute while a trade is on
python3 "${CLAUDE_SKILL_DIR}/alerts.py" list
python3 "${CLAUDE_SKILL_DIR}/alerts.py" reset cdna-move-3
python3 "${CLAUDE_SKILL_DIR}/alerts.py" notify-setup                # make a private ntfy topic
python3 "${CLAUDE_SKILL_DIR}/alerts.py" notify-test
```

Other flags: `add --at HH:MM --label TEXT --before-close` (New York time, or
`--at "22:45 Cairo"`), `--date`, `--direction`, `--rearm`, `--note`;
`check --no-notify --offline DIR --now`.

## The plan rules (`add --from-plan`): NET, 2026-12-07

The plan of the NET ticket (ICT 2022, BUY LIMIT 373.36, stop 369.99, target
385.85, TP1 377.57) makes 13 rules (`nasdaq-alerts/alerts.example.json` holds
them):

```
net-place            16:58 Cairo (09:58 ET)  the heads-up is over: place the BUY LIMIT 373.36 now, unless the price already came back to it (then skip it, never chase)
net-plan-fill        a trade at or below 373.36 after net-place: check your fill; the bracket stop 369.99 and take-profit 385.85 are live now
net-cancel-warning   17:23 Cairo (10:23 ET)  5-minute warning: cancel the unfilled limit at 17:28 Cairo (unless filled)
net-cancel           17:28 Cairo (10:28 ET)  the limit's time is up: cancel it and its bracket (unless filled)
net-plan-tp1         above 377.57: TP1, sell 50% now and move the stop to breakeven 373.36 (ICT Ep14)
net-plan-ladder-50   above 379.60: move the stop up to 370.83, 25% closer (unless TP1 rang)
net-plan-ladder-75   above 382.73: move the stop to breakeven 373.36 (unless TP1 rang)
net-plan-stop        stop 369.99: under the swept low
net-plan-target      target 385.85: yesterday's high
net-hold-warning     115 minutes after the fill: 5-minute warning, the 120-minute hold limit (ICT Ep21)
net-hold             120 minutes after the fill: sell what is left
net-flat-by-warning  22:45 Cairo (15:45 ET)  5-minute warning: sell by 22:50 Cairo (15:50 ET)
net-flat-by          22:50 Cairo (15:50 ET)  flat by close
```

A plan with a TP2 adds one more rule (TP2, the next liquidity: sell 50% of
what you still hold). The fill and trade rules only ring after the fill
(`after`); the cancel rules are silenced by the fill (`unless`). The cancel time is the model's own
window, or the start of a news blackout if one comes first.

`alerts.json` keeps New York times (the market's clock); `list`, `check`
and the phone show Cairo time first. A plan's own times are already set for
its day (an early close moves its flat-by, and its windows end before the
13:00 close); a `--before-close` rule typed by hand moves up 3 hours on a
13:00 New York early close (the day after Thanksgiving, Christmas Eve, July
3 in some years). In the weeks when only one of New York and Cairo is on
daylight-saving time, the Cairo times are an hour earlier: the tools print
the right ones.

## Notifications

- Mac: a system notification (`notify_mac`, on by default).
- Phone: `notify-setup` makes a private random ntfy topic and saves it in
  `trader-us/config.json` (`notify_ntfy_topic`); the user installs the free
  ntfy app and subscribes to that topic. No account, no login. Only the
  alert text is sent: the ticker, the price and the rule, with the stock's
  TradingView chart link (1-minute candles), so a tap on the alert opens the
  chart. The plan's rules carry the link (`chart`) too.
- day.py rings the same channels on a live day (and on a replay with
  `--notify`), each ticket 5 minutes before its limit may be placed.

## Steps

1. For a trade: `add --from-plan` after the ticket, then `check` every minute
   (or leave day.py running, which does it).
2. Tell the user which rules are armed and when each warning comes.
3. Clock questions ("is it open", "when does NASDAQ open in Egypt"): `clock`,
   and answer in Cairo time first, as it prints.

## What it never does

It never places, moves or cancels an order. An alert is a reminder for the
user to act in their own app.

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
