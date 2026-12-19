import pytest

import facts


@pytest.mark.parametrize("route", [
    {"Summary": {"Distance": 1240, "Duration": 900}, "Legs": []},
    {"Legs": [{"Type": "Pedestrian", "PedestrianLegDetails": {"Summary": {"Overview": {"Distance": 1240, "Duration": 900}}}}]},
])
def test_walking_distance_is_asked_for_and_read(monkeypatch, route):
    asked = {}

    class Routes:
        def calculate_routes(self, **kw):
            asked.update(kw)
            return {"Routes": [route]}
    facts.route_km.cache_clear()
    monkeypatch.setattr(facts, "client", lambda name: Routes())
    assert facts.route_km((28.7, 77.27), (28.71, 77.28)) == 1.24
    assert asked["LegAdditionalFeatures"] == ["Summary"]
    facts.route_km.cache_clear()
