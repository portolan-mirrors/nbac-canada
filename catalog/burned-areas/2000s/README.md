# NBAC fire years 2000 to 2009

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2000s/catalog.json) · [Source repository](https://github.com/portolan-mirrors/nbac-canada) · [Report a problem](https://github.com/portolan-mirrors/nbac-canada/issues) · [Hosting repository](https://source.coop/portolan-mirrors/nbac-canada)

One STAC item per fire year of the [NBAC burned area polygons](../README.md), with its
GeoParquet partition and the NRCan zip it came from. Read the collection's
[agent guide](../AGENTS.md) for the columns and queries; this subcatalog's
[AGENTS.md](AGENTS.md) has the query for these years only.

| Year | Release | Polygons | Fires (distinct NFIREID) | Sum of SIZE_HA |
|---|---|---|---|---|
| [2000](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2000s/nbac-2000/nbac-2000.json) | R3 | 807 | 801 | 586,753 |
| [2001](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2000s/nbac-2001/nbac-2001.json) | R3 | 832 | 823 | 634,858 |
| [2002](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2000s/nbac-2002/nbac-2002.json) | R3 | 854 | 849 | 2,587,306 |
| [2003](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2000s/nbac-2003/nbac-2003.json) | R3 | 1,168 | 1,156 | 1,775,650 |
| [2004](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2000s/nbac-2004/nbac-2004.json) | R3 | 909 | 902 | 2,847,559 |
| [2005](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2000s/nbac-2005/nbac-2005.json) | R3 | 953 | 945 | 1,630,380 |
| [2006](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2000s/nbac-2006/nbac-2006.json) | R3 | 1,583 | 1,573 | 1,875,530 |
| [2007](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2000s/nbac-2007/nbac-2007.json) | R3 | 1,179 | 1,175 | 1,528,676 |
| [2008](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2000s/nbac-2008/nbac-2008.json) | R3 | 1,259 | 1,250 | 1,378,368 |
| [2009](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2000s/nbac-2009/nbac-2009.json) | R3 | 1,221 | 1,214 | 772,101 |

The counts are generated from the build report by `tools/make_catalog.py`.
