"""Decides who gets called in a run. Bed and helper calls go out only on cold or foggy nights."""
import json
import os

from boto3.dynamodb.conditions import Attr

from common import client, day, districts, event_log, query, scan
from facts import coldest_areas

ROLE = {"dadi": "dadi", "bed": "bed", "helper": "helper", "grap": "grap"}


def cold_night():
    areas = coldest_areas(1)
    low, vis = areas["coldest_exact"], areas["worst_visibility_m"]
    cold = low is not None and low <= float(os.environ["COLD_MARK"])
    fog = vis is not None and vis < float(os.environ["FOG_MARK_M"])
    return {"cold": cold or fog, "low": low, "visibility": vis, "mark": float(os.environ["COLD_MARK"])}


def who(call_type):
    if call_type == "helper_count":
        rounds = [r for d in districts() for r in query("rounds", "dateDistrict", f"{day(-1)}#{d['id']}")]
        return sorted({r["helperId"] for r in rounds})
    people = scan("people", FilterExpression=Attr("role").eq(ROLE[call_type]) & Attr("active").eq(True))
    return [p["personId"] for p in people]


def handler(event, context=None):
    call_type = event["callType"]
    if call_type in ("bed", "helper"):
        night = cold_night()
        event_log("cold_night_check", callType=call_type, **night)
        if not night["cold"]:
            return {"callType": call_type, "called": 0, "reason": "not a cold night", **night}
    people = who(call_type)
    for person_id in people:
        client("lambda").invoke(FunctionName=os.environ["DIALLER_ARN"], InvocationType="Event",
                                Payload=json.dumps({"personId": person_id, "callType": call_type}).encode())
    event_log("dispatched", callType=call_type, people=len(people))
    return {"callType": call_type, "called": len(people)}
