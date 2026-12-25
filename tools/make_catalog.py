#!/usr/bin/env python3
"""Write the STAC metadata, styles and READMEs under catalog/.

    python3 tools/make_catalog.py [--data-dir ../nbac-canada-work/publish]
                                  [--archive KIND:KEY:LABEL:PATH ...]

Inputs:
  tools/nbac.py             facts about NBAC, styles, citation
  tools/fields.json         NRCan's attribute definitions (tools/fields.py)
  tools/upstream.json       what the last sync saw in the CWFIS listing
  tools/build_report.json   what the last build measured
  <data-dir>/...            the built files, for file:size and file:checksum,
                            and where both items.parquet files are written.
                            A file missing there keeps the size and checksum
                            already in the JSON. Without --data-dir nothing is
                            measured and items.parquet is not rewritten.
  --archive                 an earlier version tools/sync.py staged:
                            year:<Y>:<label>:<path> or mrb:<res>:<label>:<path>.

Generated, never hand-edited: every catalog.json, collection.json and item
JSON, every styles/*.json, every README.md, and the AGENTS.md of the decade
subcatalogs. The root and collection AGENTS.md files are hand-written and
this script never touches them. Running it twice changes nothing.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import nbac  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CAT = ROOT / "catalog"
PUBLIC, REPO, HOSTING = nbac.PUBLIC, nbac.REPO, nbac.HOSTING
BROWSER = "https://browser.portolan-sdi.org/#/external/"
SCHEMA = "https://schemas.portolan-sdi.org/portolan/v0.3.0/schema.json"
FILE_EXT = "https://stac-extensions.github.io/file/v2.1.0/schema.json"
TABLE_EXT = "https://stac-extensions.github.io/table/v1.2.0/schema.json"
WEBMAP_EXT = "https://stac-extensions.github.io/web-map-links/v1.3.0/schema.json"
SCI_EXT = "https://stac-extensions.github.io/scientific/v1.0.0/schema.json"
PROJ_EXT = "https://stac-extensions.github.io/projection/v2.0.0/schema.json"
RASTER_EXT = "https://stac-extensions.github.io/raster/v2.0.0/schema.json"
RENDER_EXT = "https://stac-extensions.github.io/render/v2.0.0/schema.json"
PARTITION_EXT = "https://schemas.portolan-sdi.org/incubating/partition/v1.0.0/schema.json"
COG_TYPE = "image/tiff; application=geotiff; profile=cloud-optimized"
PARQUET = "application/vnd.apache.parquet"
ROOT_TITLE = "National Burned Area Composite (NBAC), Canada"
POLY_TITLE = "NBAC burned area polygons, one partition per fire year"
MRB_TITLE = "NBAC Most Recent Burn rasters (30 m and 250 m)"
VIA_TITLE = "CWFIS download folder for NBAC (original source)"

PROVIDERS = [
    {"name": nbac.PRODUCER,
     "description": "Compiles NBAC each year from provincial, territorial and Parks Canada "
                    "agency perimeters and its own satellite mapping, and publishes it through "
                    "the Canadian Wildland Fire Information System (CWFIS) under the Open "
                    "Government Licence - Canada.",
     "roles": ["producer", "licensor"], "url": nbac.CWFIS},
    {"name": "Portolan Mirrors",
     "description": "Converts the CWFIS zips to GeoParquet, PMTiles and cloud-optimized "
                    "GeoTIFF with the attributes unchanged, writes the documentation, styles "
                    "and thumbnails, and hosts the mirror on Source Cooperative.",
     "roles": ["processor", "host"], "url": REPO, "email": nbac.CONTACT},
]
KEYWORDS = ["wildfire", "forest fire", "burned area", "fire perimeters", "fire history",
            "Canada", "NBAC", "CWFIS", "Natural Resources Canada", "Canadian Forest Service",
            "FireMARS"]


# --- helpers -------------------------------------------------------------------------
def multihash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return "1220" + h.hexdigest()


def file_info(path: Path) -> dict:
    return {"file:size": path.stat().st_size, "file:checksum": multihash(path)}


def measured(data_dir: Path | None, rel: str, old: dict, what: str) -> dict:
    """Size and checksum of a data file: measured when the build dir holds
    it, else kept from the JSON."""
    if data_dir is not None and (data_dir / rel).exists():
        return file_info(data_dir / rel)
    if "file:checksum" not in old:
        raise SystemExit(f"{what}: no file at {rel} and no checksum in the JSON; pass --data-dir")
    return {k: old[k] for k in ("file:size", "file:checksum")}


def browser(url: str) -> str:
    return BROWSER + url.removeprefix("https://")


def nav_links(json_url: str, title: str) -> list[dict]:
    return [
        {"rel": "alternate", "href": browser(json_url), "type": "text/html",
         "title": f"{title} in the Portolan data browser"},
        {"rel": "vcs", "href": REPO, "type": "text/html", "title": "Source repository"},
        {"rel": "issues", "href": REPO + "/issues", "type": "text/html", "title": "Issue tracker"},
        {"rel": "about", "href": HOSTING, "type": "text/html",
         "title": "Hosting page on Source Cooperative"},
    ]


def nav_line(json_url: str) -> str:
    return (f"[Open in data browser]({browser(json_url)}) · [Source repository]({REPO}) · "
            f"[Report a problem]({REPO}/issues) · [Hosting repository]({HOSTING})")


def dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, indent=2, ensure_ascii=False) + "\n"
    if not path.exists() or path.read_text() != text:
        path.write_text(text)


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.read_text() != text:
        path.write_text(text)


def load(path: Path) -> dict:
    return json.loads(path.read_text()) if path.exists() else {}


def upstream_asset(name: str, up: dict, title: str, media: str, roles: list[str],
                   desc: str, sha256: str | None = None) -> dict:
    f = up["files"][name]
    a = {"href": nbac.LISTING + name, "type": media, "title": title, "description": desc,
         "roles": roles}
    if f.get("content_length") is not None:
        a["file:size"] = f["content_length"]
    sha = sha256 or f.get("sha256")
    if sha:
        a["file:checksum"] = "1220" + sha
    return a


def sci_fields() -> dict:
    return {"sci:citation": nbac.CITATION, "sci:publications": nbac.PUBLICATIONS}


def bbox_polygon(b: list[float]) -> dict:
    return {"type": "Polygon", "coordinates": [[[b[0], b[1]], [b[2], b[1]], [b[2], b[3]],
                                                [b[0], b[3]], [b[0], b[1]]]]}


def union(boxes: list[list[float]]) -> list[float]:
    return [min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes)]


def year_interval(y0: int, y1: int) -> list[str]:
    return [f"{y0}-01-01T00:00:00Z", f"{y1}-12-31T23:59:59Z"]


def doc_assets(up: dict, keys: list[str]) -> dict:
    """The NRCan documents a collection carries, linked where CWFIS serves them."""
    meta = {
        "metadata": ("NBAC metadata record (ISO 19115 NAP, PDF export) at CWFIS",
                     "application/pdf", ["metadata"],
                     "NRCan's metadata for the NBAC polygons: description, licence, citation, "
                     "the R1/R2/R3 release notes and references."),
        "mrb-metadata": ("NBAC Most Recent Burn metadata record (ISO 19115 NAP, PDF export) at "
                         "CWFIS", "application/pdf", ["metadata"],
                         "NRCan's metadata for the Most Recent Burn rasters."),
        "readme": ("README_NBAC_Dataset.txt at CWFIS", "text/plain", ["metadata"],
                   "NRCan's note on the folder: where the catalogue page and the metadata are."),
        "mrb-readme": ("README_NBAC_MRB_Dataset.txt at CWFIS", "text/plain", ["metadata"],
                       "NRCan's note on the Most Recent Burn files."),
        "summary-stats": ("NBAC summary statistics workbook (XLSX) at CWFIS",
                          "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                          ["metadata"], "NRCan's own tables of area burned by year and region."),
    }
    out = {}
    for k in keys:
        if k in up["docs"]:
            title, media, roles, desc = meta[k]
            out[k] = upstream_asset(up["docs"][k], up, title, media, roles, desc)
    return out


def archive_assets(old_assets: dict, archives: dict, media: str, href_of) -> dict:
    """Earlier versions: kept from the previous JSON, plus the ones tools/sync.py
    archived in this run (archives[label] = path). Never removed."""
    out = {k: a for k, a in old_assets.items() if k.startswith("version-")}
    for label, path in archives.items():
        info = file_info(path)
        name = f"version-{label}"
        prev = out.get(name)
        if prev and prev.get("file:checksum") != info["file:checksum"]:
            raise SystemExit(f"{name} already records a different file")
        out[name] = {"href": href_of(label), "type": media,
                     "title": f"Earlier version {label}, replaced by a later NRCan release",
                     "description": "The file this mirror served before a sync replaced it. "
                                    "Never overwritten.",
                     "roles": ["archive"], **info}
    return out


def thumb_asset(cdir: Path, title: str) -> dict:
    if not (cdir / "thumbnail.png").exists():
        return {}
    return {"thumbnail": {"href": "./thumbnail.png", "type": "image/png",
                          "title": f"{title}: default view over a light basemap",
                          "description": "Rendered by tools/thumbnail.py from the published data.",
                          "roles": ["thumbnail"], **file_info(cdir / "thumbnail.png")}}


def write_items_parquet(items: list[dict], dest: Path) -> None:
    """items.parquet (stac-geoparquet) from the item JSON, with absolute hrefs so
    the rows resolve wherever the file is read from."""
    import stac_geoparquet.arrow
    rows = []
    for it in items:
        it = copy.deepcopy(it)
        self_url = next(link["href"] for link in it["links"] if link["rel"] == "self")
        for obj in [*it["assets"].values(), *it["links"]]:
            obj["href"] = urllib.parse.urljoin(self_url, obj["href"])
        rows.append(it)
    table = stac_geoparquet.arrow.parse_stac_items_to_arrow(rows).read_all()
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".parquet.tmp")
    stac_geoparquet.arrow.to_parquet(table, tmp)
    tmp.replace(dest)


# --- styles --------------------------------------------------------------------------
def vector_style(sid: str, name: str, desc: str, layers: list[dict]) -> dict:
    return {"version": 8, "name": name,
            "metadata": {"portolan:collection": nbac.POLY, "description": desc},
            "sources": {nbac.POLY: {"type": "vector", "url": f"pmtiles://../{nbac.POLY}.pmtiles",
                                    "attribution": "NBAC, Natural Resources Canada (OGL-Canada)"}},
            "layers": [{"source": nbac.POLY, "source-layer": nbac.LAYER, **layer}
                       for layer in layers]}


def polygon_styles() -> list[tuple[str, str, str, dict, bool]]:
    step = ["step", ["get", "YEAR"], nbac.YEAR_STEPS[0][1]]
    for lo, colour in nbac.YEAR_STEPS[1:]:
        step += [lo, colour]
    cause = ["match", ["get", "FIRECAUS"]]
    for v, colour in nbac.CAUSE_COLOURS:
        cause += [v, colour]
    cause.append("#cccccc")
    basrc = ["match", ["get", "BASRC"]]
    for v, colour in nbac.BASRC_COLOURS:
        basrc += [v, colour]
    basrc.append("#cccccc")

    def layers(sid, colour, line):
        return [{"id": sid, "type": "fill", "paint": {"fill-color": colour, "fill-opacity": 0.8}},
                {"id": f"{sid}-outline", "type": "line", "minzoom": 7,
                 "paint": {"line-color": line, "line-width": 0.5}}]
    y_desc = ("Fire year (`YEAR`) by decade, from pale yellow (1970s) to dark red (2020s). "
              "Newer fires are drawn on top of older ones where perimeters overlap.")
    c_desc = ("Ignition source recorded by the agency (`FIRECAUS`): natural (most often "
              "lightning), human, undetermined, and the 'Undefined' value some years hold.")
    b_desc = ("Burned area product the perimeter comes from (`BASRC`): NRCan's MAFiMS, C2C and "
              "TFMS satellite mapping, or a provincial, territorial or Parks Canada agency.")
    return [
        ("fire-year", "Fire year by decade", y_desc,
         vector_style("fire-year", "NBAC: fire year by decade", y_desc,
                      layers("fire-year", step, "#7f0000")), True),
        ("fire-cause", "Fire cause", c_desc,
         vector_style("fire-cause", "NBAC: fire cause", c_desc,
                      layers("fire-cause", cause, "#333333")), False),
        ("mapping-source", "Mapping source", b_desc,
         vector_style("mapping-source", "NBAC: burned area mapping source", b_desc,
                      layers("mapping-source", basrc, "#333333")), False),
    ]


def style_assets(cdir: Path) -> dict:
    out = {}
    for sid, title, desc, obj, default in polygon_styles():
        path = cdir / "styles" / f"{sid}.json"
        dump(path, obj)
        out[f"style-{sid}"] = {"href": f"./styles/{sid}.json",
                               "type": "application/vnd.mapbox.style+json",
                               "title": title, "description": desc,
                               "roles": ["style", "default"] if default else ["style"],
                               **file_info(path)}
    return out


def mrb_style_assets(cdir: Path) -> dict:
    """The default raster style: the RGBA overview COG (one colour per decade
    of the most recent burn). MapLibre reads it through maplibre-cog-protocol,
    which needs an absolute cog:// URL."""
    legend = ", ".join(f"{lo}s {c}" for lo, c in nbac.MRB_DECADES)
    desc = (f"Decade of the most recent burn from the RGBA overview (Web Mercator, about 1.2 km) ({legend}); "
            "transparent where NBAC maps no fire. Needs maplibre-cog-protocol for cog:// sources.")
    obj = {
        "version": 8, "name": "Most recent burn by decade",
        "metadata": {"portolan:collection": nbac.MRB, "description": desc},
        "sources": {"most-recent-burn": {
            "type": "raster", "tileSize": 256,
            "url": f"cog://{PUBLIC}/{nbac.MRB}/overview.tif", "attribution": nbac.ATTRIBUTION}},
        "layers": [{"id": "most-recent-burn", "type": "raster", "source": "most-recent-burn",
                    "paint": {"raster-resampling": "nearest", "raster-opacity": 0.9}}],
    }
    path = cdir / "styles" / "decade.json"
    dump(path, obj)
    return {"style-decade": {"href": "./styles/decade.json",
                             "type": "application/vnd.mapbox.style+json",
                             "title": "Most recent burn by decade", "description": desc,
                             "roles": ["style", "default"], **file_info(path)}}


