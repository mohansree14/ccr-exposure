# ccr-exposure

Monte Carlo counterparty credit exposure for a netted set of FX forwards: expected exposure (EE), potential
future exposure (PFE, 97.5%), expected positive exposure (EPE), effective EPE (EEPE) and unilateral CVA.

    pip install -r requirements.txt
    python exposure.py portfolios/netted.csv
    ./run_batch.sh            # every portfolio, one retry, logged, non-zero exit on failure
    pytest -q && bash test_batch.sh
    python benchmark.py
    python explain.py days/2026-12-21 days/2026-12-22

## Why did the number move?
`explain.py` compares two days and splits the move in PFE, EEPE and CVA into time passing, each market input and
trade changes. It changes one input at a time with the same random numbers, so the steps add up exactly to the
total. It also prints the simulation noise, to show whether a move is large enough to mean anything.

- The split depends on the order of the steps, because inputs interact.
- It covers trades and market data, not code changes. For those, rerun the old version on the new inputs.
- It uses a daily grid and 10,000 paths, so its totals differ slightly from `exposure.py` (weekly, 50,000).

## How it is checked
- One forward's expected exposure is a Black-Scholes call, so the simulation is tested against that closed form
  to within 4 standard errors.
- Offsetting trades net to zero; netting never raises exposure; CVA matches a hand calculation on flat exposure.
- The fast valuation is tested against the slow one.

## Performance
200 trades, 10,000 paths, 61 dates, on one laptop:

| Valuation | Median time | Peak memory |
|---|---|---|
| Baseline: every trade on every path | 999 ms | 986 MB |
| Netted coefficients | 4 ms | 10 MB |

cProfile put nearly all the time in per-trade revaluation. A forward is linear in spot, so the whole netting set
collapses to `a(t) * S(t) - b(t)`. This works only for linear products; options would still need per-trade pricing.

## Limits
A learning project, not a production model. Made-up portfolios and market data, one currency pair, constant
volatility, rates and hazard rate, no collateral, no wrong-way risk. EE is simulated under the risk-neutral measure.
Built with Claude Code.
