#!/usr/bin/env python3
"""One-click runner for the county land value panel.

Asks for your free USDA Quick Stats API key (https://quickstats.nass.usda.gov/api)
the first time, saves it to nass_api_key.txt next to this file (gitignored),
clears any empty download caches, then builds county_landcost_panel_tx.csv.

    python run_land_panel.py
"""
import getpass
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEY_FILE = HERE / "nass_api_key.txt"

# Works both from county_data_build/ (files side by side) and from the repo (scripts/ + data/).
if (HERE / "build_county_landcost_panel.py").exists() and (HERE / "county_geo_landcost_tx.csv").exists():
    builder, geo, out, cache = (HERE / "build_county_landcost_panel.py", HERE / "county_geo_landcost_tx.csv",
                                HERE / "county_landcost_panel_tx.csv", HERE / "raw")
else:
    root = HERE.parent
    builder, geo, out, cache = (HERE / "build_county_landcost_panel.py", root / "data/county_geo_landcost_tx.csv",
                                root / "data/county_landcost_panel_tx.csv", root / "data/raw")

key = os.environ.get("NASS_API_KEY") or (KEY_FILE.read_text().strip() if KEY_FILE.exists() else "")
if not key:
    key = getpass.getpass("Paste your USDA Quick Stats API key (input is hidden), then press Enter: ").strip()
    if not key:
        sys.exit("No key entered. Get one free at https://quickstats.nass.usda.gov/api")
    KEY_FILE.write_text(key)
    print(f"Saved key to {KEY_FILE.name} for next time.")

# Remove empty caches left by failed downloads so those years are fetched again.
cache.mkdir(parents=True, exist_ok=True)
for f in cache.glob("qs_*.json"):
    try:
        if not json.loads(f.read_text()):
            f.unlink()
    except ValueError:
        f.unlink()

env = dict(os.environ, NASS_API_KEY=key)
cmd = [sys.executable, str(builder), "--geo", str(geo), "--out", str(out), "--cache", str(cache)]
r = subprocess.run(cmd, env=env)
if r.returncode == 0:
    print(f"\nDone: {out}")
sys.exit(r.returncode)
