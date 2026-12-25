# NBAC Most Recent Burn rasters (30 m and 250 m)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/most-recent-burn/collection.json) · [Source repository](https://github.com/portolan-mirrors/nbac-canada) · [Report a problem](https://github.com/portolan-mirrors/nbac-canada/issues) · [Hosting repository](https://source.coop/portolan-mirrors/nbac-canada)

The Most Recent Burn rasters NRCan derives from the [NBAC](https://cwfis.cfs.nrcan.gc.ca/en/catalogue/results/71e65a89-8f05-416d-bb46-c619f1654fc1) polygons: each cell holds the year of the most recent fire mapped there, at 30 m and at 250 m over Canada. One item per resolution, each a cloud-optimized GeoTIFF converted from the CWFIS GeoTIFF with every pixel value unchanged. Read the [agent guide](AGENTS.md): the rasters say when a place last burned, not how often, and 65535 marks no mapped fire.

NRCan's metadata describes the product as "a raster dataset derived from the NBAC fire polygon
(vector) dataset, whereby the pixel value is the year of the most recent burn." The producer is
the Natural Resources Canada, Canadian Forest Service (Northern Forestry Centre). Read the [agent guide](AGENTS.md) before you use it.

| Item | Width × height (pixels) | Years | Source |
|---|---|---|---|
| [30m](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/most-recent-burn/nbac-mrb-30m/nbac-mrb-30m.json) | 176,865 × 115,308 | 1972 to 2026 | [NBAC_MRB_20261027_30m.zip](https://cwfis.cfs.nrcan.gc.ca/downloads/nbac/NBAC_MRB_20261027_30m.zip) |
| [250m](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/most-recent-burn/nbac-mrb-250m/nbac-mrb-250m.json) | 21,224 × 13,838 | 1972 to 2026 | [NBAC_MRB_20261027_250m.zip](https://cwfis.cfs.nrcan.gc.ca/downloads/nbac/NBAC_MRB_20261027_250m.zip) |

Both are UInt16 in EPSG:3978 (NAD83 / Canada Atlas Lambert, metres), nodata 65535.

## Quickstart

```python
# Most recent burn year around Fort McMurray, Alberta, from the published 250 m COG.
import rasterio
from rasterio.windows import from_bounds
from pyproj import Transformer

with rasterio.open("https://data.source.coop/portolan-mirrors/nbac-canada/most-recent-burn/nbac-mrb-250m/nbac_mrb_250m.tif") as ds:
    x, y = Transformer.from_crs(4326, ds.crs, always_xy=True).transform(-111.38, 56.73)
    win = from_bounds(x - 25_000, y - 25_000, x + 25_000, y + 25_000, ds.transform)
    a = ds.read(1, window=win)
    years = a[a != ds.nodata]
    print(sorted(set(years.tolist()))[-5:])
```

## Files

- `nbac-mrb-30m/nbac_mrb_30m.tif` and `nbac-mrb-250m/nbac_mrb_250m.tif`: cloud-optimized
  GeoTIFFs, DEFLATE with a horizontal predictor, 512 px tiles, nearest-neighbour overviews.
- [`overview.tif`](https://data.source.coop/portolan-mirrors/nbac-canada/most-recent-burn/overview.tif): an RGBA 1 km rendering of the 250 m
  raster by decade of the most recent burn (1970s #440154 · 1980s #414487 · 1990s #2a788e · 2000s #22a884 · 2010s #7ad151 · 2020s #fde725). For display, not for analysis.
- [`items.parquet`](https://data.source.coop/portolan-mirrors/nbac-canada/most-recent-burn/items.parquet): both items as stac-geoparquet.

## Known limitations

- A cell shows only the latest fire. Where fires overlap, the earlier ones are not in these
  rasters; use the [polygons](../burned-areas/README.md) for fire frequency.
- The rasters are a rasterization of the polygons at one version date; they do not change when
  a later release of a year replaces its polygons until NRCan publishes new rasters.
- The pixel counts were checked against NRCan's raster attribute table at every conversion.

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

- Source: [NBAC_MRB_20261027_30m.zip](https://cwfis.cfs.nrcan.gc.ca/downloads/nbac/NBAC_MRB_20261027_30m.zip), [NBAC_MRB_20261027_250m.zip](https://cwfis.cfs.nrcan.gc.ca/downloads/nbac/NBAC_MRB_20261027_250m.zip)
  in the [CWFIS NBAC folder](https://cwfis.cfs.nrcan.gc.ca/downloads/nbac/); each item's `source` asset carries the sha256 this
  mirror read.
- Processing: [tools/build_data.py](https://github.com/portolan-mirrors/nbac-canada/blob/main/tools/build_data.py) (`build_mrb`,
  `build_overview`).
- Updates: see [How this mirror stays current](https://github.com/portolan-mirrors/nbac-canada#how-this-mirror-stays-current).
