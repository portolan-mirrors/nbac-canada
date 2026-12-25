#!/usr/bin/env python3
"""tools/make_catalog.py keeps every archived version an item lists.

archive_assets is the only code that carries the `version-*` assets of an
item from one sync to the next and adds the ones a sync just archived. If it
dropped one, the file would stay in the bucket but vanish from the catalog,
and no other gate would notice. Offline, on small temporary files.

    python3 tests/test_catalog.py
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import make_catalog as mc  # noqa: E402

errors: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("ok    " if cond else "FAIL  ") + msg)
    if not cond:
        errors.append(msg)


def href(label: str) -> str:
    return f"../../versions/2023/{label}.parquet"


with tempfile.TemporaryDirectory() as tmp:
    t = Path(tmp)
    a1 = t / "R2_20250501.parquet"
    a1.write_bytes(b"first")
    a2 = t / "R3_20261027.parquet"
    a2.write_bytes(b"second")
    other = t / "other.parquet"
    other.write_bytes(b"different")
    data = {"href": "../../YEAR=2023/nbac_2023.parquet", "roles": ["data"]}

    first = mc.archive_assets({"data": data}, {"R2_20250501": a1}, mc.PARQUET, href)
    v1 = first.get("version-R2_20250501", {})
    check(list(first) == ["version-R2_20250501"], "only version assets are returned")
    check(v1.get("href") == href("R2_20250501") and v1.get("roles") == ["archive"]
          and v1.get("file:size") == 5 and v1.get("file:checksum") == mc.multihash(a1),
          "a new archive gets its href, role, size and checksum")

    kept = mc.archive_assets({"data": data, **first}, {}, mc.PARQUET, href)
    check(kept == first, "a run with no new archive keeps the earlier ones unchanged")

    again = mc.archive_assets({"data": data, **first}, {"R2_20250501": a1}, mc.PARQUET, href)
    check(again == first, "the same label with the same bytes is a no-op")

    both = mc.archive_assets({"data": data, **first}, {"R3_20261027": a2}, mc.PARQUET, href)
    check(set(both) == {"version-R2_20250501", "version-R3_20261027"}
          and both["version-R2_20250501"] == v1, "a later archive is added beside the earlier one")

    try:
        mc.archive_assets({"data": data, **first}, {"R2_20250501": other}, mc.PARQUET, href)
        check(False, "the same label with different bytes is refused")
    except SystemExit:
        check(True, "the same label with different bytes is refused")

if errors:
    raise SystemExit(1)
print("archive assets hold")
