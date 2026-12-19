"""The four data readers. Each stores what the source said, when it said it, and nothing else."""
import json
import math
import os
import re
import statistics
import time
from datetime import datetime, timedelta, timezone

from bs4 import BeautifulSoup

import aqi
from common import (age_hours, alert, client, data_file, day, district, district_id, districts, event_log, fetch,
                    fetch_json, get, iso, now, param, put, query, s3_json, s3_put)

METEO = "https://api.open-meteo.com/v1/forecast"
METEO_AIR = "https://air-quality-api.open-meteo.com/v1/air-quality"
OPENAQ = "https://api.openaq.org/v3"
SHELTERS = "https://www.delhishelterboard.in/occupancy-report/"
PIB = "https://www.pib.gov.in/allRel.aspx?reg=3&lang=1"


def guarded(source):
    """Any reader failure is e-mailed and re-raised, so the last good value stays in place."""
    def wrap(fn):
        def run(event=None, context=None):
            try:
                return fn(event or {}, context)
            except Exception as err:
                alert(f"Sardi Saathi: {source} reader failed", f"{type(err).__name__}: {err}")
                raise
        run.__name__ = fn.__name__
        return run
    return wrap


def points():
    ds = districts()
    return "latitude=" + ",".join(str(d["lat"]) for d in ds) + "&longitude=" + ",".join(str(d["lng"]) for d in ds)


def snapshot(d, source, values, url):
    put("snapshots", {"districtDate": f"{d['id']}#{day()}", "sourceTime": f"{source}#{iso()}", "district": d["id"],
                      "source": source, "sourceUrl": url, "fetchedAt": iso(), **values})


# ---------- weather ----------
def window(hourly, field, start, end):
    return [v for t, v in zip(hourly["time"], hourly[field]) if start <= t < end and v is not None]


def weather_values(point, today):
    h = point["hourly"]
    tomorrow = (datetime.fromisoformat(today) + timedelta(days=1)).date().isoformat()
    night, morning = (f"{today}T18:00", f"{tomorrow}T09:00"), (f"{today}T04:00", f"{today}T11:00")

    def low(field, span):
        values = window(h, field, *span)
        return min(values) if values else None

    daily = dict(zip(point["daily"]["time"], point["daily"]["temperature_2m_min"]))
    return {"todayLow": daily.get(today), "tonightLow": low("temperature_2m", night),
            "tonightFeelsLow": low("apparent_temperature", night),
            "tonightVisibilityM": low("visibility", night), "morningVisibilityM": low("visibility", morning)}


@guarded("weather")
def weather(event, context):
    url = (f"{METEO}?{points()}&daily=temperature_2m_min&hourly=temperature_2m,apparent_temperature,visibility"
           "&timezone=Asia%2FKolkata&forecast_days=3")
    data = fetch_json(url)
    for d, point in zip(districts(), data, strict=True):
        snapshot(d, "weather", weather_values(point, day()), METEO)
    event_log("weather_saved", districts=len(data))
    return {"saved": len(data)}


# ---------- air ----------
def mean_between(hourly, field, start, end, need=20):
    values = window(hourly, field, start, end)
    return round(statistics.fmean(values), 1) if len(values) >= need else None


