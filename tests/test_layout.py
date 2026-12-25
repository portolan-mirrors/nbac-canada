#!/usr/bin/env python3
"""Layout, item-mirror, licence and style gates.

1. The root links exactly the collections in tools/nbac.py.
2. Every collection that has items (linked directly, or through the decade
   subcatalogs of burned-areas) MUST publish `items.parquet` with role
   `collection-mirror` (PORTO-FMT-040, PORTO-FMT-041), and every item link
   must have its JSON on disk. A single-file collection (one collection-level
   `data` asset and no items, PORTO-CORE-017) is exempt: most-recent-burn is
   one.
3. burned-areas has one item per fire year in tools/upstream.json, in the
   decade subcatalog the year belongs to, and declares its hive partitions
   (partition:scheme, keys, glob). most-recent-burn is a single-file
   collection: its `data` asset is the 30 m COG (no item, no items.parquet,
   no 250 m raster: portolan-mirrors/nbac-canada#1), its `source` asset is
   the zip the build report converted, and it has an overview with the
   visual and overview roles.
4. Every catalog, collection and item carries OGL-Canada-2.0, the licence
   link and the via link to the CWFIS folder.
5. The PMTiles link has layers, exactly one style is default, every style
   reads the collection's PMTiles and its layer, every `match` label exists
   in the data (tools/build_report.json) and every populated value has a
   branch, and every class of the fire-year step holds a year (the legend
   rule).
6. Every data, source, archive, visual, style and thumbnail asset has
   file:size and file:checksum (PTL-AST-003). Styles and thumbnails must
   match the file in git; source assets must match the build report; with
   LAYOUT_DATA_DIR=<publish dir> every live data file is checked too; with
   LAYOUT_PARTIAL=1 as well, only the files that directory holds (a sync's
   stage-data).

    python3 tests/test_layout.py
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import nbac  # noqa: E402

CAT = ROOT / "catalog"
COG = "image/tiff; application=geotiff; profile=cloud-optimized"
failures: list[str] = []


def fail(msg: str) -> None:
    failures.append(msg)
    print(f"FAIL  {msg}")


def load(p: Path) -> dict:
    return json.loads(p.read_text())


def multihash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return "1220" + h.hexdigest()


report = load(ROOT / "tools" / "build_report.json")
up = load(ROOT / "tools" / "upstream.json")
DATA_DIR = Path(os.environ["LAYOUT_DATA_DIR"]).resolve() if os.environ.get("LAYOUT_DATA_DIR") else None
# A sync stages only the files it rebuilt: with LAYOUT_PARTIAL=1 a live file
# absent from LAYOUT_DATA_DIR is not checked (it keeps its recorded size and
# checksum), and every file present must match.
PARTIAL = os.environ.get("LAYOUT_PARTIAL") == "1"
SOURCES = {r["source"]["name"]: r["source"] for r in [*report["years"].values(), *report["mrb"].values()]}
FILE_ROLES = {"data", "source", "archive", "visual", "style", "thumbnail", "collection-mirror", "overview"}
LIVE = {"data", "visual", "collection-mirror"}


def check_common(obj: dict, where: str, lic: str | None) -> None:
    if lic != nbac.LICENSE_ID:
        fail(f"{where}: license {lic!r}, expected {nbac.LICENSE_ID}")
    pairs = {(link["rel"], link["href"]) for link in obj["links"]}
    if ("license", nbac.LICENSE_URL) not in pairs:
        fail(f"{where}: no license link")
    if ("via", nbac.LISTING) not in pairs:
        fail(f"{where}: no via link to the CWFIS folder")


def check_files(assets: dict, where: str, base: Path, publish_rel: Path | None) -> None:
    """`base` is the folder of the JSON in catalog/; `publish_rel` the same
    folder relative to the publish dir (for LAYOUT_DATA_DIR)."""
    for key, a in assets.items():
        roles = set(a.get("roles", []))
        if not roles & FILE_ROLES:
            continue
        for f in ("file:size", "file:checksum"):
            if f not in a:
                fail(f"{where}: asset {key} has no {f}")
        href = a["href"]
        if "source" in roles:
            if roles != {"source"}:
                fail(f"{where}: source asset {key} also has roles {sorted(roles - {'source'})}")
            if not href.startswith(nbac.LISTING):
                fail(f"{where}: source asset {key} is not in the CWFIS folder: {href}")
            src = SOURCES.get(Path(href).name)
            if src is None:
                if key == "source":
                    fail(f"{where}: source asset {key} names {Path(href).name}, which the build "
                         "report never converted (rerun tools/make_catalog.py)")
            elif (a.get("file:checksum") != "1220" + src["sha256"]
                  or a.get("file:size") != src["size"]):
                fail(f"{where}: source asset {key} differs from the file the build converted")
            continue
        if "metadata" in roles and href.startswith(nbac.LISTING):
            continue
        if "://" in href or href.startswith("/"):
            fail(f"{where}: asset {key} href {href!r} is not relative")
            continue
        local = (base / href).resolve()
        if local.is_file():  # in git: styles, thumbnails
            if a.get("file:size") != local.stat().st_size or a.get("file:checksum") != multihash(local):
                fail(f"{where}: asset {key} file:size/file:checksum do not match {href}")
        elif DATA_DIR and publish_rel is not None and roles & LIVE:
            built = (DATA_DIR / publish_rel / href).resolve()
            if not built.is_file():
                if not PARTIAL:
                    fail(f"{where}: asset {key} ({href}) is missing from the local build")
            elif a.get("file:size") != built.stat().st_size or a.get("file:checksum") != multihash(built):
                fail(f"{where}: asset {key} does not match the local build")


def items_of(path: Path, coll: dict) -> list[Path]:
    """Item JSON paths under a collection, through any subcatalogs."""
    out = []
    for link in coll["links"]:
        target = (path.parent / link["href"]).resolve()
        if link["rel"] == "item":
            out.append(target)
        elif link["rel"] == "child":
            if not target.exists():
                fail(f"{path}: child link {link['href']} has no file")
                continue
            out += items_of(target, load(target))
    return out


root = load(CAT / "catalog.json")
check_common(root, "catalog.json", nbac.LICENSE_ID)
children = sorted((CAT / link["href"]).resolve() for link in root["links"] if link["rel"] == "child")
expected = sorted((CAT / c / "collection.json").resolve() for c in nbac.COLLECTION_IDS)
if children != expected:
    fail(f"root child links {children} are not exactly {expected}")

for cid in nbac.COLLECTION_IDS:
    path = CAT / cid / "collection.json"
    coll = load(path)
    if coll["id"] != cid:
        fail(f"{path}: id {coll['id']!r}")
    check_common(coll, cid, coll.get("license"))
    assets = coll["assets"]
    check_files(assets, cid, path.parent, Path(cid))
    items = items_of(path, coll)
    data = [k for k, a in assets.items() if "data" in a.get("roles", [])]
    if items:
        mirror = [a for a in assets.values() if "collection-mirror" in a.get("roles", [])
                  and a["href"] == "./items.parquet"]
        if not mirror:
            fail(f"{cid}: has {len(items)} items but no items.parquet collection-mirror asset")
        if data:
            fail(f"{cid}: has items and collection-level data assets {data}")
    elif data != ["data"]:
        fail(f"{cid}: single-file collection needs exactly one collection-level data asset, has {data}")
    if "thumbnail" not in assets:
        fail(f"{cid}: no thumbnail asset")
    for ip in items:
        if not ip.exists():
            fail(f"{cid}: item {ip} has no file")
            continue
        item = load(ip)
        where = f"{cid}/{item['id']}"
        if ip.parent.name != item["id"] or ip.stem != item["id"]:
            fail(f"{where}: item JSON is not <id>/<id>.json")
        check_common(item, where, item["properties"].get("license"))
        check_files(item["assets"], where, ip.parent, ip.parent.relative_to(CAT))
        # Each item's source is the zip its own report entry converted, not
        # merely one the report knows.
        iid = item["id"]
        own = report["years"].get(iid.removeprefix("nbac-"))
        src_href = item["assets"].get("source", {}).get("href", "")
        if own is None:
            fail(f"{where}: no build report entry for this item")
        elif Path(src_href).name != own["source"]["name"]:
            fail(f"{where}: source asset {Path(src_href).name} is not the zip the build report "
                 f"converted for it ({own['source']['name']})")
        if "data" not in item["assets"] or "source" not in item["assets"]:
            fail(f"{where}: needs a data and a source asset")
    ids = sorted(load(p)["id"] for p in items if p.exists())

    if cid == nbac.MRB:
        if ids:
            fail(f"{cid}: a single-file collection has no items, found {ids}")
        if any(a["href"].endswith("items.parquet") for a in assets.values()):
            fail(f"{cid}: a single-file collection has no items.parquet")
        if list(nbac.MRB_ITEMS) != [nbac.MRB_RES]:
            fail(f"{cid}: mirrors {list(nbac.MRB_ITEMS)}, not only {nbac.MRB_RES}")
        d = assets.get("data", {})
        if d.get("type") != COG or d.get("href") != f"./{nbac.mrb_cog_rel(nbac.MRB_RES)}":
            fail(f"{cid}: data asset must be the {nbac.MRB_RES} COG beside collection.json")
        src = Path(assets.get("source", {}).get("href", "")).name
        if src != report["mrb"][nbac.MRB_RES]["source"]["name"]:
            fail(f"{cid}: source asset {src} is not the zip the build report converted")
        if any(p.name.startswith("nbac-mrb-") for p in path.parent.iterdir()):
            fail(f"{cid}: an item directory of the old layout is left")
        ov = assets.get("overview", {})
        if set(ov.get("roles", [])) != {"visual", "overview"} or ov.get("type") != COG:
            fail(f"{cid}: overview asset must be a COG with the visual and overview roles")
        print(f"ok    {cid}")
        continue

    # burned-areas
    years = sorted(int(y) for y in up["years"])
    want = sorted(nbac.year_item_id(y) for y in years)
    if ids != want:
        fail(f"{cid}: items {ids} are not one per fire year {want}")
    for y in years:
        p = CAT / cid / nbac.item_rel(y)
        if p.exists() and load(p)["assets"]["data"]["href"] != f"../../{nbac.year_parquet_rel(y)}":
            fail(f"{cid}/{y}: data href is not the year's hive partition")
    if (coll.get("partition:scheme") != "hive" or [k.get("name") for k in coll.get("partition:keys", [])] != ["YEAR"]
            or coll.get("partition:glob") != f"{nbac.BUCKET_PREFIX}/{cid}/YEAR=*/*.parquet"):
        fail(f"{cid}: partition fields do not describe the YEAR=*/ hive layout")
    pm = [link for link in coll["links"] if link["rel"] == "pmtiles"]
    if len(pm) != 1 or pm[0].get("pmtiles:layers") != [nbac.LAYER]:
        fail(f"{cid}: needs one pmtiles link with pmtiles:layers [{nbac.LAYER}]")
    styles = {k: a for k, a in assets.items() if "style" in a.get("roles", [])}
    if len([k for k, a in styles.items() if "default" in a["roles"]]) != 1:
        fail(f"{cid}: needs exactly one default style")
    present: dict[str, set] = {}
    for r in report["years"].values():
        for col, counts in r["values"].items():
            present.setdefault(col, set()).update(v for v in counts if v != "None")
    for key, a in styles.items():
        style = load(path.parent / a["href"])
        for name, src in style["sources"].items():
            if src.get("url") != f"pmtiles://../{cid}.pmtiles":
                fail(f"{cid}/{key}: source {name} url {src.get('url')}")
        for layer in style["layers"]:
            if layer.get("source-layer") != nbac.LAYER:
                fail(f"{cid}/{key}: layer {layer['id']} reads {layer.get('source-layer')!r}")
            expr = layer.get("paint", {}).get("fill-color")
            if not isinstance(expr, list):
                continue
            if expr[0] == "match":
                col = expr[1][1]
                labels = set(expr[2:-1:2])
                for lb in sorted(labels - present.get(col, set())):
                    fail(f"{cid}/{key}: legend lists {lb!r}, which {col} does not hold")
                for lb in sorted(present.get(col, set()) - labels):
                    fail(f"{cid}/{key}: {col} value {lb!r} has no colour")
            elif expr[0] == "step":
                bounds = [-10**9] + expr[3::2] + [10**9]
                for lo, hi in zip(bounds, bounds[1:]):
                    if not any(lo <= y < hi for y in years):
                        fail(f"{cid}/{key}: step class [{lo}, {hi}) holds no fire year")
    print(f"ok    {cid}")

for dec_cat in sorted((CAT / nbac.POLY).glob("*/catalog.json")):
    check_common(load(dec_cat), str(dec_cat.relative_to(CAT)), nbac.LICENSE_ID)
    for doc in ("README.md", "AGENTS.md"):
        if not (dec_cat.parent / doc).exists():
            fail(f"{dec_cat.parent.relative_to(CAT)}: no {doc}")

if failures:
    raise SystemExit(1)
print("layout, item-mirror, licence and style gates passed")
