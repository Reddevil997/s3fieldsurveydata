"""Condense a coverage FeatureCollection (from LocationService.coverage) into a summary Claude can read.

Pure Python. Distances are great-circle (haversine) along each day's trail, so they approximate the
ground a surveyor covered; GPS jitter makes them slight overestimates.
"""

import math
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo

EARTH_RADIUS_M = 6_371_000


def haversine_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Distance in metres between two (lng, lat) points."""
    lng1, lat1, lng2, lat2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(h))


def trail_length_m(coords: list[list[float]]) -> float:
    return sum(haversine_m(tuple(coords[i]), tuple(coords[i + 1])) for i in range(len(coords) - 1))


def summarize(collection: dict, timezone: str = "Asia/Kolkata") -> dict:
    """Per surveyor and local day: trail points, distance, surveys, flagged surveys and bounding box."""
    tz = ZoneInfo(timezone)
    rows: dict[tuple[str, str], dict] = defaultdict(lambda: {
        "trail_points": 0, "distance_km": 0.0, "surveys": 0, "flagged_surveys": 0, "_coords": []})
    names: dict[str, str | None] = {}
    for f in collection.get("features", []):
        p, g = f["properties"], f["geometry"]
        sid = p["surveyor_id"]
        names[sid] = p.get("surveyor_name")
        if p["kind"] == "trail":
            row = rows[(sid, p["day"])]
            coords = g["coordinates"] if g["type"] == "LineString" else [g["coordinates"]]
            row["trail_points"] += len(coords)
            row["distance_km"] += trail_length_m(coords) / 1000
            row["_coords"] += coords
        elif p["kind"] == "survey":
            row = rows[(sid, datetime.fromisoformat(p["submitted_at"]).astimezone(tz).date().isoformat())]
            row["surveys"] += 1
            row["flagged_surveys"] += 1 if p.get("flags") else 0
            row["_coords"].append(g["coordinates"])
    out = []
    for (sid, day), row in sorted(rows.items(), key=lambda kv: (kv[0][1], names.get(kv[0][0]) or "")):
        coords = row.pop("_coords")
        lngs, lats = [c[0] for c in coords], [c[1] for c in coords]
        out.append({"surveyor_id": sid, "surveyor_name": names.get(sid), "day": day, **row,
                    "distance_km": round(row["distance_km"], 2),
                    "bbox": [min(lngs), min(lats), max(lngs), max(lats)] if coords else None})
    return {"days": out,
            "totals": {"surveyors": len(names), "surveys": sum(r["surveys"] for r in out),
                       "flagged_surveys": sum(r["flagged_surveys"] for r in out),
                       "distance_km": round(sum(r["distance_km"] for r in out), 2)}}
