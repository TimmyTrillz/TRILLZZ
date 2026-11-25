# Windows Local Worker

Use this worker for tasks that genuinely require the local machine: PowerShell, existing project folders, downloaded data, MT5 Strategy Tester, or local backtest tooling.

It starts in dry-run mode. Every task must name its working directory, evidence destination, acceptance gates, and safe command. It will reject broker actions, spending, live trading, paths outside `config/allowed-roots.json`, and commands that are not explicitly approved.

The final live worker needs a GitHub-authenticated sync process plus an approved agent runner. It must report a heartbeat to the control board when the Windows machine is online; if the computer is off, cloud workers can continue but local tasks remain visibly queued.

## MT5 / MetaEditor gate

`mt5_gate.py` is the required gate before any EA compilation or Strategy Tester
automation. It currently inspects local MT5/MetaEditor availability only. It
will not compile, open Strategy Tester, save account credentials, send demo
orders, or run live trading until a candidate has an audited evidence package
and independent replay pass.