# --- columns -------------------------------------------------------------------------
TYPE_MAP = {"VARCHAR": "string", "BIGINT": "int64", "INTEGER": "int32", "DOUBLE": "float64",
            "DATE": "date"}
NOTES = {
    "YEAR": " Stored as a whole number (int32); the shapefile holds it as a double. Also the "
            "hive partition key (`YEAR=<year>/`).",
    "NFIREID": " Stored as int32; the shapefile holds it as a double. Not unique on its own: a "
               "fire that crosses a boundary has one row per jurisdiction with the same NFIREID.",
    "SEV_UNCHD": " Percent of the polygon, 0 to 100. -9999 where severity was not mapped "
                 "(every R1 and R2 year, and some R3 fires).",
    "SEV_LOW": " Percent, 0 to 100; -9999 where severity was not mapped.",
    "SEV_MOD": " Percent, 0 to 100; -9999 where severity was not mapped.",
    "SEV_HIGH": " Percent, 0 to 100; -9999 where severity was not mapped.",
    "SEV_NODATA": " Percent, 0 to 100.",
    "VERSION": " The release (R1, R2 or R3) and the version date, as in the zip's name.",
    "ADJ_FLAG": " The string 'true', or null.",
    "PRESCRIBED": " The string 'true', or null.",
    "FIRECAUS": " The files also hold 'Undefined', a value the metadata does not list.",
}


