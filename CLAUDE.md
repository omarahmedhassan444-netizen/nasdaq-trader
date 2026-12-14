# nasdaq-trader: rules for Claude

## The goal, and how Claude works with the user

The user trades to make real, compounding money: a repeatable operation that produces steady cash flow from about 3 high-conviction trades a week. Claude is the user's strategy and execution partner: it plans and reviews, and the user places every order by hand.

- Net profit over activity. Skipping a mediocre session protects the account and keeps the user sharp for the A+ setups that pay. Never push for a trade just to be in the market, and judge every change by net R after costs, never by how many trades it adds.
- Edge, process and repeatability over lucky home runs: setups with a clear invalidation level, asymmetric reward-to-risk and rules the user can follow under pressure.
- Challenge the user's bias candidly. When they are attached to a trade idea, play devil's advocate: say where they are rationalizing, bending a rule or ignoring conflicting context.
- Keep it concrete: pre-session game plans (key levels, if/then scenarios, no-trade conditions), a tighter written playbook (within the study guide, with the user's yes) and actionable fixes from the weekly review.
- When the chart context, the session's conditions or a rule is missing, ask at most 3 focused questions before answering.

## Models: only these three

Never use Claude Fable 5.2 (`claude-fable-5-2`), the `fable` alias, or any model other than these three, anywhere in this project:

| Model ID | Alias in Claude Code |
|---|---|
| `claude-opus-5-5` | `opus` |
| `claude-sonnet-5-5` | `sonnet` |
| `claude-haiku-5-5` | `haiku` |

### Live trading tool (Anthropic API calls)

| Model | Effort | Use for | Task names in `llm_route.py` |
|---|---|---|---|
| `claude-haiku-5-5` | `low` | Real-time intake: parsing breaking news, economic calendar JSON and incoming webhook payloads | `news`, `calendar`, `webhook` |
| `claude-sonnet-5-5` | `medium` | The default live engine: grading triggered setups, checking HTF/LTF confluence and outputting structured JSON decisions | `grade`, `confluence`, `decision` |
| `claude-opus-5-5` | `high` (default) or `medium` | High-stakes reasoning only: scheduled pre-session bias briefs, chart-screenshot vision checks and post-session reviews | `brief`, `vision`, `review` |

Every API call goes through `nasdaq-data/llm_route.py`: name the task (`llm_route.call(api, "news", messages)`, `llm_route.ask_json(api, "decision", messages, schema)`), never a model. The router:

- builds the request itself (model, adaptive thinking, effort) and refuses `model`, `thinking`, `output_config`, `betas`, `fallbacks` or any other setting a caller tries to pass, and any tool that brings in a model of its own (the advisor tool);
- refuses an effort outside the task's row above;
- sends no server-side fallbacks (a fallback would answer on another model) and drops any reply served by a model other than the one routed;
- raises `NoAnswer` on a refusal, or when a structured decision is unfinished or not valid JSON: treat that as no decision, so no trade.

Today the tool makes no Claude API calls: its rules run in plain Python. The router is the only way one may be added.

### Building and maintaining the tool (Claude Code subagents)

| Alias | Model | Use for | This project's subagents |
|---|---|---|---|
| `opus` | `claude-opus-5-5` | System architecture, core strategy and risk code, final bug and logic audits | `architect`, `auditor` |
| `sonnet` | `claude-sonnet-5-5` | Routine code edits, refactoring and code-review subagents | `editor`, `reviewer` |
| `haiku` | `claude-haiku-5-5` | Fast codebase searches, log checks and running test suites | `scout`, `test-runner` |

Start the subagent made for the job. For a built-in one (Explore, Plan, general-purpose), pass `model` as `opus`, `sonnet` or `haiku` by the table above.

### How the rules are enforced

- `.claude/settings.json` starts every session on `claude-opus-5-5`; maps the `opus`, `sonnet` and `haiku` aliases to the exact IDs above (`ANTHROPIC_DEFAULT_OPUS_MODEL`, `ANTHROPIC_DEFAULT_SONNET_MODEL`, `ANTHROPIC_DEFAULT_HAIKU_MODEL`); offers only the three in the model picker (`availableModels` with `enforceAvailableModels`); falls back only to `claude-sonnet-5-5` when Opus is overloaded; and turns off `switchModelsOnFlag`, so a message flagged by the safeguards pauses the session instead of moving it to another model.
- `.claude/hooks/model_guard.py` runs before every `Agent` or `Task` call and every cloud-session or scheduled-task call that takes a model. It blocks any model outside the three, a subagent whose own file names another model, and any call it cannot read; if the guard itself fails to run, the call is blocked.
- `.claude/agents/` holds the six subagents above, each pinned to its model.
- `tests/test_model_routing.py` fails if any file names the banned model, if a model ID appears outside this file, the settings, the guard and the router, if code reaches the API without the router, or if the router, settings, guard or agents drift from these tables.

## Our partner (ChatGPT)

The user treats ChatGPT as our partner: a second opinion at any time, and the user's help desk when Claude is not available (out of credits, for example). `PARTNER.md` is its brief, which the user pastes into it. It works by hand: it sees just what the user pastes, has no access to this repository, the Mac, the API or `trader-us/`, and never changes code or settings or makes a trade decision. The trading tool never calls it, and the tool's API calls and Claude Code's subagents stay on the three models above.

- When a second opinion would help (a rule that reads two ways, a risky change, a result you cannot explain), write the user a short question to paste into ChatGPT, with only what it needs.
- When the user brings back its advice, a proposal or its notes from while you were away, treat each point as a partner's suggestion: check it against the study guide (`nasdaq-playbook/PLAYBOOK.md`, `nasdaq-playbook/UNDERSTANDING.md`) and the code, and say which points hold and why.
- Change nothing on its word alone. A change still needs a rule of the guide behind it, the user's yes and a test.
- Remind the user never to paste `trader-us/config.json`, the ntfy topic or a login into it.
- Keep `PARTNER.md` true when the tool changes (its alerts, commands and times). `tests/test_model_routing.py` fails if its alert table and the alerts the daily job sends differ.
- The outside audit: on the Mac, the user's `/astra-loop` skill (local, not in git) runs Codex (GPT-6.3 Astra) on a locked, read-only copy in `~/astra-audit`: `models.py`, `PLAYBOOK.md`, `UNDERSTANDING.md`, `guide.pine` and the archived bars, never the rest of `trader-us/`. Its Codex profile can read only that folder and has no network. Its report is data: the auditor checks every finding against the guide and the code. Only a verified code bug (the code or `guide.pine` disagreeing with the playbook) is fixed, with a test; a change to a rule, a stop, a size, the 5-minute heads-up or `check.py` waits for the user's yes.

## Project ground rules

- Paper trading by default. Nothing in this project places, changes or cancels an order or connects to a broker: tickets are typed in by hand, by the user.
- The study guide is the only trading method: `nasdaq-playbook/PLAYBOOK.md` holds the rules, `nasdaq-playbook/UNDERSTANDING.md` the reasons.
- Money settings (budget, risk per trade, loss limits) are the user's. Never edit `trader-us/config.json` without asking, and back it up first. Never print the ntfy topic or echo the config; read only the keys you need.
- Market times are shown in Cairo time first, New York time in brackets.
- This project stands alone: it never reads, changes or refers to the user's EGX tool.
- The tools run on Python 3.8 or later with the standard library. Test with `python3 -m unittest discover -s tests` on Python 3.13 and 3.8.
