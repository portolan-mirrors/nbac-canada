# NBAC fire years 1990 to 1999

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1990s/catalog.json) · [Source repository](https://github.com/portolan-mirrors/nbac-canada) · [Report a problem](https://github.com/portolan-mirrors/nbac-canada/issues) · [Hosting repository](https://source.coop/portolan-mirrors/nbac-canada)

One STAC item per fire year of the [NBAC burned area polygons](../README.md), with its
GeoParquet partition and the NRCan zip it came from. Read the collection's
[agent guide](../AGENTS.md) for the columns and queries; this subcatalog's
[AGENTS.md](AGENTS.md) has the query for these years only.

| Year | Release | Polygons | Fires (distinct NFIREID) | Sum of SIZE_HA |
|---|---|---|---|---|
| [1990](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1990s/nbac-1990/nbac-1990.json) | R3 | 532 | 528 | 870,473 |
| [1991](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1990s/nbac-1991/nbac-1991.json) | R3 | 610 | 601 | 1,551,624 |
| [1992](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1990s/nbac-1992/nbac-1992.json) | R3 | 355 | 353 | 884,511 |
| [1993](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1990s/nbac-1993/nbac-1993.json) | R3 | 384 | 382 | 1,963,686 |
| [1994](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1990s/nbac-1994/nbac-1994.json) | R3 | 732 | 720 | 5,046,313 |
| [1995](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1990s/nbac-1995/nbac-1995.json) | R3 | 806 | 799 | 5,770,473 |
| [1996](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1990s/nbac-1996/nbac-1996.json) | R3 | 909 | 900 | 1,787,494 |
| [1997](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1990s/nbac-1997/nbac-1997.json) | R3 | 387 | 385 | 707,815 |
| [1998](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1990s/nbac-1998/nbac-1998.json) | R3 | 1,277 | 1,259 | 4,117,291 |
| [1999](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1990s/nbac-1999/nbac-1999.json) | R3 | 931 | 912 | 1,660,144 |

The counts are generated from the build report by `tools/make_catalog.py`.
