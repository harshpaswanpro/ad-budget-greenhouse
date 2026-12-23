"""Write what a campaign team uses: daily and weekly reports, a campaign tracker and an A/B test plan."""

import csv
from pathlib import Path


def table(path: Path, data: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(data[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(data)


def tracker(h: dict, actions: list[str]) -> list[dict]:
    """One line per campaign, biggest spender first. The public log hides names, so campaigns are numbered."""
    return [{"campaign": i + 1, "spend_days_1_15": round(h["c1"][i], 1), "orders_days_1_15": int(h["o1"][i]), "roas_days_1_15": round(h["w1"][i] / h["c1"][i], 2), "action": a,
             "spend_days_16_30": round(h["c2"][i], 1), "orders_days_16_30": int(h["o2"][i]), "roas_days_16_30": round(h["w2"][i] / h["c2"][i], 2)} for i, a in enumerate(actions)]


def test_plan(t: dict, beyond: dict) -> str:
    cap = t["cap"]
    return f"""# A/B test plan: stop after {cap} ads per person

**Why.** Ads beyond the {cap}th to the same person took {beyond['spend_share']}% of spend and returned {beyond['roas_beyond']} per unit, but they also carried {beyond['order_share']}% of orders.
The log cannot say how many of those people would have bought anyway. Only a test can.

| | |
|---|---|
| **Who enters** | A person at the moment they are about to see ad number {cap + 1} from one campaign |
| **Group A** | Keeps seeing ads as today |
| **Group B** | Sees no more ads from that campaign for the rest of the test |
| **Main measure** | Share of people who buy, from any source |
| **Also watch** | Spend per person, ROAS, CPA |
| **Not a goal** | Click rate. It rises with repetition while returns fall |
| **People needed** | {t['per_arm']:,} in each group, to notice a {100 * t['drop']:.0f}% drop in buyers (80% power, 5% significance) |
| **Today's level** | {t['buy_share']}% of these people bought through an ad |
| **Length** | Until both groups are full, and at least two whole weeks. No stopping early because it looks good |

## Decide before starting

| Result | Action |
|---|---|
| Buyers fall by clearly less than the spend saved | Keep the cap and move the savings to campaigns marked "grow" |
| Buyers fall about as much as spend | Drop the cap |
| The range covers both | Say so, and run longer or test a higher cap |

## Test log

| Date | What we expected | What happened | Still unclear | Next step |
|---|---|---|---|---|
| | | | | |
"""
