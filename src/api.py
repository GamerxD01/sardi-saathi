"""Public, read-only site routes plus registration, and the token-guarded demo controls."""
import hashlib
import hmac
import json
import os
import re
import secrets
import time

from boto3.dynamodb.conditions import Key

import demo
import scripts_hi
from calls import find_call
from common import (allowed_numbers, client, day, district, districts, event_log, from_db, get, iso, mask, normalise_phone, param, put,
                    query, s3_json, scan, table, test_calls_on)
from dispatcher import cold_night
from facts import coldest_areas, latest
from readers import current_stage, geocode

CALL_TYPES = set(scripts_hi.TEMPLATES)


def reply(code, body, cache=0):
    return {"statusCode": code, "headers": {"Content-Type": "application/json; charset=utf-8",
                                            "Cache-Control": f"public, max-age={cache}" if cache else "no-store"},
            "body": json.dumps(body, ensure_ascii=False, default=str)}


# ---------- read-only ----------
def grap_rows(days=14):
    rows = [get("graplog", {"date": day(1 - n)}) for n in range(days)]
    return [r for r in rows if r and "forecastStage" in r]


def home(_):
    shelters, areas = s3_json("derived/shelters_latest.json"), coldest_areas(1)
    stage, rows = current_stage(), grap_rows(2)
    return reply(200, {
        "now": iso(),
        "beds": {**shelters["summary"], "fetchedAt": shelters["fetchedAt"], "sourceUrl": shelters["sourceUrl"]} if shelters else None,
        "cold": {**areas["areas"][0], "exact": areas["coldest_exact"], "nameEn": district(areas["areas"][0]["id"])["name"], "at": areas["at"]}
        if areas["available"] else None,
        "coldNight": cold_night() if areas["available"] else None,
        "grap": {**{k: rows[0].get(k) for k in ("date", "forecastStage", "forecastAqi", "confidence", "forecastAt")},
                 "held": rows[0]["inputs"]["heldInForce"]} if rows else None,
        "stageNow": {k: stage.get(k) for k in ("stage", "since", "title", "sourceUrl", "checkedAt")}}, 60)


def map_data(_):
    shelters, rows, out = s3_json("derived/shelters_latest.json"), grap_rows(2), []
    by = rows[0]["byDistrict"] if rows else {}
    for d in districts():
        w, s = latest(d["id"], "weather"), latest(d["id"], "station")
        rounds = query("rounds", "dateDistrict", f"{day()}#{d['id']}")
        out.append({**{k: d[k] for k in ("id", "name", "nameHi", "lat", "lng")},
                    "tonightLow": w.get("tonightLow") if w else None, "weatherAt": w["fetchedAt"] if w else None,
                    "aqi": s.get("aqi") if s else None, "station": s.get("station") if s else None, "aqiAt": s["fetchedAt"] if s else None,
                    "tomorrow": by.get(d["id"]), "helpersTonight": len(rounds)})
    return reply(200, {"districts": out, "forecastDate": rows[0]["date"] if rows else None,
                       "history": shelters.get("history", []) if shelters else [],
                       "shelters": shelters["shelters"] if shelters else [], "sheltersAt": shelters["fetchedAt"] if shelters else None}, 60)


def scorecard(_):
    rows = grap_rows(30)
    scored = [r for r in rows if "hit" in r]
    nights = [{k: r.get(k) for k in ("date", "forecastStage", "bandStage", "forecastAqi", "confidence", "forecastAt", "actualStage",
                                     "actualSource", "scoredAt", "hit")} for r in rows]
    rounds = [r for n in range(0, 7) for d in districts() for r in query("rounds", "dateDistrict", f"{day(-n)}#{d['id']}")]
    return reply(200, {"nights": nights, "scored": len(scored), "hits": sum(bool(r["hit"]) for r in scored),
                       "rounds": [{k: r.get(k) for k in ("date", "district", "countReported", "officialChange", "officialShelters")}
                                  for r in rounds]}, 60)


def public_call(c, full=False):
    keep = ("callId", "callType", "startedAt", "status", "to", "guardrail", "digits", "dryRun", "attempt")
    out = {k: c.get(k) for k in keep}
    if full:
        out.update(scriptHi=c.get("scriptHi"), factsUsed=c.get("factsUsed"), trace=c.get("trace", []))
    return out


def calls(_):
    rows = []
    for n in range(0, 4):
        rows += from_db(table("calls").query(IndexName="byDay", KeyConditionExpression=Key("day").eq(day(-n)),
                                             ScanIndexForward=False, Limit=25)["Items"])
    return reply(200, {"calls": [public_call(c) for c in rows[:25]]})


