# NBAC burned area polygons, one partition per fire year

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/collection.json) · [Source repository](https://github.com/portolan-mirrors/nbac-canada) · [Report a problem](https://github.com/portolan-mirrors/nbac-canada/issues) · [Hosting repository](https://source.coop/portolan-mirrors/nbac-canada)

Every burned area polygon in Natural Resources Canada's [National Burned Area Composite](https://cwfis.cfs.nrcan.gc.ca/en/catalogue/results/537a1fd0-698e-4a7b-85a1-e02581ae78b2) (NBAC), the national record of wildfire perimeters in Canada for each fire year since 1972. NBAC combines provincial, territorial and Parks Canada agency perimeters with NRCan's own satellite mapping, picking the best available perimeter for each fire. One GeoParquet partition and one STAC item per fire year, converted from the CWFIS shapefile zips with the attributes unchanged, plus PMTiles for the map. Read the [agent guide](AGENTS.md) before querying: a fire that crosses a boundary has one row per jurisdiction, and the severity columns use -9999 for not mapped.

The mirror holds 53,560 polygons in 55 fire years, 1972 to 2026 (counts
generated from `table:row_count`). The producer is the Natural Resources Canada, Canadian Forest Service (Northern Forestry Centre), through the [Canadian
Wildland Fire Information System](https://cwfis.cfs.nrcan.gc.ca) (CWFIS); NBAC is part of NRCan's
[FireMARS](https://natural-resources.canada.ca/forest-forestry/wildland-fires/fire-monitoring-accounting-reporting-system) system for forest carbon accounting. Read the [agent guide](AGENTS.md)
before you query it.

## Releases

Each fire year is published in up to three releases, and the newest replaces the older one in
the CWFIS folder. From NRCan's metadata:

- **R1** (1 years: 2026): the first annual assessment of total area burned, released at the end of the fire season; some smaller fires may not yet be mapped.
- **R2** (14 years: 1972 to 1985): adds agency fire data to map all remaining fires, with ignition cause and fire dates; released in the spring after the fire season, and the official NBAC estimate of burned area for the year.
- **R3** (40 years: 1986 to 2025): adds the post-fire burn severity proportions from the Canadian Categorical Burn Severity (CanCBS) product; released in the fall of the year after the fire season.

The item of each year says which release it holds (`nbac:release`), and every row carries it in
`VERSION`.

## Quickstart

```sql
-- Area burned per year, 2015 onward, from the published partitions (DuckDB).
-- The bucket is public: no credentials, only its region.
INSTALL spatial; LOAD spatial; INSTALL httpfs; LOAD httpfs;
SET s3_region = 'us-west-2';
SELECT YEAR, count(*) AS polygons, round(sum(SIZE_HA)) AS hectares
FROM read_parquet('s3://us-west-2.opendata.source.coop/portolan-mirrors/nbac-canada/burned-areas/YEAR=*/*.parquet',
                  hive_partitioning = true)
WHERE YEAR >= 2015
GROUP BY YEAR ORDER BY YEAR;
```

A glob needs the `s3://` form of the bucket; HTTPS cannot list files. Over HTTPS, name the
file of one year:

```sql
INSTALL spatial; LOAD spatial;
SELECT FIRECAUS, count(*) AS polygons, round(sum(SIZE_HA)) AS hectares
FROM read_parquet('https://data.source.coop/portolan-mirrors/nbac-canada/burned-areas/YEAR=2025/nbac_2025.parquet')
GROUP BY FIRECAUS ORDER BY hectares DESC;
```

## Files

- One GeoParquet per fire year at `YEAR=<year>/nbac_<year>.parquet` (hive partitions; the
  collection's `partition:glob` is `s3://us-west-2.opendata.source.coop/portolan-mirrors/nbac-canada/burned-areas/YEAR=*/*.parquet`), in EPSG:3978 with a bbox
  covering column, rows in Hilbert order. Each year is an item in the decade subcatalogs.
- [`items.parquet`](https://data.source.coop/portolan-mirrors/nbac-canada/burned-areas/items.parquet): every item as stac-geoparquet.
- [`burned-areas.pmtiles`](https://data.source.coop/portolan-mirrors/nbac-canada/burned-areas/burned-areas.pmtiles): all years as vector tiles
  for the styles below.

## Styles

- **Fire year by decade** (default): Fire year (`YEAR`) by decade, from pale yellow (1970s) to dark red (2020s). Newer fires are drawn on top of older ones where perimeters overlap.
- **Fire cause**: Ignition source recorded by the agency (`FIRECAUS`): natural (most often lightning), human, undetermined, and the 'Undefined' value some years hold.
- **Mapping source**: Burned area product the perimeter comes from (`BASRC`): NRCan's MAFiMS, C2C and TFMS satellite mapping, or a provincial, territorial or Parks Canada agency.

## Columns

| Column | Type | Meaning (NRCan's definition, then this mirror's notes) |
|---|---|---|
| `YEAR` | int32 | YEAR is the fire year. Stored as a whole number (int32); the shapefile holds it as a double. Also the hive partition key (`YEAR=<year>/`). |
| `NFIREID` | int32 | NFIREID is a uniquely assigned ID to each fire event over a spatial region and for a specific year. It is the common ID used to link a fire event crossing a provincial, territorial, or national park boundary for a specific year. Stored as int32; the shapefile holds it as a double. Not unique on its own: a fire that crosses a boundary has one row per jurisdiction with the same NFIREID. |
| `BASRC` | string | BASRC identifies the burned area product from a data provider. Values: 'MAFiMS' = MAFiMS (Multi-Acquisition Fire Mapping System) is a burned area product created by the Canadian Forest Service of Natural Resources Canada. https://doi.org/10.1071/WF19201; 'C2C' = C2C (Composite to Change) is a burned area product created by the Canadian Forest Service of Natural Resources Canada. https://doi.org/10.1016/j.rse.2017.03.035; 'TFMS' = TFMS (Tundra Fire Mapping System) is a burned area product created by the Canadian Forest Service of Natural Resources Canada. https://doi.org/10.3390/rs16020230; 'Agency' = Agency are burned area products created by the Provincial, Territorial, and Parks Canada fire management agencies.. |
| `FIREMAPS` | string | FIREMAPS describes the data source or platform used to identify the burn. Values: 'Undefined' = Source of detection not defined; 'Ground survey' = Ground or field survey; 'Aerial survey' = Helicopter or fixed-wing aircraft; 'Aerial photography' = Digital or analogue aerial photographs; 'Satellite hotspots' = Point hotspot derived from satellite (MODIS, AVHRR, VIIRS-AF, VIIRS-I); 'Satellite undefined' = Source of satellite undefined; 'MODIS' = Moderate Resolution Imaging Spectroradiometer (MODIS) satellite imagery; 'Landsat' = Landsat 5, 7, 8, or 9 satellite imagery (30m resolution); 'Landsat MSS' = Landsat Multi-Spectral Scanner (60m resolution); 'Sentinel-2' = Sentinel-2 satellite imagery; 'Other sources' = A defined source that is not part of the categories (ex. FireMapper); 'Drone (UAV)' = Unmanned Aerial Vehicle, often referred to as a drone; 'Harmonized LS' = Harmonized Landsat and Sentinel-2 satellite imagery. |
| `FIREMAPM` | string | FIREMAPM describes the method used to delineate the burn polygon. Values: 'Undefined' = Method of burned area mapping not defined; 'Manually delineated' = Sketch mapping or manual (human) interpretation. May be manually delineated onto a map and subsequently digitized or digitized directly using a digital tablet or computer monitor; 'Direct from GPS' = Digitized from a Global Positioning System (GPS) unit; 'Processed imagery' = Digitized using automated remote sensing methods; 'Buffered points' = Digitized by buffering a fire location. |
| `FIRECAUS` | string | FIRECAUS describes the ignition source of the fire recorded by the agency. Values: 'Undetermined' = Ignition source undetermined; 'Natural' = Ignition source by natural cause. Most often lightning; 'Human' = Ignition source by human cause. Examples include non-industrial activity, industrial activity, prescribed burn, arson, and miscellaneous activity. The files also hold 'Undefined', a value the metadata does not list. |
| `HS_SDATE` | date | HS_SDATE is the date of the first detected hotspot within the spatial extent of the fire event. Null if no hotspots were detected. Hotspots are obtained from the Canadian Wildland Fire Information System (CWFIS) Fire M3 Hotspots product. |
| `HS_EDATE` | date | HS_EDATE is the date of the last detected hotspot within the spatial extent of the fire event. Null if no hotspots were detected. Hotspots are obtained from the Canadian Wildland Fire Information System (CWFIS) Fire M3 Hotspots product. |
| `AG_SDATE` | date | AG_SDATE is the fire start date reported by the agency. The date could also represent the recorded date or detection date of the fire by the agency. Where different dates are recorded by agencies for cross-border fires, NBAC uses the earliest date. Null if agency date was not provided. |
| `AG_EDATE` | date | AG_EDATE is the fire end date reported by the agency. Where different dates are recorded by agencies for cross-border fires, NBAC uses the last date. Null if agency date was not provided. |
| `CAPDATE` | date | CAPDATE is the acquisition date of the source data. Examples include date of GPS acquisition, air photo acquisition, and satellite image. Null if not provided. |
| `SIZE_HA` | float64 | SIZE_HA is the mapped area calculated in hectares using the Canada Albers Equal Area Conic projection. Where ADJ_FLAG = true, an adjusted area burned estimate is used. |
| `ADJ_FLAG` | string | ADJ_FLAG identifies adjusted area calculations. Area burned adjustment models are described in https://doi.org/10.1088/1748-9326/abfb2c. Values: 'true' = True is when an adjustment area model is applied. The string 'true', or null. |
| `ADMIN_NAME` | string | ADMIN_NAME is the location (Province, Territory, Parks Canada, or Department of National Defense) where the fire perimeter is mapped. Values: 'AB' = Alberta; 'BC' = British Columbia; 'MB' = Manitoba; 'NB' = New Brunswick; 'NL' = Newfoundland and Labrador; 'NS' = Nova Scotia; 'NT' = Northwest Territories; 'NU' = Nunavut; 'ON' = Ontario; 'PC' = Parks Canada; 'PE' = Prince Edward Island; 'QC' = Quebec; 'SK' = Saskatchewan; 'YT' = Yukon Territory; 'DND' = Department of National Defense. |
| `ADMIN_DIV` | string | ADMIN_DIV is the name of the Parks Canada national park, national historic site, or Department of National Defense military base within which the fire perimeter has been mapped. Two-letter codes for 61 parks and bases, decoded in the collection README. |
| `PRESCRIBED` | string | PRESCRIBED identifies a prescribed fire as reported by the agency. Values: 'true' = True is when a prescribed fire is reported by the agency. The string 'true', or null. |
| `SEV_UNCHD` | float64 | The proportion of area mapped in the unchanged to very low severity class from the Canadian Categorical Burn Severity product. The class represents vegetation that is mostly recovered to pre-fire conditions or reflectance one year after fire. For cross-border fires, severity proportions are calculated within the respective jurisdiction. To determine the severity proportions across a cross-border fire, as well as for regional and national averages, the severity proportions must be weighted by the total mapped area. If burn severity has not been mapped, a null value of -9999 is used. Percent of the polygon, 0 to 100. -9999 where severity was not mapped (every R1 and R2 year, and some R3 fires). |
| `SEV_LOW` | float64 | The proportion of area mapped in the low severity class from the Canadian Categorical Burn Severity product. The class represents lightly charred ground surfaces with low overstory tree mortality one year after fire. For cross-border fires, severity proportions are calculated within the respective jurisdiction. To determine the severity proportions across a cross-border fire, as well as for regional and national averages, the severity proportions must be weighted by the total mapped area. If burn severity has not been mapped, a null value of -9999 is used. Percent, 0 to 100; -9999 where severity was not mapped. |
| `SEV_MOD` | float64 | The proportion of area mapped in the moderate severity class from the Canadian Categorical Burn Severity product. The class represents moderately charred ground surfaces with significant overstory tree mortality one year after fire. For cross-border fires, severity proportions are calculated within the respective jurisdiction. To determine the severity proportions across a cross-border fire, as well as for regional and national averages, the severity proportions must be weighted by the total mapped area. If burn severity has not been mapped, a null value of -9999 is used. Percent, 0 to 100; -9999 where severity was not mapped. |
| `SEV_HIGH` | float64 | The proportion of area mapped in the high severity class from the Canadian Categorical Burn Severity product. The class represents exposed mineral soil or ash with complete tree mortality one year after fire. For cross-border fires, severity proportions are calculated within the respective jurisdiction. To determine the severity proportions across a cross-border fire, as well as for regional and national averages, the severity proportions must be weighted by the total mapped area. If burn severity has not been mapped, a null value of -9999 is used. Percent, 0 to 100; -9999 where severity was not mapped. |
| `SEV_NODATA` | float64 | The proportion of area mapped in the nodata class from the Canadian Categorical Burn Severity product. No data is due to clouds or other conditions prohibiting clear-sky image pixels for burn severity classification. If burn severity has not been mapped, a null value of -9999 is used. Percent, 0 to 100. |
| `VERSION` | string | VERSION identifies the annual dataset version. The release (R1, R2 or R3) and the version date, as in the zip's name. |
| `GID` | string | GID is a Global Identifier that concatenates the fire year and NFIREID. This identifier is useful for selecting unique fire records merged by year. |
| `geometry` | geometry | Burned area polygon or multipolygon in EPSG:3978 (NAD83 / Canada Atlas Lambert, metres), the projection of NRCan's shapefiles. Invalid polygons repaired with ST_MakeValid. |
| `bbox` | struct | Derived: bounding box of `geometry` in EPSG:3978 (GeoParquet 1.1 covering column). |

`ADMIN_DIV` codes, from the metadata's coded values:

| Code | Park or base |
|---|---|
| `MM` | Mealy Mountains National Park Reserve of Canada |
| `AL` | Aulavik National Park of Canada |
| `AY` | Auyuittuq National Park of Canada |
| `BA` | Banff National Park of Canada |
| `BP` | Bruce Peninsula National Park of Canada |
| `CB` | Cape Breton Highlands National Park of Canada |
| `EI` | Elk Island National Park of Canada |
| `FO` | Forillon National Park of Canada |
| `FU` | Fundy National Park of Canada |
| `GB` | Georgian Bay Islands National Park of Canada |
| `GL` | Glacier National Park of Canada |
| `GR` | Grasslands National Park of Canada |
| `GM` | Gros Morne National Park of Canada |
| `GF` | Gulf Islands National Park Reserve of Canada |
| `IV` | Ivvavik National Park of Canada |
| `JA` | Jasper National Park of Canada |
| `KE` | Kejimkujik National Park and National Historic Site of Canada |
| `KL` | Kluane National Park Reserve of Canada |
| `KO` | Kootenay National Park of Canada |
| `KG` | Kouchibouguac National Park of Canada |
| `LM` | La Mauricie National Park of Canada |
| `MI` | Mingan Archipelago National Park Reserve of Canada |
| `RE` | Mount Revelstoke National Park of Canada |
| `NA` | Nahanni National Park Reserve of Canada |
| `PR` | Pacific Rim National Park Reserve of Canada |
| `PP` | Point Pelee National Park of Canada |
| `PA` | Prince Albert National Park of Canada |
| `PE` | Prince Edward Island National Park of Canada |
| `PU` | Pukaskwa National Park of Canada |
| `QU` | Quttinirpaaq National Park of Canada |
| `RM` | Riding Mountain National Park of Canada |
| `SI` | Sirmilik National Park of Canada |
| `TN` | Terra Nova National Park of Canada |
| `TI` | Thousand Islands National Park of Canada |
| `TM` | Torngat Mountains National Park Reserve of Canada |
| `TU` | Tuktut Nogait National Park of Canada |
| `UK` | Ukkusiksalik National Park of Canada |
| `VU` | Vuntut National Park of Canada |
| `WP` | Wapusk National Park of Canada |
| `WL` | Waterton Lakes National Park of Canada |
| `WB` | Wood Buffalo National Park of Canada |
| `YO` | Yoho National Park of Canada |
| `TH` | Thaidene Nene National Park Reserve of Canada |
| `GH` | Gwaii Haanas National Park Reserve and Haida Heritage Site |
| `SE` | Saoyú-Ɂehdacho National Historic Site of Canada |
| `NI` | Navy Island National Historic Site of Canada |
| `GI` | Grosse Île and the Irish Memorial National Historic Site of Canada |
| `LO` | Fortress of Louisbourg National Historic Site of Canada |
| `LE` | Fort Lennox National Historic Site of Canada |
| `GE` | Fort George National Historic Site (Paradise Grove) |
| `BI` | Boishébert National Historic Site of Canada |
| `WW` | CFB Wainwright |
| `VA` | CFB Valcartier |
| `SF` | CFB Suffield |
| `PW` | CFB Petawawa |
| `GB` | CFB Goose Bay |
| `GT` | CFB Gagetown |
| `ED` | CFB Edmonton |
| `DD` | CFB Dundurn |
| `CL` | CFB Cold Lake |
| `BO` | CFB Borden |

The metadata gives `GB` more than one meaning (Georgian Bay Islands National Park of Canada or CFB Goose Bay). Decode `ADMIN_DIV` together with `ADMIN_NAME`: 'PC' for a park, 'DND' for a base.

## Known limitations

- A fire that crosses a provincial, territorial or national park boundary is split into one row
  per jurisdiction, all with the same `NFIREID` and `GID`. Count fires with
  `count(DISTINCT NFIREID)` per year, not rows.
- `SIZE_HA` is NRCan's area in Canada Albers Equal Area; where `ADJ_FLAG` is 'true' it is an
  adjusted estimate, not the polygon's area.
- R1 years are preliminary: some smaller fires are not yet mapped. In 2026 every `FIRECAUS` is 'Undetermined' (agency causes come with R2).
- Severity (`SEV_*`) is mapped only in R3 years; in R1 and R2 years every row holds -9999.
- `FIRECAUS` holds 'Undefined' in some years, a value the metadata's code list does not define.
- 47 invalid polygons in the source were repaired with ST_MakeValid (polygon parts kept).
- `Shape_Area` (ArcGIS's own area measure, in projected
  units and not defined in the metadata) appears only in 1973, 2026
  and is dropped.
- Earlier NBAC versions changed perimeters and attributes; see NRCan's
  [update notes](https://cwfis.cfs.nrcan.gc.ca/downloads/nbac/archive/README_updates.txt) and the archived composites in the
  [archive folder](https://cwfis.cfs.nrcan.gc.ca/downloads/nbac/archive/).

## License and citation

[Open Government Licence - Canada](https://open.canada.ca/en/open-government-licence-canada) (`OGL-Canada-2.0`), as NRCan's metadata states under Legal constraints. Attribution: Contains information licensed under the Open Government Licence - Canada. Source: Natural Resources Canada, Canadian Forest Service, National Burned Area Composite (NBAC).

NRCan asks that you acknowledge the source with this citation ([metadata record](https://cwfis.cfs.nrcan.gc.ca/en/catalogue/results/537a1fd0-698e-4a7b-85a1-e02581ae78b2)):

> Canadian Forest Service. National Burned Area Composite (NBAC). Natural Resources Canada, Canadian Forest Service, Northern Forestry Centre, Edmonton, Alberta. https://cwfis.cfs.nrcan.gc.ca

The methods are described in:

- Hall, R.J.; Skakun, R.S.; Metsaranta, J.M.; Landry, R.; Fraser, R.H.; Raymond, D.A.; Gartrell, J.M.; Decker, V. and Little, J.M. (2020). Generating annual estimates of forest fire disturbance in Canada: the National Burned Area Composite. International Journal of Wildland Fire. [doi:10.1071/WF19201](https://doi.org/10.1071/WF19201)
- Skakun, R.; Castilla, G.; Jain P. (2024). Mapping wildfires in Canada with Landsat MSS to extend the National Burned Area Composite (NBAC) time series back to 1972. International Journal of Wildland Fire, 33, WF24138. [doi:10.1071/WF24138](https://doi.org/10.1071/WF24138)
- Skakun, R.; Castilla, G.; Metsaranta, J.; Whitman, E.; Rodrigue, S.; Little, J.; Groenewegen, K.; Coyle, M. (2022). Extending the National Burned Area Composite Time Series of Wildfires in Canada. Remote Sensing, 14, 3050. [doi:10.3390/rs14133050](https://doi.org/10.3390/rs14133050)
- Skakun, R.S.; Whitman, E.; Little, J.M.; and Parisien, M.-A. (2021). Area burned adjustments to historical wildland fires in Canada. Environmental Research Letters 16 064014. [doi:10.1088/1748-9326/abfb2c](https://doi.org/10.1088/1748-9326/abfb2c)

## Provenance

- Source: the per-year shapefile zips in the [CWFIS NBAC folder](https://cwfis.cfs.nrcan.gc.ca/downloads/nbac/); each item's
  `source` asset links its zip with the sha256 this mirror read.
- Processing: [tools/build_data.py](https://github.com/portolan-mirrors/nbac-canada/blob/main/tools/build_data.py); the steps are in its
  docstring and in [AGENTS.md](AGENTS.md). Column definitions are NRCan's own, extracted from the
  zips' metadata by [tools/fields.py](https://github.com/portolan-mirrors/nbac-canada/blob/main/tools/fields.py).
- Updates: see [How this mirror stays current](https://github.com/portolan-mirrors/nbac-canada#how-this-mirror-stays-current). The
  newest year zip was last modified 2026-11-24; `updated` in
  `collection.json` is the last sync.