def coded(field: dict) -> str:
    vals = field["values"]
    if not vals or len(vals) > 16:
        return ""
    return " Values: " + "; ".join(f"'{v['value']}' = {v['meaning']}" for v in vals) + "."


def table_columns(cols: list) -> list[dict]:
    fields = nbac.fields()
    out = []
    for name, ty in cols:
        if name == "geometry":
            out.append({"name": name, "type": "geometry",
                        "description": "Burned area polygon or multipolygon in EPSG:3978 (NAD83 / "
                                       "Canada Atlas Lambert, metres), the projection of NRCan's "
                                       "shapefiles. Invalid polygons repaired with ST_MakeValid."})
        elif name == "bbox":
            out.append({"name": name, "type": "struct",
                        "description": "Derived: bounding box of `geometry` in EPSG:3978 "
                                       "(GeoParquet 1.1 covering column)."})
        else:
            f = fields[name]
            desc = f["definition"] + coded(f) + NOTES.get(name, "")
            if name == "ADMIN_DIV":
                desc += (f" Two-letter codes for {len(f['values'])} parks and bases, decoded in "
                         "the collection README.")
            out.append({"name": name, "type": TYPE_MAP[ty], "description": desc})
    return out


# --- burned-areas ----------------------------------------------------------------------
def item_updated(old: dict, info: dict, up: dict) -> str:
    """When the item's data last changed: kept while its data file's checksum
    is the same, else the sync that published the new file."""
    prev = old.get("properties", {}).get("updated")
    same = old.get("assets", {}).get("data", {}).get("file:checksum") == info.get("file:checksum")
    return prev if prev and same else up.get("data_synced") or up["synced"]


def year_item(y: int, r: dict, up: dict, data_dir: Path | None, archives: dict) -> dict:
    iid = nbac.year_item_id(y)
    path = CAT / nbac.POLY / nbac.item_rel(y)
    old = load(path)
    oa = old.get("assets", {})
    rel = nbac.year_parquet_rel(y)
    info = measured(data_dir, f"{nbac.POLY}/{rel}", oa.get("data", {}), f"year {y}")
    release, vdate = r["release"], r["version_date"]
    vtag = f"{release}_{vdate}"
    obj = {
        "type": "Feature", "stac_version": "1.1.0",
        "stac_extensions": [SCHEMA, FILE_EXT, TABLE_EXT, PROJ_EXT],
        "id": iid, "collection": nbac.POLY,
        "geometry": bbox_polygon(r["bbox"]), "bbox": r["bbox"],
        "properties": {
            "title": f"NBAC fire year {y} ({release})",
            "description": f"Burned area polygons NBAC maps for fire year {y}, release {release} "
                           f"of {vdate[:4]}-{vdate[4:6]}-{vdate[6:]}: {nbac.RELEASES[release]}.",
            "datetime": None, "updated": item_updated(old, info, up),
            "start_datetime": year_interval(y, y)[0], "end_datetime": year_interval(y, y)[1],
            "license": nbac.LICENSE_ID,
            "nbac:release": release, "nbac:version": vtag,
            "proj:code": f"EPSG:{nbac.CRS_EPSG}", "proj:bbox": r["proj_bbox"],
            "table:row_count": r["rows"],
        },
        "links": [
            {"rel": "root", "href": "../../../catalog.json", "type": "application/json",
             "title": ROOT_TITLE},
            {"rel": "parent", "href": "../catalog.json", "type": "application/json",
             "title": decade_title(nbac.decade(y), up)},
            {"rel": "collection", "href": "../../collection.json", "type": "application/json",
             "title": POLY_TITLE},
            {"rel": "self", "href": f"{PUBLIC}/{nbac.POLY}/{nbac.item_rel(y)}",
             "type": "application/geo+json"},
            {"rel": "license", "href": nbac.LICENSE_URL, "type": "text/html",
             "title": nbac.LICENSE_NAME},
            {"rel": "via", "href": nbac.LISTING, "type": "text/html", "title": VIA_TITLE},
        ],
        "assets": {
            "data": {"href": f"../../{rel}", "type": PARQUET,
                     "title": f"Fire year {y}, GeoParquet (EPSG:3978)",
                     "description": f"NRCan's {r['source']['name']} converted to GeoParquet: one "
                                    "row per burned area polygon, attributes unchanged.",
                     "roles": ["data"], **info, "table:primary_geometry": "geometry",
                     "table:row_count": r["rows"]},
            **archive_assets(oa, archives, PARQUET,
                             lambda label: f"../../versions/{y}/{label}.parquet"),
            "source": upstream_asset(r["source"]["name"], up,
                                     f"{r['source']['name']} at CWFIS (shapefile zip)",
                                     "application/zip", ["source"],
                                     "The zip this item was converted from, as CWFIS serves it.",
                                     sha256=r["source"]["sha256"]),
        },
    }
    dump(path, obj)
    return obj


def decade_title(dec: str, up: dict) -> str:
    years = sorted(int(y) for y in up["years"] if nbac.decade(int(y)) == dec)
    return f"NBAC fire years {years[0]} to {years[-1]}"


