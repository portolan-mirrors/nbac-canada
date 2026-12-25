# Agent guide: NBAC Most Recent Burn raster

Every claim here is quoted from NRCan's metadata or measured with the code beside it.

## What a pixel is

NRCan: "a raster dataset derived from the NBAC fire polygon (vector) dataset, whereby the
pixel value is the year of the most recent burn." One cloud-optimized GeoTIFF, the collection's own
`data` asset (a single-file collection: no items), one UInt16 band in EPSG:3978 (NAD83 / Canada Atlas Lambert, metres). NRCan also serves a 250 m version
(`NBAC_MRB_<date>_250m.zip` in the [CWFIS folder](https://cwfis.cfs.nrcan.gc.ca/downloads/nbac/));
this mirror does not carry it, so read the 30 m COG, or its internal overviews for a coarse read.
65535 is nodata: NBAC maps no fire there. A pixel never says how many times a place burned,
or anything about the fires before the latest one; use the [polygons](../burned-areas/AGENTS.md)
for that.

## Read a window over HTTPS

The COG has internal overviews, so a small window or a coarse read costs a few range
requests. The 30 m COG covers all of Canada at full resolution (its size is `proj:shape` on the
`data` asset); never read it whole.

```python
import rasterio
from rasterio.windows import from_bounds
from pyproj import Transformer

url = "https://data.source.coop/portolan-mirrors/nbac-canada/most-recent-burn/nbac_mrb_30m.tif"
with rasterio.open(url) as ds:
    # A 20 km square around Jasper townsite, Alberta.
    x, y = Transformer.from_crs(4326, ds.crs, always_xy=True).transform(-118.08, 52.88)
    a = ds.read(1, window=from_bounds(x - 10_000, y - 10_000, x + 10_000, y + 10_000, ds.transform))
    burned = a[a != ds.nodata]
    print(f"{burned.size / a.size:.1%} of the square burned; latest year {burned.max()}")
```

## Time since fire for a set of points

Sample the 30 m COG at point locations, in longitude and latitude. Here: south of Fort
McMurray, Lytton and Enterprise, which burned in recent fires, and Yellowknife townsite, where
NBAC maps no fire:

```python
import rasterio
from pyproj import Transformer

url = "https://data.source.coop/portolan-mirrors/nbac-canada/most-recent-burn/nbac_mrb_30m.tif"
pts = {"south of Fort McMurray": (-111.30, 56.62), "Lytton": (-121.58, 50.23),
       "Enterprise": (-116.14, 60.55), "Yellowknife": (-114.37, 62.45)}
with rasterio.open(url) as ds:
    t = Transformer.from_crs(4326, ds.crs, always_xy=True)
    for name, (lon, lat) in pts.items():
        v = next(ds.sample([t.transform(lon, lat)]))[0]
        print(name, "no mapped fire" if v == ds.nodata else int(v))
```

## Quirks

- The raster is a rasterization of the polygons: a fire smaller than a 30 m cell can be
  missing from it or fill a whole cell. NRCan's metadata does not say how it rasterized the
  polygons, so use the polygons for areas in hectares.
- A sample point is one 30 m cell; a point on a fire's edge can read either side of it.
- Values are years, so resample with nearest neighbour only. An average over a window makes
  up years no fire had.
- The collection's `nbac:version` is the date of NRCan's raster (in its file name). The polygons
  carry their own `VERSION`; compare the two before combining them.
- `overview.tif` is a coloured picture of the 30 m raster in Web Mercator at about 1.2 km:
  each 960 m cell shows the latest year among the COG's 120 m overview pixels inside it
  (decades as colours, alpha for no fire). It is for display; do not read years from its RGB values.

## Provenance

The collection's `source` asset is NRCan's zip in the
[CWFIS folder](https://cwfis.cfs.nrcan.gc.ca/downloads/nbac/), with the sha256 this mirror
read. The conversion checked the count of each pixel value against the raster attribute table
(`.tif.vat.dbf`) NRCan ships in the zip.
