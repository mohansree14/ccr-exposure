import json
from datetime import date

import numpy as np
import pytest

from explain import age, explain, load_day, trade_changes
from exposure import Trade

D0, D1 = date(2026, 12, 21), date(2026, 12, 22)
MARKET = {"spot": 1.25, "vol": 0.10, "r_dom": 0.04, "r_for": 0.03, "hazard": 0.02}
BOOK = [Trade(1e6, 1.25, 1.0, 1), Trade(8e5, 1.30, 0.5, -1)]


def run(day0, day1):
    return explain(day0, day1, n_paths=2000)


def test_nothing_changed_means_no_move():
    old, steps, new, noise = run((D0, BOOK, MARKET), (D0, BOOK, MARKET))
    assert (old == new).all() and (noise == 0).all()
    assert all((change == 0).all() for _, change in steps)


def test_steps_add_up_to_the_total_move():
    new_market = {"spot": 1.27, "vol": 0.12, "r_dom": 0.041, "r_for": 0.029, "hazard": 0.03}
    old, steps, new, _ = run((D0, BOOK, MARKET), (D1, age(BOOK, 1) + [Trade(5e5, 1.2, 0.8, 1)], new_market))
    assert len(steps) == 7
    np.testing.assert_allclose(sum(c for _, c in steps), new - old, rtol=1e-9)


def test_hazard_moves_cva_only():
    _, steps, _, _ = run((D0, BOOK, MARKET), (D0, BOOK, MARKET | {"hazard": 0.04}))
    pfe, eepe, cva = next(c for n, c in steps if n.startswith("hazard"))
    assert pfe == 0 and eepe == 0 and cva > 0


def test_ageing_is_not_reported_as_a_trade_change():
    new = [Trade(t.notional, t.strike, round(t.maturity, 4), t.direction) for t in age(BOOK, 1)]
    assert trade_changes(age(BOOK, 1), new) == (0, 0)
    assert trade_changes(BOOK, BOOK[:1] + [Trade(1.0, 1.0, 1.0, 1)] * 2) == (1, 2)


def test_days_in_the_wrong_order_are_rejected():
    with pytest.raises(ValueError, match="first day"):
        run((D1, BOOK, MARKET), (D0, BOOK, MARKET))


@pytest.mark.parametrize("bad", [{"spot": -1}, {"vol": float("nan")}, {"hazard": "x"}, {"extra": 1}])
def test_bad_market_is_rejected(tmp_path, bad):
    folder = tmp_path / "2026-12-21"
    folder.mkdir()
    (folder / "market.json").write_text(json.dumps(MARKET | bad))
    with pytest.raises(ValueError, match="market.json"):
        load_day(folder)
