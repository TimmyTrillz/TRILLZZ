# TRILLZZ Build Map

## 1. Control plane — partly built

- [x] Private GitHub evidence store and versioned registers.
- [x] Task queue, rejection register, frozen-strategy register and evidence records.
- [x] Safe local autopilot with Startup persistence, heartbeat and daily API-call circuit breaker.
- [x] No broker, demo-order, live-trading, paid-data or funded-account capability.
- [ ] State-machine orchestration: task -> artifact -> audit -> exact next task without manual hand-off.
- [ ] Budget/usage ledger and spend circuit breaker based on actual provider usage.

## 2. Research workers — partly built

- [x] Claude API research worker and contract validation.
- [x] Local Windows workspace registration for QS10.
- [ ] Codex CLI coding-worker adapter with bounded repo/workspace permissions.
- [ ] Local data-inventory worker and reproducible source receipt capture.
- [ ] Independent-review adapter (temporary Claude separation now; restore cross-provider review when OpenAI API billing is available).

## 3. Evidence and research engine — next

- [x] QS09/QS10 baseline audit captured; QS09 remains frozen and NO-GO.
- [ ] Data provenance gate: source hashes, timestamp coverage, bid/ask integrity, news source and broker-cost receipts.
- [ ] Candidate-spec gate: frozen rules, execution semantics and preregistered IS/OOS dates.
- [ ] Backtest runner: deterministic ledger, realistic spreads/commission/slippage/swaps, drawdown and opportunity metrics.
- [ ] Independent replay and anti-overfitting checks.
- [ ] New-strategy discovery portfolio: independent FX mechanisms, not edits to rejected/frozen routes.

## 4. Strategy promotion — intentionally not built yet

- [ ] Candidate board showing evidence quality, sample size, after-cost expectancy, drawdown and decision.
- [ ] Demo-forward-test adapter for the $5k MT5 account, gated behind completed research evidence.
- [ ] MT5 EA build/test adapter with no account credential stored in repo.
- [ ] FundedNext rule profile only after the exact account/rules are supplied.

## 5. Safety and operations — ongoing

- [x] Startup persistence, heartbeat and local process verification.
- [x] API call daily cap; background logs excluded from Git.
- [ ] Automatic restart/health recovery after crash.
- [ ] Notifications only for a material decision, failure, budget limit or required approval.
- [ ] Dashboard wired to live evidence/register files.

## Promotion path

`new hypothesis -> frozen candidate specification -> source/data gate -> after-cost backtest -> independent replay -> demo forward test -> human approval for any funded/live step`

No stage may skip the prior one.
