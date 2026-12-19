"""What we know right now, read back from storage. The agent's tools and the fixed scripts both use only this."""
import math
import re
from functools import lru_cache

from boto3.dynamodb.conditions import Key

from common import age_hours, client, data_file, day, district, districts, event_log, from_db, get, s3_json, table
from readers import current_stage

MAX_AGE_H = 26  # older than this is shown on the site with its time, but never spoken as current


def latest(district_id, source):
    for back in range(0, 4):
        rows = table("snapshots").query(
            KeyConditionExpression=Key("districtDate").eq(f"{district_id}#{day(-back)}") & Key("sourceTime").begins_with(f"{source}#"),
            ScanIndexForward=False, Limit=1)["Items"]
        if rows:
            return from_db(rows[0])
    return None


def fresh(row):
    return row if row and age_hours(row["fetchedAt"]) <= MAX_AGE_H else None


def whole(value):
    return None if value is None else math.floor(value + 0.5)


def snapshot(district_id):
    d = district(district_id)
    weather, station, stage = fresh(latest(district_id, "weather")), fresh(latest(district_id, "station")), current_stage()
    out = {"district": d["nameHi"]}
    if weather:
        vis = weather.get("morningVisibilityM")
        out["weather"] = {"low_c": whole(weather.get("todayLow")), "tonight_low_c": whole(weather.get("tonightLow")),
                          "visibility_m": int(round(vis, -2)) if vis is not None else None,
                          "fog_expected": vis is not None and vis < 1000,
                          "source": "Open-Meteo", "at": weather["fetchedAt"]}
    if station and station.get("aqi") is not None:
        out["air"] = {"aqi": station["aqi"], "source": f"{station['provider']}: {station['station']}", "at": station["fetchedAt"]}
    if age_hours(stage["checkedAt"]) <= 48:
        out["grap_now"] = {"stage": stage["stage"], "source": stage["source"], "at": stage["checkedAt"]}
    return out


def grap_forecast(date=None):
    row = get("graplog", {"date": date or day(1)})
    if not row or "forecastStage" not in row:
        return {"available": False}
    return {"available": True, "for_date_text": "tomorrow" if row["date"] == day(1) else "today", "stage": row["forecastStage"],
            "aqi": row["forecastAqi"], "confidence": row["confidence"], "stage_now": row["inputs"].get("stageInForce"),
            "source": "CAMS forecast (Open-Meteo), CPCB breakpoints", "at": row["forecastAt"]}


# ---------- shelters ----------
def km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def direction(a, b):
    east, north = (b[1] - a[1]) * math.cos(math.radians(a[0])), b[0] - a[0]
    names = ["उत्तर", "उत्तर-पूर्व", "पूर्व", "दक्षिण-पूर्व", "दक्षिण", "दक्षिण-पश्चिम", "पश्चिम", "उत्तर-पश्चिम"]
    return names[round(math.degrees(math.atan2(east, north)) / 45) % 8]


def spoken_name(name):
    """The board's names are written for paper. Keep the landmark, drop property numbers and stray punctuation."""
    s = re.sub(r"\(\s*\d+\s*tents?\s*\)|\bproperty\s+no\.?\s*[\w/\-]+", " ", name, flags=re.I)
    s = re.sub(r"^\s*at\b", "", re.sub(r"\bIst\b", "1st", s), flags=re.I)
    parts = [re.sub(r"\s+", " ", p).strip(" .-") for p in re.split(r"[(),]", s)]
    return ", ".join(p for p in parts if p) or name


def suits(shelter, group):
    """Never send someone to a shelter kept for another group."""
    text = f"{shelter.get('purpose') or ''} {shelter['name']}".lower()
    has = lambda *words: any(w in text for w in words)
    if has("drug", "de-addiction", "recovery", "handicap", "disab", "psych", "patient"):
        return False
    women, family, children = has("women", "ladies", "female"), has("famil", "f.f."), has("child", "boys", "girls")
    if women:
        return group == "woman"
    if family:
        return group == "family"
    if children:
        return False
    return group in ("man", "any") if has("(men)", "(male)", " men") else True


