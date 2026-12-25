#!/usr/bin/env python3
"""Build the mirror's data files from the zips NRCan serves.

    python3 tools/build_data.py --work ../nbac-canada-work [--years 1972,2026] [--mrb]
                                [--overview] [--fresh] [--memory 8GB]

With no --years, --mrb or --overview, everything is built. Downloads go to
<work>/src/ (reused unless --fresh, or unless a cached file fails its
check against tools/upstream.json). Units:

year <Y>   NBAC_<Y>_<release>_<date>.zip. Read the shapefile with DuckDB
           spatial and write burned-areas/YEAR=<Y>/nbac_<Y>.parquet:
           GeoParquet 1.1 in EPSG:3978 (the zip's own projection, checked
           point by point against EPSG:3978), a bbox covering column, rows in
           Hilbert order. Every attribute is copied unchanged except that YEAR
           and NFIREID, whole numbers stored as doubles, become integers, and
           GDAL's row number is dropped. Invalid polygons are repaired with
           ST_MakeValid (polygon parts kept). Guards: the file holds one fire
           year, the VERSION column matches the file name, the columns, types
           and NRCan's definitions (the zip's .shp.xml) match
           tools/fields.json, and no geometry is null or empty.
pmtiles    burned-areas/burned-areas.pmtiles from every year's GeoParquet
           (all years must be in <work>/publish; tools/sync.py downloads the
           unchanged ones). Rebuilt whenever a year is.
mrb 30m    NBAC_MRB_<date>_30m.zip (the only Most Recent Burn raster mirrored;
           NRCan's 250 m raster is not carried, see tools/nbac.py MRB_ZIP).
           The GeoTIFF rewritten as a COG (DEFLATE, predictor 2, 512 px
           tiles, nearest-neighbour overviews), with its projection recorded
           as EPSG:3978. Guard: the count of each pixel value equals the
           raster attribute table NRCan ships with it.
overview   most-recent-burn/overview.tif: the 30 m raster at 960 m (each cell
           the latest year among the 30 m COG's 120 m overview pixels in it),
           coloured by decade (tools/nbac.py MRB_DECADES) as an 8-bit RGBA
           COG, warped to Web Mercator (GoogleMapsCompatible grid, zoom 7).
           Rebuilt with the 30 m raster, or alone with --overview from the
           30 m COG in <work>/publish.

Outputs are built in a private staging directory and promoted into
<work>/publish/ only after every requested unit passed, together with
tools/build_report.json (counts, content hashes, extents, value counts,
source checksums), which tools/make_catalog.py and tools/sync.py read.
"""
from __future__ import annotations

import argparse
import contextlib
import email.utils
import fcntl
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import nbac  # noqa: E402
import fields as fields_mod  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "tools" / "build_report.json"
UPSTREAM = ROOT / "tools" / "upstream.json"
INCOMPLETE = ".promotion-incomplete"
LOCK = ".build.lock"

DROP = ("Shape_Area", "Shape_Leng", "Shape_Length")
# DuckDB type of each column as written (after the YEAR/NFIREID casts).
TYPES = {"YEAR": "INTEGER", "NFIREID": "INTEGER", "SIZE_HA": "DOUBLE",
         **{c: "DATE" for c in ("HS_SDATE", "HS_EDATE", "AG_SDATE", "AG_EDATE", "CAPDATE")},
         **{c: "DOUBLE" for c in ("SEV_UNCHD", "SEV_LOW", "SEV_MOD", "SEV_HIGH", "SEV_NODATA")}}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def lit(value) -> str:
    """A SQL string literal."""
    return "'" + str(value).replace("'", "''") + "'"


def check(cond: bool, msg: str) -> None:
    if not cond:
        raise SystemExit(f"guard failed: {msg}")


def request(url: str, method: str = "GET", tries: int = 5):
    """urlopen with a few retries on a server error or a dropped connection."""
    delay = 10
    for attempt in range(tries):
        req = urllib.request.Request(url, method=method, headers={"User-Agent": nbac.USER_AGENT})
        try:
            return urllib.request.urlopen(req, timeout=600)
        except urllib.error.HTTPError as exc:
            if exc.code < 500 and exc.code != 429 or attempt == tries - 1:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt == tries - 1:
                raise
        print(f"{url}: retrying in {delay} s", flush=True)
        time.sleep(delay)
        delay = min(delay * 2, 120)
    raise AssertionError("unreachable")


