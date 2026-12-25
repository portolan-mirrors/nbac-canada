# NBAC fire years 2010 to 2019

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2010s/catalog.json) · [Source repository](https://github.com/portolan-mirrors/nbac-canada) · [Report a problem](https://github.com/portolan-mirrors/nbac-canada/issues) · [Hosting repository](https://source.coop/portolan-mirrors/nbac-canada)

One STAC item per fire year of the [NBAC burned area polygons](../README.md), with its
GeoParquet partition and the NRCan zip it came from. Read the collection's
[agent guide](../AGENTS.md) for the columns and queries; this subcatalog's
[AGENTS.md](AGENTS.md) has the query for these years only.

| Year | Release | Polygons | Fires (distinct NFIREID) | Sum of SIZE_HA |
|---|---|---|---|---|
| [2010](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2010s/nbac-2010/nbac-2010.json) | R3 | 1,594 | 1,585 | 2,799,306 |
| [2011](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2010s/nbac-2011/nbac-2011.json) | R3 | 857 | 850 | 1,929,501 |
| [2012](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2010s/nbac-2012/nbac-2012.json) | R3 | 1,431 | 1,419 | 1,627,579 |
| [2013](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2010s/nbac-2013/nbac-2013.json) | R3 | 1,456 | 1,443 | 3,963,366 |
| [2014](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2010s/nbac-2014/nbac-2014.json) | R3 | 1,174 | 1,163 | 3,854,055 |
| [2015](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2010s/nbac-2015/nbac-2015.json) | R3 | 1,698 | 1,682 | 3,355,048 |
| [2016](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2010s/nbac-2016/nbac-2016.json) | R3 | 962 | 955 | 1,211,061 |
| [2017](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2010s/nbac-2017/nbac-2017.json) | R3 | 1,534 | 1,522 | 3,019,006 |
| [2018](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2010s/nbac-2018/nbac-2018.json) | R3 | 1,707 | 1,693 | 1,859,884 |
| [2019](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2010s/nbac-2019/nbac-2019.json) | R3 | 900 | 894 | 1,599,853 |

The counts are generated from the build report by `tools/make_catalog.py`.
