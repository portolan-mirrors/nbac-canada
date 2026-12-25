#!/usr/bin/env python3
"""Keep the mirror in step with NRCan's NBAC download listing.

NRCan publishes NBAC as one zip per fire year in
https://cwfis.cfs.nrcan.gc.ca/downloads/nbac/, named
NBAC_<year>_<release>_<version date>.zip, beside the Most Recent Burn
rasters (NBAC_MRB_<date>_<30m|250m>.zip) and the ISO metadata PDFs. Only the
30 m raster is mirrored; the 250 m zip is sorted with the untracked files. A fire
year moves from release R1 (end of the season) to R2 (the next spring) to R3
(the next fall), and each release replaces the year's zip under a new name.
The metadata states an annual cadence; the releases arrive in between.

probe (every run: one GET of the listing, then one HEAD per tracked file)
    Parse the listing's links, sort the files into fire years, MRB rasters
    and documents, and HEAD each for ETag, Last-Modified and Content-Length
    (nginx's ETag is the file's mtime and size, so a replaced file shows).
    Compare with tools/upstream.json.

    unchanged          -> exit 0, changed=false.
    a fire year, an    -> exit 2: a missing file or a second zip for one year
    MRB raster or a       needs a person's review. The report job opens an issue.
    document missing
    a document changed -> regenerate the metadata only (changed=metadata).
    a year or a raster -> changed=probe from --probe-only; the rebuild runs.
    changed or added

rebuild (only when a year or a raster changed, or with --force)
    1. Download the published GeoParquet of every year that did not change
       (each checked against its item's file:checksum), because the PMTiles
       hold every year.
    2. tools/build_data.py (in process) for the changed years (and the tiles)
       and the changed raster (and the overview, drawn from the 30 m raster). Its guards stop the run on
       a schema change, a wrong projection or a pixel count mismatch.
    3. A year or raster whose content hash and source sha256 both equal
       tools/build_report.json is unchanged: its files are not republished.
       If nothing changed, record the check and publish metadata only.
    4. For each changed year and raster, download the published file, check
       it against its file:checksum, and stage it under versions/: a year's
       GeoParquet at burned-areas/versions/<year>/<old VERSION>.parquet, a
       raster at most-recent-burn/versions/<old date>/. Archives are
       uploaded create-only. A live file that differs is accepted only as an
       interrupted run of this same rebuild: its archive must hold the
       recorded file and the live file must equal what this run built.
    5. Stage, hard-linked, exactly the files this run publishes: archives
       under <work>/stage-archive, the changed years, rasters, tiles and
       overview under <work>/stage-data. tools/make_catalog.py measures
       only stage-data (and writes burned-areas/items.parquet there), so every other
       asset keeps its recorded size and checksum. Then tools/thumbnail.py
       if a chiitiler server is up, and make_catalog.py again for the
       thumbnail checksums. The workflow uploads the archives first, the
       data next and the metadata last.

    On a failure the generated catalog files, tools/build_report.json and
    tools/upstream.json are restored, so a retry sees the same change.

    python3 tools/sync.py --probe-only
    python3 tools/sync.py --work ../nbac-canada-work [--force] [--dry-run]

In GitHub Actions it writes `changed=` to $GITHUB_OUTPUT: `false`, `probe`
(from --probe-only: run the rebuild), `metadata` (publish and commit
metadata only) or `true` (publish archives, data and metadata).
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html.parser
import json
import os
import shutil
import subprocess
import sys
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import nbac  # noqa: E402
import build_data  # noqa: E402
from build_data import request, http_date  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
UPSTREAM = ROOT / "tools" / "upstream.json"
REPORT = ROOT / "tools" / "build_report.json"
CATALOG = ROOT / "catalog"
HEADER_KEYS = ("etag", "last_modified", "content_length")


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class _Links(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href") or ""
            if href and "/" not in href and not href.startswith(("?", "#")):
                self.hrefs.append(href)


def parse_listing(text: str) -> list[str]:
    """File names linked from the nginx autoindex page (folders skipped)."""
    p = _Links()
    p.feed(text)
    return sorted(set(p.hrefs))


def classify(names: list[str]) -> dict:
    """Sort the listing into fire-year zips, MRB zips, documents and the rest.
    `problems` lists what needs a person: two zips for one year, two files
    for one document."""
    years: dict[str, list[str]] = {}
    mrb: dict[str, list[str]] = {}
    docs: dict[str, list[str]] = {}
    other = []
    for n in names:
        if m := nbac.YEAR_ZIP.match(n):
            years.setdefault(m[1], []).append(n)
        elif m := nbac.MRB_ZIP.match(n):
            mrb.setdefault(m[2], []).append(n)
        elif key := next((k for k, rx in nbac.DOC_FILES.items() if rx.match(n)), None):
            docs.setdefault(key, []).append(n)
        else:
            other.append(n)
    problems = [f"{len(v)} zips for fire year {k}: {', '.join(v)}" for k, v in years.items() if len(v) > 1]
    problems += [f"{len(v)} {k} MRB zips: {', '.join(v)}" for k, v in mrb.items() if len(v) > 1]
    problems += [f"{len(v)} files for {k}: {', '.join(v)}" for k, v in docs.items() if len(v) > 1]
    return {"years": {k: v[0] for k, v in sorted(years.items())},
            "mrb": {k: v[0] for k, v in sorted(mrb.items())},
            "docs": {k: v[0] for k, v in sorted(docs.items())},
            "other": other, "problems": problems}


def head(name: str) -> dict:
    with request(nbac.LISTING + name, "HEAD") as r:
        h = r.headers
        return {"etag": (h.get("ETag") or "").strip('"') or None,
                "last_modified": http_date(h.get("Last-Modified")),
                "content_length": int(h["Content-Length"]) if h.get("Content-Length") else None}


def probe() -> dict:
    with request(nbac.LISTING) as r:
        names = parse_listing(r.read().decode("utf-8", "replace"))
    c = classify(names)
    tracked = [*c["years"].values(), *c["mrb"].values(), *c["docs"].values()]
    return {**c, "files": {n: head(n) for n in tracked}}


def compare(old: dict, new: dict) -> dict:
    """What moved between the state and a probe."""
    def moved(name_old, name_new):
        if name_old != name_new:
            return True
        a, b = old["files"].get(name_old, {}), new["files"][name_new]
        return any(a.get(k) != b.get(k) for k in HEADER_KEYS)

    years = sorted(int(y) for y, n in new["years"].items()
                   if y not in old["years"] or moved(old["years"][y], n))
    removed = sorted(int(y) for y in old["years"] if y not in new["years"])
    mrb = sorted(r for r, n in new["mrb"].items() if r not in old["mrb"] or moved(old["mrb"][r], n))
    missing = [f"MRB {r}" for r in nbac.MRB_ITEMS if r not in new["mrb"]]
    missing += [f"document {k}" for k in nbac.DOC_FILES if k not in new["docs"]]
    docs = sorted(k for k, n in new["docs"].items() if k not in old["docs"] or moved(old["docs"][k], n))
    return {"years": years, "removed_years": removed, "mrb": mrb, "docs": docs,
            "missing": missing, "problems": new.get("problems", []),
            # The 250 m raster is known and deliberately not mirrored: no notice
            # each time NRCan renames it for a new version.
            "new_other": sorted(n for n in set(new["other"]) - set(old.get("other", []))
                                if not nbac.MRB_250M_ZIP.match(n))}


def output(**kv) -> None:
    gh = os.environ.get("GITHUB_OUTPUT")
    for k, v in kv.items():
        print(f"{k}={v}")
        if gh:
            with open(gh, "a") as f:
                f.write(f"{k}={v}\n")


def multihash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return "1220" + h.hexdigest()


# The hand-written guides; make_catalog.py writes the decade AGENTS.md files.
HAND_WRITTEN = ("AGENTS.md", f"{nbac.POLY}/AGENTS.md", f"{nbac.MRB}/AGENTS.md")


def generated_files() -> list[Path]:
    """Every file tools/make_catalog.py and tools/thumbnail.py write under
    catalog/: what a failed sync rolls back. The hand-written guides and the
    icon are never touched."""
    return sorted(p for p in CATALOG.rglob("*")
                  if p.is_file() and p.relative_to(CATALOG).as_posix() not in HAND_WRITTEN
                  and "_assets" not in p.parts)


# The documents a collection lists as assets, hashed so each can carry a
# file:checksum. The composite (all years in one 1 GB zip) is a link, not an
# asset, so it is never downloaded.
HASHED_DOCS = tuple(k for k in nbac.DOC_FILES if k != "composite")


def hash_docs(state: dict) -> None:
    """Fill in the sha256 of each asset document that has none (new, or
    changed since the last state). The bytes must match the HEAD's size."""
    for key in HASHED_DOCS:
        name = state["docs"].get(key)
        if name is None or state["files"][name].get("sha256"):
            continue
        h, n = hashlib.sha256(), 0
        with request(nbac.LISTING + name) as r:
            for chunk in iter(lambda: r.read(1 << 20), b""):
                h.update(chunk)
                n += len(chunk)
        want = state["files"][name].get("content_length")
        if want is not None and n != want:
            raise SystemExit(f"{name}: downloaded {n} bytes, the listing's HEAD said {want}")
        state["files"][name]["sha256"] = h.hexdigest()
        print(f"hashed {name}")