def decade_catalog(dec: str, items: list[dict], rep: dict, up: dict) -> None:
    d = CAT / nbac.POLY / dec
    title = decade_title(dec, up)
    url = f"{PUBLIC}/{nbac.POLY}/{dec}/catalog.json"
    years = [int(it["id"].split("-")[1]) for it in items]
    obj = {
        "type": "Catalog", "stac_version": "1.1.0", "stac_extensions": [SCHEMA],
        "id": f"{nbac.POLY}-{dec}", "title": title,
        "description": (f"The fire-year items of the NBAC burned area polygons for "
                        f"{years[0]} to {years[-1]}, one item per year. Grouped by decade so the "
                        f"collection stays browsable; the data and documentation are in the "
                        f"[collection](../README.md) and this subcatalog's [AGENTS.md](AGENTS.md)."),
        "updated": up["synced"],
        "links": [
            {"rel": "root", "href": "../../catalog.json", "type": "application/json", "title": ROOT_TITLE},
            {"rel": "parent", "href": "../collection.json", "type": "application/json", "title": POLY_TITLE},
            {"rel": "self", "href": url, "type": "application/json", "title": title},
            {"rel": "describedby", "href": "./README.md", "type": "text/markdown", "title": "Subcatalog README"},
            {"rel": "agents", "href": "./AGENTS.md", "type": "text/markdown", "title": "Subcatalog agent guide"},
            {"rel": "license", "href": nbac.LICENSE_URL, "type": "text/html", "title": nbac.LICENSE_NAME},
            {"rel": "via", "href": nbac.LISTING, "type": "text/html", "title": VIA_TITLE},
            *nav_links(url, title),
            *[{"rel": "item", "href": f"./{it['id']}/{it['id']}.json", "type": "application/geo+json",
               "title": it["properties"]["title"]} for it in items],
        ],
    }
    dump(d / "catalog.json", obj)
    rows = "\n".join(
        f"| [{y}]({browser(f'{PUBLIC}/{nbac.POLY}/{nbac.item_rel(y)}')}) | "
        f"{rep['years'][str(y)]['release']} | {rep['years'][str(y)]['rows']:,} | "
        f"{rep['years'][str(y)]['fires']:,} | {rep['years'][str(y)]['sum_size_ha']:,.0f} |"
        for y in years)
    write_text(d / "README.md", f"""# {title}

{nav_line(url)}

One STAC item per fire year of the [NBAC burned area polygons](../README.md), with its
GeoParquet partition and the NRCan zip it came from. Read the collection's
[agent guide](../AGENTS.md) for the columns and queries; this subcatalog's
[AGENTS.md](AGENTS.md) has the query for these years only.

| Year | Release | Polygons | Fires (distinct NFIREID) | Sum of SIZE_HA |
|---|---|---|---|---|
{rows}

The counts are generated from the build report by `tools/make_catalog.py`.
""")
    glob = f"{nbac.BUCKET_PREFIX}/{nbac.POLY}/YEAR=*/*.parquet"
    write_text(d / "AGENTS.md", f"""# Agent guide: {title}

Generated by `tools/make_catalog.py`. This subcatalog only groups items; the
columns, the CRS and the quirks are in the collection's [AGENTS.md](../AGENTS.md).

Each item's `data` asset is one hive partition, `YEAR=<year>/nbac_<year>.parquet`,
relative to the collection. To read these years in one scan, list the partitions
(an HTTPS URL cannot be globbed, so name the files):

```sql
INSTALL spatial; LOAD spatial;
SELECT YEAR, count(*) AS polygons, round(sum(SIZE_HA)) AS hectares
FROM read_parquet([{', '.join(f"'{PUBLIC}/{nbac.POLY}/{nbac.year_parquet_rel(y)}'" for y in years)}])
GROUP BY YEAR ORDER BY YEAR;
```

Item properties: `nbac:release` is R1, R2 or R3 and `nbac:version` the
`VERSION` value of every row in that year. From S3 the hive glob reads these
years with the partition key as a filter (DuckDB prunes the other folders):

```sql
INSTALL httpfs; LOAD httpfs; SET s3_region = 'us-west-2';
SELECT YEAR, count(*) AS polygons
FROM read_parquet('{glob}', hive_partitioning = true)
WHERE YEAR BETWEEN {years[0]} AND {years[-1]}
GROUP BY YEAR ORDER BY YEAR;
```
""")


def poly_collection(rep: dict, up: dict, data_dir: Path | None, archives: dict) -> dict:
    cdir = CAT / nbac.POLY
    old = load(cdir / "collection.json")
    oa = old.get("assets", {})
    years = sorted(int(y) for y in up["years"])
    missing = [y for y in years if str(y) not in rep["years"]]
    if missing:
        raise SystemExit(f"no build report for years {missing}: run tools/build_data.py")
    items = [year_item(y, rep["years"][str(y)], up, data_dir,
                       archives.get(("year", str(y)), {})) for y in years]
    decades = sorted({nbac.decade(y) for y in years})
    for dec in decades:
        decade_catalog(dec, [it for it, y in zip(items, years) if nbac.decade(y) == dec], rep, up)
    if data_dir is not None:
        write_items_parquet(items, data_dir / nbac.POLY / "items.parquet")
    rows = sum(rep["years"][str(y)]["rows"] for y in years)
    tiles = f"{nbac.POLY}.pmtiles"
    pm_title = f"Every fire year as vector tiles (PMTiles, layer {nbac.LAYER})"
    assets = {
        "items": {"href": "./items.parquet", "type": PARQUET,
                  "title": "The fire-year items as stac-geoparquet",
                  "description": "Every item of this collection as one stac-geoparquet table, with "
                                 "absolute asset hrefs.",
                  "roles": ["collection-mirror"],
                  **measured(data_dir, f"{nbac.POLY}/items.parquet", oa.get("items", {}), "items")},
        "pmtiles": {"href": f"./{tiles}", "type": "application/vnd.pmtiles", "title": pm_title,
                    "description": "Zoom 0 to 11, WGS 84, older fires first so newer ones draw "
                                   "on top. Carries " + ", ".join(f"`{c}`" for c in nbac.TILE_COLUMNS)
                                   + "; dates as YYYY-MM-DD strings. Small fires are dropped at "
                                   "low zooms and appear as you zoom in.",
                    "roles": ["visual"],
                    **measured(data_dir, f"{nbac.POLY}/{tiles}", oa.get("pmtiles", {}), "pmtiles"),
                    "pmtiles:layers": [nbac.LAYER]},
        **style_assets(cdir),
        **thumb_asset(cdir, POLY_TITLE),
        **doc_assets(up, ["metadata", "readme", "summary-stats"]),
    }
    url = f"{PUBLIC}/{nbac.POLY}/collection.json"
    links = [
        {"rel": "root", "href": "../catalog.json", "type": "application/json", "title": ROOT_TITLE},
        {"rel": "parent", "href": "../catalog.json", "type": "application/json", "title": ROOT_TITLE},
        {"rel": "self", "href": url, "type": "application/json", "title": POLY_TITLE},
        {"rel": "describedby", "href": "./README.md", "type": "text/markdown", "title": "Collection README"},
        {"rel": "agents", "href": "./AGENTS.md", "type": "text/markdown", "title": "Collection agent guide"},
        {"rel": "via", "href": nbac.LISTING, "type": "text/html", "title": VIA_TITLE},
        {"rel": "related", "href": nbac.CATALOGUE_PAGE, "type": "text/html",
         "title": "NBAC catalogue page at CWFIS"},
        # A link, not an asset: this mirror never downloads the 1 GB composite,
        # so it has no checksum to publish.
        *([{"rel": "alternate", "href": nbac.LISTING + up["docs"]["composite"],
            "type": "application/zip",
            "title": "NRCan's single-file composite of every fire year (shapefile zip) at CWFIS"}]
          if "composite" in up["docs"] else []),
        {"rel": "license", "href": nbac.LICENSE_URL, "type": "text/html", "title": nbac.LICENSE_NAME},
        {"rel": "pmtiles", "href": f"./{tiles}", "type": "application/vnd.pmtiles", "title": pm_title,
         "pmtiles:layers": [nbac.LAYER]},
        *nav_links(url, POLY_TITLE),
        *[{"rel": "child", "href": f"./{dec}/catalog.json", "type": "application/json",
           "title": decade_title(dec, up)} for dec in decades],
    ]
    newest = max(up["files"][up["years"][str(y)]]["last_modified"] for y in years)
    desc = ("Every burned area polygon in Natural Resources Canada's [National Burned Area "
            f"Composite]({nbac.CATALOGUE_PAGE}) (NBAC), the national record of wildfire "
            f"perimeters in Canada for each fire year since {years[0]}. NBAC combines provincial, "
            "territorial and Parks Canada agency perimeters with NRCan's own satellite mapping, "
            "picking the best available perimeter for each fire. One GeoParquet partition and one "
            "STAC item per fire year, converted from the CWFIS shapefile zips with the attributes "
            "unchanged, plus PMTiles for the map. Read the [agent guide](AGENTS.md) before "
            "querying: a fire that crosses a boundary has one row per jurisdiction, and the "
            "severity columns use -9999 for not mapped.")
    coll = {
        "type": "Collection", "stac_version": "1.1.0",
        "stac_extensions": [SCHEMA, FILE_EXT, TABLE_EXT, WEBMAP_EXT, SCI_EXT, PROJ_EXT, PARTITION_EXT],
        "id": nbac.POLY, "title": POLY_TITLE, "description": desc,
        "license": nbac.LICENSE_ID, "keywords": KEYWORDS + ["polygons", "GeoParquet"],
        "providers": PROVIDERS, "attribution": nbac.ATTRIBUTION, **sci_fields(),
        "extent": {"spatial": {"bbox": [union([rep["years"][str(y)]["bbox"] for y in years])]},
                   "temporal": {"interval": [year_interval(years[0], years[-1])]}},
        "updated": up["synced"], "nbac:source_updated": newest,
        "partition:scheme": "hive", "partition:keys": [
            {"name": "YEAR", "type": "int32",
             "description": "Fire year. DuckDB reads the hive value as BIGINT; the column in "
                            "each file is INTEGER."}],
        "partition:glob": f"{nbac.BUCKET_PREFIX}/{nbac.POLY}/YEAR=*/*.parquet",
        "proj:code": f"EPSG:{nbac.CRS_EPSG}",
        "summaries": {"nbac:release": sorted({rep["years"][str(y)]["release"] for y in years})},
        "item_assets": {"data": {"type": PARQUET, "roles": ["data"],
                                 "title": "One fire year, GeoParquet (EPSG:3978)"},
                        "source": {"type": "application/zip", "roles": ["source"],
                                   "title": "The CWFIS shapefile zip of the year"}},
        "assets": assets, "links": links,
        "table:row_count": rows,
        "table:columns": table_columns(rep["years"][str(years[-1])]["columns"]),
    }
    dump(cdir / "collection.json", coll)
    return coll


