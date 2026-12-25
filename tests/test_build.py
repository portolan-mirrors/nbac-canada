#!/usr/bin/env python3
"""Behaviour of tools/build_data.py on tiny synthetic NBAC zips.

No download. The test writes a small fire-year shapefile zip (with a .prj
in ESRI's name for EPSG:3978, a .shp.xml generated from tools/fields.json,
an extra Shape_Area column and a self-intersecting polygon) and a small
Most Recent Burn GeoTIFF zip with its raster attribute table, then checks:

- the year builds to GeoParquet in EPSG:3978 with YEAR and NFIREID as
  integers, Shape_Area dropped, the bowtie repaired, every other value
  unchanged, and a bbox covering;
- a zip whose VERSION or YEAR disagrees with its name, or whose definitions
  differ from tools/fields.json, stops the build;
- the raster builds to a COG with every pixel and the nodata kept, and a
  raster attribute table that disagrees stops the build;
- a failing unit leaves publish/ and the report as they were.

    python3 tests/test_build.py
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

try:
    import duckdb
    import numpy as np
    import rasterio
    import rasterio.shutil
    from rasterio.transform import from_origin
except ImportError:
    print("skip: duckdb, numpy or rasterio not installed (pip install -r requirements.txt)")
    raise SystemExit(0)

import build_data as bd  # noqa: E402
import nbac  # noqa: E402

failures: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("ok    " if cond else "FAIL  ") + msg)
    if not cond:
        failures.append(msg)


def raises(fn, msg: str) -> None:
    try:
        fn()
    except SystemExit:
        check(True, msg)
        return
    check(False, msg)


ESRI_PRJ = ('PROJCS["Canada_Lambert_Conformal_Conic",GEOGCS["GCS_North_American_1983",'
            'DATUM["D_North_American_1983",SPHEROID["GRS_1980",6378137.0,298.257222101]],'
            'PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433]],'
            'PROJECTION["Lambert_Conformal_Conic"],PARAMETER["False_Easting",0.0],'
            'PARAMETER["False_Northing",0.0],PARAMETER["Central_Meridian",-95.0],'
            'PARAMETER["Standard_Parallel_1",49.0],PARAMETER["Standard_Parallel_2",77.0],'
            'PARAMETER["Latitude_Of_Origin",49.0],UNIT["Meter",1.0]]')


def shp_xml(fields: dict) -> str:
    """An ESRI metadata file carrying the definitions in `fields`."""
    from xml.sax.saxutils import escape
    attrs = "".join(
        f"<attr><attrlabl>{escape(k)}</attrlabl><attrdef>{escape(v['definition'])}\n"
        f"==================================\nFR</attrdef>"
        + "".join(f"<attrdomv><edom><edomv>{escape(e['value'])}</edomv>"
                  f"<edomvd>{escape(e['meaning'])} // FR</edomvd></edom></attrdomv>"
                  for e in v["values"]) + "</attr>"
        for k, v in fields.items())
    return f"<metadata><eainfo><detailed>{attrs}</detailed></eainfo></metadata>"


def year_zip(d: Path, year: int, version: str, name: str, fields: dict | None = None) -> Path:
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial")
    shp = d / f"{name}.shp"
    con.execute(f"""
        COPY (SELECT {year}.0::DOUBLE AS YEAR, n::DOUBLE AS NFIREID, 'MAFiMS' AS BASRC,
                     'Landsat' AS FIREMAPS, 'Processed imagery' AS FIREMAPM, 'Natural' AS FIRECAUS,
                     DATE '{year}-07-01' AS HS_SDATE, DATE '{year}-07-09' AS HS_EDATE,
                     NULL::DATE AS AG_SDATE, NULL::DATE AS AG_EDATE, NULL::DATE AS CAPDATE,
                     (100.5 * n)::DOUBLE AS SIZE_HA, NULL::VARCHAR AS ADJ_FLAG, 'NT' AS ADMIN_NAME,
                     NULL::VARCHAR AS ADMIN_DIV, NULL::VARCHAR AS PRESCRIBED,
                     -9999.0::DOUBLE AS SEV_UNCHD, -9999.0::DOUBLE AS SEV_LOW, -9999.0::DOUBLE AS SEV_MOD,
                     -9999.0::DOUBLE AS SEV_HIGH, -9999.0::DOUBLE AS SEV_NODATA, '{version}' AS VERSION,
                     '{year}_' || n AS GID, 1.0::DOUBLE AS Shape_Area,
                     CASE WHEN n = 2
                          THEN ST_GeomFromText('POLYGON((0 1000000, 1000 1001000, 1000 1000000, 0 1001000, 0 1000000))')
                          ELSE ST_Buffer(ST_Point(-1000000 + n * 5000, 1500000), 1000) END AS geom
              FROM range(1, 4) t(n))
        TO {bd.lit(shp)} (FORMAT gdal, DRIVER 'ESRI Shapefile')""")
    (d / f"{name}.prj").write_text(ESRI_PRJ)
    (d / f"{name}.shp.xml").write_text(shp_xml(fields or nbac.fields()))
    z = d / f"{name}.zip"
    with zipfile.ZipFile(z, "w") as zf:
        for f in d.glob(f"{name}.*"):
            if f.suffix != ".zip":
                zf.write(f, f.name)
    return z


def mrb_zip(d: Path, name: str, wrong_vat: bool = False) -> tuple[Path, np.ndarray]:
    # 30 m cells, large enough that the COG gets the 4x overview the
    # collection overview reads.
    a = np.full((1800, 2100), 65535, dtype="uint16")
    a[30:600, 30:900] = 1975
    a[900:1500, 600:1950] = 2023
    a[960:1280, 600:620] = 2001  # an older fire beside the 2023 one
    a[0, 0] = 2026
    tif = d / f"{name}.tif"
    prof = {"driver": "GTiff", "width": 2100, "height": 1800, "count": 1, "dtype": "uint16",
            "crs": rasterio.crs.CRS.from_wkt(ESRI_PRJ), "nodata": 65535,
            "transform": from_origin(-2_000_000, 2_000_000, 30, 30)}
    # NRCan ships COGs, which GDAL refuses to update in place without an
    # explicit option; write one so the test covers that.
    plain = d / f"{name}.plain.tif"
    with rasterio.open(plain, "w", **prof) as o:
        o.write(a, 1)
    rasterio.shutil.copy(str(plain), str(tif), driver="COG", COMPRESS="LZW")
    plain.unlink()
    vals, counts = np.unique(a[a != 65535], return_counts=True)
    if wrong_vat:
        counts = counts + 1
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial")
    rows = " UNION ALL ".join(f"SELECT {int(v)}::BIGINT AS Value, {int(c)}::DOUBLE AS Count"
                              for v, c in zip(vals, counts))
    con.execute(f"COPY ({rows}) TO {bd.lit(d / (name + '.tif.vat.dbf'))} "
                "(FORMAT gdal, DRIVER 'ESRI Shapefile')")
    z = d / f"{name}.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.write(tif, tif.name)
        zf.write(d / f"{name}.tif.vat.dbf", f"{name}.tif.vat.dbf")
    return z, a


with tempfile.TemporaryDirectory(prefix="nbac 'test ") as tmp:
    t = Path(tmp)
    out = t / "out"
    out.mkdir()
    con = bd.connect("1GB")

    z = year_zip(t, 2030, "R1_20301015", "NBAC_2030_R1_20301015")
    rep = bd.build_year(con, z, 2030, "R1", "20301015", out)
    pq = out / nbac.POLY / nbac.year_parquet_rel(2030)
    check(pq.exists(), "the year's GeoParquet is written at its hive path")
    cols = {r[0]: r[1] for r in con.execute(
        f"DESCRIBE SELECT * FROM read_parquet({bd.lit(pq)}, hive_partitioning=false)").fetchall()}
    check(cols.get("YEAR") == "INTEGER" and cols.get("NFIREID") == "INTEGER", "YEAR and NFIREID are integers")
    check("Shape_Area" not in cols and "OGC_FID" not in cols, "Shape_Area and GDAL's row number are dropped")
    check(rep["dropped_columns"] == ["Shape_Area"], "the report names the dropped column")
    check(rep["rows"] == 3 and rep["repaired"] == 1, "three rows, the bowtie repaired")
    geo = json.loads(con.execute(f"SELECT decode(value) FROM parquet_kv_metadata({bd.lit(pq)}) "
                                 "WHERE decode(key) = 'geo'").fetchone()[0])
    col = geo["columns"]["geometry"]
    check(col["crs"]["id"]["code"] == 3978 and "covering" in col, "GeoParquet declares EPSG:3978 and a bbox covering")
    vals = con.execute(f"SELECT SIZE_HA, VERSION, SEV_HIGH FROM read_parquet({bd.lit(pq)}, hive_partitioning=false) "
                       "ORDER BY NFIREID").fetchall()
    check(vals == [(100.5, "R1_20301015", -9999.0), (201.0, "R1_20301015", -9999.0),
                   (301.5, "R1_20301015", -9999.0)], "attribute values are unchanged")
    check(-180 < rep["bbox"][0] < rep["bbox"][2] < 0 and 40 < rep["bbox"][1] < rep["bbox"][3] < 90,
          "the item bbox is in WGS 84")
    raises(lambda: bd.build_year(con, z, 2030, "R2", "20301015", out), "a VERSION unlike the name stops the build")
    raises(lambda: bd.build_year(con, z, 2031, "R1", "20301015", out), "a YEAR unlike the name stops the build")
    f2 = json.loads(json.dumps(nbac.fields()))
    f2["YEAR"]["definition"] = "Something else."
    (t / "x").mkdir()
    zdiff = year_zip(t / "x", 2030, "R1_20301015", "NBAC_2030_R1_20301015", fields=f2)
    raises(lambda: bd.build_year(con, zdiff, 2030, "R1", "20301015", out),
           "changed definitions in the .shp.xml stop the build")
    # Tiles: features reach tippecanoe oldest first, so newer fires draw on
    # top. Three years of 60 fires scattered over the same 2,000 km square:
    # any spatial order (an R-tree sorts along a Hilbert curve) breaks YEAR
    # order, so an indexed FlatGeobuf fails write_tile_source's check.
    base = out / nbac.POLY / nbac.year_parquet_rel(2030)
    shifted = [out / nbac.POLY / nbac.year_parquet_rel(y) for y in (2029, 2031)]
    for f in shifted:
        f.parent.mkdir(parents=True, exist_ok=True)
    con.execute("SELECT setseed(0.42)")
    scattered = t / "scattered.parquet"
    con.execute(f"""COPY (SELECT * REPLACE (ST_Translate(geometry, random() * 2e6, random() * 2e6)
                                     AS geometry)
                    FROM read_parquet({bd.lit(base)}, hive_partitioning = false), range(20))
                 TO {bd.lit(scattered)} (FORMAT parquet)""")
    for y, f in ((2029, shifted[0]), (2030, t / "y2030.parquet"), (2031, shifted[1])):
        con.execute(f"COPY (SELECT * REPLACE ({y} AS YEAR, ST_Translate(geometry, random() * 1e4, 0) "
                    f"AS geometry) FROM read_parquet({bd.lit(scattered)})) TO {bd.lit(f)} (FORMAT parquet)")
    files = [shifted[0], t / "y2030.parquet", shifted[1]]
    fgb = t / "tiles.fgb"
    bd.write_tile_source(con, files, fgb)
    got = [r[0] for r in con.execute(f"SELECT YEAR FROM ST_Read({bd.lit(fgb)})").fetchall()]
    check(got == sorted(got) and len(got) == 180, "the tile source holds every fire, oldest first")
    if shutil.which("tippecanoe"):
        saved = t / "real2030.parquet"
        shutil.copy(base, saved)
        shutil.copy(t / "y2030.parquet", base)
        rep_t = bd.build_pmtiles(con, out, [2029, 2030, 2031])
        saved.replace(base)
        check(rep_t["years"] == [2029, 2030, 2031] and (out / nbac.POLY / f"{nbac.POLY}.pmtiles").exists(),
              "the PMTiles build")
    else:
        print("skip  tippecanoe not installed: the PMTiles build")
    for f in shifted:
        f.unlink()

    check(bd.same_as_epsg3978(ESRI_PRJ), "ESRI's Canada_Lambert_Conformal_Conic is EPSG:3978")
    check(not bd.same_as_epsg3978(rasterio.crs.CRS.from_epsg(3347).to_wkt()),
          "another Lambert projection (EPSG:3347) is not")

    m = t / "m"
    m.mkdir()
    zm, a = mrb_zip(m, "NBAC_MRB_20301015_30m")
    rep = bd.build_mrb(zm, "30m", "20301015", out)
    cog = out / nbac.MRB / nbac.mrb_cog_rel("30m")
    with rasterio.open(cog) as ds:
        check(ds.crs.to_epsg() == 3978 and ds.nodata == 65535, "the COG is EPSG:3978 with nodata 65535")
        check(np.array_equal(ds.read(1), a), "every pixel is unchanged")
    check(rep["min"] == 1975 and rep["max"] == 2026, "the report has the year range")
    years, _t, _crs, _nd = bd.overview_years(cog)
    check(years.shape == (1800 // 32, 2100 // 32), "the overview grid is 960 m")
    check(years[31, 19] == 2023, "a 960 m cell holding 2001 and 2023 shows the latest year")
    check(years[5, 5] == 1975 and years[45, 5] == 65535, "a burned cell keeps its year, an unburned one is nodata")
    ov = bd.build_overview(cog, out)
    check(ov["band_stats"][3]["maximum"] == 255, "the overview has an alpha band")
    with rasterio.open(out / nbac.MRB / "overview.tif") as o:
        check(o.crs.to_epsg() == 3857 and ov["crs"] == "EPSG:3857",
              "the overview is Web Mercator, as maplibre-cog-protocol needs")
    check(not list(out.rglob("*.aux.xml")), "no GDAL .aux.xml sidecar is left beside the outputs")
    m2 = t / "m2"
    m2.mkdir()
    zbad, _a = mrb_zip(m2, "NBAC_MRB_20301015_30m", wrong_vat=True)
    raises(lambda: bd.build_mrb(zbad, "30m", "20301015", out),
           "pixel counts unlike the attribute table stop the build")

    # Orchestration: a failing unit leaves publish/ and the report untouched.
    work = t / "work"
    (work / "src").mkdir(parents=True)
    (work / "publish").mkdir()
    shutil.copy(zbad, work / "src" / zbad.name)
    rp = t / "report.json"
    rp.write_text('{"years": {}, "mrb": {}}\n')
    up_save = bd.UPSTREAM
    state = t / "upstream.json"
    state.write_text(json.dumps({"files": {zbad.name: {}}}))
    bd.UPSTREAM = state
    try:
        raises(lambda: bd.build(work, [], ["30m"], False, rp, "1GB"), "a failing raster stops the build")
    finally:
        bd.UPSTREAM = up_save
    check(rp.read_text() == '{"years": {}, "mrb": {}}\n', "the report is unchanged after a failure")
    check(not any((work / "publish").rglob("*.tif")), "nothing was promoted after a failure")

if failures:
    raise SystemExit(1)
print("build gates passed")
