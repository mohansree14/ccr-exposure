"""Time, peak memory and cProfile for the two valuation methods. Run: python benchmark.py"""
import cProfile
import pstats
import time
import tracemalloc

import numpy as np

from exposure import Market, Trade, simulate_spot, value_netted, value_per_trade

rng = np.random.default_rng(0)
mkt, times = Market(), np.linspace(0, 5, 61)
trades = [Trade(1e6, k, m, d) for k, m, d in
          zip(rng.uniform(1.1, 1.4, 200), rng.uniform(0.5, 5, 200), rng.choice([-1, 1], 200).tolist())]
spot = simulate_spot(mkt, times, 10_000)

for f in (value_per_trade, value_netted):
    runs = []
    for _ in range(5):
        t = time.perf_counter()
        f(trades, mkt, times, spot)
        runs.append(time.perf_counter() - t)
    tracemalloc.start()
    f(trades, mkt, times, spot)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    print(f"{f.__name__:16} median {sorted(runs)[2] * 1000:9.1f} ms   peak {peak / 1e6:8.1f} MB")

with cProfile.Profile() as p:
    value_per_trade(trades, mkt, times, spot)
pstats.Stats(p).sort_stats("tottime").print_stats(4)
