#!/usr/bin/env python3
"""Extract NRCan's attribute definitions from a year's .shp.xml into tools/fields.json.

Each NBAC zip carries ESRI metadata (`<name>.shp.xml`) whose `eainfo` section
defines every attribute in English and French, separated by a line of `=`
signs, with the coded values (`edom`) of the categorical ones. This keeps the
English definition and the English half of each coded-value meaning, word for
word, so the catalog documents the columns in NRCan's own words.

    python3 tools/fields.py path/to/NBAC_2025_R3_20261027.shp.xml [--check]

With --check, exit 1 if the file's definitions differ from tools/fields.json
(tools/sync.py uses this to notice a schema change).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

OUT = Path(__file__).resolve().parent / "fields.json"
SKIP = {"FID", "Shape"}  # ESRI's internal feature number and geometry


def english(text: str) -> str:
    """The English half of a bilingual NRCan string, whitespace normalised."""
    text = re.split(r"\n\s*={5,}\s*\n|\s//\s", text or "", maxsplit=1)[0]
    return " ".join(text.replace("\u2013", "-").split())


def extract(xml: Path) -> dict:
    out = {}
    for attr in ET.parse(xml).getroot().iter("attr"):
        name = (attr.findtext("attrlabl") or "").strip()
        if not name or name in SKIP:
            continue
        values = []
        for e in attr.iter("edom"):
            v = " ".join((e.findtext("edomv") or "").replace("\xa0", " ").split())
            values.append({"value": v, "meaning": english(e.findtext("edomvd") or "")})
        out[name] = {"definition": english(attr.findtext("attrdef") or ""), "values": values}
    if not out:
        raise SystemExit(f"{xml}: no attribute definitions found")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("xml", type=Path)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    got = extract(args.xml)
    if args.check:
        same = OUT.exists() and json.loads(OUT.read_text()) == got
        print("fields unchanged" if same else "fields differ from tools/fields.json")
        return 0 if same else 1
    OUT.write_text(json.dumps(got, indent=1, ensure_ascii=False) + "\n")
    print(f"wrote {OUT} ({len(got)} fields)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
