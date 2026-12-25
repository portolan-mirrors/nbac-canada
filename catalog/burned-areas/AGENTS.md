# Agent guide: NBAC burned area polygons

Every claim here is quoted from NRCan's metadata (the ISO record and the `.shp.xml` in each
zip; the column definitions are in [README.md](README.md#columns)) or checked by the query
beside it. Row counts and areas are not written here: read `table:row_count` in
`collection.json`, or run the queries.

## What a row is

One burned area polygon of one fire year, in one jurisdiction. NRCan: NFIREID "is a uniquely
assigned ID to each fire event over a spatial region and for a specific year. It is the
common ID used to link a fire event crossing a provincial, territorial, or national park
boundary for a specific year." So a fire is `(YEAR, NFIREID)` and a row is
`(YEAR, NFIREID, ADMIN_NAME)`:

<!-- claim-check: SELECT YEAR, NFIREID, ADMIN_NAME FROM read_parquet('s3://us-west-2.opendata.source.coop/portolan-mirrors/nbac-canada/burned-areas/YEAR=*/*.parquet') GROUP BY ALL HAVING count(*) > 1 -->
<!-- claim-check: SELECT GID FROM read_parquet('s3://us-west-2.opendata.source.coop/portolan-mirrors/nbac-canada/burned-areas/YEAR=*/*.parquet') WHERE GID IS DISTINCT FROM YEAR::VARCHAR || '_' || NFIREID::VARCHAR -->

`GID` is `<YEAR>_<NFIREID>`, so it names the fire, not the row. Count fires with
`count(DISTINCT NFIREID)` within a year (or `count(DISTINCT GID)` across years), and areas
with `sum(SIZE_HA)` over rows.

## Files and partitions

- `YEAR=<year>/nbac_<year>.parquet`: GeoParquet 1.1, EPSG:3978, a `bbox` covering column,
  rows in Hilbert order. Every file holds one fire year and one `VERSION`.
- The S3 glob reads every year with no credentials (the bucket is public). DuckDB adds the
  hive key `YEAR` from the path:

```sql
INSTALL spatial; LOAD spatial; INSTALL httpfs; LOAD httpfs;
SET s3_region = 'us-west-2';
SELECT YEAR, count(DISTINCT NFIREID) AS fires, round(sum(SIZE_HA)) AS hectares
FROM read_parquet('s3://us-west-2.opendata.source.coop/portolan-mirrors/nbac-canada/burned-areas/YEAR=*/*.parquet',
                  hive_partitioning = true)
WHERE YEAR BETWEEN 2019 AND 2025
GROUP BY YEAR ORDER BY YEAR;
```

- Over HTTPS name the files (an HTTPS URL cannot be listed). `items.parquet` lists them, with
  each year's release:

```sql
INSTALL httpfs; LOAD httpfs;
SELECT id, "nbac:release", assets.data.href AS parquet
FROM read_parquet('https://data.source.coop/portolan-mirrors/nbac-canada/burned-areas/items.parquet')
WHERE "nbac:release" <> 'R3'
ORDER BY id;
```

## CRS and what it costs

EPSG:3978 is NAD83 / Canada Atlas Lambert, a conformal projection in metres: shapes are true
but areas are not. Use `SIZE_HA` for area (NRCan computes it in Canada Albers Equal Area).
To filter by a longitude/latitude, transform the point into EPSG:3978 rather than every
polygon out of it, and let the `bbox` column skip row groups. DuckDB 2.0 requires
`geometry_always_xy` to be set before any transform:

```sql
-- Fires that burned within 20 km of Kelowna, BC (-119.50, 49.89), 2003 to 2023.
INSTALL spatial; LOAD spatial; INSTALL httpfs; LOAD httpfs;
SET geometry_always_xy = true; SET s3_region = 'us-west-2';
WITH p AS (SELECT ST_Transform(ST_Point(-119.50, 49.89), 'EPSG:4326', 'EPSG:3978') AS g)
SELECT YEAR, GID, FIRECAUS, round(SIZE_HA) AS ha
FROM read_parquet('s3://us-west-2.opendata.source.coop/portolan-mirrors/nbac-canada/burned-areas/YEAR=*/*.parquet',
                  hive_partitioning = true), p
WHERE YEAR BETWEEN 2003 AND 2023
  AND bbox.xmin < ST_X(p.g) + 20000 AND bbox.xmax > ST_X(p.g) - 20000
  AND bbox.ymin < ST_Y(p.g) + 20000 AND bbox.ymax > ST_Y(p.g) - 20000
  AND ST_DWithin(geometry, p.g, 20000)
ORDER BY YEAR;
```

## Quirks that produce silently wrong answers

- **Severity sentinel.** The five `SEV_*` columns are the percent of the polygon in each burn
  severity class, from the Canadian Categorical Burn Severity product, and they sum to 100
  where severity was mapped. Where it was not, all five are -9999 together, and only R3 years
  have any mapped severity:

<!-- claim-check: SELECT YEAR FROM read_parquet('s3://us-west-2.opendata.source.coop/portolan-mirrors/nbac-canada/burned-areas/YEAR=*/*.parquet') WHERE ((SEV_HIGH = -9999) <> (SEV_LOW = -9999)) OR ((SEV_HIGH = -9999) <> (SEV_MOD = -9999)) OR ((SEV_HIGH = -9999) <> (SEV_UNCHD = -9999)) OR ((SEV_HIGH = -9999) <> (SEV_NODATA = -9999)) -->
<!-- claim-check: SELECT YEAR FROM read_parquet('s3://us-west-2.opendata.source.coop/portolan-mirrors/nbac-canada/burned-areas/YEAR=*/*.parquet') WHERE SEV_HIGH <> -9999 AND (VERSION NOT LIKE 'R3_%' OR abs(SEV_UNCHD + SEV_LOW + SEV_MOD + SEV_HIGH + SEV_NODATA - 100) > 0.01) -->

```sql
-- Area-weighted share of high severity per R3 year, 2015 onward, sentinel excluded.
INSTALL httpfs; LOAD httpfs; SET s3_region = 'us-west-2';
SELECT YEAR, round(sum(SEV_HIGH * SIZE_HA) / sum(SIZE_HA), 1) AS pct_high
FROM read_parquet('s3://us-west-2.opendata.source.coop/portolan-mirrors/nbac-canada/burned-areas/YEAR=*/*.parquet',
                  hive_partitioning = true)
WHERE SEV_HIGH <> -9999 AND YEAR >= 2015
GROUP BY YEAR ORDER BY YEAR;
```

- **Releases.** NRCan's metadata: R1 "captures the majority of burned area across the
  country. Some smaller fires may not yet be mapped and are therefore not included in R1." R2
  "incorporates agency fire data to map all remaining fires and add detailed fire
  information, including ignition cause and fire dates" and "is considered the official NBAC
  estimate of burned area for a given fire year"; R3 "incorporates post-fire burn severity
  information". A year's numbers move when its next release lands, and "some
  fire identifiers (NFIREID) may be revised" in R2. Check `nbac:release` on the item or
  `VERSION` on the row before comparing years.
- **Flags are strings.** `ADJ_FLAG` and `PRESCRIBED` hold the string 'true' or null, never
  'false'. Filter with `PRESCRIBED = 'true'` or `PRESCRIBED IS NULL`.

<!-- claim-check: SELECT DISTINCT ADJ_FLAG, PRESCRIBED FROM read_parquet('s3://us-west-2.opendata.source.coop/portolan-mirrors/nbac-canada/burned-areas/YEAR=*/*.parquet') WHERE coalesce(ADJ_FLAG, 'true') <> 'true' OR coalesce(PRESCRIBED, 'true') <> 'true' -->

- **Adjusted areas.** NRCan: "Where ADJ_FLAG = true, an adjusted area burned estimate is
  used" for `SIZE_HA`; the adjustment models are in
  [Skakun et al. 2021](https://doi.org/10.1088/1748-9326/abfb2c).
- **Undefined cause.** `FIRECAUS` holds 'Undefined' in some rows beside the three values the
  metadata defines ('Undetermined', 'Natural', 'Human'). NRCan does not say how 'Undefined'
  differs from 'Undetermined'; group them if you need a clean three-way split:

```sql
INSTALL httpfs; LOAD httpfs; SET s3_region = 'us-west-2';
SELECT FIRECAUS, count(*) AS polygons, min(YEAR) AS first_year, max(YEAR) AS last_year
FROM read_parquet('s3://us-west-2.opendata.source.coop/portolan-mirrors/nbac-canada/burned-areas/YEAR=*/*.parquet', hive_partitioning = true)
GROUP BY FIRECAUS ORDER BY polygons DESC;
```
- **One code, two places.** NRCan's coded values give `ADMIN_DIV` 'GB' two meanings:
  Georgian Bay Islands National Park of Canada and CFB Goose Bay. Decode `ADMIN_DIV` with
  `ADMIN_NAME` ('PC' for a park, 'DND' for a base), never by the code alone.

<!-- claim-check: SELECT ADMIN_NAME FROM read_parquet('s3://us-west-2.opendata.source.coop/portolan-mirrors/nbac-canada/burned-areas/YEAR=*/*.parquet') WHERE ADMIN_DIV = 'GB' AND ADMIN_NAME NOT IN ('PC', 'DND') -->

- **Dates.** `HS_SDATE`/`HS_EDATE` are the first and last CWFIS hotspot detected within the
  fire, `AG_SDATE`/`AG_EDATE` the agency's start and end dates, and `CAPDATE` the acquisition
  date of the source data (GPS, air photo or satellite image). Any can be null.
- **Overlap across years.** Land that burned twice is in two years. A sum of `SIZE_HA` over
  years is area burned, not land burned; for "land that ever burned", dissolve the geometry
  or use the [Most Recent Burn rasters](../most-recent-burn/AGENTS.md).

## Accuracy and biases

- NRCan's metadata gives no accuracy figure for the perimeters or the areas; it cites the method
  papers listed in the [catalog README](../README.md#license-and-citation) (Hall et al. 2020 for
  the composite, Skakun et al. 2021 for the area adjustments). Do not quote an error margin from
  this catalog.
- The mapping method changes over the record. NRCan extended the series back to 1972 with
  Landsat MSS imagery (Skakun et al. 2024, "Mapping wildfires in Canada with Landsat MSS to
  extend the National Burned Area Composite (NBAC) time series back to 1972"), and `BASRC`
  records which product drew each polygon. The decade query under
  Recipes shows the mix, so a trend across decades also compares methods.
- A year still in R1 (`nbac:release` on its item) leaves some smaller fires unmapped by NRCan's
  description, so its totals are low against R2 and R3 years until its next release.

## Recipes

Area and fire count by province or territory for one year (`ADMIN_NAME` codes are decoded in
the README; 'PC' is Parks Canada land, 'DND' National Defence):

```sql
INSTALL httpfs; LOAD httpfs;
SELECT ADMIN_NAME, count(DISTINCT NFIREID) AS fires, round(sum(SIZE_HA)) AS hectares
FROM read_parquet('https://data.source.coop/portolan-mirrors/nbac-canada/burned-areas/YEAR=2023/nbac_2023.parquet')
GROUP BY ADMIN_NAME ORDER BY hectares DESC;
```

Who mapped the perimeters, by decade (`BASRC`: NRCan's MAFiMS, C2C and TFMS products, or the
agencies):

```sql
INSTALL httpfs; LOAD httpfs; SET s3_region = 'us-west-2';
SELECT (YEAR // 10) * 10 AS decade, BASRC, count(*) AS polygons
FROM read_parquet('s3://us-west-2.opendata.source.coop/portolan-mirrors/nbac-canada/burned-areas/YEAR=*/*.parquet',
                  hive_partitioning = true)
GROUP BY ALL ORDER BY decade, polygons DESC;
```

## Related

- [`most-recent-burn`](../most-recent-burn/AGENTS.md): the same polygons rasterized to the
  year each cell last burned.
- The CWFIS folder also has NRCan's summary statistics workbook (the `summary-stats` asset)
  and a single-file composite of all years (the collection's `alternate` link); this mirror
  converts the per-year zips.

## Provenance

Each item's `source` asset is the CWFIS zip of that year with the sha256 this mirror read.
[tools/build_data.py](https://github.com/portolan-mirrors/nbac-canada/blob/main/tools/build_data.py)
copies every attribute; the only changes are YEAR and NFIREID stored as integers, ArcGIS's
`Shape_Area` dropped where present, and invalid polygons repaired with ST_MakeValid.