def http_date(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return email.utils.parsedate_to_datetime(value).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError):
        return None


def headers_path(src: Path) -> Path:
    return src.with_name(src.name + ".headers.json")


def valid_zip(path: Path) -> bool:
    return path.exists() and path.stat().st_size > 0 and zipfile.is_zipfile(path)


def fetch(work: Path, name: str, fresh: bool = False) -> Path:
    """Download one upstream file to <work>/src/<name> and record the headers
    the bytes came with. A cached copy is reused unless --fresh, unless it is
    not a zip, or unless its size differs from tools/upstream.json."""
    dest = work / "src" / name
    known = json.loads(UPSTREAM.read_text())["files"].get(name, {}) if UPSTREAM.exists() else {}
    if (dest.exists() and not fresh and valid_zip(dest)
            and known.get("content_length") in (None, dest.stat().st_size)):
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".part")
    print(f"download {nbac.LISTING}{name}", flush=True)
    with request(nbac.LISTING + name) as r, tmp.open("wb") as f:
        length = r.headers.get("Content-Length")
        got = {"etag": (r.headers.get("ETag") or "").strip('"') or None,
               "last_modified": http_date(r.headers.get("Last-Modified")),
               "content_length": int(length) if length is not None else None}
        shutil.copyfileobj(r, f, 1 << 20)
    if length is not None and tmp.stat().st_size != int(length):
        tmp.unlink()
        raise SystemExit(f"{name}: short download")
    if not valid_zip(tmp):
        tmp.unlink()
        raise SystemExit(f"the download of {name} is not a zip file")
    tmp.replace(dest)
    headers_path(dest).write_text(json.dumps(got) + "\n")
    return dest


def source_info(path: Path) -> dict:
    info = {"name": path.name, "sha256": sha256(path), "size": path.stat().st_size}
    hp = headers_path(path)
    if hp.exists():
        got = json.loads(hp.read_text())
        info.update({k: got[k] for k in ("etag", "last_modified") if got.get(k)})
    return info


def connect(memory: str = "8GB"):
    import duckdb
    con = duckdb.connect()
    con.execute(f"SET memory_limit={lit(memory)}")
    con.execute("INSTALL spatial; LOAD spatial")
    con.execute("SET geometry_always_xy = true")
    return con


def unzip(zpath: Path, dest: Path, suffixes: tuple[str, ...]) -> dict[str, Path]:
    """Extract the members with the given suffixes (flat; the zips have no folders)."""
    out = {}
    with zipfile.ZipFile(zpath) as z:
        for m in z.infolist():
            name = Path(m.filename).name
            low = name.lower()
            suffix = next((s for s in suffixes if low.endswith(s)), None)
            if suffix is None or m.is_dir():
                continue
            target = dest / name
            with z.open(m) as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)
            out[suffix] = target
    return out


def same_as_epsg3978(wkt: str) -> bool:
    """True when a .prj describes EPSG:3978: transform a grid of points over
    Canada from the .prj CRS to EPSG:3978 and require sub-millimetre agreement.
    (ESRI writes the same projection under two names in these zips.)"""
    from pyproj import CRS, Transformer
    t = Transformer.from_crs(CRS.from_wkt(wkt), CRS.from_epsg(nbac.CRS_EPSG), always_xy=True)
    for x in range(-2_500_000, 3_100_001, 400_000):
        for y in range(-800_000, 4_200_001, 400_000):
            x2, y2 = t.transform(x, y)
            if abs(x2 - x) > 1e-3 or abs(y2 - y) > 1e-3:
                return False
    return True


def projjson() -> dict:
    from pyproj import CRS
    return CRS.from_epsg(nbac.CRS_EPSG).to_json_dict()


def table_hash(con, path: Path) -> str:
    """Order-independent hash of a GeoParquet file's rows, geometry normalised
    (automated-catalog-updates skill). Equal rows hash the same even when the
    bytes differ."""
    inner = (f"SELECT * EXCLUDE (bbox) REPLACE (ST_AsWKB(ST_Normalize(geometry)) "
             f"AS geometry) FROM read_parquet({lit(path)}, hive_partitioning = false)")
    return con.execute(f"SELECT sum(hash(t)::HUGEINT)::VARCHAR || ':' || count(*) "
                       f"FROM ({inner}) t").fetchone()[0]


