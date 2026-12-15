from app.mcp.coverage.domain import haversine_m, summarize


def test_haversine_one_degree_latitude():
    assert abs(haversine_m((78.4, 17.0), (78.4, 18.0)) - 111_195) < 50


def test_summarize_groups_by_surveyor_and_day():
    fc = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": {"type": "LineString", "coordinates": [[78.40, 17.40], [78.40, 17.41]]},
         "properties": {"kind": "trail", "surveyor_id": "s1", "surveyor_name": "Asha", "day": "2026-12-16",
                        "points": 2}},
        {"type": "Feature", "geometry": {"type": "Point", "coordinates": [78.41, 17.41]},
         "properties": {"kind": "survey", "survey_id": "v1", "surveyor_id": "s1", "surveyor_name": "Asha",
                        "project_id": "p", "submitted_at": "2026-12-15T20:00:00+00:00", "flags": ["far_from_trail"]}},
        {"type": "Feature", "geometry": {"type": "Point", "coordinates": [78.5, 17.5]},
         "properties": {"kind": "trail", "surveyor_id": "s2", "surveyor_name": "Ravi", "day": "2026-12-16",
                        "points": 1}},
    ]}
    s = summarize(fc)
    asha = next(d for d in s["days"] if d["surveyor_name"] == "Asha")
    assert asha["surveys"] == 1 and asha["flagged_surveys"] == 1 and asha["trail_points"] == 2
    assert abs(asha["distance_km"] - 1.11) < 0.01
    assert asha["bbox"] == [78.40, 17.40, 78.41, 17.41]
    assert s["totals"] == {"surveyors": 2, "surveys": 1, "flagged_surveys": 1, "distance_km": 1.11}


def test_empty():
    assert summarize({"features": []})["totals"]["surveys"] == 0
