from datetime import datetime, timedelta

import backtest
import common
import grap
import readers
from common import IST


def test_stage_in_force_follows_the_orders():
    assert [backtest.in_force(d) for d in ("2026-10-20", "2026-10-21", "2026-11-05", "2026-11-06", "2026-11-16", "2026-11-17", "2026-12-18")] \
        == [0, 1, 2, 3, 3, 2, 2]


def test_day_mean_needs_16_hours_and_never_looks_ahead():
    at = datetime(2026, 11, 5, 17, 30, tzinfo=IST)
    hours = [(at - timedelta(hours=h), 100.0) for h in range(1, 17)]
    assert backtest.day_mean(hours, at) == 100 and backtest.day_mean(hours[1:], at) is None
    assert backtest.day_mean([*hours, (at + timedelta(hours=1), 9999.0)], at) == 100


def test_summary_counts_changes_and_false_alarms():
    day = lambda before, forecast, actual: {"before": before, "forecast": forecast, "actual": actual}
    assert backtest.summary([day(2, 2, 2), day(2, 3, 3), day(2, 2, 3), day(2, 3, 2)]) == {
        "days": 4, "right": 2, "sameAsToday": 2, "changes": 2, "changesCaught": 1, "falseAlarms": 1}


def test_run_uses_the_live_forecast_code(aws, monkeypatch):
    hours = [(datetime(2026, 11, 1, tzinfo=IST) + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M") for h in range(24 * 8)]
    point = {"hourly": {"time": hours, "pm2_5": [60.0] * len(hours), "pm10": [100.0] * len(hours)}}
    monkeypatch.setattr(backtest, "fetch_json", lambda url, **kw: [point] * 11)
    seen = [(datetime.fromisoformat(t).replace(tzinfo=IST), 320.0) for t in hours]  # monitors read far above the model
    monkeypatch.setattr(backtest, "station_hours", lambda *a: ("X", seen, []))
    out = readers.air({"backtest": ["2026-11-04", "2026-11-07"]})
    assert [(d["date"], d["before"], d["actual"]) for d in out["days"]] == [("2026-11-04", 2, 2), ("2026-11-05", 2, 2), ("2026-11-06", 2, 3), ("2026-11-07", 3, 3)]
    assert out["days"][0]["aqi"] > 300 and out["days"][0]["live"] > 400


def test_published_result_matches_its_own_days():
    data = common.data_file("backtest.json")
    assert data["summary"] == backtest.summary(data["days"]) and len(data["days"]) == 65
    assert all(d["actual"] == backtest.in_force(d["date"]) for d in data["days"])


def test_a_forecast_of_change_is_never_more_than_low_confidence():
    cams = {"tomorrowDate": "2026-12-19", "tomorrowPm25": 20.0, "tomorrowPm10": 30.0, "past24Pm25": 20.0, "past24Pm10": 30.0}
    seen = {"pm25": 20.0, "pm10": 30.0, "aqi": 33}
    out = grap.build([(str(n), cams, seen) for n in range(11)], 2, "2026-12-19")
    assert out["forecastStage"] == 1 and out["confidence"] == "low"
