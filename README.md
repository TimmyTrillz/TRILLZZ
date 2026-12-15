# TRILLZZ Autonomy Kit

This is the controller layer for the TRILLZZ research machine. It replaces the manual loop of copying a ChatGPT prompt into Claude, copying the response back, and guessing what to say next.

## What it does

1. A named project receives one well-defined research task.
2. The worker saves its code, test evidence and result summary.
3. The final reviewer evaluates the evidence against fixed gates.
4. The reviewer either rejects the route, requests independent validation, or creates the next exact task.
5. The dispatcher sends that task to the correct worker.

Research runs on two concurrent tracks: existing evidence repair (such as QS10)
and independent discovery of mechanically different strategy families. A failed
or blocked track writes a rejection/learning record and generates a new bounded
hypothesis; it never silently mutates a frozen strategy to chase a result.

The controller never calls an unverified result a winning strategy. It also never authorizes live trading, broker activity, funded-account purchases, or paid data.

## Free data resilience

Free-source mode rotates across separate local canonical BID/ASK packages, the public Dukascopy archive route, existing MT5 history exports, and timestamped official-calendar collectors. OHLC-only sources may support hypothesis research but can never validate executable BID/ASK performance. A missing source quarantines only the affected candidate; the queue continues with other independent strategy families and retries the next free route on a 1/6/24-hour cadence. Missing records are never synthesized.

The free TrueFX fallback is also wired in: if a user has already downloaded an
archive from their own TrueFX account, placing it in `data/truefx/inbox` makes
the scheduled worker validate and canonicalise it automatically. The worker
never creates an account, signs in, accepts provider terms, or downloads on
the user's behalf. This keeps the system autonomous after a lawful source file
exists without pretending a login-only archive is an unauthenticated API.

## Connection model

The existing browser chats are **project context**, not automated endpoints. Their roles are preserved by exact name in `registry/projects.json`. The live system uses API-driven workers instead:

```text
GitHub task + evidence  ->  Final reviewer  ->  queued next task
       ^                                             |
       |                                             v
  Claude/Codex worker  <-  dispatcher selects worker
```

## What must be connected before it runs unattended

- A private GitHub repository (the evidence store and event source)
- An OpenAI API project for the reviewer/Codex route
- An Anthropic API project for the Claude Code route
- A controlled runner for each worker; it must have repository access but no broker credentials

API keys belong in encrypted GitHub Actions secrets or another secret manager—never in this repository or a chat.

## Controller commands

`controller.py` is the actual hand-off controller. It uses the locally stored
API keys only when `--allow-api` is passed; that flag consumes API credits but
does **not** enable any live-trading capability.

```powershell
python controller.py status
python controller.py dispatch queue/pending/TRZ-0001.json       # no API cost
python controller.py dispatch queue/pending/TRZ-0001.json --allow-api
python controller.py review path/to/result.json --allow-api
```

Every invocation saves a dated evidence record. The controller blocks tasks
that request a broker action, a purchase, or any live trade.

## First deployment steps

1. Put this folder in the private TRILLZZ GitHub repository.
2. Set the repository secrets listed in `.env.example`.
3. Choose an approved non-interactive runner command for each coding agent in `config/runtime.json`.
4. Add the GitHub Actions workflow after the repository is connected. The workflow intentionally starts in **dry-run** mode.
5. Send a test task. Verify it creates only a task record and produces no external trading activity.
6. Change `dry_run` to `false` only after the health-check board shows all three connections as healthy.

## Files that become the machine's memory

- `registry/projects.json` — exact project names, roles, and worker assignments
- `registry/strategy-register.json` — every route and its factual current verdict
- `registry/rejection-register.json` — failed routes that may not be silently recycled
- `queue/` — current, completed, blocked and rejected tasks
- `evidence/` — immutable results, ledgers, source hashes and reports

## A result is not a win until

- rules are frozen and reproducible;
- market data and costs are documented;
- results are positive after spread, commission, slippage and swaps;
- enough observations and genuinely untouched validation exist;
- drawdown and opportunity frequency remain meaningful under the funded-account policy;
- an independent worker reproduces the result.
# TRILLZZ Autonomy Kit

## Evidence gates

`workers/provenance_gate.py` verifies the declared SHA-256 hashes, canonical
BID/ASK schema, UTC monotonicity, timestamped-news declaration, and explicit
commission/slippage/swap assumptions. It returns `NO_GO` on any gap.

`workers/backtest_runner.py` accepts a job only after that provenance result,
the exact frozen-spec SHA-256, a named reviewed adapter, explicit friction, and
pre-registered IS/OOS windows are present. Its current output is an immutable
preflight record; it does not place orders, open MT5, or claim profitability.

`workers/decision_ledger.py` records reviewer outcomes with hashes of the
candidate and review evidence. A review saying `BLOCKED` remains a preserved
NO-GO entry, not a prompt to tune a strategy into approval.