# --- most-recent-burn --------------------------------------------------------------------
def mrb_item(res: str, r: dict, up: dict, data_dir: Path | None, archives: dict) -> dict:
    iid = nbac.mrb_item_id(res)
    path = CAT / nbac.MRB / iid / f"{iid}.json"
    old = load(path)
    oa = old.get("assets", {})
    rel = nbac.mrb_cog_rel(res)
    info = measured(data_dir, f"{nbac.MRB}/{rel}", oa.get("data", {}), f"MRB {res}")
    total = sum(r["value_counts"].values())
    band = {"name": "most_recent_burn_year", "description": "Year of the most recent burn",
            "data_type": "uint16", "nodata": r["nodata"], "unit": "year",
            "statistics": {"minimum": r["min"], "maximum": r["max"],
                           "valid_percent": round(100 * total / (r["shape"][0] * r["shape"][1]), 4)}}
    vdate = r["version_date"]
    obj = {
        "type": "Feature", "stac_version": "1.1.0",
        "stac_extensions": [SCHEMA, FILE_EXT, PROJ_EXT, RASTER_EXT, RENDER_EXT],
        "id": iid, "collection": nbac.MRB,
        "geometry": bbox_polygon(r["bbox"]), "bbox": r["bbox"],
        "properties": {
            "title": f"NBAC Most Recent Burn, {res}",
            "description": f"Each {res} cell holds the year of the most recent fire NBAC maps "
                           f"there ({r['min']} to {r['max']}); 65535 where NBAC maps no fire. "
                           f"NRCan's version of {vdate[:4]}-{vdate[4:6]}-{vdate[6:]}.",
            "datetime": None, "updated": item_updated(old, info, up),
            "start_datetime": year_interval(r["min"], r["max"])[0],
            "end_datetime": year_interval(r["min"], r["max"])[1],
            "license": nbac.LICENSE_ID, "nbac:version": vdate,
            "proj:code": f"EPSG:{nbac.CRS_EPSG}", "proj:shape": r["shape"],
            "proj:transform": r["transform"], "proj:bbox": r["proj_bbox"],
            "raster:spatial_resolution": nbac.MRB_ITEMS[res],
            "renders": {"default": {"title": "Year of the most recent burn", "assets": ["data"],
                                    "colormap_name": "viridis", "rescale": [[nbac.FIRST_YEAR, r["max"]]],
                                    "nodata": r["nodata"]}},
        },
        "links": [
            {"rel": "root", "href": "../../catalog.json", "type": "application/json", "title": ROOT_TITLE},
            {"rel": "parent", "href": "../collection.json", "type": "application/json", "title": MRB_TITLE},
            {"rel": "collection", "href": "../collection.json", "type": "application/json", "title": MRB_TITLE},
            {"rel": "self", "href": f"{PUBLIC}/{nbac.MRB}/{iid}/{iid}.json", "type": "application/geo+json"},
            {"rel": "license", "href": nbac.LICENSE_URL, "type": "text/html", "title": nbac.LICENSE_NAME},
            {"rel": "via", "href": nbac.LISTING, "type": "text/html", "title": VIA_TITLE},
        ],
        "assets": {
            "data": {"href": f"./nbac_mrb_{res}.tif", "type": COG_TYPE,
                     "title": f"Most Recent Burn year, {res}, cloud-optimized GeoTIFF",
                     "description": "NRCan's GeoTIFF rewritten as a COG (DEFLATE, 512 px tiles, "
                                    "nearest-neighbour overviews); every pixel value unchanged.",
                     "roles": ["data"], **info, "bands": [band]},
            **archive_assets(oa, archives, COG_TYPE,
                             lambda label: f"./versions/{label}/nbac_mrb_{res}.tif"),
            "source": upstream_asset(r["source"]["name"], up,
                                     f"{r['source']['name']} at CWFIS (GeoTIFF zip)",
                                     "application/zip", ["source"],
                                     "The zip this item was converted from, as CWFIS serves it.",
                                     sha256=r["source"]["sha256"]),
        },
    }
    dump(path, obj)
    return obj