def year_item(year: int) -> dict:
    return json.loads((CATALOG / nbac.POLY / nbac.item_rel(year)).read_text())


def mrb_data_asset() -> dict:
    """The most-recent-burn collection's `data` asset: a single-file collection."""
    return json.loads((CATALOG / nbac.MRB / "collection.json").read_text())["assets"]["data"]


def download(url: str, dest: Path) -> str | None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        with request(url) as r, dest.open("wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
    except urllib.error.HTTPError as exc:
        if exc.code in (403, 404):
            dest.unlink(missing_ok=True)
            return None
        raise
    return multihash(dest)


def borrow_years(work: Path, years: list[int]) -> None:
    """Make sure <work>/publish holds the published GeoParquet of each year,
    as the catalog records it (the tiles are built from every year)."""
    for y in years:
        rel = f"{nbac.POLY}/{nbac.year_parquet_rel(y)}"
        dest = work / "publish" / rel
        want = year_item(y)["assets"]["data"]["file:checksum"]
        if dest.exists() and multihash(dest) == want:
            continue
        got = download(f"{nbac.PUBLIC}/{rel}", dest)
        if got != want:
            raise SystemExit(f"{rel}: the bucket serves {got}, the catalog records {want}")


def archive_one(stage: Path, rel: str, arel: str, want: str) -> tuple[str | None, Path]:
    """Download the live file at `rel` into stage/<arel>. Returns the live
    checksum when it differs from the record but the archive at `arel`
    already holds the recorded file (an interrupted run of this rebuild)."""
    dest = stage / arel
    live = download(f"{nbac.PUBLIC}/{rel}", dest)
    if live == want:
        return None, dest
    archived = download(f"{nbac.PUBLIC}/{arel}", dest)
    if archived != want or live is None:
        raise SystemExit(
            f"{rel}: the bucket serves {live}, the catalog records {want} and the archive "
            f"{arel} holds {archived}. That is not an interrupted run of this rebuild: "
            "something else wrote to the bucket. Stop and recover by hand.")
    return live, dest


def archive_label(old_label: str, new_label: str, synced: str) -> str:
    """The archive's name: the outgoing VERSION (or MRB date). A replacement
    under the same name gets the date of the sync that published it too."""
    return old_label if old_label != new_label else f"{old_label}-{synced[:10]}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--probe-only", action="store_true")
    ap.add_argument("--work", type=Path, default=ROOT.parent / "nbac-canada-work")
    ap.add_argument("--force", action="store_true", help="rebuild everything even if nothing changed")
    ap.add_argument("--dry-run", action="store_true", help="report and stop before building")
    ap.add_argument("--memory", default="8GB", help="DuckDB memory limit")
    ap.add_argument("--init", action="store_true",
                    help="write the first tools/upstream.json from a probe (none may exist)")
    args = ap.parse_args()
    if args.init:
        if UPSTREAM.exists():
            raise SystemExit(f"{UPSTREAM} exists; --init writes only the first state")
        state = probe()
        if state["problems"]:
            raise SystemExit("\n".join(state["problems"]))
        state.pop("problems")
        stamp = now()
        state.update(checked=stamp, synced=stamp, data_synced=stamp)
        hash_docs(state)
        UPSTREAM.write_text(json.dumps(state, indent=1) + "\n")
        print(f"wrote {UPSTREAM}; build with tools/build_data.py, which records the sha256s")
        return 0
    if args.probe_only or args.dry_run:
        return sync_once(args)  # writes nothing
    with build_data.locked(args.work.resolve(), REPORT):
        return sync_once(args)


