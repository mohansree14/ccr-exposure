# ccr-exposure

[![ci](https://github.com/mohansree14/ccr-exposure/actions/workflows/ci.yml/badge.svg)](https://github.com/mohansree14/ccr-exposure/actions/workflows/ci.yml)

If a trading counterparty defaults, how much could you lose? This project estimates that for a netted set of FX
forwards by Monte Carlo simulation, and explains why the answer changed from one day to the next.

It reports expected exposure (EE), 97.5% potential future exposure (PFE), expected positive exposure (EPE),
effective EPE (EEPE) and unilateral CVA.

## Quick start

```bash
pip install -r requirements.txt
python exposure.py portfolios/netted.csv                  # one portfolio
./run_batch.sh                                            # every portfolio in a folder
python explain.py days/2026-12-21 days/2026-12-22         # why did the numbers move?
```

## Explaining an overnight move

```
                                peak_pfe          eepe           cva
2026-12-21                       543,458        88,101         2,082
  time passing (1d)               -1,736            20            -3
  spot 1.25 -> 1.258              15,144         4,995           127
  vol 0.1 -> 0.104                21,083           264            34
  hazard 0.02 -> 0.021                 0             0           110
  trades (-0 +1)                  13,625        10,280           125
2026-12-22                       591,575       103,660         2,474
total move                        48,116        15,559           392
simulation noise (1 sd)              996           312             6
```

Inputs change one at a time and every step uses the same random numbers, so the steps add up to the total. The
split depends on the order of the steps. Code changes are not covered: rerun the old version to isolate those.

Totals differ slightly from `exposure.py`, which uses a weekly grid and 50,000 paths instead of daily and 10,000.

## Files

| File | Purpose |
|---|---|
| `exposure.py` | Simulation, valuation and risk measures |
| `explain.py` | Splits a move between two days into its causes |
| `run_batch.sh` | Runs a folder of portfolios: one retry, a log, non-zero exit on failure |
| `benchmark.py` | Time, memory and cProfile for the two valuation methods |

## Testing

```bash
pytest -q && bash test_batch.sh
```

- Simulated exposure of a single forward is within 4 standard errors of the Black-Scholes closed form.
- Offsetting trades net to zero, and netting never raises exposure.
- CVA matches a hand calculation on flat exposure.
- The fast valuation matches the trade-by-trade one.

## Performance

200 trades, 10,000 paths, 61 dates, on one laptop. Valuation only, not path simulation.

| Valuation | Median time | Peak memory |
|---|---|---|
| Trade by trade | 999 ms | 986 MB |
| Netted first | 4 ms | 10 MB |

A forward is linear in spot, so a netting set reduces to `a(t) * S(t) - b(t)`. Options would still need pricing
trade by trade.

## Limitations

A learning project with made-up portfolios and market data, not a production model. One currency pair; constant
volatility, rates and hazard rate; no collateral or wrong-way risk. EE is simulated under the risk-neutral measure.

Built with Claude Code.