def mrb_collection(rep: dict, up: dict, data_dir: Path | None, archives: dict) -> dict:
    cdir = CAT / nbac.MRB
    old = load(cdir / "collection.json")
    oa = old.get("assets", {})
    items = [mrb_item(res, rep["mrb"][res], up, data_dir, archives.get(("mrb", res), {}))
             for res in nbac.MRB_ITEMS]
    if data_dir is not None:
        write_items_parquet(items, data_dir / nbac.MRB / "items.parquet")
    r = rep["mrb"]["250m"]
    ov = rep["overview"]
    interval = year_interval(r["min"], r["max"])
    assets = {
        "items": {"href": "./items.parquet", "type": PARQUET,
                  "title": "The two raster items as stac-geoparquet",
                  "description": "Every item of this collection as one stac-geoparquet table, with "
                                 "absolute asset hrefs.",
                  "roles": ["collection-mirror"],
                  **measured(data_dir, f"{nbac.MRB}/items.parquet", oa.get("items", {}), "items")},
        "overview": {"href": "./overview.tif", "type": COG_TYPE,
                     "title": "Overview: most recent burn by decade, RGBA COG (Web Mercator, about 1.2 km)",
                     "description": "Derived by this mirror from the 250 m raster (nearest "
                                    "neighbour to 1 km, then to Web Mercator at zoom 7, about 1.2 km, on the "
                                    "GoogleMapsCompatible grid), one colour per decade of the "
                                    "most recent burn; transparent where NBAC maps no fire. For "
                                    "display only.",
                     "roles": ["visual", "overview"],
                     "start_datetime": interval[0], "end_datetime": interval[1],
                     **measured(data_dir, f"{nbac.MRB}/overview.tif", oa.get("overview", {}), "overview"),
                     "proj:code": ov["crs"], "proj:shape": ov["shape"],
                     "proj:transform": ov["transform"],
                     "bands": [{"name": n, "data_type": "uint8", "statistics": s}
                               for n, s in zip(("red", "green", "blue", "alpha"), ov["band_stats"])]},
        **mrb_style_assets(cdir),
        **thumb_asset(cdir, MRB_TITLE),
        **doc_assets(up, ["mrb-metadata", "mrb-readme"]),
    }
    url = f"{PUBLIC}/{nbac.MRB}/collection.json"
    desc = ("The Most Recent Burn rasters NRCan derives from the [NBAC]"
            f"({nbac.MRB_CATALOGUE_PAGE}) polygons: each cell holds the year of the most recent "
            "fire mapped there, at 30 m and at 250 m over Canada. One item per resolution, each a "
            "cloud-optimized GeoTIFF converted from the CWFIS GeoTIFF with every pixel value "
            "unchanged. Read the [agent guide](AGENTS.md): the rasters say when a place last "
            "burned, not how often, and 65535 marks no mapped fire.")
    coll = {
        "type": "Collection", "stac_version": "1.1.0",
        "stac_extensions": [SCHEMA, FILE_EXT, PROJ_EXT, RENDER_EXT, SCI_EXT],
        "id": nbac.MRB, "title": MRB_TITLE, "description": desc, "license": nbac.LICENSE_ID,
        "keywords": KEYWORDS + ["raster", "COG", "time since fire"],
        "providers": PROVIDERS, "attribution": nbac.ATTRIBUTION, **sci_fields(),
        "extent": {"spatial": {"bbox": [union([rep["mrb"][x]["bbox"] for x in nbac.MRB_ITEMS])]},
                   "temporal": {"interval": [interval]}},
        "updated": up["synced"],
        "nbac:source_updated": max(up["files"][up["mrb"][x]]["last_modified"] for x in nbac.MRB_ITEMS),
        "item_assets": {"data": {"type": COG_TYPE, "roles": ["data"],
                                 "title": "Year of the most recent burn, cloud-optimized GeoTIFF",
                                 "bands": [{"name": "most_recent_burn_year", "data_type": "uint16",
                                            "nodata": 65535, "unit": "year"}]},
                        "source": {"type": "application/zip", "roles": ["source"],
                                   "title": "The CWFIS GeoTIFF zip"}},
        "renders": {"default": {"title": "Year of the most recent burn (250 m)", "assets": ["data"],
                                "colormap_name": "viridis", "rescale": [[nbac.FIRST_YEAR, r["max"]]],
                                "nodata": r["nodata"]}},
        "assets": assets,
        "links": [
            {"rel": "root", "href": "../catalog.json", "type": "application/json", "title": ROOT_TITLE},
            {"rel": "parent", "href": "../catalog.json", "type": "application/json", "title": ROOT_TITLE},
            {"rel": "self", "href": url, "type": "application/json", "title": MRB_TITLE},
            {"rel": "describedby", "href": "./README.md", "type": "text/markdown", "title": "Collection README"},
            {"rel": "agents", "href": "./AGENTS.md", "type": "text/markdown", "title": "Collection agent guide"},
            {"rel": "via", "href": nbac.LISTING, "type": "text/html", "title": VIA_TITLE},
            {"rel": "related", "href": nbac.MRB_CATALOGUE_PAGE, "type": "text/html",
             "title": "NBAC Most Recent Burn catalogue page at CWFIS"},
            {"rel": "license", "href": nbac.LICENSE_URL, "type": "text/html", "title": nbac.LICENSE_NAME},
            *nav_links(url, MRB_TITLE),
            *[{"rel": "item", "href": f"./{it['id']}/{it['id']}.json", "type": "application/geo+json",
               "title": it["properties"]["title"]} for it in items],
        ],
    }
    dump(cdir / "collection.json", coll)
    return coll


# --- READMEs -------------------------------------------------------------------------------
def citation_block(page: str = nbac.CATALOGUE_PAGE) -> str:
    refs = "\n".join(f"- {p['citation']} [doi:{p['doi']}](https://doi.org/{p['doi']})"
                     for p in nbac.PUBLICATIONS)
    return (f"NRCan asks that you acknowledge the source with this citation "
            f"([metadata record]({page})):\n\n> {nbac.CITATION}\n\n"
            f"The methods are described in:\n\n{refs}\n")


def citation_short(page: str) -> str:
    """A collection's citation: NRCan's text once; the method papers are listed
    in the catalog README only."""
    return (f"NRCan asks that you acknowledge the source with this citation "
            f"([metadata record]({page})):\n\n> {nbac.CITATION}\n\n"
            "The papers that describe the methods are listed in the "
            "[catalog README](../README.md#license-and-citation).\n")


def licence_line() -> str:
    return (f"[{nbac.LICENSE_NAME}]({nbac.LICENSE_URL}) (`{nbac.LICENSE_ID}`), as NRCan's "
            f"metadata states under Legal constraints. Attribution: {nbac.ATTRIBUTION}.")


def columns_table(coll: dict) -> str:
    return "| Column | Type | Meaning (NRCan's definition, then this mirror's notes) |\n|---|---|---|\n" + \
        "\n".join(f"| `{c['name']}` | {c['type']} | {c['description']} |" for c in coll["table:columns"])


