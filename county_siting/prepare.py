"""Explicit external-input preparation; regular analyses never download."""
import json
import shutil
from pathlib import Path
import requests
import geopandas as gpd
from .config import resolve, write_json
from .data import sha

BOUNDARY_URL = "https://www2.census.gov/geo/tiger/GENZ2025/shp/cb_2025_us_county_500k.zip"


def prepare(c, local_boundary=None):
    ref = resolve(c["reference"])
    ref.mkdir(parents=True, exist_ok=True)
    dest = ref / "texas_counties_2025.geojson"
    if local_boundary is None and dest.exists():
        return dest
    raw = resolve("data/raw/siting/cb_2025_us_county_500k.zip")
    if local_boundary:
        source = Path(local_boundary)
    else:
        raw.parent.mkdir(parents=True, exist_ok=True)
        if not raw.exists():
            r = requests.get(BOUNDARY_URL, timeout=60)
            r.raise_for_status()
            raw.write_bytes(r.content)
        source = raw
    g = gpd.read_file(source)
    if "STATEFP" in g:
        g = g.loc[g.STATEFP.eq("48")].copy()
    elif "GEOID" in g:
        g = g.loc[g.GEOID.str.startswith("48")].copy()
    if "GEOID" not in g or len(g) != 254 or g.GEOID.duplicated().any() or not g.geometry.is_valid.all():
        raise ValueError("Boundary input must have 254 unique valid Texas county GEOIDs")
    g = g.to_crs("EPSG:4326")[["GEOID", "NAME", "geometry"]]
    # True boundaries retained; simplify minimally for lightweight self-contained HTML.
    g.geometry = g.geometry.simplify(0.0005, preserve_topology=True)
    g.to_file(dest, driver="GeoJSON")
    write_json(ref / "boundary_provenance.json", {"source_url": BOUNDARY_URL if not local_boundary else "local import",
        "source_sha256": sha(source), "output_sha256": sha(dest), "vintage": 2025,
        "crs": "EPSG:4326", "static_projection": "EPSG:3083 Texas Centric Albers",
        "simplification": "0.0005 degrees, preserve topology", "counties": len(g)})
    return dest
