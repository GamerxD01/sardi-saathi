"""How would the evening forecast have done earlier this winter? The same code as grap.forecast, fed with past data.

One difference from a live forecast, said on the page too: the CAMS values are the ones Open-Meteo keeps for each day, not the
forecast exactly as it stood the evening before. So this flatters us a little, and it is never mixed with the live score.
Run once by hand: the air reader with {"backtest": ["2026-10-15", "2026-12-18"]}.
"""
import statistics
import time
from datetime import datetime, timedelta

import aqi
import grap
import readers
from common import IST, data_file, districts, event_log, fetch_json, param

READ_AT = 17.5  # the evening air reading is at 17:30


def dates(first, last):
    d, end = datetime.fromisoformat(first), datetime.fromisoformat(last)
    while d <= end:
        yield d.date().isoformat()
        d += timedelta(days=1)


def in_force(date):
    """Stage at the end of that day, from CAQM's own list of orders."""
    return [o["stage"] for o in data_file("grap_orders_2026.json")["orders"] if o["date"] <= date][-1]


def evening(date):
    return datetime.fromisoformat(date).replace(tzinfo=IST) + timedelta(hours=READ_AT)


def day_mean(hours, at):
    """Same rule as the live reader: 24 hours up to the reading, at least 16 of them present."""
    values = [v for t, v in hours if at - timedelta(hours=24) <= t < at]
    return round(statistics.fmean(values), 1) if len(values) >= 16 else None


def sensor_hours(sensor_id, first, last, headers):
    out, page = [], 1
    while True:
        data = fetch_json(f"{readers.OPENAQ}/sensors/{sensor_id}/hours?datetime_from={first}T00:00:00%2B05:30"
                          f"&datetime_to={last}T23:59:59%2B05:30&limit=1000&page={page}", headers=headers)
        time.sleep(1.1)  # OpenAQ allows 60 requests a minute
        rows = data["results"]
        out += [(datetime.fromisoformat(r["period"]["datetimeFrom"]["utc"].replace("Z", "+00:00")).astimezone(IST), r["value"])
                for r in rows if r.get("value") is not None and r["value"] >= 0]
        if len(rows) < 1000:
            return out
        page += 1


def station_hours(d, first, last, headers):
    """The nearest station that reported on at least 80% of the days."""
    found = fetch_json(f"{readers.OPENAQ}/locations?coordinates={d['lat']},{d['lng']}&radius=12000&limit=100", headers=headers)
    time.sleep(1.1)
    near = sorted((x for x in found["results"] if any(s["parameter"]["name"] == "pm25" for s in x.get("sensors", []))
                   and ((x.get("datetimeLast") or {}).get("utc") or "") >= last), key=lambda x: x.get("distance") or 0)
    wanted = list(dates(first, last))
    for loc in near[:3]:
        sensors = {s["parameter"]["name"]: s["id"] for s in loc["sensors"] if s["parameter"]["units"] == "µg/m³"}
        if "pm25" not in sensors:
            continue
        pm25 = sensor_hours(sensors["pm25"], first, last, headers)
        if sum(day_mean(pm25, evening(x)) is not None for x in wanted) >= 0.8 * len(wanted):
            return loc["name"], pm25, sensor_hours(sensors["pm10"], first, last, headers) if "pm10" in sensors else []
    return None, [], []


def run(first, last):
    before = (datetime.fromisoformat(first) - timedelta(days=2)).date().isoformat()
    after = (datetime.fromisoformat(last) + timedelta(days=1)).date().isoformat()
    cams = fetch_json(f"{readers.METEO_AIR}?{readers.points()}&hourly=pm2_5,pm10&timezone=Asia%2FKolkata&start_date={before}"
                      f"&end_date={after}&domains=cams_global", timeout=60)
    headers, stations, rows = {"X-API-Key": param("openaq_key")}, {}, []
    for d in districts():
        try:
            stations[d["id"]] = station_hours(d, before, last, headers)
        except Exception as err:
            event_log("backtest_station_failed", district=d["id"], error=type(err).__name__)
            stations[d["id"]] = (None, [], [])
    for date in dates(first, last):
        made_on = (datetime.fromisoformat(date) - timedelta(days=1)).date().isoformat()
        at, inputs = evening(made_on), []
        for d, point in zip(districts(), cams, strict=True):
            _, h25, h10 = stations[d["id"]]
            pm25, pm10 = day_mean(h25, at), day_mean(h10, at)
            seen = {"pm25": pm25, "pm10": pm10, "aqi": aqi.aqi(pm25, pm10)} if pm25 is not None else None
            inputs.append((d["id"], readers.cams_values(point, at), seen))
        try:
            f = grap.build(inputs, in_force(made_on), date)
        except ValueError as err:
            event_log("backtest_day_skipped", date=date, error=str(err))
            continue
        rows.append({"date": date, "before": in_force(made_on), "forecast": f["forecastStage"], "actual": in_force(date),
                     "aqi": f["forecastAqi"], "live": f["inputs"]["liveAqi"], "confidence": f["confidence"]})
    return {"first": first, "last": last, "stations": {k: v[0] for k, v in stations.items()}, "days": rows}


def summary(days):
    """Right days, the same for 'nothing changes', and how the days with a change went."""
    changed = [d for d in days if d["actual"] != d["before"]]
    return {"days": len(days), "right": sum(d["forecast"] == d["actual"] for d in days),
            "sameAsToday": sum(d["before"] == d["actual"] for d in days), "changes": len(changed),
            "changesCaught": sum(d["forecast"] == d["actual"] for d in changed),
            "falseAlarms": sum(d["forecast"] != d["before"] == d["actual"] for d in days)}