def family(event):
    """A relative's private page. A wrong or old link looks exactly like a person with no calls yet."""
    pid, _, key = event["pathParameters"]["key"].partition(".")
    person, rows = get("people", {"personId": pid}) if pid else None, []
    if person and person["role"] == "dadi" and hmac.compare_digest(str(person.get("viewKey") or secrets.token_hex(8)).encode(), key.encode()):
        rows = query("calls", "personId", pid, ScanIndexForward=False, Limit=40)
    keep = ("callType", "startedAt", "status", "digits", "attempt", "dryRun")
    return reply(200, {"calls": [{k: c.get(k) for k in keep} for c in rows if c["day"] >= day(-6)]})


def one_call(event):
    call_id = event["pathParameters"]["id"]
    if call_id.startswith("demo-"):  # demo-bed-north-east: the recording anyone can hear on the home page
        kind, _, place = call_id[5:].partition("-")
        heard = demo.read(kind, place)
        return reply(200, heard) if heard else reply(404, {"error": "No fresh recording yet."})
    call = find_call(call_id)
    return reply(200, public_call(call, True)) if call else reply(404, {"error": "No such call."})


# ---------- registration ----------
def person_id(role, phone):
    return hmac.new(param("admin_token").encode(), f"{role}:{phone}".encode(), hashlib.sha256).hexdigest()[:20]


# Twilio's free trial gives 75 minutes in all. A test call stays under one, so these limits leave room for the real ones.
TEST_GAP_SECONDS, TESTS_PER_NUMBER, TESTS_PER_DAY, TESTS_IN_ALL = 90, 6, 15, 45


def take(key, most):
    """Count one use of a limit, in a single write, so that two clicks at once cannot both get the last one."""
    try:
        table("people").update_item(Key={"personId": f"limit#{key}"}, UpdateExpression="ADD used :one",
                                    ConditionExpression="attribute_not_exists(used) OR used < :most",
                                    ExpressionAttributeValues={":one": 1, ":most": most})
        return True
    except table("people").meta.client.exceptions.ConditionalCheckFailedException:
        return False


def waited(key):
    try:
        table("people").update_item(Key={"personId": f"limit#gap#{key}"}, UpdateExpression="SET lastAt = :now",
                                    ConditionExpression="attribute_not_exists(lastAt) OR lastAt < :before",
                                    ExpressionAttributeValues={":now": int(time.time()), ":before": int(time.time()) - TEST_GAP_SECONDS})
        return True
    except table("people").meta.client.exceptions.ConditionalCheckFailedException:
        return False


def ring_now(role, phone):
    """One real call, asked for on the site. Returns what happened, for the page to explain."""
    person, number = get("people", {"personId": person_id(role, phone)}), person_id("number", phone)
    if not test_calls_on():
        out = "off"
    elif phone not in allowed_numbers() or not person or not person.get("active"):
        out = "unverified"  # the same answer for someone who pressed 9, so nobody can probe for that
    elif not waited(number):
        out = "wait"
    elif not (take(f"{number}#{day()}", TESTS_PER_NUMBER) and take(day(), TESTS_PER_DAY) and take("all", TESTS_IN_ALL)):
        out = "limit"
    else:
        dialler = os.environ["AWS_LAMBDA_FUNCTION_NAME"].rsplit("-", 1)[0] + "-dialler"
        client("lambda").invoke(FunctionName=dialler, InvocationType="Event",
                                Payload=json.dumps({"personId": person["personId"], "callType": role, "test": True}).encode())
        out = "calling"
    event_log("test_call", result=out, role=role, to=mask(phone))
    return out


def registered(role, phone, link, ring):
    return reply(200, {"ok": True, "to": mask(phone), **({"ring": ring_now(role, phone)} if ring else {}), **({"familyKey": link} if role == "dadi" else {})})


