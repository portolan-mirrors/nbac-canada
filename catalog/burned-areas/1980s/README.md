# NBAC fire years 1980 to 1989

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1980s/catalog.json) · [Source repository](https://github.com/portolan-mirrors/nbac-canada) · [Report a problem](https://github.com/portolan-mirrors/nbac-canada/issues) · [Hosting repository](https://source.coop/portolan-mirrors/nbac-canada)

One STAC item per fire year of the [NBAC burned area polygons](../README.md), with its
GeoParquet partition and the NRCan zip it came from. Read the collection's
[agent guide](../AGENTS.md) for the columns and queries; this subcatalog's
[AGENTS.md](AGENTS.md) has the query for these years only.

| Year | Release | Polygons | Fires (distinct NFIREID) | Sum of SIZE_HA |
|---|---|---|---|---|
| [1980](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1980s/nbac-1980/nbac-1980.json) | R2 | 528 | 515 | 4,722,221 |
| [1981](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1980s/nbac-1981/nbac-1981.json) | R2 | 452 | 443 | 5,115,169 |
| [1982](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1980s/nbac-1982/nbac-1982.json) | R2 | 362 | 352 | 1,660,195 |
| [1983](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1980s/nbac-1983/nbac-1983.json) | R2 | 403 | 398 | 1,806,191 |
| [1984](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1980s/nbac-1984/nbac-1984.json) | R2 | 387 | 380 | 880,481 |
| [1985](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1980s/nbac-1985/nbac-1985.json) | R2 | 411 | 409 | 699,016 |
| [1986](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1980s/nbac-1986/nbac-1986.json) | R3 | 363 | 362 | 815,548 |
| [1987](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1980s/nbac-1987/nbac-1987.json) | R3 | 567 | 565 | 900,360 |
| [1988](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1980s/nbac-1988/nbac-1988.json) | R3 | 563 | 559 | 1,222,794 |
| [1989](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/1980s/nbac-1989/nbac-1989.json) | R3 | 1,262 | 1,244 | 6,687,683 |

The counts are generated from the build report by `tools/make_catalog.py`.