@lru_cache(maxsize=512)
def route_km(a, b):
    """Walking distance on real streets; None lets the caller fall back to a straight line."""
    try:
        res = client("geo-routes").calculate_routes(Origin=[a[1], a[0]], Destination=[b[1], b[0]], TravelMode="Pedestrian",
                                                         LegAdditionalFeatures=["Summary"])  # no distance comes back without this
        route = res["Routes"][0]
        if "Summary" in route:
            return route["Summary"]["Distance"] / 1000
        return sum(leg["PedestrianLegDetails"]["Summary"]["Overview"]["Distance"] for leg in route["Legs"]) / 1000
    except Exception as err:
        event_log("route_fallback", error=type(err).__name__)
        return None


def find_shelters(lat, lng, k=3, group="any"):
    data = s3_json("derived/shelters_latest.json")
    if not data or age_hours(data["fetchedAt"]) > 50:
        return {"available": False}
    here, options = (float(lat), float(lng)), []
    for s in data["shelters"]:
        nights = [n["night"] for n in s["nights"]]
        # Both of the last two nights must have been reported, or the free-bed figure is a guess.
        if not s.get("lat") or not s["capacity"] or None in nights or s.get("status") not in (None, "Active"):
            continue
        free = s["capacity"] - nights[-1]
        if free <= 0 or not suits(s, group):
            continue
        there = (s["lat"], s["lng"])
        options.append({"code": s["code"], "name": spoken_name(s["name"]), "free_beds": free, "lat": s["lat"], "lng": s["lng"],
                        "line": km(here, there), "direction": direction(here, there),
                        "count_is_from": "last night" if s["nights"][-1]["date"] == day(-1) else "the latest count"})
    options = sorted(options, key=lambda o: o["line"])[: k + 2]
    for o in options:
        walked = route_km(here, (o["lat"], o["lng"]))
        o["distance_km"] = round(walked if walked is not None else o["line"], 1)
        o["distance_kind"] = "walking route" if walked is not None else "straight line"
        del o["line"]
    options.sort(key=lambda o: (o["distance_km"], -o["free_beds"]))
    return {"available": bool(options), "shelters": options[:k], "source": "Delhi shelter board", "at": data["fetchedAt"]}


def coldest_areas(k=2):
    rows = [(d, fresh(latest(d["id"], "weather"))) for d in districts()]
    rows = [(d, w) for d, w in rows if w and w.get("tonightLow") is not None]
    rows.sort(key=lambda r: r[1]["tonightLow"])
    return {"available": bool(rows), "areas": [{"id": d["id"], "name": d["nameHi"], "tonight_low_c": whole(w["tonightLow"])}
                                               for d, w in rows[:k]],
            "coldest_exact": rows[0][1]["tonightLow"] if rows else None,
            "worst_visibility_m": min((w["tonightVisibilityM"] for _, w in rows if w.get("tonightVisibilityM") is not None),
                                      default=None),
            "source": "Open-Meteo", "at": rows[0][1]["fetchedAt"] if rows else None}


def rules_for(stage, vehicle, child_class):
    """What a likely stage would mean for this family. Stages add up, so III's rules hold in IV too."""
    rules = data_file("grap_rules.json")["stages"]
    car = school = False
    for n in range(1, (stage or 0) + 1):
        r = rules[str(n)]
        if r.get("car") and vehicle:
            limit = r["car"]["petrolMaxBs" if vehicle.get("fuel") == "petrol" else "dieselMaxBs"]
            car = car or (vehicle.get("fuel") in ("petrol", "diesel") and int(vehicle.get("bsNorm") or 6) <= limit)
        if r.get("school") and child_class:
            school = school or str(child_class) in r["school"]["classes"]
    return {"car_restricted": car, "school_hybrid": school}
