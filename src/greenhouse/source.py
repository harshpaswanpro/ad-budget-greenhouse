"""Download the public ad log, check it, and keep only the columns this project needs."""

import hashlib
import logging
import urllib.request
from pathlib import Path

import duckdb

log = logging.getLogger("greenhouse")
COLUMNS = {"timestamp", "uid", "campaign", "conversion", "conversion_id", "attribution", "click", "click_pos", "click_nb", "cost", "cpo"}


def fingerprint(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(url: str, sha256: str, out: Path) -> None:
    if out.exists() and fingerprint(out) == sha256:
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_name(out.name + ".part")
    with urllib.request.urlopen(url, timeout=60) as r, part.open("wb") as f:
        while block := r.read(1 << 20):
            f.write(block)
    if (got := fingerprint(part)) != sha256:
        part.unlink()
        raise ValueError(f"the download does not match the expected file: {got}")
    part.replace(out)


def connect(memory: str = "2500MB") -> duckdb.DuckDBPyConnection:
    c = duckdb.connect()
    c.execute(f"set memory_limit='{memory}'; set threads=4; set preserve_insertion_order=false")
    return c


def shrink(c: duckdb.DuckDBPyConnection, raw: Path, out: Path) -> None:
    """Write the needed columns to a Parquet file. User and conversion ids stay here only to count repeats."""
    have = {r[0] for r in c.execute("describe select * from read_csv(?, delim='\t', header=true)", [str(raw)]).fetchall()}
    if missing := COLUMNS - have:
        raise ValueError(f"the ad log has no column {', '.join(sorted(missing))}")
    part = out.with_name(out.name + ".part")
    c.execute(f"""copy (select "timestamp"::int as t, uid::bigint as uid, campaign::bigint as campaign, conversion_id::bigint as cid, attribution::tinyint as credited,
        click::tinyint as click, click_pos::int as click_pos, click_nb::int as click_nb, cost::double * 1000 as cost, cpo::double * 1000 as cpo
        from read_csv('{raw.as_posix()}', delim='\t', header=true)) to '{part.as_posix()}' (format parquet, compression zstd)""")
    part.replace(out)


def load(c: duckdb.DuckDBPyConnection, table: Path, days: int) -> None:
    """Make the tables in tables.sql, then refuse data that cannot be right."""
    c.execute(f"create or replace view ads as select *, t // 86400 as day from '{table.as_posix()}' where t < {days} * 86400")
    c.execute(Path(__file__).with_name("tables.sql").read_text(encoding="utf-8"))
    checks = {
        "a negative cost or order value": "select count(*) from ads where cost < 0 or cpo < 0",
        "a click that is not 0 or 1": "select count(*) from ads where click not in (0, 1)",
        "more clicks than views": "select count(*) from daily where clicks > views",
        "more orders than clicks": "select count(*) from daily where orders > clicks",
        "a missing day": f"select {days} - count(distinct day) from daily",
        "an order counted twice": "select count(*) - count(distinct cid) from orders",
    }
    for what, sql in checks.items():
        if n := c.execute(sql).fetchone()[0]:
            raise ValueError(f"the ad log has {what}: {n}")
    n, camps = c.execute("select sum(views), count(distinct campaign) from daily").fetchone()
    log.info("%s ad views in %s campaigns over %d days", f"{n:,}", f"{camps:,}", days)
