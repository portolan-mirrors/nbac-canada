# NBAC Most Recent Burn raster (30 m)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/most-recent-burn/collection.json) · [Source repository](https://github.com/portolan-mirrors/nbac-canada) · [Report a problem](https://github.com/portolan-mirrors/nbac-canada/issues) · [Hosting repository](https://source.coop/portolan-mirrors/nbac-canada)

The Most Recent Burn raster NRCan derives from the [NBAC](https://cwfis.cfs.nrcan.gc.ca/en/catalogue/results/71e65a89-8f05-416d-bb46-c619f1654fc1) polygons: each cell holds the year of the most recent fire mapped there, at 30 m over Canada. One cloud-optimized GeoTIFF, the collection's `data` asset, converted from the CWFIS GeoTIFF with every pixel value unchanged. NRCan also serves a 250 m version in the [CWFIS folder](https://cwfis.cfs.nrcan.gc.ca/downloads/nbac/); this mirror does not carry it. Read the [agent guide](AGENTS.md): the raster says when a place last burned, not how often, and 65535 marks no mapped fire.

NRCan's metadata describes the product as "a raster dataset derived from the NBAC fire polygon
(vector) dataset, whereby the pixel value is the year of the most recent burn." The producer is
the Natural Resources Canada, Canadian Forest Service (Northern Forestry Centre).

| Data asset | Width × height (pixels) | Years | Source |
|---|---|---|---|
| `nbac_mrb_30m.tif` | 176,865 × 115,308 | 1972 to 2026 | [NBAC_MRB_20261027_30m.zip](https://cwfis.cfs.nrcan.gc.ca/downloads/nbac/NBAC_MRB_20261027_30m.zip) |

It is UInt16 in EPSG:3978 (NAD83 / Canada Atlas Lambert, metres), nodata 65535. NRCan's
250 m version of the same raster (`NBAC_MRB_<date>_250m.zip` in the
[CWFIS folder](https://cwfis.cfs.nrcan.gc.ca/downloads/nbac/)) is not mirrored: it covers the same area at a coarser cell, and
map clients drew it in place of the 30 m raster ([nbac-canada#1](https://github.com/portolan-mirrors/nbac-canada/issues/1)). The COG is the collection's own `data`
asset (a single-file collection), so there is no item and no `items.parquet`.

## Quickstart

```python
# Most recent burn year around Fort McMurray, Alberta, from the published 30 m COG.
import rasterio
from rasterio.windows import from_bounds
from pyproj import Transformer

with rasterio.open("https://data.source.coop/portolan-mirrors/nbac-canada/most-recent-burn/nbac_mrb_30m.tif") as ds:
    x, y = Transformer.from_crs(4326, ds.crs, always_xy=True).transform(-111.38, 56.73)
    win = from_bounds(x - 25_000, y - 25_000, x + 25_000, y + 25_000, ds.transform)
    a = ds.read(1, window=win)
    years = a[a != ds.nodata]
    print(sorted(set(years.tolist()))[-5:])
```

## Files

- [`nbac_mrb_30m.tif`](https://data.source.coop/portolan-mirrors/nbac-canada/most-recent-burn/nbac_mrb_30m.tif): the `data` asset, a cloud-optimized
  GeoTIFF, DEFLATE with a horizontal predictor, 512 px tiles, nearest-neighbour overviews.
- [`overview.tif`](https://data.source.coop/portolan-mirrors/nbac-canada/most-recent-burn/overview.tif): an RGBA rendering (Web Mercator, about 1.2 km) of the 30 m
  raster by decade of the most recent burn (1970s #440154 · 1980s #414487 · 1990s #2a788e · 2000s #22a884 · 2010s #7ad151 · 2020s #fde725). For display, not for analysis.

## Known limitations

- A cell shows only the latest fire. Where fires overlap, the earlier ones are not in these
  rasters; use the [polygons](../burned-areas/README.md) for fire frequency.
- The raster is NRCan's product of one version date (`nbac:version` on the collection, from
  its file name); the polygons carry their own `VERSION`, so compare the two before combining them.
- The pixel counts were checked against NRCan's raster attribute table at every conversion.

## License and citation

[Open Government Licence - Canada](https://open.canada.ca/en/open-government-licence-canada) (`OGL-Canada-2.0`), as NRCan's metadata states under Legal constraints. Attribution: Contains information licensed under the Open Government Licence - Canada. Source: Natural Resources Canada, Canadian Forest Service, National Burned Area Composite (NBAC).

NRCan asks that you acknowledge the source with this citation ([metadata record](https://cwfis.cfs.nrcan.gc.ca/en/catalogue/results/71e65a89-8f05-416d-bb46-c619f1654fc1)):

> Canadian Forest Service. National Burned Area Composite (NBAC). Natural Resources Canada, Canadian Forest Service, Northern Forestry Centre, Edmonton, Alberta. https://cwfis.cfs.nrcan.gc.ca

The papers that describe the methods are listed in the [catalog README](../README.md#license-and-citation).

## Provenance

- Source: [NBAC_MRB_20261027_30m.zip](https://cwfis.cfs.nrcan.gc.ca/downloads/nbac/NBAC_MRB_20261027_30m.zip)
  in the [CWFIS NBAC folder](https://cwfis.cfs.nrcan.gc.ca/downloads/nbac/); the collection's `source` asset carries the sha256
  this mirror read.
- Processing: [tools/build_data.py](https://github.com/portolan-mirrors/nbac-canada/blob/main/tools/build_data.py) (`build_mrb`,
  `build_overview`).
- Updates: see [How this mirror stays current](https://github.com/portolan-mirrors/nbac-canada#how-this-mirror-stays-current).