def sync_once(args) -> int:
    old = json.loads(UPSTREAM.read_text())
    new = probe()
    diff = compare(old, new)
    print(json.dumps(diff, indent=1))
    if diff["new_other"]:
        print("notice: new files in the listing that this mirror does not track: "
              + ", ".join(diff["new_other"]))
    if diff["removed_years"] or diff["missing"] or diff["problems"]:
        for y in diff["removed_years"]:
            print(f"fire year {y} is no longer in the listing", file=sys.stderr)
        for m in diff["missing"]:
            print(f"{m} is no longer in the listing", file=sys.stderr)
        for p in diff["problems"]:
            print(p, file=sys.stderr)
        print("A person must review this before the mirror changes. Nothing was built.",
              file=sys.stderr)
        output(changed="false")
        return 2
    data = bool(diff["years"] or diff["mrb"] or args.force)
    if args.probe_only:
        output(changed="probe" if data or diff["docs"] else "false")
        return 0
    if not data and not diff["docs"]:
        print("upstream unchanged; nothing to do")
        output(changed="false")
        return 0
    if args.dry_run:
        print("dry run: would " + (f"rebuild years {diff['years']} and rasters {diff['mrb']}"
                                   if data else f"refresh the metadata for {diff['docs']}"))
        output(changed="false")
        return 0
    stamp = now()
    for name, h in new["files"].items():
        prev = old["files"].get(name, {})
        if prev.get("sha256") and all(prev.get(k) == h.get(k) for k in HEADER_KEYS):
            h["sha256"] = prev["sha256"]
    new.update(checked=stamp, synced=stamp,
               data_synced=old.get("data_synced", old.get("synced")))
    hash_docs(new)
    new.pop("problems", None)
    return run(args, old, new, diff, stamp)


