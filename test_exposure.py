import math
from statistics import NormalDist

import numpy as np
import pytest

from exposure import Market, Trade, load_trades, metrics, simulate_spot, value_netted, value_per_trade

MKT = Market()
TIMES = np.linspace(0.0, 2.0, 105)
BOOK = [Trade(1e6, 1.25, 2.0, 1), Trade(8e5, 1.30, 1.0, -1), Trade(5e5, 1.20, 1.5, 1)]


def closed_form_ee(t, time):
    """Expected exposure of one bought forward is a Black-Scholes call on spot at `time`."""
    tau, n = t.maturity - time, NormalDist().cdf
    k = t.strike * math.exp(-(MKT.r_dom - MKT.r_for) * tau)
    fwd, sd = MKT.spot * math.exp((MKT.r_dom - MKT.r_for) * time), MKT.vol * math.sqrt(time)
    d1 = math.log(fwd / k) / sd + sd / 2
    return t.notional * math.exp(-MKT.r_for * tau) * (fwd * n(d1) - k * n(d1 - sd))


def test_expected_exposure_matches_closed_form():
    trade = Trade(1e6, 1.25, 2.0, 1)
    v = value_netted([trade], MKT, TIMES, simulate_spot(MKT, TIMES, 200_000, seed=1))
    exposure = np.maximum(v, 0)
    for i in (26, 52, 104):
        se = exposure[:, i].std() / math.sqrt(len(exposure))
        assert abs(exposure[:, i].mean() - closed_form_ee(trade, TIMES[i])) < 4 * se


def test_fast_valuation_equals_baseline():
    s = simulate_spot(MKT, TIMES, 500)
    np.testing.assert_allclose(value_netted(BOOK, MKT, TIMES, s), value_per_trade(BOOK, MKT, TIMES, s), atol=1e-6)


def test_offsetting_trades_net_to_zero():
    s = simulate_spot(MKT, TIMES, 500)
    pair = [Trade(1e6, 1.25, 2.0, 1), Trade(1e6, 1.25, 2.0, -1)]
    assert metrics(value_netted(pair, MKT, TIMES, s), TIMES, MKT)["cva"] == pytest.approx(0, abs=1e-6)


def test_netting_never_increases_exposure():
    s = simulate_spot(MKT, TIMES, 5000)
    net = metrics(value_netted(BOOK, MKT, TIMES, s), TIMES, MKT)["ee"]
    gross = sum(metrics(value_netted([t], MKT, TIMES, s), TIMES, MKT)["ee"] for t in BOOK)
    assert (net <= gross + 1e-6).all()


def test_metrics_on_constant_exposure():
    m = metrics(np.full((10, len(TIMES)), 100.0), TIMES, Market(r_dom=0.0), hazard=0.02, recovery=0.4)
    assert m["epe"] == pytest.approx(100) and m["eepe"] == pytest.approx(100)
    assert m["cva"] == pytest.approx(0.6 * 100 * (1 - math.exp(-0.04)))


@pytest.mark.parametrize("row", ["-1,1.25,1,1", "1e6,abc,1,1", "1e6,1.25,1,2", "nan,1.25,1,1", "1e6,1.25"])
def test_bad_rows_are_rejected(tmp_path, row):
    f = tmp_path / "bad.csv"
    f.write_text("notional,strike,maturity,direction\n" + row + "\n")
    with pytest.raises(ValueError, match="line 2"):
        load_trades(f)