def counts(con, table: str, col: str) -> dict:
    return {str(k): n for k, n in con.execute(
        f"SELECT {col}, count(*) FROM {table} GROUP BY 1 ORDER BY 1 NULLS FIRST").fetchall()}


def build_year(con, zpath: Path, year: int, release: str, vdate: str, out: Path) -> dict:
    tmp = Path(tempfile.mkdtemp(prefix=f"nbac-{year}-", dir=out))
    try:
        files = unzip(zpath, tmp, (".shp", ".shx", ".dbf", ".prj", ".cpg", ".shp.xml"))
        for s in (".shp", ".shx", ".dbf", ".prj", ".shp.xml"):
            check(s in files, f"{zpath.name}: no {s} member")
        check(fields_mod.extract(files[".shp.xml"]) == nbac.fields(),
              f"{zpath.name}: NRCan's attribute definitions differ from tools/fields.json. "
              "Review them, run tools/fields.py on the zip's .shp.xml, and rebuild")
        check(same_as_epsg3978(files[".prj"].read_text()),
              f"{zpath.name}: the .prj is not EPSG:3978")
        con.execute(f"CREATE OR REPLACE TABLE raw AS SELECT * FROM ST_Read({lit(files['.shp'])})")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    cols = [(r[0], r[1]) for r in con.execute("DESCRIBE raw").fetchall()]
    # ArcGIS adds its own geometry measures to some years (Shape_Area in 1973
    # and 2026): undocumented, in projected units, and not NBAC attributes.
    dropped = sorted(c for c, _t in cols if c in DROP)
    names = [c for c, _t in cols if c not in ("OGC_FID", "geom", *DROP)]
    check(names == list(nbac.fields()), f"{year}: columns {names} differ from tools/fields.json")
    n, years, versions, frac, empty, invalid = con.execute("""
        SELECT count(*), list(DISTINCT YEAR), list(DISTINCT VERSION),
               count(*) FILTER (WHERE YEAR != floor(YEAR) OR NFIREID != floor(NFIREID)
                                OR NFIREID IS NULL),
               count(*) FILTER (WHERE geom IS NULL OR ST_IsEmpty(geom)),
               count(*) FILTER (WHERE NOT ST_IsValid(geom)) FROM raw""").fetchone()
    check(n > 0, f"{year}: no rows")
    check(years == [year], f"{zpath.name}: YEAR values {years}, expected [{year}]")
    check(versions == [f"{release}_{vdate}"], f"{zpath.name}: VERSION values {versions}")
    check(frac == 0, f"{year}: {frac} rows with a fractional or missing YEAR or NFIREID")
    check(empty == 0, f"{year}: {empty} null or empty geometries")
    select = ", ".join(f"CAST({c} AS INTEGER) AS {c}" if c in ("YEAR", "NFIREID") else c
                       for c in names)
    # Repair: keep the polygon parts of ST_MakeValid's result. A valid
    # geometry is copied unchanged.
    con.execute(f"""
        CREATE OR REPLACE TABLE poly AS
        SELECT {select},
               CASE WHEN ST_IsValid(geom) THEN geom
                    ELSE ST_CollectionExtract(ST_MakeValid(geom), 3) END AS geometry
        FROM raw""")
    types = sorted(r[0] for r in con.execute(
        "SELECT DISTINCT ST_GeometryType(geometry)::VARCHAR FROM poly").fetchall())
    check(set(types) <= {"POLYGON", "MULTIPOLYGON"}, f"{year}: geometry types {types}")
    bad = con.execute("SELECT count(*) FROM poly WHERE NOT ST_IsValid(geometry) "
                      "OR ST_IsEmpty(geometry)").fetchone()[0]
    check(bad == 0, f"{year}: {bad} geometries invalid or empty after repair")
    got = {r[0]: r[1] for r in con.execute("DESCRIBE poly").fetchall()}
    for c, t in TYPES.items():
        check(got[c] == t, f"{year}: {c} is {got[c]}, expected {t}")
    ext = con.execute("SELECT min(ST_XMin(geometry)), min(ST_YMin(geometry)), "
                      "max(ST_XMax(geometry)), max(ST_YMax(geometry)) FROM poly").fetchone()
    # The WGS 84 extent from the transformed geometries (a projected bbox's
    # corners would miss the curved edges).
    ll = con.execute(f"""
        SELECT min(ST_XMin(g)), min(ST_YMin(g)), max(ST_XMax(g)), max(ST_YMax(g)) FROM (
          SELECT ST_Transform(geometry, 'EPSG:{nbac.CRS_EPSG}', 'EPSG:4326', always_xy := true) AS g
          FROM poly)""").fetchone()
    gtypes = sorted({"POLYGON": "Polygon", "MULTIPOLYGON": "MultiPolygon"}[t] for t in types)
    geo = {"version": "1.1.0", "primary_column": "geometry",
           "columns": {"geometry": {
               "encoding": "WKB", "geometry_types": gtypes, "crs": projjson(),
               "bbox": [float(v) for v in ext],
               "covering": {"bbox": {k: ["bbox", k] for k in ("xmin", "ymin", "xmax", "ymax")}}}}}
    dest = out / nbac.POLY / nbac.year_parquet_rel(year)
    dest.parent.mkdir(parents=True, exist_ok=True)
    con.execute(f"""
        COPY (
          SELECT * EXCLUDE (geometry), ST_AsWKB(geometry) AS geometry,
                 struct_pack(xmin := ST_XMin(geometry), ymin := ST_YMin(geometry),
                             xmax := ST_XMax(geometry), ymax := ST_YMax(geometry)) AS bbox
          FROM poly
          ORDER BY ST_Hilbert(geometry, ST_Extent(ST_MakeEnvelope({ext[0]}, {ext[1]},
                                                                  {ext[2]}, {ext[3]}))),
                   NFIREID, ADMIN_NAME, SIZE_HA
        ) TO {lit(dest)} (FORMAT parquet, COMPRESSION zstd, ROW_GROUP_SIZE 4096,
                          GEOPARQUET_VERSION 'NONE', KV_METADATA {{geo: {lit(json.dumps(geo))}}})""")
    sev_null = con.execute(f"SELECT count(*) FROM poly WHERE SEV_HIGH = {nbac.SEV_NULL}").fetchone()[0]
    return {
        "year": year, "release": release, "version_date": vdate, "rows": n,
        "dropped_columns": dropped,
        "repaired": invalid, "geometry_types": gtypes,
        "bbox": [round(float(v), 6) for v in ll],
        "proj_bbox": [round(float(v), 3) for v in ext],
        "row_hash": table_hash(con, dest),
        "sum_size_ha": round(con.execute("SELECT sum(SIZE_HA) FROM poly").fetchone()[0], 3),
        "fires": con.execute("SELECT count(DISTINCT NFIREID) FROM poly").fetchone()[0],
        "sev_null_rows": sev_null,
        "values": {c: counts(con, "poly", c) for c in ("FIRECAUS", "BASRC", "FIREMAPS",
                                                        "FIREMAPM", "ADMIN_NAME", "ADJ_FLAG",
                                                        "PRESCRIBED")},
        "columns": [[r[0], r[1]] for r in con.execute(
            f"DESCRIBE SELECT * FROM read_parquet({lit(dest)}, hive_partitioning = false)").fetchall()],
    }