def cams_values(point, at):
    h, tomorrow = point["hourly"], day(1, at)
    past = (at - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M"), at.strftime("%Y-%m-%dT%H:%M")
    return {"tomorrowDate": tomorrow,
            "tomorrowPm25": mean_between(h, "pm2_5", f"{tomorrow}T00:00", f"{tomorrow}T24:00"),
            "tomorrowPm10": mean_between(h, "pm10", f"{tomorrow}T00:00", f"{tomorrow}T24:00"),
            "past24Pm25": mean_between(h, "pm2_5", *past), "past24Pm10": mean_between(h, "pm10", *past)}


def openaq_day_mean(sensor_id, headers):
    """Mean of the last 24 hourly values. CPCB needs at least 16 of 24 hours for a daily AQI."""
    end = datetime.now(timezone.utc)
    start = end - timedelta(hours=25)
    stamp = "%Y-%m-%dT%H:%M:%SZ"
    data = fetch_json(f"{OPENAQ}/sensors/{sensor_id}/hours?datetime_from={start.strftime(stamp)}"
                      f"&datetime_to={end.strftime(stamp)}&limit=100", headers=headers)
    values = [r["value"] for r in data["results"] if r.get("value") is not None and r["value"] >= 0]
    return round(statistics.fmean(values[-24:]), 1) if len(values) >= 16 else None


def openaq(d, key):
    headers = {"X-API-Key": key}
    found = fetch_json(f"{OPENAQ}/locations?coordinates={d['lat']},{d['lng']}&radius=12000&limit=100", headers=headers)
    stations = []
    for loc in found["results"]:
        sensors = {s["parameter"]["name"]: s["id"] for s in loc.get("sensors", []) if s["parameter"]["units"] == "µg/m³"}
        last = (loc.get("datetimeLast") or {}).get("utc")
        if "pm25" in sensors and last and age_hours(last.replace("Z", "+00:00")) < 6:
            stations.append((loc.get("distance") or 0, loc["name"], sensors))
    for _, name, sensors in sorted(stations, key=lambda s: s[0])[:3]:
        pm25 = openaq_day_mean(sensors["pm25"], headers)
        pm10 = openaq_day_mean(sensors["pm10"], headers) if "pm10" in sensors else None
        if pm25 is not None:
            return {"station": name, "pm25": pm25, "pm10": pm10, "window": "24h mean"}, f"{OPENAQ}/locations"
    return None


def waqi(d, token):
    data = fetch_json(f"https://api.waqi.info/feed/geo:{d['lat']};{d['lng']}/?token={token}")
    if data.get("status") != "ok":
        return None
    body = data["data"]
    iaqi, stamp = body.get("iaqi", {}), (body.get("time") or {}).get("iso")
    if "pm25" not in iaqi or not stamp or age_hours(stamp) > 6:
        return None
    return {"station": body["city"]["name"], "pm25": round(aqi.us_index_to_conc(iaqi["pm25"]["v"], aqi.US_PM25), 1),
            "pm10": round(aqi.us_index_to_conc(iaqi["pm10"]["v"], aqi.US_PM10), 1) if "pm10" in iaqi else None,
            "window": "latest reading, converted from the US index"}, body["city"].get("url", "https://waqi.info")


def station(d):
    for name, secret, read in (("openaq", "openaq_key", openaq), ("waqi", "waqi_token", waqi)):
        key = param(secret)
        if not key:
            continue
        try:
            hit = read(d, key)
            if hit:
                return name, *hit
        except Exception as err:
            event_log("station_failed", provider=name, district=d["id"], error=type(err).__name__)
    return None


@guarded("air quality")
def air(event, context):
    if event.get("backtest"):  # run once by hand; see backtest.py
        import backtest
        return backtest.run(*event["backtest"])
    url = (f"{METEO_AIR}?{points()}&hourly=pm2_5,pm10&timezone=Asia%2FKolkata&past_days=1&forecast_days=3"
           "&domains=cams_global")
    data, at, live = fetch_json(url), now(), 0
    for d, point in zip(districts(), data, strict=True):
        snapshot(d, "cams", cams_values(point, at), METEO_AIR)
        hit = station(d)
        if hit:
            provider, values, source_url = hit
            snapshot(d, "station", {**values, "provider": provider, "aqi": aqi.aqi(values["pm25"], values["pm10"])}, source_url)
            live += 1
    if not live:
        alert("Sardi Saathi: no live station readings", "Neither OpenAQ nor WAQI returned a fresh reading for any district.")
    event_log("air_saved", cams=len(data), stations=live)
    return {"cams": len(data), "stations": live}


# ---------- shelters ----------
def parse_report(html):
    """Rows of {code, name, type, capacity, days:{date:{day,night}}}. 'NA' becomes None."""
    soup = BeautifulSoup(html, "html.parser")
    grid = next(t for t in soup.find_all("table") if t.find(string=re.compile("NS Code")) and len(t.find_all("tr")) > 50)
    dates, kind, out = [], None, []
    number = lambda s: int(s) if s.isdigit() else None
    for row in grid.find_all("tr"):
        if row.find_parent("table") is not grid:
            continue
        cells = row.find_all(["td", "th"], recursive=False)
        texts = [c.get_text(" ", strip=True) for c in cells]
        if not dates:
            dates = [datetime.strptime(t, "%d/%m/%Y").date().isoformat() for t in texts if re.fullmatch(r"\d\d/\d\d/\d{4}", t)]
        elif len(cells) == 1:
            kind = texts[0].title()
        elif len(cells) == 4 + 2 * len(dates) and texts[0].isdigit():
            link = cells[2].find("a")
            out.append({"code": texts[1], "name": (link or cells[2]).get_text(" ", strip=True).rstrip(". "),
                        "type": kind, "capacity": number(texts[3]),
                        "days": {d: {"day": number(texts[4 + 2 * i]), "night": number(texts[5 + 2 * i])}
                                 for i, d in enumerate(dates)}})
    if len(out) < 50:
        raise ValueError(f"shelter report layout changed: only {len(out)} rows read")
    return out


def strip_contacts(html):
    """The public report lists staff phone numbers. They are never stored."""
    soup = BeautifulSoup(html, "html.parser")
    for t in soup.find_all("table"):
        if t.find("th", string=re.compile("Contact No")) and len(t.find_all("tr")) < 10:
            t.decompose()
    return re.sub(r"(?<!\d)[6-9]\d{9}(?!\d)", "[removed]", str(soup))


def parse_detail(html):
    """Only the five public facts we need; the page also holds staff contacts, which are ignored."""
    def field(label):
        m = re.search(rf"<td[^>]*>\s*{label}\s*</td>\s*<td[^>]*>(.*?)</td>", html, re.S)
        return re.sub(r"&nbsp;|\s+", " ", m.group(1)).strip() or None if m else None
    numbers = [float(x) for x in re.findall(r"var\s+(?:lat|lng)\s*=\s*(\d+\.\d+)", html)]
    # The page swaps its own "lat" and "lng" labels, so pick by what is possible in Delhi.
    lat = next((x for x in numbers if 28.3 <= x <= 29.0), None)
    lng = next((x for x in numbers if 76.8 <= x <= 77.5), None)
    return {"status": field("Status"), "purpose": field("Purpose"), "district": district_id(field("Revenue Dist Name")),
            "lat": lat if lng else None, "lng": lng if lat else None}


def settled_night(rows):
    """The newest night most shelters have reported. The board opens a blank column at midnight and it fills up through the next day."""
    counts = {d: sum(r["days"][d]["night"] is not None for r in rows) for d in rows[0]["days"]}
    return max(d for d, n in counts.items() if n and n >= 0.6 * max(counts.values()))


def last_two_nights(row, settled):
    """Ends at the settled night, or at the shelter's own newer figure when it has already sent one."""
    dates = sorted(row["days"])
    end = max([d for d in dates if d >= settled and row["days"][d]["night"] is not None], default=settled)
    return [{"date": d, "night": row["days"][d]["night"]} for d in dates[: dates.index(end) + 1][-2:]]


def summarise(rows):
    latest = settled_night(rows)
    told = [r for r in rows if r["days"][latest]["night"] is not None]
    return {"date": latest, "reporting": len(told), "listed": len(rows), "capacity": sum(r["capacity"] or 0 for r in told),
            "night": sum(r["days"][latest]["night"] for r in told),
            "free": sum(max(0, (r["capacity"] or 0) - r["days"][latest]["night"]) for r in told)}


def week(rows, lows):
    """Empty beds night by night, counted only over shelters that reported every night, so the nights can be compared."""
    last = settled_night(rows)
    dates = [d for d in sorted(rows[0]["days"]) if d <= last]
    same = [r for r in rows if r["capacity"] and all(r["days"][d]["night"] is not None for d in dates)]
    return [{"date": d, "free": sum(max(0, r["capacity"] - r["days"][d]["night"]) for r in same), "shelters": len(same), "low": lows.get(d)}
            for d in dates] if same else []


def night_lows(data):
    """Each night's low (6 pm to 9 am), averaged over the 11 districts."""
    out = {}
    for date in sorted({t[:10] for t in data[0]["hourly"]["time"]}):
        end = (datetime.fromisoformat(date) + timedelta(days=1)).date().isoformat()
        spans = [window(p["hourly"], "temperature_2m", f"{date}T18:00", f"{end}T09:00") for p in data]
        if all(len(s) == 15 for s in spans):
            out[date] = round(statistics.fmean(min(s) for s in spans), 1)
    return out


def past_lows():
    try:
        return night_lows(fetch_json(f"{METEO}?{points()}&hourly=temperature_2m&timezone=Asia%2FKolkata&past_days=8&forecast_days=2"))
    except Exception as err:  # the chart can wait; tonight's beds cannot
        event_log("past_lows_failed", error=type(err).__name__)
        return {}


def geocode(text):
    res = client("geo-places").geocode(QueryText=f"{text}, Delhi, India", BiasPosition=[77.209, 28.6139], MaxResults=1,
                                       IntendedUse="Storage", Filter={"IncludeCountries": ["IND"]})
    for item in res.get("ResultItems", []):
        lng, lat = item["Position"]
        if 28.3 <= lat <= 29.0 and 76.8 <= lng <= 77.5:
            return round(lat, 6), round(lng, 6)
    return None, None


def load_details(event, context):
    """One-off, polite crawl (one page a second) for official position, district and purpose."""
    done = misses = 0
    for row in s3_json("derived/shelters_latest.json")["shelters"]:
        if context and context.get_remaining_time_in_millis() < 60_000:
            break
        meta = get("shelters", {"nsCode": row["code"], "date": "META"}) or {}
        if meta.get("checkedAt") and not event.get("force"):
            continue
        facts = parse_detail(fetch(f"{SHELTERS}ns-detail.php?nsid={int(row['code'])}"))
        facts["positionFrom"] = "shelter board" if facts["lat"] else None
        if not facts["lat"]:
            facts["lat"], facts["lng"] = geocode(re.sub(r"\(.*?\)", "", row["name"]))
            facts["positionFrom"] = "Amazon Location" if facts["lat"] else None
            misses += not facts["lat"]
        put("shelters", {"nsCode": row["code"], "date": "META", "name": row["name"], **facts, "checkedAt": iso()})
        done += 1
        time.sleep(1)
    publish_latest()
    event_log("shelter_details", done=done, misses=misses)
    return {"done": done, "noPosition": misses}


def believable(meta):
    """A position must sit near the shelter's official district. Being sent to the wrong end of Delhi is worse than no answer."""
    d = district(meta.get("district"))
    if not meta.get("lat"):
        return False
    if not d:
        return meta.get("positionFrom") == "shelter board"
    off = 111 * math.hypot(meta["lat"] - d["lat"], (meta["lng"] - d["lng"]) * math.cos(math.radians(d["lat"])))
    return off <= (16 if meta.get("positionFrom") == "shelter board" else 10)


def publish_latest(rows=None):
    """One compact file the agent and the site both read."""
    old = s3_json("derived/shelters_latest.json") or {}
    metas = {m["nsCode"]: m for m in shelter_metas()}
    if rows is None:
        shelters, summary, fetched, history = old["shelters"], old["summary"], old["fetchedAt"], old.get("history", [])
    else:
        summary, fetched, history = summarise(rows), iso(), week(rows, past_lows())
        settled = summary["date"]
        shelters = [{"code": r["code"], "name": r["name"], "type": r["type"], "capacity": r["capacity"],
                     "nights": last_two_nights(r, settled)} for r in rows]
    for s in shelters:
        meta = metas.get(s["code"], {})
        s.update({k: meta.get(k) for k in ("lat", "lng", "district", "purpose", "status")})
        if not believable(meta):
            s["lat"] = s["lng"] = None
    s3_put("derived/shelters_latest.json", json.dumps({"fetchedAt": fetched, "sourceUrl": SHELTERS, "summary": summary, "history": history,
                                                       "shelters": shelters}, ensure_ascii=False))
    return summary


def shelter_metas():
    from boto3.dynamodb.conditions import Attr
    from common import scan
    return scan("shelters", FilterExpression=Attr("date").eq("META"))


def score_rounds(rows):
    """Put the board's own night change beside what helpers told us."""
    where = {m["nsCode"]: m.get("district") for m in shelter_metas()}
    for date in sorted(rows[0]["days"])[1:]:
        before = (datetime.fromisoformat(date) - timedelta(days=1)).date().isoformat()
        for d in districts():
            rounds = query("rounds", "dateDistrict", f"{date}#{d['id']}")
            pairs = [(r["days"][date]["night"], r["days"].get(before, {}).get("night")) for r in rows
                     if where.get(r["code"]) == d["id"]]
            pairs = [(a, b) for a, b in pairs if a is not None and b is not None]
            for item in rounds:
                if pairs:
                    put("rounds", {**item, "officialChange": sum(a - b for a, b in pairs), "officialShelters": len(pairs),
                                   "officialAt": iso()})


@guarded("shelter")
def shelters(event, context):
    if event.get("mode") == "details":
        return load_details(event, context)
    html = fetch(SHELTERS, timeout=60)
    rows = parse_report(html)
    s3_put(f"raw/shelters/{day()}.html", strip_contacts(html), "text/html; charset=utf-8")
    recent = sorted(rows[0]["days"])[-7 if event.get("mode") == "full" else -3:]
    from common import table, to_db
    with table("shelters").batch_writer() as batch:
        for r in rows:
            for d in recent:
                v = {k: x for k, x in r["days"][d].items() if x is not None}
                batch.put_item(Item=to_db({"nsCode": r["code"], "date": d, "name": r["name"], "capacity": r["capacity"],
                                           **v, "fetchedAt": iso(), "sourceUrl": SHELTERS}))
    summary = publish_latest(rows)
    score_rounds(rows)
    event_log("shelters_saved", **summary)
    return summary


# ---------- GRAP stage in force ----------
ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "1": 1, "2": 2, "3": 3, "4": 4}
STAGE = r"(?:grap|stage)[\s\-–]*(?:stage)?[\s\-–]*(iv|iii|ii|i|[1-4])\b"


