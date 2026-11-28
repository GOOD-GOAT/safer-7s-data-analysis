"""The heat map's background: one grey street map of the corridor, drawn once from OpenStreetMap.

Input: data/raw/osm/midtown_roads_2026-11-28.json (an Overpass API extract of roads and light rail,
(c) OpenStreetMap contributors, ODbL). Output: release/basemap.webp and release/basemap.json, the
image's geographic bounds and projection, so the site can place crashes on it exactly.

Projection: equirectangular with x scaled by cos(33.51 deg), accurate to well under a pixel over
this 7-mile corridor. Pixel (x, y) = ((lon - WEST) * K * COS_LAT, (NORTH - lat) * K).
"""
from __future__ import annotations

import json
import math

from . import paths

WEST, EAST, SOUTH, NORTH = -112.1080, -112.0380, 33.4600, 33.5600
COS_LAT = math.cos(math.radians(33.51))
WIDTH = 1200
K = WIDTH / ((EAST - WEST) * COS_LAT)
HEIGHT = round((NORTH - SOUTH) * K)

GROUND = (28, 29, 31)  # asphalt (dark)
STYLE = {  # highway class -> (rgb, width px)
    "motorway": ((112, 114, 118), 7), "trunk": ((112, 114, 118), 6),
    "motorway_link": ((92, 94, 98), 3), "trunk_link": ((92, 94, 98), 3),
    "primary": ((88, 90, 94), 4), "primary_link": ((78, 80, 84), 2),
    "secondary": ((80, 82, 86), 3), "secondary_link": ((72, 74, 78), 2),
    "tertiary": ((66, 68, 72), 2), "unclassified": ((52, 54, 58), 1),
    "residential": ((46, 48, 52), 1),
}
RAIL = ((70, 72, 76), 2)
ORDER = ["residential", "unclassified", "tertiary", "secondary_link", "primary_link", "secondary",
         "primary", "trunk_link", "motorway_link", "trunk", "motorway"]
SOURCE = paths.RAW / "osm" / "midtown_roads_2026-11-28.json"


def project(lat: float, lon: float) -> tuple[float, float]:
    return (lon - WEST) * K * COS_LAT, (NORTH - lat) * K


def build() -> dict:
    from PIL import Image, ImageDraw  # imported here so the rest of the package needs no Pillow

    data = json.loads(SOURCE.read_text())
    scale = 2  # draw at 2x and downsample for smooth lines
    img = Image.new("RGB", (WIDTH * scale, HEIGHT * scale), GROUND)
    d = ImageDraw.Draw(img)
    ways = [e for e in data["elements"] if e.get("type") == "way" and "geometry" in e]
    rank = {k: i for i, k in enumerate(ORDER)}
    ways.sort(key=lambda e: rank.get(e.get("tags", {}).get("highway", ""), -1))
    for w in ways:
        tags = w.get("tags", {})
        colour, width = (RAIL if tags.get("railway") == "light_rail" else STYLE.get(tags.get("highway"), (None, 0)))
        if colour is None:
            continue
        pts = [tuple(c * scale for c in project(p["lat"], p["lon"])) for p in w["geometry"]]
        if len(pts) > 1:
            d.line(pts, fill=colour, width=width * scale, joint="curve")
    img = img.resize((WIDTH, HEIGHT), Image.LANCZOS)
    out = paths.ROOT / "release"
    out.mkdir(exist_ok=True)
    img.save(out / "basemap.webp", "WEBP", quality=82, method=6)
    meta = {"west": WEST, "east": EAST, "south": SOUTH, "north": NORTH, "width": WIDTH, "height": HEIGHT,
            "cos_lat": COS_LAT, "k": K,
            "attribution": "Street map: (c) OpenStreetMap contributors, ODbL (openstreetmap.org/copyright)",
            "osm_extract": SOURCE.name, "osm_timestamp": data.get("osm3s", {}).get("timestamp_osm_base")}
    (out / "basemap.json").write_text(json.dumps(meta, indent=1))
    return meta


if __name__ == "__main__":
    print(build())