def run(args, old: dict, new: dict, diff: dict, stamp: str) -> int:
    work = args.work.resolve()
    # Stage dirs hold only this run's files: an earlier run's must never be
    # uploaded after a metadata-only or failed run.
    for d in (work / "stage-archive", work / "stage-data"):
        if d.exists():
            shutil.rmtree(d)
    report_now = json.loads(REPORT.read_text())
    dirty = [f"{k}" for k, r in [*report_now["years"].items(), *report_now["mrb"].items()]
             if old["files"].get(r["source"]["name"], {}).get("sha256") != r["source"]["sha256"]]
    if dirty:
        raise SystemExit("tools/build_report.json describes source files that were never "
                         f"published (a hand build?): {', '.join(dirty)}. Restore it (git checkout "
                         "tools/build_report.json) and rerun.")
    saved = {p: p.read_text() for p in (REPORT, UPSTREAM)}
    snapshot = {p: p.read_bytes() for p in generated_files()}
    try:
        if not (diff["years"] or diff["mrb"] or args.force):
            print(f"documents changed ({', '.join(diff['docs'])}); refreshing the metadata")
            UPSTREAM.write_text(json.dumps(new, indent=1) + "\n")
            subprocess.run([sys.executable, str(ROOT / "tools" / "make_catalog.py")], check=True)
            output(changed="metadata")
            return 0
        return rebuild(args, work, old, new, diff, stamp, report_now)
    except BaseException:
        for path, text in saved.items():
            path.write_text(text)
        for path in generated_files():
            if path not in snapshot:
                path.unlink()
        for path, data in snapshot.items():
            if not path.exists() or path.read_bytes() != data:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
        print("sync failed: the generated catalog files, tools/build_report.json and "
              "tools/upstream.json restored", file=sys.stderr)
        raise