def parse_title(title):
    """The stage left in force after this release, or None when the title is not a stage decision."""
    t = title.lower()
    if not re.search(r"caqm|grap", t):
        return None
    moves = re.search(r"(?:moves?|back|returns?|shifts?) to " + STAGE, t)
    if moves:
        return ROMAN[moves.group(1)]
    found = [ROMAN[m] for m in re.findall(STAGE, t)]
    if not found:
        return None
    if re.search(r"revok|lift|withdraw", t):
        return min(found) - 1
    if re.search(r"invok|impos|implement|enforce", t):
        return max(found)
    return None


def nova_reads(title):
    """Second opinion from Nova 2 Lite on an official title. It never decides alone."""
    ask = ("Title of an official Delhi air-quality release:\n" + title + "\nWhich GRAP stage (0 to 4) is the highest in force "
           "after this decision? If the title is not a decision to invoke or revoke a stage, answer NONE. Reply with one token.")
    res = client("bedrock-runtime").converse(modelId=os.environ["MODEL_ID"], messages=[{"role": "user", "content": [{"text": ask}]}],
                                             inferenceConfig={"maxTokens": 10, "temperature": 0})
    text = "".join(b.get("text", "") for b in res["output"]["message"]["content"])
    m = re.search(r"\b[0-4]\b", text)
    return int(m.group(0)) if m else None