def write_tile_source(con, files: list[Path], fgb: Path) -> None:
    """The tiles' input: every year in WGS 84, oldest first, as FlatGeobuf.
    Tippecanoe keeps the file's order (--preserve-input-order), so newer
    fires draw on top. With a spatial index GDAL would write the features in
    R-tree order instead, so the file is written without one and its order
    checked."""
    cols = ", ".join(f"strftime({c}, '%Y-%m-%d') AS {c}" if c.endswith("DATE") else c
                     for c in nbac.TILE_COLUMNS)
    src = "[" + ", ".join(lit(f) for f in files) + "]"
    con.execute(f"""
        COPY (SELECT {cols},
                     ST_Transform(geometry, 'EPSG:{nbac.CRS_EPSG}', 'EPSG:4326',
                                  always_xy := true) AS geometry
              FROM read_parquet({src}, hive_partitioning = false)
              ORDER BY YEAR, NFIREID, ADMIN_NAME, SIZE_HA)
        TO {lit(fgb)} (FORMAT gdal, DRIVER 'FlatGeobuf', SRS 'EPSG:4326',
                       LAYER_CREATION_OPTIONS 'SPATIAL_INDEX=NO')""")
    order = con.execute(f"SELECT bool_and(d >= 0) FROM (SELECT YEAR - lag(YEAR) OVER () AS d "
                        f"FROM ST_Read({lit(fgb)}))").fetchone()[0]
    check(order is not False, f"{fgb.name}: features are not in YEAR order")


