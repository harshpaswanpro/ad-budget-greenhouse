import hashlib

import pytest
from conftest import make_lines, write_log

from greenhouse import source


def loaded(tmp_path, lines, days):
    write_log(tmp_path / "a.tsv.gz", lines)
    c = source.connect()
    source.shrink(c, tmp_path / "a.tsv.gz", tmp_path / "a.parquet")
    source.load(c, tmp_path / "a.parquet", days)
    return c


def line(t, uid=1, camp=1, cid=-1, credited=0, click=0, pos=-1, nb=-1, cost=0.001, cpo=0.02):
    return [t, uid, camp, int(cid > 0), -1, cid, credited, click, pos, nb, cost, cpo, -1, 7]


def test_fetch_checks_the_fingerprint(tmp_path):
    (tmp_path / "a").write_bytes(b"ads")
    good = hashlib.sha256(b"ads").hexdigest()
    url = (tmp_path / "a").as_uri()
    source.fetch(url, good, tmp_path / "in" / "b")
    assert (tmp_path / "in" / "b").read_bytes() == b"ads"
    with pytest.raises(ValueError, match="does not match"):
        source.fetch(url, "0" * 64, tmp_path / "c")
    assert not list(tmp_path.glob("c*"))


def test_a_missing_column_is_named(tmp_path):
    import gzip
    with gzip.open(tmp_path / "a.tsv.gz", "wt") as f:
        f.write("timestamp\tuid\n1\t2\n")
    with pytest.raises(ValueError, match="campaign"):
        source.shrink(source.connect(), tmp_path / "a.tsv.gz", tmp_path / "a.parquet")


def test_an_order_belongs_to_the_last_click(tmp_path):
    c = loaded(tmp_path, [line(5, camp=1, cid=9, credited=1, click=1, pos=0, nb=2), line(50, camp=2, cid=9, credited=1, click=1, pos=1, nb=2)], 1)
    assert c.execute("select campaign, orders from daily order by campaign").fetchall() == [(1, 0), (2, 1)]


def test_an_order_listed_twice_counts_once(tmp_path):
    twice = [line(t, cid=9, credited=1, click=1, pos=0, nb=1) for t in (5, 6)]
    c = loaded(tmp_path, twice, 1)
    assert c.execute("select sum(orders), sum(clicks) from daily").fetchone() == (1, 2)


def test_uncredited_sales_are_not_orders(tmp_path):
    assert loaded(tmp_path, [line(5, cid=9, credited=0, click=1, pos=0, nb=1)], 1).execute("select sum(orders) from daily").fetchone()[0] == 0


def test_days_after_the_last_full_day_are_left_out(tmp_path):
    assert loaded(tmp_path, [line(5), line(86400 + 5)], 1).execute("select sum(views) from daily").fetchone()[0] == 1


@pytest.mark.parametrize(("lines", "days", "problem"), [
    ([line(5, cost=-0.001)], 1, "negative cost"), ([line(5, click=2)], 1, "not 0 or 1"), ([line(5)], 2, "missing day")])
def test_impossible_data_is_refused(tmp_path, lines, days, problem):
    with pytest.raises(ValueError, match=problem):
        loaded(tmp_path, lines, days)


def test_repeats_are_counted_per_person_and_campaign(tmp_path):
    c = loaded(tmp_path, [line(1), line(2), line(3), line(4, uid=2), line(5, camp=2)], 1)
    assert c.execute("select nth, views from repeats order by nth").fetchall() == [(1, 3), (2, 1), (3, 1)]


def test_every_order_has_a_repeat_number(db):
    assert db.execute("select (select sum(orders) from repeats) = (select count(*) from orders)").fetchone()[0]
    assert db.execute("select count(*) from orders").fetchone()[0] == sum(x[6] for x in make_lines())