def releases(html):
    soup, out = BeautifulSoup(html, "html.parser"), []
    for a in soup.find_all("a", href=re.compile(r"PRID=\d+")):
        prid = re.search(r"PRID=(\d+)", a["href"]).group(1)
        out.append({"prid": int(prid), "title": a.get_text(" ", strip=True),
                    "url": f"https://www.pib.gov.in/PressReleasePage.aspx?PRID={prid}"})
    return sorted(out, key=lambda r: r["prid"])


def current_stage():
    """A manual override wins for its day; otherwise the last decision the reader saw."""
    override = get("graplog", {"date": "OVERRIDE"})
    current = get("graplog", {"date": "CURRENT"}) or data_file("grap_stage_verified.json")
    return override if override and override["checkedAt"] > current["checkedAt"] else current


@guarded("GRAP stage")
def grap_stage(event, context):
    page = fetch(PIB)
    listed = releases(page)
    # Just after midnight the day's list is still empty, which is fine. A page without its date picker is not.
    if not listed and "ddlMonth" not in page:
        raise ValueError("PIB release list layout changed: no releases and no date picker")
    state = {k: v for k, v in current_stage().items() if k != "date"}
    for r in listed:
        if r["prid"] <= state.get("prid", 0):
            continue
        by_rule = parse_title(r["title"])
        if by_rule is None:
            continue
        try:
            by_nova = nova_reads(r["title"])
        except Exception as err:
            event_log("nova_failed", error=type(err).__name__)
            by_nova = by_rule
        if by_nova != by_rule:
            alert("Sardi Saathi: please check the GRAP stage", f"Rule says {by_rule}, Nova says {by_nova}: {r['title']} {r['url']}")
            continue
        state = {"stage": by_rule, "since": day(), "title": r["title"], "prid": r["prid"], "source": "PIB release by CAQM",
                 "sourceUrl": r["url"]}
    state["checkedAt"] = iso()
    put("graplog", {"date": "CURRENT", **state})
    event_log("grap_stage", stage=state["stage"], since=state["since"], releases=len(listed))
    return state