def rebuild(args, work: Path, old: dict, new: dict, diff: dict, stamp: str,
            old_report: dict) -> int:
    all_years = sorted(int(y) for y in new["years"])
    years = all_years if args.force else diff["years"]
    mrb = sorted(nbac.MRB_ITEMS) if args.force else diff["mrb"]
    # The new names must be in the state before the build reads it.
    UPSTREAM.write_text(json.dumps(new, indent=1) + "\n")
    known = [y for y in all_years if str(y) in old_report["years"] and y not in years]
    borrow_years(work, known)
    build_data.build(work, years, mrb, tiles=bool(years), memory=args.memory, fresh=True)
    report = json.loads(REPORT.read_text())
    for y in years:
        src = report["years"][str(y)]["source"]
        new["files"][src["name"]]["sha256"] = src["sha256"]
    for r in mrb:
        src = report["mrb"][r]["source"]
        new["files"][src["name"]]["sha256"] = src["sha256"]

    def same(kind, key, hkey):
        a, b = old_report[kind].get(key), report[kind][key]
        return a is not None and a[hkey] == b[hkey] and a["source"]["sha256"] == b["source"]["sha256"]

    changed_years = [y for y in years if not same("years", str(y), "row_hash")]
    changed_mrb = [r for r in mrb if not same("mrb", r, "pixel_hash")]
    for y in years:
        if y not in changed_years:
            report["years"][str(y)] = old_report["years"][str(y)]
    for r in mrb:
        if r not in changed_mrb:
            report["mrb"][r] = old_report["mrb"][r]
    if not changed_years:
        report["pmtiles"] = old_report["pmtiles"]
    if nbac.MRB_OVERVIEW_RES not in changed_mrb and "overview" in old_report:
        report["overview"] = old_report["overview"]
    REPORT.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n")
    if not changed_years and not changed_mrb:
        print("rebuilt, same content; recording the check, metadata only")
        UPSTREAM.write_text(json.dumps(new, indent=1) + "\n")
        subprocess.run([sys.executable, str(ROOT / "tools" / "make_catalog.py")], check=True)
        output(changed="metadata")
        return 0

    new["data_synced"] = stamp
    UPSTREAM.write_text(json.dumps(new, indent=1) + "\n")
    stage, data_stage = work / "stage-archive", work / "stage-data"
    publish = work / "publish"
    archive_args, resumes = [], []
    for y in changed_years:
        if str(y) not in old_report["years"]:
            continue  # a new fire year has nothing to archive
        o, n = old_report["years"][str(y)], report["years"][str(y)]
        label = archive_label(f"{o['release']}_{o['version_date']}",
                              f"{n['release']}_{n['version_date']}", old["data_synced"])
        rel = f"{nbac.POLY}/{nbac.year_parquet_rel(y)}"
        arel = f"{nbac.POLY}/versions/{y}/{label}.parquet"
        live, path = archive_one(stage, rel, arel, year_item(y)["assets"]["data"]["file:checksum"])
        if live:
            resumes.append((rel, live))
        archive_args += ["--archive", f"year:{y}:{label}:{path}"]
    for r in changed_mrb:
        if r not in old_report["mrb"]:
            continue
        label = archive_label(old_report["mrb"][r]["version_date"], report["mrb"][r]["version_date"],
                              old["data_synced"])
        rel = f"{nbac.MRB}/{nbac.mrb_cog_rel(r)}"
        arel = f"{nbac.MRB}/versions/{label}/{nbac.mrb_cog_rel(r)}"
        live, path = archive_one(stage, rel, arel, mrb_data_asset()["file:checksum"])
        if live:
            resumes.append((rel, live))
        archive_args += ["--archive", f"mrb:{r}:{label}:{path}"]
    # stage-data holds exactly the files this run publishes, and the catalog
    # measures only those: every other asset keeps its recorded size and
    # checksum, whatever publish/ holds (a stale local copy, or tiles rebuilt
    # from unchanged years).
    files = [f"{nbac.POLY}/{nbac.year_parquet_rel(y)}" for y in changed_years]
    files += [f"{nbac.MRB}/{nbac.mrb_cog_rel(r)}" for r in changed_mrb]
    if changed_years:
        files.append(f"{nbac.POLY}/{nbac.POLY}.pmtiles")
    if nbac.MRB_OVERVIEW_RES in changed_mrb:
        files.append(f"{nbac.MRB}/overview.tif")
    for rel in files:
        dest = data_stage / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        os.link(publish / rel, dest)
    catalog = [sys.executable, str(ROOT / "tools" / "make_catalog.py"), "--data-dir", str(data_stage)]
    subprocess.run(catalog + archive_args, check=True)
    for rel, live in resumes:
        mine = multihash(publish / rel)
        if mine != live:
            raise SystemExit(f"{rel}: the bucket serves {live} but this run built {mine}: "
                             "something else wrote to the bucket. Stop and recover by hand.")
        print(f"{rel}: resuming an interrupted publication of this rebuild")
    thumbs = ([nbac.POLY] if changed_years else []) + ([nbac.MRB] if nbac.MRB_OVERVIEW_RES in changed_mrb else [])
    if thumbs:
        t = subprocess.run([sys.executable, str(ROOT / "tools" / "thumbnail.py"),
                            "--data-dir", str(data_stage), "--only", ",".join(thumbs)])
        if t.returncode != 0:
            print("thumbnail render failed or no server; the previous thumbnails stay")
    subprocess.run(catalog, check=True)
    # The new item indexes go to publish/ too, so the documented queries can
    # read them there beside the borrowed years.
    for c in [nbac.POLY]:  # most-recent-burn is a single-file collection: no items
        rel = f"{c}/items.parquet"
        (publish / rel).parent.mkdir(parents=True, exist_ok=True)
        (publish / rel).unlink(missing_ok=True)
        os.link(data_stage / rel, publish / rel)
    print(f"staged years {changed_years} and rasters {changed_mrb}: archives in {stage}, "
          f"new files in {data_stage}")
    output(changed="true", years=",".join(map(str, changed_years)), mrb=",".join(changed_mrb))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
