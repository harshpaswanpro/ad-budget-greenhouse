"""greenhouse fetch: download the public ad log. greenhouse run: analyse it, then write the reports, charts and page."""

import argparse
import json
import logging
import sys
from pathlib import Path

import yaml

from . import charts, findings, reports, site, source

log = logging.getLogger("greenhouse")


def settings(root: Path) -> dict:
    cfg = yaml.safe_load((root / "config.yml").read_text(encoding="utf-8"))
    if not 0 < cfg["judge_day"] < cfg["days"] or cfg["weakest"] + cfg["strongest"] > 1 or not 0 < cfg["cut"] < 1 or not 0 < cfg["cap"] < cfg["max_repeat"]:
        raise ValueError("config.yml: check judge_day, weakest, strongest, cut and cap")
    return cfg


def study(c, cfg: dict) -> tuple[dict, dict, tuple]:
    h, grids = findings.halves(c, cfg["judge_day"]), findings.day_grids(c, cfg["days"])
    return {
        "totals": findings.totals(c), "weeks": findings.by_week(c), "repetition": findings.repetition(c, cfg["max_repeat"]), "caps": findings.caps(c, cfg["max_repeat"]),
        "early": findings.early(c, cfg["early_days"], cfg["judge_day"], cfg["weakest"]), "groups": findings.groups(h),
        "move": findings.move_budget(h, cfg["weakest"], cfg["strongest"], cfg["cut"], cfg["seed"]), "cap_test": findings.cap_test(c, cfg["cap"], cfg["smallest_drop"]),
        "timing": findings.timing(*grids, cfg["move_days"], cfg["bands"], cfg["tap_limit"]),
    }, h, grids


def run(root: Path) -> dict:
    cfg = settings(root)
    raw, small = root / cfg["log"]["file"], root / cfg["log"]["table"]
    c = source.connect(cfg["log"]["memory"])
    if not small.exists():
        if not raw.exists():
            raise ValueError("the ad log is not here yet: run 'greenhouse fetch' first")
        source.shrink(c, raw, small)
    source.load(c, small, cfg["days"])
    found, h, grids = study(c, cfg)
    actions = findings.advice(h, cfg["weakest"], cfg["strongest"], cfg["enough_orders"])
    out = root / "reports"
    reports.table(out / "daily.csv", findings.by_day(c))
    reports.table(out / "weekly.csv", found["weeks"])
    reports.table(out / "campaign_tracker.csv", reports.tracker(h, actions))
    (out / "test_plan.md").write_text(reports.test_plan(found["cap_test"], found["caps"][cfg["cap"] - 1]), encoding="utf-8", newline="\n")
    (out / "summary.json").write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8", newline="\n")
    charts.draw(found, root / "assets")
    site.write_page(root / "docs" / "index.html", site.page_data(c, cfg, found, h, actions, grids))
    m = found["move"]
    log.info("moving %.1f%% of budget promised +%.1f%% value and delivered +%.1f%% (%.1f to %.1f)", m["moved_share"], m["promised"], m["delivered"], m["low"], m["high"])
    return found


def main() -> None:
    p = argparse.ArgumentParser(prog="greenhouse", description=__doc__)
    p.add_argument("command", choices=["fetch", "run"])
    p.add_argument("--root", type=Path, default=Path.cwd(), help="folder with config.yml")
    a = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s", stream=sys.stdout)
    logging.getLogger("matplotlib").setLevel(logging.WARNING)
    try:
        if a.command == "fetch":
            cfg = settings(a.root)["log"]
            source.fetch(cfg["url"], cfg["sha256"], a.root / cfg["file"])
            log.info("the ad log is ready")
        else:
            run(a.root)
    except (OSError, ValueError) as e:
        log.error("%s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()
