"""Facts about the National Burned Area Composite (NBAC) that the tools share.

Everything here is quoted from, or points at, Natural Resources Canada's own
pages: the CWFIS download listing, the ISO metadata PDFs beside it, and the
ESRI metadata (`.shp.xml`) inside each zip. tools/fields.json holds the
attribute definitions taken from that `.shp.xml`.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SLUG = "nbac-canada"
PUBLIC = f"https://data.source.coop/portolan-mirrors/{SLUG}"
BUCKET_PREFIX = f"s3://us-west-2.opendata.source.coop/portolan-mirrors/{SLUG}"
HOSTING = f"https://source.coop/portolan-mirrors/{SLUG}"
REPO = f"https://github.com/portolan-mirrors/{SLUG}"
CONTACT = "nissim@radiant.earth"
USER_AGENT = f"portolan-mirrors/{SLUG} sync (+{REPO})"

# --- upstream -------------------------------------------------------------------
LISTING = "https://cwfis.cfs.nrcan.gc.ca/downloads/nbac/"
CWFIS = "https://cwfis.cfs.nrcan.gc.ca"
DATASET_UUID = "537a1fd0-698e-4a7b-85a1-e02581ae78b2"
MRB_UUID = "71e65a89-8f05-416d-bb46-c619f1654fc1"
CATALOGUE_PAGE = f"{CWFIS}/en/catalogue/results/{DATASET_UUID}"
MRB_CATALOGUE_PAGE = f"{CWFIS}/en/catalogue/results/{MRB_UUID}"
FIREMARS = ("https://natural-resources.canada.ca/forest-forestry/wildland-fires/"
            "fire-monitoring-accounting-reporting-system")

# One zip per fire year: NBAC_<year>_<release>_<version date>.zip
YEAR_ZIP = re.compile(r"^NBAC_(\d{4})_(R\d)_(\d{8})\.zip$")
# The Most Recent Burn raster this mirror converts: NBAC_MRB_<version date>_30m.zip.
# NRCan also serves a 250 m raster (NBAC_MRB_<date>_250m.zip, MRB_250M_ZIP); the
# mirror does not carry it, because a 250 m item over the same area as the 30 m
# one is what map clients drew (portolan-mirrors/nbac-canada#1). The sync sorts
# it with the untracked files, and the collection links the listing as provenance.
MRB_ZIP = re.compile(r"^NBAC_MRB_(\d{8})_(30m)\.zip$")
MRB_250M_ZIP = re.compile(r"^NBAC_MRB_\d{8}_250m\.zip$")
# Files carried as provenance assets (metadata, source) but not converted.
DOC_FILES = {
    "metadata": re.compile(r"^METADATA_EN_NBAC_Dataset_[0-9a-f-]+\.pdf$"),
    "mrb-metadata": re.compile(r"^METADATA_EN_NBAC_MRB_Dataset_[0-9a-f-]+\.pdf$"),
    "readme": re.compile(r"^README_NBAC_Dataset\.txt$"),
    "mrb-readme": re.compile(r"^README_NBAC_MRB_Dataset\.txt$"),
    "composite": re.compile(r"^NBAC_1972to\d{4}_\d{8}\.zip$"),
    "summary-stats": re.compile(r"^NBAC_summarystats_1972_to_\d{4}_\d{8}\.xlsx$"),
}

# --- licence and citation (ISO metadata PDF, "Legal constraints") ----------------
LICENSE_ID = "OGL-Canada-2.0"
LICENSE_NAME = "Open Government Licence - Canada"
LICENSE_URL = "https://open.canada.ca/en/open-government-licence-canada"
# The citation NRCan asks for, verbatim apart from the stray full stop
# before the URL in the PDF.
CITATION = ("Canadian Forest Service. National Burned Area Composite (NBAC). Natural Resources "
            "Canada, Canadian Forest Service, Northern Forestry Centre, Edmonton, Alberta. "
            "https://cwfis.cfs.nrcan.gc.ca")
ATTRIBUTION = ("Contains information licensed under the Open Government Licence - Canada. "
               "Source: Natural Resources Canada, Canadian Forest Service, National Burned "
               "Area Composite (NBAC)")
PRODUCER = "Natural Resources Canada, Canadian Forest Service (Northern Forestry Centre)"

# References the ISO metadata lists (DOIs as printed there).
PUBLICATIONS = [
    {"doi": "10.1071/WF19201",
     "citation": "Hall, R.J.; Skakun, R.S.; Metsaranta, J.M.; Landry, R.; Fraser, R.H.; Raymond, "
                 "D.A.; Gartrell, J.M.; Decker, V. and Little, J.M. (2020). Generating annual "
                 "estimates of forest fire disturbance in Canada: the National Burned Area "
                 "Composite. International Journal of Wildland Fire."},
    {"doi": "10.1071/WF24138",
     "citation": "Skakun, R.; Castilla, G.; Jain P. (2024). Mapping wildfires in Canada with "
                 "Landsat MSS to extend the National Burned Area Composite (NBAC) time series "
                 "back to 1972. International Journal of Wildland Fire, 33, WF24138."},
    {"doi": "10.3390/rs14133050",
     "citation": "Skakun, R.; Castilla, G.; Metsaranta, J.; Whitman, E.; Rodrigue, S.; Little, "
                 "J.; Groenewegen, K.; Coyle, M. (2022). Extending the National Burned Area "
                 "Composite Time Series of Wildfires in Canada. Remote Sensing, 14, 3050."},
    {"doi": "10.1088/1748-9326/abfb2c",
     "citation": "Skakun, R.S.; Whitman, E.; Little, J.M.; and Parisien, M.-A. (2021). Area "
                 "burned adjustments to historical wildland fires in Canada. Environmental "
                 "Research Letters 16 064014."},
]

# The release notes in the ISO metadata ("Supplemental Information").
RELEASES = {
    "R1": "the first annual assessment of total area burned, released at the end of the fire "
          "season; some smaller fires may not yet be mapped",
    "R2": "adds agency fire data to map all remaining fires, with ignition cause and fire "
          "dates; released in the spring after the fire season, and the official NBAC "
          "estimate of burned area for the year",
    "R3": "adds the post-fire burn severity proportions from the Canadian Categorical Burn "
          "Severity (CanCBS) product; released in the fall of the year after the fire season",
}

# --- the mirror's layout ----------------------------------------------------------
POLY = "burned-areas"
MRB = "most-recent-burn"
COLLECTION_IDS = [POLY, MRB]
MRB_ITEMS = {"30m": 30.0}  # resolution -> pixel size (m); the only raster mirrored
MRB_RES = "30m"
# The raster the collection overview is drawn from.
MRB_OVERVIEW_RES = MRB_RES
CRS_EPSG = 3978  # NAD83 / Canada Atlas Lambert; every zip's .prj describes it (checked)
FIRST_YEAR = 1972
SEV_NULL = -9999.0


def decade(year: int) -> str:
    return f"{year // 10 * 10}s"


def year_parquet_rel(year: int) -> str:
    """Path of a year's GeoParquet, relative to the burned-areas collection
    (hive partition directory, so `YEAR=*/*.parquet` reads all years)."""
    return f"YEAR={year}/nbac_{year}.parquet"


def year_item_id(year: int) -> str:
    return f"nbac-{year}"


def item_rel(year: int) -> str:
    """Path of a year's item JSON, relative to the burned-areas collection:
    grouped in one subcatalog per decade."""
    return f"{decade(year)}/{year_item_id(year)}/{year_item_id(year)}.json"


def mrb_cog_rel(res: str) -> str:
    """Path of the Most Recent Burn COG, relative to the most-recent-burn collection:
    a single-file collection, so the COG sits beside collection.json."""
    return f"nbac_mrb_{res}.tif"


# --- styles: one place for every legend --------------------------------------------
# Fire year in decades (step on YEAR). Colours: ColorBrewer YlOrRd, 6 classes,
# so recent fires read darkest.
YEAR_STEPS = [(1970, "#ffffb2"), (1980, "#fed976"), (1990, "#feb24c"), (2000, "#fd8d3c"),
              (2010, "#f03b20"), (2020, "#bd0026")]
# FIRECAUS values, as the .shp.xml domain lists them, plus "Undefined", which
# the files hold but the domain does not list.
CAUSE_COLOURS = [("Natural", "#1b9e77"), ("Human", "#d95f02"), ("Undetermined", "#7570b3"),
                 ("Undefined", "#bdbdbd")]
# BASRC values (.shp.xml domain).
BASRC_COLOURS = [("MAFiMS", "#e7298a"), ("Agency", "#66a61e"), ("C2C", "#e6ab02"),
                 ("TFMS", "#1f78b4")]
# Most-recent-burn raster: decades, a palette distinct from the polygons' (viridis-like).
MRB_DECADES = [(1970, "#440154"), (1980, "#414487"), (1990, "#2a788e"), (2000, "#22a884"),
               (2010, "#7ad151"), (2020, "#fde725")]

# Columns carried into the PMTiles.
TILE_COLUMNS = ["YEAR", "GID", "NFIREID", "FIRECAUS", "BASRC", "SIZE_HA", "ADMIN_NAME",
                "AG_SDATE", "HS_SDATE", "PRESCRIBED"]
TIPPECANOE = ["-Z0", "-z11", "--drop-smallest-as-needed", "--extend-zooms-if-still-dropping",
              "--simplification=4", "--detect-shared-borders", "--preserve-input-order",
              "--maximum-tile-bytes=1000000"]
LAYER = "burned_areas"


def fields() -> dict:
    """The attribute definitions NRCan publishes in each zip's .shp.xml."""
    return json.loads((ROOT / "tools" / "fields.json").read_text())
