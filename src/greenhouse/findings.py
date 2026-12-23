"""The questions: what does repetition cost, how early can a campaign be judged, and does moving budget pay off later?"""

from math import ceil
from statistics import NormalDist

import duckdb
import numpy as np

RATES = """round(100.0 * sum(clicks) / sum(views), 2) as ctr, round(sum(cost) / nullif(sum(clicks), 0), 3) as cpc,
    round(sum(cost) / nullif(sum(orders), 0), 2) as cpa, round(100.0 * sum(orders) / nullif(sum(clicks), 0), 2) as click_to_order, round(sum(worth) / sum(cost), 3) as roas"""
SUMS = "sum(views)::bigint as views, sum(clicks)::bigint as clicks, sum(orders)::bigint as orders, round(sum(cost), 1) as cost, round(sum(worth), 1) as worth"


def rows(c: duckdb.DuckDBPyConnection, sql: str, params: list | None = None) -> list[dict]:
    r = c.execute(sql, params or [])
    names = [d[0] for d in r.description]
    return [dict(zip(names, x, strict=True)) for x in r.fetchall()]


def totals(c) -> dict:
    return rows(c, f"select count(distinct campaign) as campaigns, {SUMS}, {RATES} from daily")[0]


def by_day(c) -> list[dict]:
    return rows(c, f"select (day + 1)::int as day, {SUMS}, {RATES} from daily group by day order by day")


def by_week(c) -> list[dict]:
    return rows(c, f"select (day // 7 + 1)::int as week, count(distinct day)::int as days, {SUMS}, {RATES} from daily group by week order by week")


def repetition(c, top: int) -> list[dict]:
    """Results for the 1st, 2nd, 3rd... ad the same person saw. The last row holds everything from `top` on."""
    return rows(c, f"select least(nth, {int(top)})::int as nth, {SUMS}, {RATES} from repeats group by 1 order by 1")


def caps(c, top: int) -> list[dict]:
    """If nobody saw more than `cap` ads from one campaign: how much spend and how many orders sat beyond the cap?"""
    return rows(c, f"""with t as (select sum(cost) as cost, sum(orders) as orders, sum(worth) as worth from repeats)
        select cap::int as cap, round(100 * sum(r.cost) / any_value(t.cost), 1) as spend_share, round(100.0 * sum(r.orders) / any_value(t.orders), 1) as order_share,
        round(100 * sum(r.worth) / any_value(t.worth), 1) as worth_share, round(sum(r.worth) / sum(r.cost), 2) as roas_beyond
        from range(1, {int(top)} + 1) as g(cap), repeats r, t where r.nth > cap group by cap order by cap""")


def early(c, days: list[int], judge: int, weakest: float) -> list[dict]:
    """Rank campaigns on their first k days. How many of the 'weakest' are still in the lower half after the judging day?"""
    out = []
    for k in days:
        r = rows(c, """with a as (select campaign, sum(worth) / sum(cost) as r from daily where day < ? group by campaign),
            b as (select campaign, sum(worth) / sum(cost) as r from daily where day >= ? group by campaign),
            j as (select percent_rank() over (order by a.r) as was, percent_rank() over (order by b.r) as later from a join b using (campaign))
            select count(*) as campaigns, count(*) filter (was < ?) as flagged, round(100 * avg((later < 0.5)::int) filter (was < ?), 1) as right_share from j""",
                 [k, judge, weakest, weakest])[0]
        out.append({"days": k, **r})
    return out


def halves(c, judge: int) -> dict[str, np.ndarray]:
    """Cost, orders and worth per campaign, before and after the judging day. Biggest spender first."""
    r = c.execute("""select campaign, sum(cost) filter (day < $j) as c1, sum(worth) filter (day < $j) as w1, sum(orders) filter (day < $j) as o1,
        sum(cost) filter (day >= $j) as c2, sum(worth) filter (day >= $j) as w2, sum(orders) filter (day >= $j) as o2
        from daily group by campaign having c1 > 0 and c2 > 0 order by sum(cost) desc, campaign""", {"j": judge}).fetchnumpy()
    return {k: np.asarray(v, dtype=np.int64 if k == "campaign" else float) for k, v in r.items()}


def groups(h: dict[str, np.ndarray], parts: int = 5) -> list[dict]:
    """Five equal groups by return on days 1 to 15, and what each group did next."""
    order = np.argsort(h["w1"] / h["c1"], kind="stable")
    return [{"group": i + 1, "campaigns": len(g), "spend_share": round(100 * h["c1"][g].sum() / h["c1"].sum(), 1),
             "before": round(h["w1"][g].sum() / h["c1"][g].sum(), 2), "after": round(h["w2"][g].sum() / h["c2"][g].sum(), 2)} for i, g in enumerate(np.array_split(order, parts))]


def _move(h: dict[str, np.ndarray], weakest: float, strongest: float, cut: float) -> tuple[float, float, float, float]:
    n = len(h["c1"])
    order = np.argsort(h["w1"] / h["c1"], kind="stable")
    low, high = order[: round(n * weakest)], order[n - round(n * strongest):]
    moved = cut * h["c2"][low].sum()
    grow = moved / h["c2"][high].sum()

    def gain(worth: np.ndarray) -> float:
        return float((grow * worth[high].sum() - cut * worth[low].sum()) / h["w2"].sum() * 100)

    return gain(h["c2"] * h["w1"] / h["c1"]), gain(h["w2"]), float(100 * moved / h["c2"].sum()), float(100 * grow)


