#!/usr/bin/env python3
"""tools/sync.py's rebuild path, offline: what it stages, archives and rolls back.

The build, the downloads and the make_catalog/thumbnail subprocesses are
stubbed; the code under test is tools/sync.py itself:

- a year-only change stages that year's GeoParquet, the PMTiles and the
  burned-areas item index, archives the outgoing year, and tells make_catalog.py to
  measure stage-data only (so the rasters keep their recorded checksums);
- a raster-only change stages the 30 m COG (the single-file collection's
  data asset) and the overview, and archives the outgoing COG under
  most-recent-burn/versions/<old date>/;
- archive_one accepts a live file unlike the record only when its archive
  already holds the recorded bytes (an interrupted run), and stops otherwise;
- a rebuild whose live file differs from what this run built stops;
- a failure restores the generated catalog files (decade AGENTS.md
  included), tools/build_report.json and tools/upstream.json, and leaves the
  hand-written guides alone.

    python3 tests/test_sync_rebuild.py
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import nbac  # noqa: E402
import sync  # noqa: E402

errors: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("ok    " if cond else "FAIL  ") + msg)
    if not cond:
        errors.append(msg)


def raises(fn, msg: str) -> None:
    try:
        fn()
    except SystemExit:
        check(True, msg)
        return
    check(False, msg)


def write_json(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=1) + "\n")


def setup(t: Path):
    """A two-year, one-raster mirror in t: catalog/, report, state, work/."""
    cat = t / "catalog"
    for y in (1990, 1991):
        write_json(cat / nbac.POLY / nbac.item_rel(y),
                   {"id": nbac.year_item_id(y), "assets": {"data": {"file:checksum": f"1220old{y}"}}})
    # most-recent-burn is a single-file collection: the COG is its data asset.
    write_json(cat / nbac.MRB / "collection.json",
               {"id": nbac.MRB, "assets": {"data": {"file:checksum": f"1220old{nbac.MRB_RES}"}}})
    write_json(cat / nbac.POLY / "1990s" / "catalog.json", {"id": "1990s"})
    (cat / nbac.POLY / "1990s" / "AGENTS.md").write_text("generated decade guide\n")
    (cat / nbac.POLY / "AGENTS.md").write_text("hand-written guide\n")
    (cat / "AGENTS.md").write_text("hand-written root guide\n")
    years = {str(y): {"row_hash": f"h{y}", "release": "R2", "version_date": "20250501",
                      "source": {"name": f"NBAC_{y}_R2_20250501.zip", "sha256": f"s{y}"}}
             for y in (1990, 1991)}
    mrb = {r: {"pixel_hash": f"p{r}", "version_date": "20250501",
               "source": {"name": f"NBAC_MRB_20250501_{r}.zip", "sha256": f"m{r}"}}
           for r in nbac.MRB_ITEMS}
    report = {"years": years, "mrb": mrb, "pmtiles": {"years": [1990, 1991]}, "overview": {}}
    files = {v["source"]["name"]: {"etag": "e", "last_modified": "t", "content_length": 1,
                                   "sha256": v["source"]["sha256"]}
             for v in [*years.values(), *mrb.values()]}
    old = {"files": files, "years": {y: v["source"]["name"] for y, v in years.items()},
           "mrb": {r: v["source"]["name"] for r, v in mrb.items()}, "docs": {}, "other": [],
           "synced": "2026-01-01T00:00:00Z", "data_synced": "2026-01-01T00:00:00Z"}
    work = t / "work"
    (work / "publish").mkdir(parents=True)
    return cat, report, old, work


class Patched:
    """Point tools/sync.py at a temporary tree and stub its side effects."""

    def __init__(self, t: Path, cat: Path, live: dict):
        self.t, self.cat, self.live = t, cat, live
        self.calls: list[list[str]] = []

    def __enter__(self):
        self.saved = {k: getattr(sync, k) for k in ("CATALOG", "REPORT", "UPSTREAM", "download",
                                                     "borrow_years")}
        self.saved_build = sync.build_data.build
        self.saved_run = sync.subprocess.run
        sync.CATALOG, sync.REPORT, sync.UPSTREAM = self.cat, self.t / "report.json", self.t / "up.json"

        def download(url, dest):
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(b"live bytes")
            return self.live.get(url.removeprefix(nbac.PUBLIC + "/"))
        sync.download = download
        sync.borrow_years = lambda work, years: None

        def run(cmd, check=False):
            self.calls.append([str(c) for c in cmd])
            if "--data-dir" in cmd:
                d = Path(cmd[cmd.index("--data-dir") + 1])
                (d / nbac.POLY).mkdir(parents=True, exist_ok=True)
                (d / nbac.POLY / "items.parquet").write_bytes(b"items " + nbac.POLY.encode())
            return argparse.Namespace(returncode=0)
        sync.subprocess.run = run
        return self

    def __exit__(self, *exc):
        for k, v in self.saved.items():
            setattr(sync, k, v)
        sync.build_data.build = self.saved_build
        sync.subprocess.run = self.saved_run


def fake_build(report: dict):
    """build_data.build replacing fire year 1991 with an R3 release."""
    def build(work, years, mrb, tiles, memory="8GB", fresh=False):
        r = copy.deepcopy(report)
        r["years"]["1991"] = {"row_hash": "h1991-new", "release": "R3", "version_date": "20261027",
                              "source": {"name": "NBAC_1991_R3_20261027.zip", "sha256": "s1991-new"}}
        sync.REPORT.write_text(json.dumps(r))
        pub = work / "publish" / nbac.POLY
        (pub / nbac.year_parquet_rel(1991)).parent.mkdir(parents=True, exist_ok=True)
        (pub / nbac.year_parquet_rel(1991)).write_bytes(b"new 1991")
        if tiles:
            (pub / f"{nbac.POLY}.pmtiles").write_bytes(b"tiles")
        # A stale raster in publish/ that this run did not build.
        mrb_f = work / "publish" / nbac.MRB / nbac.mrb_cog_rel("30m")
        mrb_f.parent.mkdir(parents=True, exist_ok=True)
        mrb_f.write_bytes(b"stale local raster")
        return r
    return build


def new_state(old: dict) -> dict:
    new = copy.deepcopy(old)
    del new["files"]["NBAC_1991_R2_20250501.zip"]
    new["files"]["NBAC_1991_R3_20261027.zip"] = {"etag": "e2", "last_modified": "t2",
                                                 "content_length": 2}
    new["years"]["1991"] = "NBAC_1991_R3_20261027.zip"
    return new


ARGS = dict(force=False, memory="1GB", probe_only=False, dry_run=False)
DIFF = {"years": [1991], "removed_years": [], "mrb": [], "docs": [], "missing": [],
        "problems": [], "new_other": []}
YEAR_REL = f"{nbac.POLY}/{nbac.year_parquet_rel(1991)}"
AREL = f"{nbac.POLY}/versions/1991/R2_20250501.parquet"
STAMP = "2026-12-25T00:00:00Z"

# --- a year-only change ---------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    t = Path(tmp)
    cat, report, old, work = setup(t)
    with Patched(t, cat, {YEAR_REL: "1220old1991"}) as p:
        sync.REPORT.write_text(json.dumps(report))
        sync.UPSTREAM.write_text(json.dumps(old))
        sync.build_data.build = fake_build(report)
        args = argparse.Namespace(**ARGS, work=work)
        code = sync.rebuild(args, work, old, new_state(old), DIFF, STAMP, report)
        stage = work / "stage-data"
        staged = sorted(f.relative_to(stage).as_posix() for f in stage.rglob("*") if f.is_file())
        check(code == 0, "the rebuild succeeds")
        check(staged == sorted([YEAR_REL, f"{nbac.POLY}/{nbac.POLY}.pmtiles",
                                f"{nbac.POLY}/items.parquet"]),
              f"stage-data holds the year, the tiles and the item index only: {staged}")
        arch = work / "stage-archive" / AREL
        check(arch.is_file(), "the outgoing 1991 GeoParquet is archived under its old VERSION")
        mc = [c for c in p.calls if c[1].endswith("make_catalog.py")]
        check(len(mc) == 2 and all(c[c.index("--data-dir") + 1] == str(stage) for c in mc),
              "make_catalog.py measures stage-data only, not publish/ with its stale raster")
        check(f"year:1991:R2_20250501:{arch}" in mc[0], "the archive reaches make_catalog.py")
        check((work / "publish" / nbac.POLY / "items.parquet").read_bytes()
              == b"items " + nbac.POLY.encode(),
              "the new item index is in publish/ for the documented queries")
        up = json.loads(sync.UPSTREAM.read_text())
        check(up["files"]["NBAC_1991_R3_20261027.zip"].get("sha256") == "s1991-new",
              "the new zip's sha256 is recorded")

# --- a raster-only change -------------------------------------------------
def fake_raster_build(report: dict):
    """build_data.build replacing the 30 m raster with a new NRCan version."""
    def build(work, years, mrb, tiles, memory="8GB", fresh=False):
        r = copy.deepcopy(report)
        r["mrb"][nbac.MRB_RES] = {"pixel_hash": "p-new", "version_date": "20261027",
                                  "source": {"name": "NBAC_MRB_20261027_30m.zip", "sha256": "m-new"}}
        r["overview"] = {"new": True}
        sync.REPORT.write_text(json.dumps(r))
        pub = work / "publish" / nbac.MRB
        pub.mkdir(parents=True, exist_ok=True)
        (pub / nbac.mrb_cog_rel(nbac.MRB_RES)).write_bytes(b"new raster")
        (pub / "overview.tif").write_bytes(b"new overview")
        return r
    return build


MRB_REL = f"{nbac.MRB}/{nbac.mrb_cog_rel(nbac.MRB_RES)}"
MRB_AREL = f"{nbac.MRB}/versions/20250501/{nbac.mrb_cog_rel(nbac.MRB_RES)}"
with tempfile.TemporaryDirectory() as tmp:
    t = Path(tmp)
    cat, report, old, work = setup(t)
    new = copy.deepcopy(old)
    old_name = old["mrb"][nbac.MRB_RES]
    del new["files"][old_name]
    new["files"]["NBAC_MRB_20261027_30m.zip"] = {"etag": "e2", "last_modified": "t2", "content_length": 2}
    new["mrb"][nbac.MRB_RES] = "NBAC_MRB_20261027_30m.zip"
    diff = {**DIFF, "years": [], "mrb": [nbac.MRB_RES]}
    with Patched(t, cat, {MRB_REL: f"1220old{nbac.MRB_RES}"}) as p:
        sync.REPORT.write_text(json.dumps(report))
        sync.UPSTREAM.write_text(json.dumps(old))
        sync.build_data.build = fake_raster_build(report)
        args = argparse.Namespace(**ARGS, work=work)
        code = sync.rebuild(args, work, old, new, diff, STAMP, report)
        stage = work / "stage-data"
        staged = sorted(f.relative_to(stage).as_posix() for f in stage.rglob("*") if f.is_file())
        check(code == 0, "the raster rebuild succeeds")
        check(staged == sorted([MRB_REL, f"{nbac.MRB}/overview.tif", f"{nbac.POLY}/items.parquet"]),
              f"stage-data holds the COG beside collection.json, the overview and no MRB item index: {staged}")
        arch = work / "stage-archive" / MRB_AREL
        check(arch.is_file(), "the outgoing COG is archived at most-recent-burn/versions/<old date>/")
        mc = [c for c in p.calls if c[1].endswith("make_catalog.py")]
        check(f"mrb:{nbac.MRB_RES}:20250501:{arch}" in mc[0],
              "the raster archive reaches make_catalog.py under its old date")
        check(not (work / "publish" / nbac.MRB / "items.parquet").exists(),
              "no item index is linked into most-recent-burn")

# --- archive_one ----------------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    t = Path(tmp)
    cat, report, old, work = setup(t)
    with Patched(t, cat, {YEAR_REL: "1220old1991"}):
        live, _ = sync.archive_one(t / "s", YEAR_REL, AREL, "1220old1991")
        check(live is None, "a live file that matches the record is archived as is")
    with Patched(t, cat, {YEAR_REL: "1220mine", AREL: "1220old1991"}):
        live, _ = sync.archive_one(t / "s", YEAR_REL, AREL, "1220old1991")
        check(live == "1220mine", "a differing live file passes when the archive holds the record")
    with Patched(t, cat, {YEAR_REL: "1220other", AREL: None}):
        raises(lambda: sync.archive_one(t / "s", YEAR_REL, AREL, "1220old1991"),
               "a differing live file with no archive stops the run")
    with Patched(t, cat, {YEAR_REL: "1220other", AREL: "1220else"}):
        raises(lambda: sync.archive_one(t / "s", YEAR_REL, AREL, "1220old1991"),
               "a differing live file with another archive stops the run")

# --- resume: the live file must be what this run built --------------------
with tempfile.TemporaryDirectory() as tmp:
    t = Path(tmp)
    cat, report, old, work = setup(t)
    with Patched(t, cat, {YEAR_REL: "1220someone-else", AREL: "1220old1991"}):
        sync.REPORT.write_text(json.dumps(report))
        sync.UPSTREAM.write_text(json.dumps(old))
        sync.build_data.build = fake_build(report)
        args = argparse.Namespace(**ARGS, work=work)
        raises(lambda: sync.rebuild(args, work, old, new_state(old), DIFF, STAMP, report),
               "a live file unlike this run's build stops the rebuild")

# --- rollback ------------------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    t = Path(tmp)
    cat, report, old, work = setup(t)
    with Patched(t, cat, {}):
        sync.REPORT.write_text(json.dumps(report))
        sync.UPSTREAM.write_text(json.dumps(old))
        before = {f: f.read_bytes() for f in cat.rglob("*") if f.is_file()}
        saved_rebuild = sync.rebuild

        def failing(args, work, old, new, diff, stamp, rep):
            sync.REPORT.write_text("{}")
            sync.UPSTREAM.write_text("{}")
            (cat / nbac.POLY / "1990s" / "AGENTS.md").write_text("rewritten\n")
            (cat / nbac.POLY / "2020s").mkdir(parents=True)
            (cat / nbac.POLY / "2020s" / "AGENTS.md").write_text("new decade\n")
            raise SystemExit("build guard")
        sync.rebuild = failing
        try:
            args = argparse.Namespace(**ARGS, work=work)
            raises(lambda: sync.run(args, old, new_state(old), DIFF, STAMP),
                   "a failing rebuild fails the run")
        finally:
            sync.rebuild = saved_rebuild
        after = {f: f.read_bytes() for f in cat.rglob("*") if f.is_file()}
        check(after == before, "every catalog file, decade AGENTS.md included, is restored")
        check(json.loads(sync.REPORT.read_text()) == report
              and json.loads(sync.UPSTREAM.read_text()) == old,
              "the build report and the state are restored")
        check([q.relative_to(cat).as_posix() for q in sync.generated_files()
               if q.name == "AGENTS.md"] == [f"{nbac.POLY}/1990s/AGENTS.md"],
              "only generated guides are in the rollback set")

if errors:
    raise SystemExit(1)
print("sync rebuild gates passed")
