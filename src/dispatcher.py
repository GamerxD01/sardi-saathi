"""Decides who gets called in a run. Bed and helper calls need a cold or foggy night; the angithi call needs a cold one."""
import json
import os

from boto3.dynamodb.conditions import Attr

from common import alert, client, day, districts, event_log, query, scan
from facts import coldest_areas, fresh, latest

DEMO = ("dadi", "bed", "helper", "grap")
SEVERE_AQI, DENSE_FOG_M = 400, 200
ROLE = {"dadi": "dadi", "angithi": "dadi", "bed": "bed", "helper": "helper", "grap": "grap"}


def cold_night():
    areas = coldest_areas(1)
    low, vis = areas["coldest_exact"], areas["worst_visibility_m"]
    cold = low is not None and low <= float(os.environ["COLD_MARK"])
    fog = vis is not None and vis < float(os.environ["FOG_MARK_M"])
    return {"cold": cold or fog, "low": low, "visibility": vis, "mark": float(os.environ["COLD_MARK"])}


def severe_day():
    """Districts with Severe air (AQI over 400) or very dense morning fog, from readings that are still fresh."""
    out = []
    for d in districts():
        air, weather = fresh(latest(d["id"], "station")) or {}, fresh(latest(d["id"], "weather")) or {}
        aqi, fog = air.get("aqi"), weather.get("morningVisibilityM")
        if aqi is not None and aqi > SEVERE_AQI:
            out.append(f"{d['name']}: AQI {aqi}")
        if fog is not None and fog < DENSE_FOG_M:
            out.append(f"{d['name']}: visibility about {round(fog)} m this morning")
    return out


def cold_district(district_id):
    weather = fresh(latest(district_id, "weather"))
    return bool(weather and weather.get("tonightLow") is not None and weather["tonightLow"] <= float(os.environ["COLD_MARK"]))


def who(call_type):
    if call_type == "helper_count":
        rounds = [r for d in districts() for r in query("rounds", "dateDistrict", f"{day(-1)}#{d['id']}")]
        return sorted({r["helperId"] for r in rounds})
    people = scan("people", FilterExpression=Attr("role").eq(ROLE[call_type]) & Attr("active").eq(True))
    if call_type == "angithi":  # judged by the person's own district
        cold = {d: cold_district(d) for d in {p["district"] for p in people}}
        people = [p for p in people if cold[p["district"]]]
    return [p["personId"] for p in people]


def handler(event, context=None):
    """People first; then the same call is recorded for anyone to hear on the site."""
    try:
        return run(event)
    finally:
        if event["callType"] in DEMO:
            client("lambda").invoke(FunctionName=os.environ["DIALLER_ARN"], InvocationType="Event",
                                    Payload=json.dumps({"demo": event["callType"]}).encode())


def run(event):
    call_type = event["callType"]
    if call_type in ("bed", "helper"):
        night = cold_night()
        event_log("cold_night_check", callType=call_type, **night)
        if not night["cold"]:
            return {"callType": call_type, "called": 0, "reason": "not a cold night", **night}
    if call_type == "dadi":
        severe = severe_day()
        if severe:
            alert("Sardi Saathi: severe air or fog today", "\n".join(severe))
    people = who(call_type)
    for person_id in people:
        client("lambda").invoke(FunctionName=os.environ["DIALLER_ARN"], InvocationType="Event",
                                Payload=json.dumps({"personId": person_id, "callType": call_type}).encode())
    event_log("dispatched", callType=call_type, people=len(people))
    return {"callType": call_type, "called": len(people)}
