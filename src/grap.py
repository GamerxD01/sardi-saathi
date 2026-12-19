"""Evening GRAP forecast, and the next evening's score against what CAQM actually has in force."""
import statistics

import aqi
from common import age_hours, alert, data_file, day, districts, event_log, get, iso, put
from facts import fresh, latest
from readers import current_stage

DOWN = {"high": "medium", "medium": "low", "low": "low"}
# Stages stay in force until CAQM revokes them, usually long after the air leaves the band:
# Stage III went on 17 Nov 2026 at AQI 204, and Stage II was still on at about 220 in mid-December.
LIFT_MARGIN = 100


def correction(pairs):
    """How far the global model has been off at Delhi's monitors over the last day (station / model)."""
    ratios = [s / c for s, c in pairs if s and c]
    return round(min(3.0, max(0.5, statistics.median(ratios))), 2) if len(ratios) >= 3 else None


def likely_stage(value, in_force, corrected=True):
    """Returns (stage, held). CAQM steps down one stage at a time, so we never forecast a bigger drop for one day."""
    band = aqi.stage(value)
    if in_force is None or band >= in_force:
        return band, False
    lower = aqi.STAGES[in_force][0]
    # The global model reads low over Delhi; without today's monitors to correct it, it can't argue for lifting a stage.
    return (in_force - 1, False) if corrected and value <= lower - LIFT_MARGIN else (in_force, True)


def confidence(value, model_aqi, live_aqi, held, corrected):
    gap = aqi.edge_distance(value)
    level = "high" if gap > 40 else "medium" if gap >= 20 else "low"
    if live_aqi is not None and abs(live_aqi - model_aqi) > 100:
        level = DOWN[level]
    if held and level == "high":
        level = "medium"
    return level if corrected else DOWN[level]


def mean_aqi(values):
    values = [v for v in values if v is not None]
    return round(statistics.fmean(values)) if values else None


def build(rows, in_force, date):
    """rows: [(district_id, cams snapshot, station snapshot or None)]"""
    rows = [r for r in rows if r[1] and r[1].get("tomorrowDate") == date and r[1].get("tomorrowPm25") is not None]
    if len(rows) < 6:
        raise ValueError(f"only {len(rows)} districts have a forecast for {date}")
    f25 = correction([(s["pm25"], c.get("past24Pm25")) for _, c, s in rows if s])
    f10 = correction([(s.get("pm10"), c.get("past24Pm10")) for _, c, s in rows if s])
    per = {d: aqi.aqi(c["tomorrowPm25"] * (f25 or 1), (c["tomorrowPm10"] * (f10 or f25 or 1)) if c.get("tomorrowPm10") is not None else None)
           for d, c, _ in rows}
    value = mean_aqi(per.values())
    model_now = mean_aqi(aqi.aqi(c.get("past24Pm25"), c.get("past24Pm10")) for _, c, _ in rows)
    live_now = mean_aqi(s["aqi"] for _, _, s in rows if s)
    stage, held = likely_stage(value, in_force, f25 is not None)
    changes = in_force is not None and stage != in_force
    return {"forecastStage": stage, "bandStage": aqi.stage(value), "forecastAqi": value,
            # Over 65 past days (data/backtest.json) only 2 of 16 forecasts of a change came true, so a change is never spoken as more than low.
            "confidence": "low" if changes else confidence(value, model_now if model_now is not None else value, live_now, held, f25 is not None),
            "byDistrict": {d: {"aqi": v, "bandStage": aqi.stage(v)} for d, v in per.items()},
            "inputs": {"stageInForce": in_force, "heldInForce": held, "factorPm25": f25, "factorPm10": f10,
                       "liveAqi": live_now, "modelAqiSameDay": model_now, "districts": len(rows)}}


def forecast(event=None, context=None):
    try:
        date, state = day(1), current_stage()
        rows = [(d["id"], fresh(latest(d["id"], "cams")), fresh(latest(d["id"], "station"))) for d in districts()]
        result = build(rows, state["stage"], date)
    except Exception as err:
        alert("Sardi Saathi: GRAP forecast failed", f"{type(err).__name__}: {err}")
        raise
    put("graplog", {**(get("graplog", {"date": date}) or {}), "date": date, **result, "forecastAt": iso()})
    event_log("grap_forecast", date=date, stage=result["forecastStage"], aqi=result["forecastAqi"], confidence=result["confidence"])
    return {"date": date, **result}


def score(event=None, context=None):
    date, state = (event or {}).get("date") or day(), current_stage()
    first = data_file("first_forecast.json")  # made and committed on 18 Dec, before the stack existed
    row = get("graplog", {"date": date}) or (first if first["date"] == date else None)
    if not row or "forecastStage" not in row:
        event_log("grap_score_skipped", date=date, reason="no forecast was saved for this day")
        return {"date": date, "scored": False}
    if date != day() or age_hours(state["checkedAt"]) > 14:
        alert("Sardi Saathi: GRAP score skipped", f"No stage reading from today for {date}; not scoring from old data.")
        return {"date": date, "scored": False}
    row.update(actualStage=state["stage"], actualSource=state.get("sourceUrl"), actualCheckedAt=state["checkedAt"],
               scoredAt=iso(), hit=row["forecastStage"] == state["stage"])
    put("graplog", row)
    event_log("grap_score", date=date, forecast=row["forecastStage"], actual=state["stage"], hit=row["hit"])
    return {"date": date, "scored": True, "hit": row["hit"]}