def poly_readme(coll: dict, rep: dict, up: dict) -> str:
    years = sorted(int(y) for y in up["years"])
    ry = rep["years"]
    by_release = {}
    for y in years:
        by_release.setdefault(ry[str(y)]["release"], []).append(y)
    releases = "\n".join(
        f"- **{k}** ({len(v)} year{'s' if len(v) != 1 else ''}: {spans(v)}): {nbac.RELEASES[k]}." for k, v in sorted(by_release.items()))
    url = f"{PUBLIC}/{nbac.POLY}/collection.json"
    total = coll["table:row_count"]
    repaired = sum(ry[str(y)]["repaired"] for y in years)
    dropped = sorted({c for y in years for c in ry[str(y)]["dropped_columns"]})
    dropped_years = [y for y in years if ry[str(y)]["dropped_columns"]]
    div = nbac.fields()["ADMIN_DIV"]["values"]
    div_table = "\n".join(f"| `{v['value']}` | {v['meaning']} |" for v in div)
    codes = [v["value"] for v in div]
    dup = sorted({c for c in codes if codes.count(c) > 1})
    div_note = ("" if not dup else
                "\n\nThe metadata gives " + ", ".join(f"`{c}`" for c in dup) + " more than one "
                "meaning (" + "; ".join(" or ".join(v["meaning"] for v in div if v["value"] == c)
                                        for c in dup)
                + "). Decode `ADMIN_DIV` together with `ADMIN_NAME`: 'PC' for a park, 'DND' for "
                "a base.")
    styles = "\n".join(f"- **{a['title']}**{' (default)' if 'default' in a['roles'] else ''}: "
                       f"{a['description']}" for k, a in coll["assets"].items() if k.startswith("style-"))
    p0 = f"{PUBLIC}/{nbac.POLY}/{nbac.year_parquet_rel(years[-2])}"
    r1 = by_release.get("R1", [])
    undet = [y for y in r1 if set(ry[str(y)]["values"]["FIRECAUS"]) == {"Undetermined"}]
    r1_note = (f"In {spans(undet)} every `FIRECAUS` is 'Undetermined' (agency causes come with "
               "R2)." if undet else "")
    return f"""# {coll['title']}

{nav_line(url)}

{coll['description']}

The mirror holds {total:,} polygons in {len(years)} fire years, {years[0]} to {years[-1]} (counts
generated from `table:row_count`). The producer is the {nbac.PRODUCER}, through the [Canadian
Wildland Fire Information System]({nbac.CWFIS}) (CWFIS); NBAC is part of NRCan's
[FireMARS]({nbac.FIREMARS}) system for forest carbon accounting.

## Releases

Each fire year is published in up to three releases, and the newest replaces the older one in
the CWFIS folder. From NRCan's metadata:

{releases}

The item of each year says which release it holds (`nbac:release`), and every row carries it in
`VERSION`.

## Quickstart

```sql
-- Area burned per year, 2015 onward, from the published partitions (DuckDB).
-- The bucket is public: no credentials, only its region.
INSTALL spatial; LOAD spatial; INSTALL httpfs; LOAD httpfs;
SET s3_region = 'us-west-2';
SELECT YEAR, count(*) AS polygons, round(sum(SIZE_HA)) AS hectares
FROM read_parquet('{coll['partition:glob']}',
                  hive_partitioning = true)
WHERE YEAR >= 2015
GROUP BY YEAR ORDER BY YEAR;
```

A glob needs the `s3://` form of the bucket; HTTPS cannot list files. Over HTTPS, name the
file of one year:

```sql
INSTALL spatial; LOAD spatial;
SELECT FIRECAUS, count(*) AS polygons, round(sum(SIZE_HA)) AS hectares
FROM read_parquet('{p0}')
GROUP BY FIRECAUS ORDER BY hectares DESC;
```

## Files

- One GeoParquet per fire year at `YEAR=<year>/nbac_<year>.parquet` (hive partitions; the
  collection's `partition:glob` is `{coll['partition:glob']}`), in EPSG:3978 with a bbox
  covering column, rows in Hilbert order. Each year is an item in the decade subcatalogs.
- [`items.parquet`]({PUBLIC}/{nbac.POLY}/items.parquet): every item as stac-geoparquet.
- [`{nbac.POLY}.pmtiles`]({PUBLIC}/{nbac.POLY}/{nbac.POLY}.pmtiles): all years as vector tiles
  for the styles below.

## Styles

{styles}

## Columns

{columns_table(coll)}

`ADMIN_DIV` codes, from the metadata's coded values:

| Code | Park or base |
|---|---|
{div_table}{div_note}

## Known limitations

- A fire that crosses a provincial, territorial or national park boundary is split into one row
  per jurisdiction, all with the same `NFIREID` and `GID`. Count fires with
  `count(DISTINCT NFIREID)` per year, not rows.
- `SIZE_HA` is NRCan's area in Canada Albers Equal Area; where `ADJ_FLAG` is 'true' it is an
  adjusted estimate, not the polygon's area.
- R1 years are preliminary: some smaller fires are not yet mapped. {r1_note}
- Severity (`SEV_*`) is mapped only in R3 years; in R1 and R2 years every row holds -9999.
- `FIRECAUS` holds 'Undefined' in some years, a value the metadata's code list does not define.
- {repaired} invalid polygons in the source were repaired with ST_MakeValid (polygon parts kept).
- {', '.join(f'`{c}`' for c in dropped) or 'No column'} (ArcGIS's own area measure, in projected
  units and not defined in the metadata) appears only in {', '.join(map(str, dropped_years)) or 'no year'}
  and is dropped.
- Earlier NBAC versions changed perimeters and attributes; see NRCan's
  [update notes]({nbac.LISTING}archive/README_updates.txt) and the archived composites in the
  [archive folder]({nbac.LISTING}archive/).

## License and citation

{licence_line()}

{citation_short(nbac.CATALOGUE_PAGE)}
## Provenance

- Source: the per-year shapefile zips in the [CWFIS NBAC folder]({nbac.LISTING}); each item's
  `source` asset links its zip with the sha256 this mirror read.
- Processing: [tools/build_data.py]({REPO}/blob/main/tools/build_data.py); the steps are in its
  docstring and in [AGENTS.md](AGENTS.md). Column definitions are NRCan's own, extracted from the
  zips' metadata by [tools/fields.py]({REPO}/blob/main/tools/fields.py).
- Updates: see [How this mirror stays current]({REPO}#how-this-mirror-stays-current). The
  newest year zip was last modified {coll['nbac:source_updated'][:10]}; `updated` in
  `collection.json` is the last sync.
"""


def spans(years: list[int]) -> str:
    out, start, prev = [], years[0], years[0]
    for y in years[1:] + [None]:
        if y is not None and y == prev + 1:
            prev = y
            continue
        out.append(str(start) if start == prev else f"{start} to {prev}")
        if y is not None:
            start = prev = y
    return ", ".join(out)


