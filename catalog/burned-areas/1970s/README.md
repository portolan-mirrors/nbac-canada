# NBAC fire years 1972 to 1979

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1970s/catalog.json) · [Source repository](https://github.com/portolan-mirrors/nbac-canada) · [Report a problem](https://github.com/portolan-mirrors/nbac-canada/issues) · [Hosting repository](https://source.coop/portolan-mirrors/nbac-canada)

One STAC item per fire year of the [NBAC burned area polygons](../README.md), with its
GeoParquet partition and the NRCan zip it came from. Read the collection's
[agent guide](../AGENTS.md) for the columns and queries; this subcatalog's
[AGENTS.md](AGENTS.md) has the query for these years only.

| Year | Release | Polygons | Fires (distinct NFIREID) | Sum of SIZE_HA |
|---|---|---|---|---|
| [1972](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1970s/nbac-1972/nbac-1972.json) | R2 | 334 | 334 | 587,967 |
| [1973](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1970s/nbac-1973/nbac-1973.json) | R2 | 516 | 512 | 1,821,108 |
| [1974](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1970s/nbac-1974/nbac-1974.json) | R2 | 375 | 373 | 899,596 |
| [1975](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1970s/nbac-1975/nbac-1975.json) | R2 | 298 | 295 | 798,909 |
| [1976](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1970s/nbac-1976/nbac-1976.json) | R2 | 1,548 | 1,540 | 2,305,889 |
| [1977](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1970s/nbac-1977/nbac-1977.json) | R2 | 1,132 | 1,126 | 1,187,696 |
| [1978](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1970s/nbac-1978/nbac-1978.json) | R2 | 497 | 497 | 251,735 |
| [1979](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1970s/nbac-1979/nbac-1979.json) | R2 | 1,053 | 1,044 | 2,524,932 |

The counts are generated from the build report by `tools/make_catalog.py`.
