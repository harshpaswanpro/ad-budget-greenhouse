"""Write docs/index.html: one self-contained page, a 3D greenhouse where every plant is a real campaign."""

import json
from pathlib import Path

import numpy as np

from .findings import by_day, rows


def game(cost: np.ndarray, worth: np.ndarray, bands: dict, limit: float) -> dict:
    """The first ten campaigns of each size band, day by day. They are the first ten, not a chosen ten."""
    return {"limit": limit, "sets": {name: {"first": lo + 1, "c": cost[lo:lo + 10].round(1).tolist(), "w": worth[lo:lo + 10].round(1).tolist()} for name, (lo, _) in bands.items()}}


def page_data(c, cfg: dict, found: dict, h: dict[str, np.ndarray], actions: list[str], grids: tuple) -> dict:
    days, plants = cfg["days"], []
    for i, camp in enumerate(h["campaign"][: cfg["plants"]]):
        p = {k: [0] * days for k in ("c", "w", "o")}
        for r in rows(c, "select day::int as day, cost, worth, orders from daily where campaign = ?", [int(camp)]):
            p["c"][r["day"]], p["w"][r["day"]], p["o"][r["day"]] = round(r["cost"]), round(r["worth"]), r["orders"]
        plants.append({"n": i + 1, "a": actions[i], **p})
    return {**found, "daily": by_day(c), "plants": plants, "judge": cfg["judge_day"], "game": game(*grids, cfg["bands"], cfg["tap_limit"]),
            "rule": {k: cfg[k] for k in ("weakest", "strongest", "cut", "enough_orders")}, "counts": {a: actions.count(a) for a in ("cut", "hold", "grow", "wait")}}


def write_page(out: Path, data: dict) -> None:
    template = Path(__file__).with_name("site.html").read_text(encoding="utf-8")
    if template.count("/*DATA*/null") != 1:
        raise ValueError("the page template has no single data slot")
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(template.replace("/*DATA*/null", text), encoding="utf-8", newline="\n")
