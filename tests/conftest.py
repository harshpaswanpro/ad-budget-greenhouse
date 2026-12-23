"""A small made-up ad log in the same format as the real one. Campaign 1 is strong, campaign 6 is weak."""

import gzip

import numpy as np
import pytest

from greenhouse import source

HEAD = "timestamp uid campaign conversion conversion_timestamp conversion_id attribution click click_pos click_nb cost cpo time_since_last_click cat1".split()


def write_log(path, lines):
    with gzip.open(path, "wt", encoding="utf-8", newline="\n") as f:
        f.write("\n".join("\t".join(map(str, x)) for x in [HEAD, *sorted(lines, key=lambda x: x[0])]) + "\n")


def make_lines(days=6, people=60, seed=3):
    r, lines, cid = np.random.default_rng(seed), [], 0
    for camp in range(1, 7):
        for person in range(people):
            for day in range(days):
                click = int(r.random() < 0.5)
                sale = int(click and r.random() < 0.7 / camp)
                cid += sale
                lines.append([day * 86400 + int(r.integers(0, 86000)), 1000 + person, camp, sale, -1, cid if sale else -1, sale, click, 0 if sale else -1, 1 if sale else -1, 0.001, 0.02, -1, 7])
    return lines


@pytest.fixture(scope="session")
def small(tmp_path_factory):
    """The made-up log as the working table."""
    d = tmp_path_factory.mktemp("log")
    write_log(d / "ads.tsv.gz", make_lines())
    source.shrink(source.connect(), d / "ads.tsv.gz", d / "ads.parquet")
    return d / "ads.parquet"


@pytest.fixture
def db(small):
    c = source.connect()
    source.load(c, small, 6)
    return c