def register(event):
    try:
        body = json.loads(event.get("body") or "{}")
        assert isinstance(body, dict)
    except (ValueError, AssertionError):
        return reply(400, {"error": "The form could not be read."})
    role, phone = body.get("role"), normalise_phone(body.get("phone"))
    name = re.sub(r"\s+", " ", str(body.get("name") or "")).strip()[:60]
    where = district(body.get("district"))
    errors = {}
    if role not in ("dadi", "bed", "helper", "grap"):
        errors["role"] = "Choose who the calls are for."
    if not name:
        errors["name"] = "Enter a name."
    if not phone:
        errors["phone"] = "Enter a 10-digit Indian mobile number."
    if not where:
        errors["district"] = "Choose a district."
    if body.get("consent") is not True:
        errors["consent"] = "We can only call with consent."
    if body.get("forSomeoneElse") is True and body.get("personAgreed") is not True:
        errors["personAgreed"] = "The person must have agreed to get these calls."
    family_phone = normalise_phone(body.get("familyPhone")) if role == "dadi" else None
    if role == "dadi" and (not family_phone or family_phone == phone):
        errors["familyPhone"] = "Enter a different family number for missed calls."
    if errors:
        return reply(400, {"error": "Please check the form.", "fields": errors})
    pid = person_id(role, phone)
    before = get("people", {"personId": pid})
    if before:
        # Say the same thing in both cases, so nobody can probe who is registered or who opted out.
        event_log("register_repeat", role=role, optedOut=bool(before.get("optedOutAt")))
        return registered(role, phone, f"{secrets.token_hex(10)}.{secrets.token_urlsafe(16)}", body.get("ring") is True)
    lat, lng, area = where["lat"], where["lng"], str(body.get("area") or "").strip()[:80]
    if area:
        try:
            found = geocode(area)
            if found[0]:
                lat, lng = found
        except Exception as err:
            event_log("geocode_failed", error=type(err).__name__)
    item = {"personId": pid, "role": role, "name": name, "phone": phone, "language": "hi", "district": where["id"],
            "lat": round(lat, 3), "lng": round(lng, 3), "active": True, "consentAt": iso(),
            "consentBy": "someone else, with the person's agreement" if body.get("forSomeoneElse") is True else "self", "familyPhone": family_phone, "viewKey": secrets.token_urlsafe(16) if role == "dadi" else None}
    if role == "bed":
        item["group"] = body.get("group") if body.get("group") in ("man", "woman", "family") else "any"
    if role == "grap":
        fuel, bs, klass = body.get("fuel"), str(body.get("bsNorm") or ""), str(body.get("childClass") or "")
        if fuel in ("petrol", "diesel", "cng", "electric"):
            item["vehicle"] = {"fuel": fuel, "bsNorm": int(bs) if bs in ("3", "4", "6") else 6}
        if klass in {str(n) for n in range(1, 13)}:
            item["childClass"] = klass
    put("people", item)
    event_log("registered", role=role, district=where["id"], phone=mask(phone))
    return registered(role, phone, f"{pid}.{item['viewKey']}", body.get("ring") is True)


ROUTES = {"GET /api/home": home, "GET /api/map": map_data, "GET /api/scorecard": scorecard, "GET /api/calls": calls,
          "GET /api/calls/{id}": one_call, "GET /api/family/{key}": family, "POST /api/register": register}


def handler(event, context):
    try:
        return ROUTES[event["routeKey"]](event)
    except Exception as err:
        event_log("api_error", route=event["routeKey"], error=f"{type(err).__name__}: {err}")
        return reply(500, {"error": "Data is unavailable right now."})


# ---------- demo controls ----------
def admin(event, context):
    given = {k.lower(): v for k, v in (event.get("headers") or {}).items()}.get("x-admin-token", "")
    token = param("admin_token")
    if not token or not hmac.compare_digest(given.encode(), token.encode()):
        return reply(401, {"error": "Admin token needed."})
    route, body = event["routeKey"], json.loads(event.get("body") or "{}")
    if route == "GET /admin/people":
        return reply(200, {"people": [{"personId": p["personId"], "role": p["role"], "district": p["district"], "phone": mask(p["phone"]),
                                       "active": p["active"]} for p in scan("people") if p.get("role")]})
    if route == "POST /admin/call-now":
        if body.get("callType") not in CALL_TYPES or not body.get("personId"):
            return reply(400, {"error": f"Send personId and one callType of {sorted(CALL_TYPES)}."})
        client("lambda").invoke(FunctionName=os.environ["DIALLER_ARN"], InvocationType="Event",
                                Payload=json.dumps({"personId": body["personId"], "callType": body["callType"]}).encode())
        return reply(202, {"started": True, "next": "GET /api/calls shows it within a few seconds"})
    if route == "POST /admin/run-readers":
        for name in os.environ["READERS"].split(","):
            client("lambda").invoke(FunctionName=name, InvocationType="Event", Payload=b"{}")
        return reply(202, {"started": True})
    if route == "POST /admin/dry-run":
        if not isinstance(body.get("on"), bool):
            return reply(400, {"error": 'Send {"on": true} or {"on": false}.'})
        client("ssm").put_parameter(Name="/sardi/dry_run", Value=str(body["on"]).lower(), Type="String", Overwrite=True)
        event_log("dry_run_changed", on=body["on"])
        return reply(200, {"dryRun": body["on"]})
    if route == "POST /admin/grap-stage":
        if body.get("stage") not in (0, 1, 2, 3, 4) or not str(body.get("sourceUrl", "")).startswith("https://"):
            return reply(400, {"error": "Send stage (0 to 4) and the https sourceUrl of the CAQM order."})
        put("graplog", {"date": "OVERRIDE", "stage": body["stage"], "since": body.get("since") or day(), "title": body.get("title", ""),
                        "source": "read by hand from CAQM", "sourceUrl": body["sourceUrl"], "checkedAt": iso()})
        return reply(200, {"stage": body["stage"]})
    if route == "GET /admin/trace/{id}":
        return one_call(event)
    return reply(404, {"error": "Unknown route."})
