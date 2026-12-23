import csv
import json
import re
from pathlib import Path

import pytest
import yaml

from greenhouse import __main__ as app
from greenhouse.site import write_page

ROOT = Path(__file__).parents[1]


@pytest.fixture(scope="module")
def built(small, tmp_path_factory):
    root = tmp_path_factory.mktemp("project")
    cfg = yaml.safe_load((ROOT / "config.yml").read_text(encoding="utf-8"))
    cfg.update(days=6, judge_day=3, early_days=[1, 3], enough_orders=5, max_repeat=5, cap=2, plants=6, move_days=[1, 2, 4], bands={"big": [0, 3], "small": [3, 6]})
    cfg["log"]["table"] = small.as_posix()
    (root / "config.yml").write_text(yaml.safe_dump(cfg), encoding="utf-8")
    return root, app.run(root)


def test_every_output_is_written(built):
    root, _ = built
    for name in ("reports/daily.csv", "reports/weekly.csv", "reports/campaign_tracker.csv", "reports/test_plan.md", "reports/summary.json", "docs/index.html",
                 "assets/repeats.png", "assets/groups.png", "assets/early.png", "assets/timing.png"):
        assert (root / name).stat().st_size > 100, name


def test_reports_agree_with_the_summary(built):
    root, found = built
    with (root / "reports/daily.csv").open(encoding="utf-8") as f:
        assert sum(int(r["orders"]) for r in csv.DictReader(f)) == found["totals"]["orders"]
    assert f"{found['cap_test']['per_arm']:,}" in (root / "reports/test_plan.md").read_text(encoding="utf-8")


def test_the_page_holds_no_ids(built):
    root, _ = built
    html = (root / "docs/index.html").read_text(encoding="utf-8")
    data = json.loads(re.search(r"^const D=(\{.*\});$", html, re.M).group(1))
    assert len(data["plants"]) == 6 and "uid" not in html and '"campaign":' not in json.dumps(data["plants"])
    assert not re.search(r"""(src|href)=["']https?://[^"']+\.(js|css)""", html)


def test_the_template_needs_one_data_slot(tmp_path):
    write_page(tmp_path / "a.html", {"x": "</script>"})
    assert '{"x":"\\u003c/script>"}' in (tmp_path / "a.html").read_text(encoding="utf-8")


@pytest.mark.parametrize("bad", [{"judge_day": 0}, {"judge_day": 99}, {"weakest": 0.7}, {"cut": 0}, {"cap": 12}])
def test_bad_settings_are_refused(tmp_path, bad):
    cfg = yaml.safe_load((ROOT / "config.yml").read_text(encoding="utf-8")) | bad
    (tmp_path / "config.yml").write_text(yaml.safe_dump(cfg), encoding="utf-8")
    with pytest.raises(ValueError, match="config.yml"):
        app.settings(tmp_path)


def test_a_missing_log_gives_a_clear_message(tmp_path):
    (tmp_path / "config.yml").write_text((ROOT / "config.yml").read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(ValueError, match="greenhouse fetch"):
        app.run(tmp_path)
