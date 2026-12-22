"""Monte Carlo counterparty credit exposure for a netted set of FX forwards.

One currency pair, risk-neutral geometric Brownian motion, flat rates and hazard rate.
Run: python exposure.py portfolios/netted.csv
"""
import argparse
import csv
import json
import math
import sys
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Trade:
    notional: float  # foreign currency
    strike: float
    maturity: float  # years
    direction: int  # +1 buys foreign currency, -1 sells it


@dataclass(frozen=True)
class Market:
    spot: float = 1.25
    r_dom: float = 0.04
    r_for: float = 0.03
    vol: float = 0.10


def load_trades(path):
    trades = []
    with open(path, newline="") as f:
        for n, row in enumerate(csv.DictReader(f), start=2):
            try:
                t = Trade(float(row["notional"]), float(row["strike"]), float(row["maturity"]), int(row["direction"]))
            except (KeyError, TypeError, ValueError) as e:
                raise ValueError(f"{path} line {n}: {e!r}") from e
            numbers = (t.notional, t.strike, t.maturity)
            if not all(math.isfinite(x) and x > 0 for x in numbers) or t.direction not in (1, -1):
                raise ValueError(f"{path} line {n}: notional, strike, maturity must be positive; direction 1 or -1")
            trades.append(t)
    if not trades:
        raise ValueError(f"{path}: no trades")
    return trades


def simulate_spot(mkt, times, n_paths, seed=0):
    """Exact lognormal steps, shape (n_paths, n_times). times must start at 0."""
    dt = np.diff(times)
    z = np.random.default_rng(seed).standard_normal((n_paths, len(dt)))
    steps = (mkt.r_dom - mkt.r_for - 0.5 * mkt.vol**2) * dt + mkt.vol * np.sqrt(dt) * z
    return mkt.spot * np.exp(np.hstack([np.zeros((n_paths, 1)), np.cumsum(steps, axis=1)]))


def value_per_trade(trades, mkt, times, spot):
    """Baseline: revalue every trade on every path, then net."""
    values = np.zeros((len(trades), *spot.shape))
    for i, t in enumerate(trades):
        tau = t.maturity - times
        live = tau >= 0
        values[i][:, live] = t.direction * t.notional * (
            spot[:, live] * np.exp(-mkt.r_for * tau[live]) - t.strike * np.exp(-mkt.r_dom * tau[live])
        )
    return values.sum(axis=0)


def value_netted(trades, mkt, times, spot):
    """A forward is linear in spot, so a netting set is a(t) * S(t) - b(t).

    Summing the coefficients first makes the path work independent of the number of trades.
    """
    a, b = np.zeros(len(times)), np.zeros(len(times))
    for t in trades:
        tau = t.maturity - times
        live = tau >= 0
        a[live] += t.direction * t.notional * np.exp(-mkt.r_for * tau[live])
        b[live] += t.direction * t.notional * t.strike * np.exp(-mkt.r_dom * tau[live])
    return a * spot - b


def metrics(values, times, mkt, quantile=0.975, hazard=0.02, recovery=0.4):
    """Exposure profile and summary numbers. EEPE is over the first year, as in Basel."""
    exposure = np.maximum(values, 0.0)
    ee = exposure.mean(axis=0)
    dt = np.diff(times)
    year = times[1:] <= 1.0 + 1e-12
    effective_ee = np.maximum.accumulate(ee)
    survival = np.exp(-hazard * times)
    discounted = np.exp(-mkt.r_dom * times) * ee
    return {
        "ee": ee,
        "pfe": np.quantile(exposure, quantile, axis=0),
        "epe": float(np.sum(ee[1:] * dt) / times[-1]),
        "eepe": float(np.sum(effective_ee[1:][year] * dt[year]) / dt[year].sum()),
        "cva": float((1 - recovery) * np.sum(0.5 * (discounted[1:] + discounted[:-1]) * -np.diff(survival))),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("portfolio")
    p.add_argument("--paths", type=int, default=50_000)
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args()
    try:
        trades = load_trades(a.portfolio)
    except (OSError, ValueError) as e:
        sys.exit(f"error: {e}")
    mkt = Market()
    horizon = max(t.maturity for t in trades)
    times = np.linspace(0.0, horizon, max(2, round(horizon * 52) + 1))
    m = metrics(value_netted(trades, mkt, times, simulate_spot(mkt, times, a.paths, a.seed)), times, mkt)
    print(json.dumps({"portfolio": a.portfolio, "trades": len(trades), "peak_pfe": round(float(m["pfe"].max()), 2),
                      **{k: round(m[k], 2) for k in ("epe", "eepe", "cva")}}))


if __name__ == "__main__":
    main()
