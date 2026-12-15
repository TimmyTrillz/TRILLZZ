# Offline development replay

From the autonomy kit, run `python -B workers/offline_research.py`. This checks
the local research queue and shared rejection registry, runs the frozen jobs in
`config/offline-research.json` in order, and saves a summary, job receipts and
trade ledgers under `evidence/offline-research/`. There are no model calls.
The initial job list is empty because this session authorized only the USD/CHF
tick backtest, whose result is recorded in reviewed history.

## Freeze a job

Add an object to the plan's `jobs` list. Use a shared mechanism ID when one
exists and a stable local ID for a genuinely new mechanism. Use a fresh
candidate ID with reviewed rules. This runner uses the kit's M15 bar replay,
its existing adapters, and its hash-verified 2015–2020 development data.
Each job needs two or more approved years, a per-year sample minimum, a
bar-open drawdown cap, and a positive extra slippage amount for stress.

```json
{
  "mechanism_id": "REPLACE-WITH-REGISTERED-MECHANISM",
  "rationale": "Record the decision-time evidence and why the move should cover costs.",
  "development_years": [2015, 2016],
  "min_trades_per_year": 20,
  "max_drawdown_pips": 100,
  "stress_extra_slippage_each_fill": 0.5,
  "spec": {
    "candidate_id": "REPLACE-WITH-NEW-ID",
    "adapter": "one_bar_direction_v1",
    "pair": "EURUSD",
    "direction": "continuation",
    "entry_hour_utc": 8,
    "pip_size": 0.0001,
    "commission_pips_round_trip": 1.2,
    "slippage_pips_each_fill": 0.8
  }
}
```

These example thresholds illustrate the plan format. Derive the actual
thresholds from the experiment before running it. The chronological ledger
uses executable bar-open quote sides. Drawdown between bar opens and actual
broker fees need separate verification.

## Use a result

- **Data coverage.** Keep the job frozen. The runner retries it when a price
  file or provenance hash changes and caches unchanged failures.
- **Weak sample or losses after spread.** Retire the tested rule. Verify
  opportunity count and a different economic mechanism before queuing another.
- **Cost sensitivity or drawdown.** One reviewed correction is eligible.
  Set `correction.parent_receipt` to the failed receipt ID, set
  `correction.failure` to `COST_SENSITIVITY` or `DRAWDOWN`, and explain the
  basis in `correction.evidence`. Cost sensitivity can test a longer fixed
  holding window. Drawdown can test a shorter window or tighter stop.
  The same years, sample floor and drawdown limit apply, with equal or stricter
  cost assumptions.
- **Development pass.** The receipt remains research only. Independently
  reproduce promising results and use separate data before evaluating promotion.

For a custom tick strategy such as M01, keep its frozen Python replay and
record the verified verdict in the plan's `reviewed_history`. The offline
summary checks each referenced artifact against its recorded SHA-256.
