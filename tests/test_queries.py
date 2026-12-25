#!/usr/bin/env python3
"""Run every ```sql and ```python block and claim check in catalog/**/*.md.

A ```sql block fails on an error or no rows. A ```python block runs in a
fresh interpreter (this one's, with requirements.txt installed) and fails on
a non-zero exit or no output. A claim check is an HTML
comment `<!-- claim-check: SELECT ... -->` beside a claim; it fails when it
errors or returns any row, because its rows are the ones that disprove the
claim (git-backed-catalog skill, "Test the documented queries and claims").

The queries read the published URLs. Set QUERY_DATA_DIR to a local build
(for example ../nbac-canada-work/publish) to run them against local files
before publishing; the public base URL, in its HTTPS and its s3:// form, is
then rewritten to that directory.
With QUERY_LOCAL_COLLECTIONS (comma-separated ids) as well, only those
collections are read locally and the rest from the bucket: the sync job's
partial rebuilds set it. In that mode a .tif a block names that is not in
the local build (the raster a sync did not rebuild) is read from the bucket.

Marker before a fence, on its own line:
    <!-- query: no-rows -->   the query may return no rows
Some docs also make claims of the form "this returns 0"; a block whose
first result cell is 0 is accepted only when the prose just before the
fence says "returns 0".

Skips (exit 0) when duckdb is not installed, so the light CI job still runs
the structural gates; the scheduled docs-check workflow installs it.

    python3 tests/test_queries.py
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = "https://data.source.coop/portolan-mirrors/nbac-canada/"
# The same objects by their bucket URL: a hive glob needs it (HTTPS cannot list).
S3_PUBLIC = "s3://us-west-2.opendata.source.coop/portolan-mirrors/nbac-canada/"
FENCE = re.compile(r"```sql\n(.*?)```", re.S)
PY_FENCE = re.compile(r"```python\n(.*?)```", re.S)
CLAIM = re.compile(r"<!--\s*claim-check:\s*(.*?)-->", re.S)

try:
    import duckdb
except ImportError:
    print("skip  duckdb is not installed")
    raise SystemExit(0)


def blocks():
    for md in sorted((ROOT / "catalog").rglob("*.md")):
        text = md.read_text()
        for m in FENCE.finditer(text):
            before = text[:m.start()].rstrip().splitlines()[-1:] or [""]
            yield md.relative_to(ROOT), m.group(1), before[0]


def python_blocks():
    for md in sorted((ROOT / "catalog").rglob("*.md")):
        for m in PY_FENCE.finditer(md.read_text()):
            yield md.relative_to(ROOT), m.group(1)


def claims():
    for md in sorted((ROOT / "catalog").rglob("*.md")):
        for m in CLAIM.finditer(md.read_text()):
            yield md.relative_to(ROOT), m.group(1).strip()


def localise(sql: str, local: str | None, only: set[str] | None) -> str:
    """Point the bucket URLs of a query at QUERY_DATA_DIR. With
    QUERY_LOCAL_COLLECTIONS set, only those collections' URLs move (a partial
    rebuild has only them locally; the rest stay on the bucket, unchanged).
    The path is escaped for a SQL string literal."""
    if not local:
        return sql
    base = str(Path(local).resolve()).replace("'", "''") + "/"
    for pub in (PUBLIC, S3_PUBLIC):
        if only is None:
            sql = sql.replace(pub, base)
            continue
        for cid in sorted(only):
            sql = sql.replace(f"{pub}{cid}/", f"{base}{cid}/")
    if only is None:
        return sql
    # A partial sync rebuilds one raster of most-recent-burn, say: a named
    # raster file this run did not build stays on the bucket.
    def keep_live(m: re.Match) -> str:
        path = m.group(0)
        return path if Path(path).exists() else PUBLIC + path[len(base):]
    return re.sub(re.escape(base) + r"[^'\"\s*{}]+\.tif\b", keep_live, sql)


def main() -> int:
    local = os.environ.get("QUERY_DATA_DIR")
    only_env = os.environ.get("QUERY_LOCAL_COLLECTIONS")
    only = {c for c in only_env.split(",") if c} if only_env is not None else None
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial; INSTALL httpfs; LOAD httpfs")
    # The claim checks share this connection: each is one statement, so it
    # cannot load an extension or set the bucket's region itself.
    con.execute("SET s3_region = 'us-west-2'")
    failures = 0
    n = 0
    for path, sql, before in blocks():
        n += 1
        sql = localise(sql, local, only)
        # Each documented block runs as a reader would paste it: a fresh
        # connection with no extension loaded and no setting carried over.
        con_block = duckdb.connect()
        try:
            # DuckDB parses the block itself, so a ';' inside a string or a
            # comment is fine; the result is that of the last statement.
            rows = None
            for stmt in con_block.extract_statements(sql):
                rows = con_block.execute(stmt).fetchall()
        except Exception as exc:  # noqa: BLE001
            print(f"FAIL  {path}: {exc}".splitlines()[0])
            failures += 1
            continue
        finally:
            con_block.close()
        if not rows and "query: no-rows" not in before:
            print(f"FAIL  {path}: no rows\n{sql}")
            failures += 1
            continue
        zero = "returns 0" in before
        if zero and rows[0][0] != 0:
            print(f"FAIL  {path}: the prose says this returns 0, it returned {rows[0][0]}")
            failures += 1
            continue
        # A single count that comes back 0 is an empty result in disguise.
        if not zero and len(rows) == 1 and len(rows[0]) == 1 and rows[0][0] in (0, None):
            print(f"FAIL  {path}: the single value is {rows[0][0]}; mark it 'returns 0' "
                  "if that is the documented answer")
            failures += 1
            continue
        print(f"ok    {path}: {len(rows)} row(s), first {rows[0] if rows else None}")
    for path, code in python_blocks():
        n += 1
        code = localise(code, local, only)
        try:
            r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                               timeout=600)
        except subprocess.TimeoutExpired:
            print(f"FAIL  {path}: python block timed out")
            failures += 1
            continue
        if r.returncode != 0 or not r.stdout.strip():
            err = (r.stderr.strip().splitlines() or ["no output"])[-1]
            print(f"FAIL  {path}: python block: {err}")
            failures += 1
            continue
        print(f"ok    {path}: python: {r.stdout.strip().splitlines()[0]}")
    for path, sql in claims():
        n += 1
        sql = localise(sql, local, only)
        try:
            rows = con.execute(sql).fetchall()
        except Exception as exc:  # noqa: BLE001
            print(f"FAIL  {path}: claim check errors: {exc}".splitlines()[0])
            failures += 1
            continue
        if rows:
            print(f"FAIL  {path}: claim check returned {rows[:3]}\n{sql}")
            failures += 1
            continue
        print(f"ok    {path}: claim holds")
    print(f"{n} queries and claim checks, {failures} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
