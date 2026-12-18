import pytest

import aqi
import grap


@pytest.mark.parametrize("pm25,pm10,want", [(0, 0, 0), (30, None, 50), (60, None, 100), (90, None, 200), (120, None, 300), (250, None, 400),
                                            (251, None, 401), (900, None, 500), (None, 50, 50), (None, 100, 100), (None, 250, 200),
                                            (None, 350, 300), (None, 430, 400), (45, 50, 75), (30, 250, 200), (None, None, None)])
def test_cpcb_breakpoints(pm25, pm10, want):
    assert aqi.aqi(pm25, pm10) == want


def test_negative_reading_is_rejected():
    with pytest.raises(ValueError):
        aqi.aqi(-1, None)


@pytest.mark.parametrize("value,want", [(200, 0), (201, 1), (300, 1), (301, 2), (400, 2), (401, 3), (450, 3), (451, 4), (None, None)])
def test_stage_edges(value, want):
    assert aqi.stage(value) == want


def test_waqi_index_is_turned_back_into_concentration():
    assert aqi.us_index_to_conc(150, aqi.US_PM25) == pytest.approx(55.4)


def test_stage_is_held_until_the_air_is_well_below_it():
    # Both real: III was revoked on 17 Nov 2026 at AQI 204; II was still in force at about 220 in mid-December.
    assert grap.likely_stage(204, 3) == (2, False)
    assert grap.likely_stage(220, 2) == (2, True)
    assert grap.likely_stage(420, 2) == (3, False)
    assert grap.likely_stage(172, 2, corrected=False) == (2, True)


def test_confidence_rules():
    assert grap.confidence(350, 340, 345, False, True) == "high"
    assert grap.confidence(330, 340, 345, False, True) == "medium"
    assert grap.confidence(305, 340, 345, False, True) == "low"
    assert grap.confidence(350, 200, 345, False, True) == "medium"  # model and monitors far apart
    assert grap.confidence(350, 340, None, False, False) == "medium"  # no monitors to correct with


def test_forecast_saved_from_real_recording(loaded):
    from common import get
    row = get("graplog", {"date": "2026-12-19"})
    assert row["inputs"]["districts"] == 11 and row["inputs"]["stageInForce"] == 2
    assert 0 < row["forecastAqi"] <= 500 and row["forecastStage"] == 2 and row["inputs"]["heldInForce"]


def test_score_marks_hit_and_miss(loaded):
    import common
    row = common.get("graplog", {"date": "2026-12-19"})
    common.put("graplog", {**row, "date": common.day()})
    assert grap.score()["hit"] is True
    common.put("graplog", {**row, "date": common.day(), "forecastStage": 3})
    assert grap.score()["hit"] is False


def test_no_score_without_a_saved_forecast(aws):
    assert grap.score() == {"date": "2026-12-18", "scored": False}