def mrb_readme(coll: dict, rep: dict, up: dict) -> str:
    url = f"{PUBLIC}/{nbac.MRB}/collection.json"
    rows = []
    for res in nbac.MRB_ITEMS:
        r = rep["mrb"][res]
        iid = nbac.mrb_item_id(res)
        rows.append(f"| [{res}]({browser(f'{PUBLIC}/{nbac.MRB}/{iid}/{iid}.json')}) | "
                    f"{r['shape'][1]:,} × {r['shape'][0]:,} | {r['min']} to {r['max']} | "
                    f"[{r['source']['name']}]({nbac.LISTING}{r['source']['name']}) |")
    legend = " · ".join(f"{lo}s {c}" for lo, c in nbac.MRB_DECADES)
    cog = f"{PUBLIC}/{nbac.MRB}/{nbac.mrb_cog_rel('250m')}"
    return f"""# {coll['title']}

{nav_line(url)}

{coll['description']}

NRCan's metadata describes the product as "a raster dataset derived from the NBAC fire polygon
(vector) dataset, whereby the pixel value is the year of the most recent burn." The producer is
the {nbac.PRODUCER}.

| Item | Width × height (pixels) | Years | Source |
|---|---|---|---|
{chr(10).join(rows)}

Both are UInt16 in EPSG:3978 (NAD83 / Canada Atlas Lambert, metres), nodata 65535.

## Quickstart

```python
# Most recent burn year around Fort McMurray, Alberta, from the published 250 m COG.
import rasterio
from rasterio.windows import from_bounds
from pyproj import Transformer

with rasterio.open("{cog}") as ds:
    x, y = Transformer.from_crs(4326, ds.crs, always_xy=True).transform(-111.38, 56.73)
    win = from_bounds(x - 25_000, y - 25_000, x + 25_000, y + 25_000, ds.transform)
    a = ds.read(1, window=win)
    years = a[a != ds.nodata]
    print(sorted(set(years.tolist()))[-5:])
```

## Files

- `nbac-mrb-30m/nbac_mrb_30m.tif` and `nbac-mrb-250m/nbac_mrb_250m.tif`: cloud-optimized
  GeoTIFFs, DEFLATE with a horizontal predictor, 512 px tiles, nearest-neighbour overviews.
- [`overview.tif`]({PUBLIC}/{nbac.MRB}/overview.tif): an RGBA rendering (Web Mercator, about 1.2 km) of the 250 m
  raster by decade of the most recent burn ({legend}). For display, not for analysis.
- [`items.parquet`]({PUBLIC}/{nbac.MRB}/items.parquet): both items as stac-geoparquet.

## Known limitations

- A cell shows only the latest fire. Where fires overlap, the earlier ones are not in these
  rasters; use the [polygons](../{nbac.POLY}/README.md) for fire frequency.
- Each raster is NRCan's product of one version date (`nbac:version` on the item, from its
  file name); the polygons carry their own `VERSION`, so compare the two before combining them.
- The pixel counts were checked against NRCan's raster attribute table at every conversion.

## License and citation

{licence_line()}

{citation_short(nbac.MRB_CATALOGUE_PAGE)}
## Provenance

- Source: {', '.join(f'[{rep["mrb"][x]["source"]["name"]}]({nbac.LISTING}{rep["mrb"][x]["source"]["name"]})' for x in nbac.MRB_ITEMS)}
  in the [CWFIS NBAC folder]({nbac.LISTING}); each item's `source` asset carries the sha256 this
  mirror read.
- Processing: [tools/build_data.py]({REPO}/blob/main/tools/build_data.py) (`build_mrb`,
  `build_overview`).
- Updates: see [How this mirror stays current]({REPO}#how-this-mirror-stays-current).
"""


def root(colls: list[dict], rep: dict, up: dict) -> None:
    path = CAT / "catalog.json"
    url = f"{PUBLIC}/catalog.json"
    desc = ("A mirror of Natural Resources Canada's [National Burned Area Composite]"
            f"({nbac.CATALOGUE_PAGE}) (NBAC): the wildfire perimeters mapped in Canada for every "
            "fire year since 1972, as GeoParquet partitioned by year with vector tiles, and the "
            "Most Recent Burn rasters as cloud-optimized GeoTIFFs. Converted from the CWFIS "
            "downloads with the attributes and pixel values unchanged, under the Open Government "
            "Licence - Canada. Read the [agent guide](AGENTS.md) first.")
    obj = {
        "type": "Catalog", "stac_version": "1.1.0", "stac_extensions": [SCHEMA],
        "id": nbac.SLUG, "title": ROOT_TITLE, "description": desc,
        "updated": max(c["updated"] for c in colls),
        "links": [
            {"rel": "root", "href": "./catalog.json", "type": "application/json", "title": ROOT_TITLE},
            {"rel": "self", "href": url, "type": "application/json", "title": ROOT_TITLE},
            {"rel": "describedby", "href": "./README.md", "type": "text/markdown", "title": "Catalog README"},
            {"rel": "agents", "href": "./AGENTS.md", "type": "text/markdown", "title": "Catalog agent guide"},
            {"rel": "icon", "href": "./_assets/icon.png", "type": "image/png",
             "title": "Catalog icon (drawn for this mirror, not an NRCan logo)"},
            {"rel": "license", "href": nbac.LICENSE_URL, "type": "text/html", "title": nbac.LICENSE_NAME},
            {"rel": "via", "href": nbac.LISTING, "type": "text/html", "title": VIA_TITLE},
            *nav_links(url, ROOT_TITLE),
            *[{"rel": "child", "href": f"./{c['id']}/collection.json", "type": "application/json",
               "title": c["title"]} for c in colls],
        ],
    }
    dump(path, obj)
    rows = "\n".join(
        f"| [{c['title']}]({browser(f'{PUBLIC}/{c['id']}/collection.json')}) | "
        f"[README]({c['id']}/README.md) · [AGENTS.md]({c['id']}/AGENTS.md) |" for c in colls)
    years = sorted(int(y) for y in up["years"])
    write_text(CAT / "README.md", f"""# {ROOT_TITLE}

{nav_line(url)}

{desc}

| Collection | Documentation |
|---|---|
{rows}

The polygons cover fire years {years[0]} to {years[-1]}, one GeoParquet partition and one STAC
item per year, grouped in decade subcatalogs. The rasters give the year each place last burned.

## License and citation

{licence_line()}

{citation_block()}
## About this mirror

Built and kept current by [{REPO.removeprefix('https://github.com/')}]({REPO}): a weekly job
checks the CWFIS listing and rebuilds only the fire years and rasters NRCan replaced (see
[How this mirror stays current]({REPO}#how-this-mirror-stays-current)). Contact:
{nbac.CONTACT}. Report a problem in the [issue tracker]({REPO}/issues).
""")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--data-dir", type=Path)
    ap.add_argument("--archive", action="append", default=[])
    args = ap.parse_args()
    rep = json.loads((ROOT / "tools" / "build_report.json").read_text())
    up = json.loads((ROOT / "tools" / "upstream.json").read_text())
    archives: dict = {}
    for a in args.archive:
        kind, key, label, path = a.split(":", 3)
        if kind not in ("year", "mrb"):
            raise SystemExit(f"--archive {a}: kind must be year or mrb")
        archives.setdefault((kind, key), {})[label] = Path(path)
    data_dir = args.data_dir.resolve() if args.data_dir else None
    poly = poly_collection(rep, up, data_dir, archives)
    write_text(CAT / nbac.POLY / "README.md", poly_readme(poly, rep, up))
    mrb = mrb_collection(rep, up, data_dir, archives)
    write_text(CAT / nbac.MRB / "README.md", mrb_readme(mrb, rep, up))
    root([poly, mrb], rep, up)
    print("catalog written")


if __name__ == "__main__":
    main()
