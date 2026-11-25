# TRILLZZ Autonomous Research System

This private repository is the shared memory and evidence trail for the TRILLZZ research machine. It replaces manual copying between ChatGPT, Claude Code, Codex, PowerShell, local project folders, and backtesting tools.

## Operating loop

1. A named project receives one bounded, evidence-producing task.
2. Its worker runs the appropriate mechanism: Claude/Codex for research or code; the Windows local worker for PowerShell, files, MT5, and local test execution.
3. Results, source revision, test output, data hashes, and ledgers are saved here.
4. The final reviewer decides: CONTINUE, INDEPENDENT_VALIDATE, REJECT, BLOCKED, or CANDIDATE.
5. The dispatcher creates and delivers the next exact task automatically.

## Safety

No broker access. No live trading. No funded-account purchases. No paid data without explicit approval. A positive result is never called a winner until independently reproduced with documented realistic costs and untouched validation.

## Initial project lanes

- Trading Audit Summary — final reviewer
- Project Status Audit — main backtest pipeline and Windows-local execution
- Trading Strategy Rejections — new mechanism research
- Backtest Results — independent profitability verification
- Build Funded Trading Robots — execution engineering only
- Trading Strategy Discovery — independent alpha research
- Convert Files For Arena — evidence integrity
- Independent Trading Bot Plan — separate quant lab

The next deployment step is to add the worker connections through encrypted GitHub repository secrets and approved runners.