def move_budget(h: dict[str, np.ndarray], weakest: float, strongest: float, cut: float, seed: int, draws: int = 1000) -> dict:
    """Choose on days 1 to 15, then score on days 16 to 30. Assumes extra budget earns each campaign's own average return."""
    promised, delivered, moved, grow = _move(h, weakest, strongest, cut)
    r, n = np.random.default_rng(seed), len(h["c1"])
    spread = [_move({k: v[i] for k, v in h.items()}, weakest, strongest, cut)[1] for i in (r.integers(0, n, n) for _ in range(draws))]
    low, high = np.percentile(spread, [2.5, 97.5])
    return {"moved_share": round(moved, 1), "strong_grow": round(grow, 1), "promised": round(promised, 1), "delivered": round(delivered, 1),
            "low": round(float(low), 1), "high": round(float(high), 1)}


def day_grids(c, days: int) -> tuple[np.ndarray, np.ndarray]:
    """Spend and value for every campaign (row) and day (column). Biggest spender first."""
    order = [r[0] for r in c.execute("select campaign from daily group by campaign order by sum(cost) desc, campaign").fetchall()]
    place, cost, worth = {k: i for i, k in enumerate(order)}, np.zeros((len(order), days)), np.zeros((len(order), days))
    for camp, day, x, y in c.execute("select campaign, day::int, cost, worth from daily").fetchall():
        cost[place[camp], day], worth[place[camp], day] = x, y
    return cost, worth


def best_split(cost: list[float], rate: list[float], limit: float) -> list[float]:
    """Share the same total budget to earn the most, if no campaign may change by more than `limit`. Returns the change per campaign, such as -0.5 or 0.2."""
    change = [-limit if x > 0 else 0.0 for x in cost]
    spare = limit * sum(cost)
    for i in sorted(range(len(cost)), key=lambda i: (-rate[i], i)):
        if cost[i] > 0:
            give = min(spare, 2 * limit * cost[i])
            change[i] += give / cost[i]
            spare -= give
    return change


def split_gain(cost: np.ndarray, worth: np.ndarray, day: int, limit: float, hindsight: bool = False) -> float:
    """Move budget after `day` days, for the rest of the month. Returns the extra value as a percent of the whole month's value."""
    use = (cost[:, day:], worth[:, day:]) if hindsight else (cost[:, :day], worth[:, :day])
    spent, earned = use[0].sum(1), use[1].sum(1)
    usual = earned.sum() / spent.sum() if spent.sum() else 0.0
    rate = np.where(spent > 0, earned / np.where(spent > 0, spent, 1), usual)  # nothing spent yet: treat as average
    change = np.array(best_split(cost[:, day:].sum(1).tolist(), rate.tolist(), limit))
    return float(100 * (change * worth[:, day:].sum(1)).sum() / worth.sum())


def timing(cost: np.ndarray, worth: np.ndarray, days: list[int], bands: dict, limit: float) -> list[dict]:
    """When is the best day to move budget? Averages over groups of ten campaigns of similar size, with a 95% margin for the average."""
    out = []
    for name, (lo, hi) in bands.items():
        groups = [slice(a, min(a + 10, hi, len(cost))) for a in range(lo, min(hi, len(cost)), 10)]
        got = np.array([[split_gain(cost[g], worth[g], d, limit) for d in days] for g in groups])
        best = np.array([[split_gain(cost[g], worth[g], d, limit, hindsight=True) for d in days] for g in groups])
        for i, d in enumerate(days):
            out.append({"size": name, "day": d, "groups": len(groups), "gain": round(float(got[:, i].mean()), 1), "possible": round(float(best[:, i].mean()), 1),
                        "margin": round(float(1.96 * got[:, i].std(ddof=1) / len(groups) ** 0.5), 1) if len(groups) > 1 else 0.0,
                        "over_day_1": round(float((got[:, i] - got[:, 0]).mean()), 1),
                        "over_day_1_margin": round(float(1.96 * (got[:, i] - got[:, 0]).std(ddof=1) / len(groups) ** 0.5), 1) if len(groups) > 1 else 0.0})
    return out


def advice(h: dict[str, np.ndarray], weakest: float, strongest: float, enough: int) -> list[str]:
    n = len(h["c1"])
    place = np.argsort(np.argsort(h["w1"] / h["c1"], kind="stable"), kind="stable")
    return ["wait" if h["o1"][i] < enough else "cut" if place[i] < round(n * weakest) else "grow" if place[i] >= n - round(n * strongest) else "hold" for i in range(n)]


def test_size(share: float, drop: float, power: float = 0.8, alpha: float = 0.05) -> int:
    """People needed in each arm to notice a relative drop in the share who buy."""
    if not 0 < share < 1 or not 0 < drop < 1:
        raise ValueError("share and drop must be between 0 and 1")
    other = share * (1 - drop)
    z = NormalDist().inv_cdf(1 - alpha / 2) + NormalDist().inv_cdf(power)
    return ceil(z**2 * (share * (1 - share) + other * (1 - other)) / (share - other) ** 2)


def cap_test(c, cap: int, drop: float) -> dict:
    """Only people who would have seen more than `cap` ads can be affected, so only they enter the test."""
    r = rows(c, """with p as (select uid, campaign, count(*) as seen from ads group by all), o as (select distinct uid, campaign from orders)
        select count(*) as people, count(o.uid) as buyers from p left join o using (uid, campaign) where seen > ?""", [cap])[0]
    share = round(r["buyers"] / r["people"], 4)
    return {"cap": cap, **r, "buy_share": round(100 * share, 2), "drop": drop, "per_arm": test_size(share, drop)}
