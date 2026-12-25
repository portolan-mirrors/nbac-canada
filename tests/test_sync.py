#!/usr/bin/env python3
"""Offline checks of tools/sync.py's listing parser, change detection and state.

No network: the probe itself runs in the scheduled workflow. The parser is
checked on a trimmed copy of the nginx autoindex page CWFIS serves.

    python3 tests/test_sync.py
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import nbac  # noqa: E402
import sync  # noqa: E402

state = json.loads((ROOT / "tools" / "upstream.json").read_text())
report = json.loads((ROOT / "tools" / "build_report.json").read_text())
failures: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("ok    " if cond else "FAIL  ") + msg)
    if not cond:
        failures.append(msg)


LISTING = """<html><head><title>Index of /downloads/nbac/</title></head><body>
<h1>Index of /downloads/nbac/</h1><hr><pre><a href="../">../</a>
<a href="archive/">archive/</a>                                           21-May-2026 19:42       -
<a href="METADATA_EN_NBAC_Dataset_537a1fd0-698e-4a7b-85a1-e02581ae78b2.pdf">METADATA_EN_NBAC_Dataset_537a1fd0-698e-4a7b-85a..&gt;</a>  05-Dec-2026 12:05    542K
<a href="NBAC_1972_R2_20261027.zip">NBAC_1972_R2_20261027.zip</a>                           24-Nov-2026 21:12      3M
<a href="NBAC_2026_R1_20261027.zip">NBAC_2026_R1_20261027.zip</a>                           24-Nov-2026 21:12     50M
<a href="NBAC_MRB_20261027_30m.zip">NBAC_MRB_20261027_30m.zip</a>                           25-Nov-2026 14:44    202M
<a href="NBAC_MRB_20261027_250m.zip">NBAC_MRB_20261027_250m.zip</a>                          25-Nov-2026 14:45     10M
<a href="NBAC_1972to2026_20261027.zip">NBAC_1972to2026_20261027.zip</a>                        17-Dec-2026 16:19      1G
<a href="Thumbs.db">Thumbs.db</a>                                           23-Dec-2025 14:54    141K
</pre><hr></body></html>"""

names = sync.parse_listing(LISTING)
check("archive/" not in names and "../" not in names, "folders are skipped")
check("METADATA_EN_NBAC_Dataset_537a1fd0-698e-4a7b-85a1-e02581ae78b2.pdf" in names,
      "a truncated link text still yields the full href")
c = sync.classify(names)
check(c["years"] == {"1972": "NBAC_1972_R2_20261027.zip", "2026": "NBAC_2026_R1_20261027.zip"},
      "fire-year zips are recognised")
check(c["mrb"] == {"30m": "NBAC_MRB_20261027_30m.zip"}, "the 30 m MRB zip is recognised")
check(c["docs"].get("composite") == "NBAC_1972to2026_20261027.zip", "the composite is a document")
check(c["other"] == ["NBAC_MRB_20261027_250m.zip", "Thumbs.db"] and not c["problems"],
      "the rest is 'other', the 250 m raster (not mirrored) included")
two = sync.classify(names + ["NBAC_2026_R2_20270501.zip"])
check(two["problems"] and "2026" in two["problems"][0], "two zips for one year is a problem")

# The state file.
for key in ("files", "years", "mrb", "docs", "synced", "checked", "data_synced"):
    check(key in state, f"upstream.json has {key}")
check(all(len(state["files"][n].get("sha256") or "") == 64
          for n in [*state["years"].values(), *state["mrb"].values()]),
      "upstream.json records the sha256 of every converted zip")
check(all(len(state["files"][state["docs"][k]].get("sha256") or "") == 64 for k in sync.HASHED_DOCS),
      "upstream.json records the sha256 of every document the catalog lists as an asset")
check("composite" not in sync.HASHED_DOCS, "the 1 GB composite is never downloaded")
check(sorted(state["years"]) == sorted(report["years"]), "the build report covers every listed year")
check(sorted(state["mrb"]) == sorted(nbac.MRB_ITEMS) == sorted(report["mrb"]),
      "the state and report hold the 30 m raster only")
for y, r in report["years"].items():
    if state["files"][state["years"][y]].get("sha256") != r["source"]["sha256"]:
        check(False, f"year {y}: build report and upstream.json disagree on the source")

# Change detection.
same = copy.deepcopy(state)
d = sync.compare(state, same)
check(not (d["years"] or d["mrb"] or d["docs"] or d["removed_years"] or d["missing"]),
      "an identical probe is no change")

y0 = sorted(state["years"])[0]
name = state["years"][y0]
for field, value in (("etag", "different"), ("last_modified", "2030-01-01T00:00:00Z"),
                     ("content_length", 1)):
    new = copy.deepcopy(state)
    new["files"][name][field] = value
    check(sync.compare(state, new)["years"] == [int(y0)], f"a new {field} is a change of that year")

new = copy.deepcopy(state)
renamed = name.replace("_R2_", "_R3_").replace("_R1_", "_R2_")
new["years"][y0] = renamed
new["files"][renamed] = new["files"].pop(name)
check(sync.compare(state, new)["years"] == [int(y0)], "a new release (new name) is a change")

new = copy.deepcopy(state)
new["years"]["2099"] = "NBAC_2099_R1_20991231.zip"
new["files"]["NBAC_2099_R1_20991231.zip"] = {"etag": "x", "last_modified": None, "content_length": 1}
check(sync.compare(state, new)["years"] == [2099], "a new fire year is a change")

new = copy.deepcopy(state)
del new["years"][y0]
check(sync.compare(state, new)["removed_years"] == [int(y0)], "a vanished year is reported")

new = copy.deepcopy(state)
new["other"] = [*new["other"], "NBAC_MRB_20271015_250m.zip", "NBAC_new_product.zip"]
d = sync.compare(state, new)
check(d["new_other"] == ["NBAC_new_product.zip"] and not d["mrb"],
      "a new 250 m raster is no change and no notice; another new file is a notice")

new = copy.deepcopy(state)
del new["mrb"]["30m"]
check("MRB 30m" in sync.compare(state, new)["missing"], "a vanished raster is reported")

new = copy.deepcopy(state)
doc = new["docs"]["metadata"]
new["files"][doc]["etag"] = "changed"
d = sync.compare(state, new)
check(d["docs"] == ["metadata"] and not d["years"], "a changed PDF is a document change only")

check(sync.archive_label("R1_20261027", "R2_20270501", "2026-12-25T00:00:00Z") == "R1_20261027",
      "an archive is named after the outgoing release")
check(sync.archive_label("R3_20261027", "R3_20261027", "2026-12-25T05:00:00Z") == "R3_20261027-2026-12-25",
      "a replacement under the same name gets the sync date")

if failures:
    raise SystemExit(1)
print("sync gates passed")
