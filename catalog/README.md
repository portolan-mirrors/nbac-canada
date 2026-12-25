# National Burned Area Composite (NBAC), Canada

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/catalog.json) · [Source repository](https://github.com/portolan-mirrors/nbac-canada) · [Report a problem](https://github.com/portolan-mirrors/nbac-canada/issues) · [Hosting repository](https://source.coop/portolan-mirrors/nbac-canada)

A mirror of Natural Resources Canada's [National Burned Area Composite](https://cwfis.cfs.nrcan.gc.ca/en/catalogue/results/537a1fd0-698e-4a7b-85a1-e02581ae78b2) (NBAC): the wildfire perimeters mapped in Canada for every fire year since 1972, as GeoParquet partitioned by year with vector tiles, and the Most Recent Burn rasters as cloud-optimized GeoTIFFs. Converted from the CWFIS downloads with the attributes and pixel values unchanged, under the Open Government Licence - Canada. Read the [agent guide](AGENTS.md) first.

| Collection | Documentation |
|---|---|
| [NBAC burned area polygons, one partition per fire year](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/burned-areas/collection.json) | [README](burned-areas/README.md) · [AGENTS.md](burned-areas/AGENTS.md) |
| [NBAC Most Recent Burn rasters (30 m and 250 m)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/nbac-canada/most-recent-burn/collection.json) | [README](most-recent-burn/README.md) · [AGENTS.md](most-recent-burn/AGENTS.md) |

The polygons cover fire years 1972 to 2026, one GeoParquet partition and one STAC
item per year, grouped in decade subcatalogs. The rasters give the year each place last burned.

## License and citation

[Open Government Licence - Canada](https://open.canada.ca/en/open-government-licence-canada) (`OGL-Canada-2.0`), as NRCan's metadata states under Legal constraints. Attribution: Contains information licensed under the Open Government Licence - Canada. Source: Natural Resources Canada, Canadian Forest Service, National Burned Area Composite (NBAC).

NRCan asks that you acknowledge the source with this citation ([metadata record](https://cwfis.cfs.nrcan.gc.ca/en/catalogue/results/537a1fd0-698e-4a7b-85a1-e02581ae78b2)):

> Canadian Forest Service. National Burned Area Composite (NBAC). Natural Resources Canada, Canadian Forest Service, Northern Forestry Centre, Edmonton, Alberta. https://cwfis.cfs.nrcan.gc.ca

The methods are described in:

- Hall, R.J.; Skakun, R.S.; Metsaranta, J.M.; Landry, R.; Fraser, R.H.; Raymond, D.A.; Gartrell, J.M.; Decker, V. and Little, J.M. (2020). Generating annual estimates of forest fire disturbance in Canada: the National Burned Area Composite. International Journal of Wildland Fire. [doi:10.1071/WF19201](https://doi.org/10.1071/WF19201)
- Skakun, R.; Castilla, G.; Jain P. (2024). Mapping wildfires in Canada with Landsat MSS to extend the National Burned Area Composite (NBAC) time series back to 1972. International Journal of Wildland Fire, 33, WF24138. [doi:10.1071/WF24138](https://doi.org/10.1071/WF24138)
- Skakun, R.; Castilla, G.; Metsaranta, J.; Whitman, E.; Rodrigue, S.; Little, J.; Groenewegen, K.; Coyle, M. (2022). Extending the National Burned Area Composite Time Series of Wildfires in Canada. Remote Sensing, 14, 3050. [doi:10.3390/rs14133050](https://doi.org/10.3390/rs14133050)
- Skakun, R.S.; Whitman, E.; Little, J.M.; and Parisien, M.-A. (2021). Area burned adjustments to historical wildland fires in Canada. Environmental Research Letters 16 064014. [doi:10.1088/1748-9326/abfb2c](https://doi.org/10.1088/1748-9326/abfb2c)

## About this mirror

Built and kept current by [portolan-mirrors/nbac-canada](https://github.com/portolan-mirrors/nbac-canada): a weekly job
checks the CWFIS listing and rebuilds only the fire years and rasters NRCan replaced (see
[How this mirror stays current](https://github.com/portolan-mirrors/nbac-canada#how-this-mirror-stays-current)). Contact:
nissim@radiant.earth. Report a problem in the [issue tracker](https://github.com/portolan-mirrors/nbac-canada/issues).
