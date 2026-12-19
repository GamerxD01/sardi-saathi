"""The calls anyone can hear on the site. Same data, same writer, same checks and same voice as a real call, but no phone and no person."""
import json
import os

import calls
import scripts_en
import scripts_hi
from common import age_hours, client, districts, event_log, iso, s3_json, s3_put

TYPES = ("dadi", "bed", "helper", "grap")
# Which short reply each key leads to. Repeats and the next shelter are handled by the page, as the webhook does for a phone.
REPLIES = {"dadi": ("fine",), "bed": ("no_more",), "helper": ("thanks_round",), "grap": ("remind",)}
EXAMPLE_FAMILY = {"vehicle": {"fuel": "diesel", "bsNorm": 4}, "childClass": "4"}  # named as an example on the page
MAX_AGE_H = 26


def places(call_type):
    """GRAP is declared for all of Delhi, so one recording serves everyone."""
    return districts() if call_type != "grap" else [{**districts()[0], "id": "delhi", "name": "Delhi", "nameHi": "दिल्ली"}]


def line(call_type, place, name, hi, en):
    return {"hi": hi, "en": en, "audio": calls.speak(hi, f"demo/{call_type}-{place}-{name}.mp3")}


def record_one(call_type, d):
    person = {"role": call_type, "district": d["id"] if d["id"] != "delhi" else districts()[0]["id"], "lat": d["lat"], "lng": d["lng"],
              "group": "any", **(EXAMPLE_FAMILY if call_type == "grap" else {})}
    res = client("lambda").invoke(FunctionName=os.environ["BRAIN_FUNCTION"],
                                  Payload=json.dumps({"person": person, "callType": call_type, "english": True}).encode())
    out = json.loads(res["Payload"].read())
    if res.get("FunctionError"):
        raise RuntimeError(f"script writer failed: {out.get('errorMessage')}")
    menu_hi, menu_en, options = scripts_hi.menu(call_type), scripts_en.menu(call_type), {"shelters": {"shelters": out.get("options", [])}}
    first = {"hi": out["script_hi"], "en": out["script_en"], "menuHi": menu_hi, "menuEn": menu_en,
             "audio": calls.speak(f"{out['script_hi']} {menu_hi}", f"demo/{call_type}-{d['id']}-0.mp3")}
    more = []
    for i in range(1, len(out.get("options", [])) if call_type == "bed" else 1):
        hi = scripts_hi.bed(options, i)
        more.append({"hi": hi, "en": scripts_en.bed(options, i), "menuHi": menu_hi, "menuEn": menu_en,
                     "audio": calls.speak(f"{hi} {menu_hi}", f"demo/{call_type}-{d['id']}-{i}.mp3")})
    s3_put(f"demo/{call_type}-{d['id']}.json", json.dumps({
        "callType": call_type, "district": d["id"], "name": d["name"], "nameHi": d["nameHi"], "madeAt": iso(), "lines": [first, *more],
        "writer": out.get("writer"), "guardrail": out["guardrail"]}, ensure_ascii=False))


def record(call_type, context=None):
    """One place at a time, to stay inside the free limits. A place that fails keeps its last recording until that is too old."""
    done, failed = 0, []
    for name in (*REPLIES[call_type], "stopped", "bye"):
        calls.speak(scripts_hi.REPLY[name], f"demo/reply-{name}.mp3")
    for d in places(call_type):
        if context and context.get_remaining_time_in_millis() < 125_000:
            failed.append(d["id"])
            continue
        try:
            record_one(call_type, d)
            done += 1
        except Exception as err:
            failed.append(d["id"])
            event_log("demo_failed", callType=call_type, district=d["id"], error=f"{type(err).__name__}: {str(err)[:160]}")
    event_log("demo_recorded", callType=call_type, done=done, failed=failed)
    return {"demo": call_type, "done": done, "failed": failed}


def read(call_type, place):
    """What the page plays, with links that work for 15 minutes. None when there is no fresh recording."""
    if call_type not in TYPES or place not in {d["id"] for d in places(call_type)}:
        return None
    data = s3_json(f"demo/{call_type}-{place}.json")
    if not data or age_hours(data["madeAt"]) > MAX_AGE_H:
        return None
    for item in data["lines"]:
        item["audio"] = calls.link(item["audio"])
    data["replies"] = {n: {"hi": scripts_hi.REPLY[n], "en": scripts_en.REPLY[n], "audio": calls.link(f"demo/reply-{n}.mp3")}
                       for n in (*REPLIES[call_type], "stopped", "bye")}
    return data
