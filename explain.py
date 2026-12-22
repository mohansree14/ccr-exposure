"""Explain why a risk number moved between two days: change one input at a time and record each effect.

Run: python explain.py days/2026-12-21 days/2026-12-22
"""
import argparse
import json
import math
import sys
from collections import Counter
from dataclasses import replace
from datetime import date
from pathlib import Path

import numpy as np

from exposure import Market, load_trades, metrics, simulate_spot, value_netted

INPUTS = ("spot", "vol", "r_dom", "r_for", "hazard")
MEASURES = ("peak_pfe", "eepe", "cva")


def load_day(folder):
    """A day is a folder named YYYY-MM-DD holding trades.csv and market.json."""
    folder = Path(folder)
    day = date.fromisoformat(folder.name)
    path = folder / "market.json"
    market = json.loads(path.read_text())
    if not isinstance(market, dict) or set(market) != set(INPUTS):
        raise ValueError(f"{path}: need exactly {', '.join(INPUTS)}")
    if not all(type(v) in (int, float) and math.isfinite(v) for v in market.values()):
        raise ValueError(f"{path}: every input must be a finite number")
    if market["spot"] <= 0 or market["vol"] <= 0 or market["hazard"] < 0:
        raise ValueError(f"{path}: spot and vol must be positive, hazard not negative")
    return day, load_trades(folder / "trades.csv"), market


def risk(trades, market, times, n_paths, seed):
    mkt = Market(**{k: v for k, v in market.items() if k != "hazard"})
    values = value_netted(trades, mkt, times, simulate_spot(mkt, times, n_paths, seed))
    m = metrics(values, times, mkt, hazard=market["hazard"])
    return np.array([m["pfe"].max(), m["eepe"], m["cva"]])


def age(trades, days):
    """The same trades, `days` closer to maturity. Trades past maturity drop out."""
    aged = [replace(t, maturity=t.maturity - days / 365) for t in trades]
    return [t for t in aged if t.maturity > 1e-4]


def trade_changes(old, new):
    """Trades removed and added. Maturities are matched to 3 decimals, under half a day."""
    def count(trades):
        return Counter(replace(t, maturity=round(t.maturity, 3)) for t in trades)
    a, b = count(old), count(new)
    return sum((a - b).values()), sum((b - a).values())


def explain(old_day, new_day, n_paths=10_000, seed=0):
    """Return (old, steps, new, noise). The steps add up exactly to new - old.

    Every step reuses the same random numbers and time grid, so a step shows its input's effect, not noise.
    noise is the standard deviation of the total move over five other seeds.
    """
    (d0, trades0, market0), (d1, trades1, market1) = old_day, new_day
    days = (d1 - d0).days
    if days < 0:
        raise ValueError("the first day must not be after the second")
    # Daily grid: on a weekly one, a trade ageing by a day can lose a whole week of exposure.
    horizon = max(t.maturity for t in trades0 + trades1)
    times = np.arange(math.ceil(horizon * 365) + 1) / 365

    old = previous = risk(trades0, market0, times, n_paths, seed)
    steps = []

    def step(name, trades, market):
        nonlocal previous
        current = risk(trades, market, times, n_paths, seed)
        steps.append((name, current - previous))
        previous = current

    aged = age(trades0, days)
    step(f"time passing ({days}d)", aged, market0)
    market = dict(market0)
    for k in INPUTS:
        if market0[k] != market1[k]:
            market[k] = market1[k]
            step(f"{k} {market0[k]:g} -> {market1[k]:g}", aged, market)
    removed, added = trade_changes(aged, trades1)
    step(f"trades (-{removed} +{added})", trades1, market)

    moves = [risk(trades1, market1, times, n_paths, s) - risk(trades0, market0, times, n_paths, s)
             for s in range(seed + 1, seed + 6)]
    return old, steps, previous, np.std(moves, axis=0, ddof=1)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("old")
    p.add_argument("new")
    p.add_argument("--paths", type=int, default=10_000)
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args()
    try:
        old, steps, new, noise = explain(load_day(a.old), load_day(a.new), a.paths, a.seed)
    except (OSError, ValueError) as e:
        sys.exit(f"error: {e}")

    def line(name, row):
        print(f"{name:26}" + "".join(f"{x:>14,.0f}" for x in row))

    print(f"{'':26}" + "".join(f"{m:>14}" for m in MEASURES))
    line(Path(a.old).name, old)
    for name, change in steps:
        line("  " + name, change)
    line(Path(a.new).name, new)
    line("total move", new - old)
    line("simulation noise (1 sd)", noise)
    for i, m in enumerate(MEASURES):
        name, change = max(steps, key=lambda s: abs(s[1][i]))
        if change[i]:
            print(f"{m}: biggest driver is {name} ({change[i]:+,.0f})")


if __name__ == "__main__":
    main()
