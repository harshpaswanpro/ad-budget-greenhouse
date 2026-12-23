import numpy as np
import pytest

from greenhouse import findings as f


def test_rates_match_their_definitions(db):
    t = f.totals(db)
    assert t["views"] == 6 * 60 * 6 and t["campaigns"] == 6
    assert t["ctr"] == pytest.approx(100 * t["clicks"] / t["views"], abs=0.01)
    assert t["cpc"] == pytest.approx(t["cost"] / t["clicks"], abs=0.001)
    assert t["cpa"] == pytest.approx(t["cost"] / t["orders"], abs=0.01)
    assert t["roas"] == pytest.approx(t["worth"] / t["cost"], abs=0.001)


def test_days_weeks_and_repeats_add_up(db):
    t = f.totals(db)
    for part in (f.by_day(db), f.by_week(db), f.repetition(db, 4)):
        for k in ("views", "clicks", "orders"):
            assert sum(r[k] for r in part) == t[k]


def test_last_repeat_row_holds_the_rest(db):
    assert [r["nth"] for r in f.repetition(db, 4)] == [1, 2, 3, 4]
    assert f.repetition(db, 4)[-1]["views"] == 6 * 60 * 3


def test_a_higher_cap_always_leaves_less_beyond_it(db):
    caps = f.caps(db, 5)
    assert [c["cap"] for c in caps] == [1, 2, 3, 4, 5]
    assert all(a["spend_share"] > b["spend_share"] for a, b in zip(caps, caps[1:], strict=False))


def test_early_judgement_uses_only_later_days_as_truth(db):
    e = f.early(db, [1, 3], 3, 0.2)
    assert [x["days"] for x in e] == [1, 3] and all(0 <= x["right_share"] <= 100 for x in e)


def test_the_biggest_spender_comes_first(db):
    h = f.halves(db, 3)
    total = h["c1"] + h["c2"]
    assert (np.diff(total) <= 1e-9).all()


def made(w1, w2, cost=100.0):
    n = len(w1)
    return {"c1": np.full(n, cost), "c2": np.full(n, cost), "w1": np.array(w1, float), "w2": np.array(w2, float), "o1": np.full(n, 50.0), "o2": np.full(n, 50.0)}


def test_moving_budget_by_hand():
    # 30 of 100 leaves campaign 1 (returns 1) and goes to campaigns 4 and 5 (returns 4 and 5): +135 - 30 on 1500
    m = f.move_budget(made([100, 200, 300, 400, 500], [100, 200, 300, 400, 500]), 0.2, 0.4, 0.3, seed=1, draws=50)
    assert m["promised"] == m["delivered"] == 7.0
    assert m["moved_share"] == 6.0 and m["strong_grow"] == 15.0


def test_the_choice_never_sees_later_days():
    swapped = f.move_budget(made([100, 200, 300, 400, 500], [500, 400, 300, 200, 100]), 0.2, 0.4, 0.3, seed=1, draws=50)
    assert swapped["promised"] > 0 > swapped["delivered"]


def test_move_is_repeatable():
    h = made([100, 200, 300, 400, 500], [150, 200, 250, 400, 450])
    assert f.move_budget(h, 0.2, 0.4, 0.3, 5, 40) == f.move_budget(h, 0.2, 0.4, 0.3, 5, 40)


def test_groups_cover_every_campaign():
    g = f.groups(made([5, 3, 1, 4, 2], [1, 1, 1, 1, 1]))
    assert sum(x["campaigns"] for x in g) == 5 and [x["before"] for x in g] == [0.01, 0.02, 0.03, 0.04, 0.05]


def test_advice_waits_for_enough_orders():
    h = made([100, 200, 300, 400, 500], [1, 1, 1, 1, 1])
    h["o1"][4] = 3
    assert f.advice(h, 0.2, 0.4, 30) == ["cut", "hold", "hold", "grow", "wait"]


def test_sample_size():
    # A textbook case: 10% against 9% needs about 13,500 people a group
    assert f.test_size(0.10, 0.10) == pytest.approx(13500, rel=0.01)
    assert f.test_size(0.10, 0.05) > 3.8 * f.test_size(0.10, 0.10)
    with pytest.raises(ValueError):
        f.test_size(0, 0.1)


def test_only_people_past_the_cap_enter_the_test(db):
    assert f.cap_test(db, 5, 0.1)["people"] == 360
    assert f.cap_test(db, 4, 0.1)["cap"] == 4


def test_best_split_keeps_the_total_and_the_limits():
    cost, rate = [100, 50, 200, 80, 0], [1.0, 4.0, 2.0, 3.0, 9.0]
    d = f.best_split(cost, rate, 0.5)
    assert sum(c * x for c, x in zip(cost, d, strict=True)) == pytest.approx(0)
    assert all(-0.5 - 1e-9 <= x <= 0.5 + 1e-9 for x in d)
    assert d[0] == -0.5 and d[1] == 0.5 and d[4] == 0


def test_split_gain_by_hand():
    # Day 1 says B is better, and it stays better. Half of A's 10 a day moves to B for the last two days: +5*(3-1)*2 on 120
    cost, worth = np.full((2, 3), 10.0), np.array([[10.0] * 3, [30.0] * 3])
    assert f.split_gain(cost, worth, 1, 0.5) == pytest.approx(100 * 20 / 120)
    assert f.split_gain(cost, worth[:, ::-1], 1, 0.5) == pytest.approx(100 * 20 / 120)


def test_hindsight_is_never_beaten_and_first_days_can_mislead():
    cost, worth = np.full((2, 3), 10.0), np.array([[40.0, 10, 10], [5.0, 30, 30]])
    assert f.split_gain(cost, worth, 1, 0.5) < 0 < f.split_gain(cost, worth, 1, 0.5, hindsight=True)


def test_day_grids_match_the_totals(db):
    cost, worth = f.day_grids(db, 6)
    t = f.totals(db)
    assert cost.sum() == pytest.approx(t["cost"], abs=0.1) and worth.sum() == pytest.approx(t["worth"], abs=0.1)
    assert (np.diff(cost.sum(1)) <= 1e-9).all()


def test_timing_covers_every_group(db):
    t = f.timing(*f.day_grids(db, 6), [1, 3], {"big": [0, 3], "small": [3, 6]}, 0.5)
    assert [(x["size"], x["day"], x["groups"]) for x in t] == [("big", 1, 1), ("big", 3, 1), ("small", 1, 1), ("small", 3, 1)]
    assert all(x["gain"] <= x["possible"] + 1e-9 for x in t)