def build_pmtiles(con, out: Path, years: list[int]) -> dict:
    """One PMTiles for every year, older fires first so newer ones draw on top."""
    files = [out / nbac.POLY / nbac.year_parquet_rel(y) for y in years]
    for f in files:
        check(f.exists(), f"{f}: missing; every year's GeoParquet is needed for the tiles")
    fgb = out / nbac.POLY / "tiles.fgb"
    write_tile_source(con, files, fgb)
    dest = out / nbac.POLY / f"{nbac.POLY}.pmtiles"
    try:
        subprocess.run(["tippecanoe", "-o", str(dest), "--force", "-q", *nbac.TIPPECANOE,
                        "-L", f"{nbac.LAYER}:{fgb}"], check=True)
    finally:
        fgb.unlink(missing_ok=True)
    return {"years": years, "tile_columns": nbac.TILE_COLUMNS, "layer": nbac.LAYER,
            "tippecanoe": nbac.TIPPECANOE}


def vat_counts(dbf: Path) -> dict[int, int]:
    """The Value/Count table NRCan's ArcGIS export ships beside the raster."""
    import duckdb
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial")
    return {int(v): int(c) for v, c in con.execute(
        f"SELECT Value, Count FROM ST_Read({lit(dbf)})").fetchall()}


def value_counts(path: Path) -> tuple[dict[int, int], str]:
    """Count of each pixel value (nodata excluded) and a hash of the pixels,
    shape, transform, CRS and nodata, read block by block."""
    import numpy as np
    import rasterio
    h = hashlib.sha256()
    total = np.zeros(65536, dtype=np.int64)
    with rasterio.open(path) as ds:
        h.update(json.dumps([ds.width, ds.height, list(ds.transform)[:6], ds.crs.to_epsg(),
                             ds.nodata, ds.dtypes[0]]).encode())
        for _ij, win in ds.block_windows(1):
            a = ds.read(1, window=win)
            total += np.bincount(a.ravel(), minlength=65536)
        # The hash runs over full-width strips so it does not depend on tiling.
        step = max(1, (1 << 27) // (ds.width * 2))
        for row in range(0, ds.height, step):
            win = rasterio.windows.Window(0, row, ds.width, min(step, ds.height - row))
            h.update(ds.read(1, window=win).tobytes())
        nodata = int(ds.nodata)
    total[nodata] = 0
    return {int(v): int(total[v]) for v in np.nonzero(total)[0]}, h.hexdigest()


def build_mrb(zpath: Path, res: str, vdate: str, out: Path) -> dict:
    import rasterio
    import rasterio.shutil
    from rasterio.crs import CRS
    tmp = Path(tempfile.mkdtemp(prefix=f"mrb-{res}-", dir=out))
    try:
        files = unzip(zpath, tmp, (".tif", ".vat.dbf"))
        check(".tif" in files and ".vat.dbf" in files, f"{zpath.name}: no .tif or .vat.dbf member")
        with rasterio.open(files[".tif"]) as ds:
            check(ds.count == 1 and ds.dtypes[0] == "uint16", f"{zpath.name}: not one uint16 band")
            check(ds.res == (nbac.MRB_ITEMS[res],) * 2, f"{zpath.name}: pixel size {ds.res}")
            check(same_as_epsg3978(ds.crs.to_wkt()), f"{zpath.name}: CRS is not EPSG:3978")
            check(ds.nodata == 65535, f"{zpath.name}: nodata {ds.nodata}")
        # Record the projection by its EPSG code; the grid is unchanged.
        with rasterio.open(files[".tif"], "r+", IGNORE_COG_LAYOUT_BREAK="YES") as ds:
            ds.crs = CRS.from_epsg(nbac.CRS_EPSG)
        dest = out / nbac.MRB / nbac.mrb_cog_rel(res)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with rasterio.Env(GDAL_NUM_THREADS="ALL_CPUS", GDAL_CACHEMAX=2048):
            rasterio.shutil.copy(str(files[".tif"]), str(dest), driver="COG", COMPRESS="DEFLATE",
                                 PREDICTOR="2", LEVEL="6", BLOCKSIZE="512",
                                 OVERVIEW_RESAMPLING="NEAREST", NUM_THREADS="ALL_CPUS",
                                 BIGTIFF="IF_SAFER")
        vat = vat_counts(files[".vat.dbf"])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    got, pixel_hash = value_counts(dest)
    check(got == vat, f"{res}: pixel value counts differ from the raster attribute table")
    with rasterio.open(dest) as ds:
        t = list(ds.transform)[:6]
        shape = [ds.height, ds.width]
        overviews = ds.overviews(1)
        from rasterio.warp import transform_bounds
        bbox = [round(v, 6) for v in transform_bounds(ds.crs, "EPSG:4326", *ds.bounds,
                                                      densify_pts=101)]
        proj_bbox = [round(v, 3) for v in ds.bounds]
    vals = sorted(got)
    return {"res": res, "version_date": vdate, "shape": shape, "transform": t,
            "bbox": bbox, "proj_bbox": proj_bbox, "overviews": overviews,
            "nodata": 65535, "min": vals[0], "max": vals[-1],
            "value_counts": {str(k): v for k, v in got.items()}, "pixel_hash": pixel_hash}


OVERVIEW_FACTOR = 32  # 30 m -> 960 m, then warped to zoom 7 (about 1.2 km)
OVERVIEW_READ_LEVEL = 4  # read the COG's 4x (120 m) internal overview


def overview_years(src: Path):
    """The 30 m raster at 960 m: each cell the latest year (the maximum) among
    the 8 x 8 pixels of the COG's 120 m nearest-neighbour overview inside it.
    That is a real year, the one "most recent burn" means, and a small fire is
    not lost to one sample per cell. Read in strips, so memory stays near
    200 MB. Returns (years, transform, crs, nodata)."""
    import numpy as np
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.windows import Window
    f, k = OVERVIEW_FACTOR, OVERVIEW_FACTOR // OVERVIEW_READ_LEVEL
    with rasterio.open(src) as ds:
        check(ds.res == (nbac.MRB_ITEMS[nbac.MRB_OVERVIEW_RES],) * 2, f"{src.name}: pixel size {ds.res}")
        check(OVERVIEW_READ_LEVEL in ds.overviews(1), f"{src.name}: no {OVERVIEW_READ_LEVEL}x overview")
        nodata = int(ds.nodata)
        h, w = ds.height // f, ds.width // f
        a = np.zeros((h, w), dtype=np.uint16)
        for r0 in range(0, h, 256):
            rows = min(256, h - r0)
            strip = ds.read(1, window=Window(0, r0 * f, w * f, rows * f),
                            out_shape=(rows * k, w * k), resampling=Resampling.nearest)
            strip[strip == nodata] = 0
            a[r0:r0 + rows] = strip.reshape(rows, k, w, k).max(axis=(1, 3))
        a[a == 0] = nodata
        return a, ds.transform * ds.transform.scale(f, f), ds.crs, nodata


def build_overview(src: Path, out: Path) -> dict:
    """An 8-bit RGBA COG of overview_years(src), one colour per decade, in Web
    Mercator on the GoogleMapsCompatible grid: maplibre-cog-protocol (the
    default style's cog:// source) reads only EPSG:3857 COGs."""
    import numpy as np
    import rasterio
    import rasterio.shutil
    dest = out / nbac.MRB / "overview.tif"
    dest.parent.mkdir(parents=True, exist_ok=True)
    a, transform, crs, nodata = overview_years(src)
    h, w = a.shape
    rgba = np.zeros((4, h, w), dtype=np.uint8)
    valid = a != nodata
    for lo, colour in nbac.MRB_DECADES:
        m = valid & (a >= lo) & (a < lo + 10)
        for b in range(3):
            rgba[b][m] = int(colour[1 + 2 * b:3 + 2 * b], 16)
    rgba[3][valid] = 255
    tmp = dest.with_name("overview.tmp.tif")
    # ALPHA=NON-PREMULTIPLIED writes ExtraSamples=unassociated alpha, which makes band
    # 4 ColorInterp=Alpha in the COG; ALPHA=UNSPECIFIED left it Undefined, so
    # readers drew the transparent area as an opaque fourth channel.
    prof = {"driver": "GTiff", "width": w, "height": h, "count": 4, "dtype": "uint8",
            "crs": crs, "transform": transform, "photometric": "RGB", "alpha": "NON-PREMULTIPLIED"}
    with rasterio.open(tmp, "w", **prof) as o:
        o.write(rgba)
        o.colorinterp = [rasterio.enums.ColorInterp.red, rasterio.enums.ColorInterp.green,
                         rasterio.enums.ColorInterp.blue, rasterio.enums.ColorInterp.alpha]
    try:
        rasterio.shutil.copy(str(tmp), str(dest), driver="COG", COMPRESS="DEFLATE",
                             TILING_SCHEME="GoogleMapsCompatible", ZOOM_LEVEL_STRATEGY="UPPER",
                             RESAMPLING="NEAREST",
                             OVERVIEW_RESAMPLING="NEAREST", ADD_ALPHA="NO")
    finally:
        tmp.unlink(missing_ok=True)
    # No PAM: statistics would otherwise land in an overview.tif.aux.xml.
    with rasterio.Env(GDAL_PAM_ENABLED="NO"), rasterio.open(dest) as o:
        check(o.crs.to_epsg() == 3857, f"{dest.name}: not EPSG:3857")
        check(o.colorinterp[3] == rasterio.enums.ColorInterp.alpha, f"{dest.name}: band 4 is not alpha")
        stats = o.stats(indexes=[1, 2, 3, 4], approx=False)
        return {"crs": "EPSG:3857", "shape": [o.height, o.width], "transform": list(o.transform)[:6],
                "valid_percent": round(100 * float(valid.mean()), 4),
                "band_stats": [{"minimum": s.min, "maximum": s.max, "mean": round(s.mean, 4),
                                "stddev": round(s.std, 4)} for s in stats]}


@contextlib.contextmanager
def flocked(path: Path, shared: bool = False):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as fh:
        fcntl.flock(fh, fcntl.LOCK_SH if shared else fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


@contextlib.contextmanager
def locked(work: Path, report_path: Path = REPORT):
    """One build at a time, for its whole run. Two locks, always in this
    order: one beside the report, so builds into different work dirs never
    overwrite each other's report entries, and <work>/.build.lock, so builds
    sharing a work dir never share downloads and tools/upload_data.py (which
    holds it shared) never reads a tree being promoted."""
    with flocked(report_path.with_name(".build_report.lock")), flocked(work / LOCK):
        yield


def upstream_names() -> tuple[dict[int, tuple[str, str, str]], dict[str, tuple[str, str]]]:
    """{year: (zip name, release, date)} and {res: (zip name, date)} from
    tools/upstream.json, the listing the last probe saw."""
    up = json.loads(UPSTREAM.read_text())
    years, mrb = {}, {}
    for name in up["files"]:
        if m := nbac.YEAR_ZIP.match(name):
            check(int(m[1]) not in years, f"two zips for {m[1]} in tools/upstream.json")
            years[int(m[1])] = (name, m[2], m[3])
        elif m := nbac.MRB_ZIP.match(name):
            check(m[2] not in mrb, f"two {m[2]} MRB zips in tools/upstream.json")
            mrb[m[2]] = (name, m[1])
    return years, mrb


def build(work: Path, years: list[int], mrb: list[str], tiles: bool, report_path: Path = REPORT,
          memory: str = "8GB", fresh: bool = False, overview: bool = False) -> dict:
    """Build the requested units into a staging dir, then merge their results
    into the report and promote all of them. The overview is rebuilt with the
    30 m raster, or with overview=True from the 30 m COG already in publish/. Nothing in publish/ or the report
    changes unless every unit built. The caller holds locked(work, report_path)."""
    publish = work / "publish"
    if (publish / INCOMPLETE).exists():
        raise SystemExit(f"{publish / INCOMPLETE} exists: a promotion was interrupted; "
                         "rebuild everything")
    up_years, up_mrb = upstream_names()
    con = connect(memory)
    staging = Path(tempfile.mkdtemp(prefix=".build-", dir=work))
    report = json.loads(report_path.read_text()) if report_path.exists() else {}
    new_years, new_mrb, extra = {}, {}, {}
    try:
        for y in years:
            name, release, vdate = up_years[y]
            print(f"== {y} ({name})", flush=True)
            z = fetch(work, name, fresh)
            rep = build_year(con, z, y, release, vdate, staging)
            rep["source"] = source_info(z)
            new_years[str(y)] = rep
        if tiles:
            # The tiles read every year: staged ones from this run, the rest
            # from publish/ (hard-linked into staging, so nothing is copied).
            all_years = sorted(up_years)
            for y in all_years:
                if str(y) in new_years:
                    continue
                f = publish / nbac.POLY / nbac.year_parquet_rel(y)
                check(f.exists(), f"{f} missing: build year {y} or download it first")
                link = staging / nbac.POLY / nbac.year_parquet_rel(y)
                link.parent.mkdir(parents=True, exist_ok=True)
                link.hardlink_to(f)
            print("== pmtiles", flush=True)
            extra["pmtiles"] = build_pmtiles(con, staging, all_years)
            for y in all_years:  # the borrowed links are not outputs
                if str(y) not in new_years:
                    (staging / nbac.POLY / nbac.year_parquet_rel(y)).unlink()
        for res in mrb:
            name, vdate = up_mrb[res]
            print(f"== mrb {res} ({name})", flush=True)
            z = fetch(work, name, fresh)
            rep = build_mrb(z, res, vdate, staging)
            rep["source"] = source_info(z)
            new_mrb[res] = rep
        if nbac.MRB_OVERVIEW_RES in mrb or overview:
            print("== overview", flush=True)
            base = staging if nbac.MRB_OVERVIEW_RES in mrb else publish
            src = base / nbac.MRB / nbac.mrb_cog_rel(nbac.MRB_OVERVIEW_RES)
            check(src.exists(), f"{src} missing: build it with --mrb")
            extra["overview"] = build_overview(src, staging)
        report.setdefault("years", {}).update(new_years)
        report.setdefault("mrb", {}).update(new_mrb)
        # A resolution the mirror no longer carries (the 250 m raster) leaves the report.
        report["mrb"] = {r: v for r, v in report["mrb"].items() if r in nbac.MRB_ITEMS}
        report.update(extra)
        fd, tmp_name = tempfile.mkstemp(prefix=".build_report-", suffix=".json",
                                        dir=report_path.parent)
        tmp_report = Path(tmp_name)
        try:
            with open(fd, "w") as fh:
                fh.write(json.dumps(report, indent=1, sort_keys=True) + "\n")
            publish.mkdir(parents=True, exist_ok=True)
            (publish / INCOMPLETE).write_text("promotion in progress\n")
            for f in sorted(staging.rglob("*")):
                if f.is_file():
                    dest = publish / f.relative_to(staging)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    f.replace(dest)
            tmp_report.replace(report_path)
            (publish / INCOMPLETE).unlink()
            record_first_hashes([*new_years.values(), *new_mrb.values()])
        finally:
            tmp_report.unlink(missing_ok=True)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    return report


def record_first_hashes(reps: list[dict]) -> None:
    """Fill in the sha256 of a zip tools/upstream.json has never hashed (the
    first build after `tools/sync.py --init`). A recorded hash is never
    replaced here: only tools/sync.py moves the state forward, so a hand build
    of different bytes still shows up as unpublished."""
    up = json.loads(UPSTREAM.read_text())
    changed = False
    for rep in reps:
        f = up["files"].get(rep["source"]["name"])
        if f is not None and not f.get("sha256"):
            f["sha256"] = rep["source"]["sha256"]
            changed = True
    if changed:
        UPSTREAM.write_text(json.dumps(up, indent=1) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", type=Path, required=True, help="work dir (holds src/ and publish/)")
    ap.add_argument("--years", default="", help="comma-separated fire years")
    ap.add_argument("--mrb", action="store_true", help="build the most-recent-burn rasters")
    ap.add_argument("--overview", action="store_true",
                    help="rebuild the most-recent-burn overview from the 30 m COG in <work>/publish")
    ap.add_argument("--no-tiles", action="store_true", help="skip the PMTiles rebuild")
    ap.add_argument("--memory", default="8GB", help="DuckDB memory limit")
    ap.add_argument("--fresh", action="store_true", help="download again even if cached")
    args = ap.parse_args()
    up_years, up_mrb = upstream_names()
    years = [int(y) for y in args.years.split(",") if y]
    unknown = sorted(set(years) - set(up_years))
    if unknown:
        raise SystemExit(f"no zip for {unknown} in tools/upstream.json")
    if not years and not args.mrb and not args.overview:
        years, mrb = sorted(up_years), sorted(up_mrb)
    else:
        mrb = sorted(up_mrb) if args.mrb else []
    tiles = bool(years) and not args.no_tiles
    with locked(args.work.resolve(), REPORT):
        build(args.work.resolve(), years, mrb, tiles, REPORT, args.memory, args.fresh,
              overview=args.overview)
    print(f"wrote {REPORT}")


if __name__ == "__main__":
    main()
