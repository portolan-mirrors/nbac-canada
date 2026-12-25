# NBAC fire years 2020 to 2026

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2020s/catalog.json) · [Source repository](https://github.com/portolan-mirrors/nbac-canada) · [Report a problem](https://github.com/portolan-mirrors/nbac-canada/issues) · [Hosting repository](https://source.coop/portolan-mirrors/nbac-canada)

One STAC item per fire year of the [NBAC burned area polygons](../README.md), with its
GeoParquet partition and the NRCan zip it came from. Read the collection's
[agent guide](../AGENTS.md) for the columns and queries; this subcatalog's
[AGENTS.md](AGENTS.md) has the query for these years only.

| Year | Release | Polygons | Fires (distinct NFIREID) | Sum of SIZE_HA |
|---|---|---|---|---|
| [2020](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2020s/nbac-2020/nbac-2020.json) | R3 | 675 | 672 | 216,127 |
| [2021](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2020s/nbac-2021/nbac-2021.json) | R3 | 1,710 | 1,699 | 3,802,208 |
| [2022](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2020s/nbac-2022/nbac-2022.json) | R3 | 1,467 | 1,456 | 1,457,681 |
| [2023](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2020s/nbac-2023/nbac-2023.json) | R3 | 2,227 | 2,203 | 14,796,853 |
| [2024](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2020s/nbac-2024/nbac-2024.json) | R3 | 1,932 | 1,922 | 4,918,308 |
| [2025](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2020s/nbac-2025/nbac-2025.json) | R3 | 1,934 | 1,915 | 7,310,704 |
| [2026](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/2020s/nbac-2026/nbac-2026.json) | R1 | 1,563 | 1,548 | 4,179,940 |

The counts are generated from the build report by `tools/make_catalog.py`.
