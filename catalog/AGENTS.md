# Agent guide: National Burned Area Composite (NBAC), Canada

Every claim here is quoted from Natural Resources Canada's metadata or measured with the
query beside it. The published root is
<https://data.source.coop/portolan-mirrors/nbac-canada/catalog.json>.

## What this catalog holds

- [`burned-areas`](burned-areas/AGENTS.md): NBAC's burned area polygons, one GeoParquet hive
  partition (`YEAR=<year>/nbac_<year>.parquet`) and one STAC item per fire year, the items
  grouped in decade subcatalogs. Start here for any question about a fire, a year or a region.
- [`most-recent-burn`](most-recent-burn/AGENTS.md): NRCan's 30 m raster of the year each cell
  last burned (one COG at collection level; NRCan's 250 m version is not mirrored). Use it
  for "how long since this place burned", not for counts or
  areas of fires.

The two collections come from the same NBAC version (the `VERSION` date in the polygons, the
`nbac:version` of the raster collection); a fire year that later gets a new release changes the
polygons before NRCan republishes the raster.

## How to read it

The GeoParquet is in EPSG:3978 (NAD83 / Canada Atlas Lambert, metres), not WGS 84. DuckDB 2.0
requires `geometry_always_xy` to be set before `ST_Transform` (it raises an error otherwise);
set it to true so the axes are longitude, latitude:

```sql
INSTALL spatial; LOAD spatial; INSTALL httpfs; LOAD httpfs;
SET geometry_always_xy = true;
SELECT GID, ADMIN_NAME, round(SIZE_HA) AS ha,
       ST_AsText(ST_Centroid(ST_Transform(geometry, 'EPSG:3978', 'EPSG:4326'))) AS centroid_lonlat
FROM read_parquet('https://data.source.coop/portolan-mirrors/nbac-canada/burned-areas/YEAR=2023/nbac_2023.parquet')
ORDER BY SIZE_HA DESC LIMIT 3;
```

To scan every year, read the hive glob from S3 (the bucket is public; set only its region):

```sql
INSTALL httpfs; LOAD httpfs; SET s3_region = 'us-west-2';
SELECT YEAR, count(DISTINCT NFIREID) AS fires
FROM read_parquet('s3://us-west-2.opendata.source.coop/portolan-mirrors/nbac-canada/burned-areas/YEAR=*/*.parquet',
                  hive_partitioning = true)
GROUP BY YEAR ORDER BY YEAR DESC LIMIT 5;
```

or read `items.parquet` to find the partitions first:

```sql
INSTALL httpfs; LOAD httpfs;
SELECT id, "nbac:release", "table:row_count"
FROM read_parquet('https://data.source.coop/portolan-mirrors/nbac-canada/burned-areas/items.parquet')
ORDER BY id DESC LIMIT 5;
```

## Join keys

- Within `burned-areas`, a fire is `(YEAR, NFIREID)`, or `GID` (`<year>_<NFIREID>`). A fire
  that crosses a provincial, territorial or national park boundary has one row per
  jurisdiction under the same key (NRCan: NFIREID "is the common ID used to link a fire event
  crossing a provincial, territorial, or national park boundary for a specific year").
- NRCan warns that in the R2 release "some fire identifiers (NFIREID) may be revised", so do
  not join NFIREID across releases of the same year.
- The raster joins to the polygons only spatially (a cell's value is the `YEAR` of the newest
  polygon covering it).

## Quirks that produce silently wrong answers

- Severity columns (`SEV_*`) hold -9999 where severity was not mapped. Averages that do not
  filter it out are wrong.
- `SIZE_HA` is NRCan's area in Canada Albers Equal Area, adjusted where `ADJ_FLAG` is 'true'.
  `ST_Area(geometry)` in EPSG:3978 (a conformal projection) is not the same number.
- The hive key turns `YEAR` into BIGINT when DuckDB reads the glob with partitioning on; the
  column inside each file is INTEGER.
- Rows overlap across years where land burned twice; summing areas over years counts it twice.

## Structure

Assets and structural links resolve relative to the object that carries them. Each catalog,
collection and item also has an absolute `self` link under the public root.
