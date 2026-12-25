# National Burned Area Composite (NBAC), Canada: Portolan mirror

A [Portolan](https://www.portolan-sdi.org/) catalog of Natural Resources Canada's
[National Burned Area Composite](https://cwfis.cfs.nrcan.gc.ca/en/catalogue/results/537a1fd0-698e-4a7b-85a1-e02581ae78b2)
(NBAC): the wildfire perimeters mapped in Canada for every fire year since 1972 as GeoParquet
partitioned by year, with PMTiles and styles by fire year, cause and mapping source, and the
NBAC Most Recent Burn raster (30 m) as a cloud-optimized GeoTIFF, with STAC
metadata, stac-geoparquet item indexes, an overview, thumbnails and agent guides.

- Catalog: <https://data.source.coop/portolan-mirrors/nbac-canada/catalog.json>
- Hosting page: <https://source.coop/portolan-mirrors/nbac-canada>
- Data browser: <https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/catalog.json>
- Upstream: <https://cwfis.cfs.nrcan.gc.ca/downloads/nbac/> (CWFIS, NRCan)
- Request: [portolan-data#50](https://github.com/portolan-sdi/portolan-data/issues/50)
- Contact: nissim@radiant.earth

| Collection | What it holds |
|---|---|
| `burned-areas` | one GeoParquet partition and one STAC item per fire year (decade subcatalogs), plus PMTiles of all years |
| `most-recent-burn` | the year each 30 m cell last burned (one COG, the collection's data asset; NRCan's 250 m version is not mirrored), plus an RGBA overview in Web Mercator for display |

## License

The data is licensed under the
[Open Government Licence - Canada](https://open.canada.ca/en/open-government-licence-canada),
as NRCan's metadata record states under "Legal constraints". Attribution: "Contains
information licensed under the Open Government Licence - Canada. Source: Natural Resources
Canada, Canadian Forest Service, National Burned Area Composite (NBAC)". NRCan asks for this
citation:

> Canadian Forest Service. National Burned Area Composite (NBAC). Natural Resources Canada,
> Canadian Forest Service, Northern Forestry Centre, Edmonton, Alberta. https://cwfis.cfs.nrcan.gc.ca

This mirror is not endorsed by NRCan. The code in `tools/` and `tests/` is under the Apache
License 2.0 in [LICENSE](LICENSE).

## How this mirror stays current

NRCan publishes one zip per fire year, named for its release: R1 at the end of the fire
season, R2 the next spring with agency data, R3 the next fall with burn severity. Each new
release replaces the year's zip under a new name. The [Sync workflow](.github/workflows/sync.yml)
runs every Monday with no person or agent involved:

1. **Probe** (one GET of the folder listing, one `HEAD` per tracked file): sort the listing
   into fire years, the 30 m raster (the 250 m zip is left untracked) and documents and read
   each tracked file's ETag, Last-Modified and size.
   nginx's ETag is the file's modification time and size, so a replaced file shows. Compare
   with [`tools/upstream.json`](tools/upstream.json). Most weeks the run stops here.
2. **Document change** (a metadata PDF, README or workbook moved): regenerate the metadata and
   publish it.
3. **Year or raster change**: rebuild only the fire years whose zip changed (and the PMTiles,
   which hold every year; the other years' GeoParquet is read back from the bucket and checked
   against its checksum), or the raster whose zip changed (and the overview). The build guards
   stop the run on a changed schema, definition, projection or pixel count. A year whose rows
   hash the same and whose zip has the same bytes is not republished. For a changed one, the
   outgoing GeoParquet or COG is checked against its `file:checksum` and archived under
   `versions/`, written create-only, before the new data and then the metadata are uploaded with
   the org-wide OIDC role. A separate job commits the new metadata.
4. **A year, raster or document gone, or two zips for one year**: the run fails and opens an
   issue for a person to review.

A [Docs check](.github/workflows/docs-check.yml) runs every documented query and claim check
against the bucket each week, runs rashid on the published catalog, and opens an issue when
either fails.

## Working on it

See [AGENTS.md](AGENTS.md) for the generators, the rebuild commands and the publish path, and
[docs/conformance.md](docs/conformance.md) for the validator gate.
