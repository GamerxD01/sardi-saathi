import base64
import hashlib
import hmac
import json
import re
from urllib.parse import urlencode

import pytest

import api
import brain
import calls
import common
import dispatcher
import facts
import scripts_hi

PHONE = "+91" + "9" * 9 + "1"  # built here so that no number-like string sits in the repo
FAMILY = "+91" + "9" * 9 + "2"
TOKEN = "twilio-test-token"


@pytest.fixture
def world(loaded, monkeypatch):
    """Real recorded data, real code; only Polly, Bedrock, Twilio and Lambda-to-Lambda are stand-ins."""
    monkeypatch.setattr(facts, "route_km", lambda a, b: None)
    loaded.load_details.__globals__["time"].sleep = lambda s: None
    ssm = common.client("ssm")
    for k, v in {"twilio_token": TOKEN, "twilio_sid": "AC1", "twilio_number": "+10000000000", "admin_token": "admin", "allowed_numbers": PHONE}.items():
        ssm.put_parameter(Name=f"/sardi/{k}", Value=v, Type="SecureString")
    latest = common.s3_json("derived/shelters_latest.json")
    for i, s in enumerate(latest["shelters"][:40]):  # positions for a few shelters, spread around Daryaganj
        common.put("shelters", {"nsCode": s["code"], "date": "META", "lat": 28.6448 + i / 900, "lng": 77.241, "district": "central", "purpose": "General",
                                "positionFrom": "shelter board"})
    loaded.publish_latest()
    log = {"invoked": [], "once": [], "dialled": [], "spoken": []}

    class Lambda:
        def invoke(self, FunctionName, Payload, InvocationType=None):
            body = json.loads(Payload)
            if FunctionName == "brain":
                out = brain.handler(body, None)
                return {"Payload": type("P", (), {"read": lambda self: json.dumps(out).encode()})()}
            log["invoked"].append((FunctionName, body))

    real = common.client
    fake = lambda name: Lambda() if name == "lambda" else real(name)
    for m in (calls, dispatcher, api):
        monkeypatch.setattr(m, "client", fake)
    monkeypatch.setattr(calls, "speak", lambda text, key: log["spoken"].append(text) or key)
    monkeypatch.setattr(calls, "once", lambda at, payload, name: log["once"].append((at, payload)))
    monkeypatch.setattr(calls, "twilio_call", lambda to, cid: log["dialled"].append(to) or "CA1")
    monkeypatch.setattr(brain, "ask_agent", lambda *a: (_ for _ in ()).throw(TimeoutError("Bedrock timed out")))
    return log


def person(role, **kw):
    common.put("people", {"personId": role, "role": role, "name": "Asha", "phone": PHONE, "district": "central", "lat": 28.645, "lng": 77.241,
                          "active": True, "familyPhone": FAMILY, **kw})


def post(path, call_id, form, token=TOKEN, port=""):
    url = f"https://api.example.com{port}{path}?callId={call_id}"
    sig = base64.b64encode(hmac.new(token.encode(), (url + "".join(k + form[k] for k in sorted(form))).encode(), hashlib.sha1).digest()).decode()
    event = {"rawPath": path, "rawQueryString": f"callId={call_id}", "queryStringParameters": {"callId": call_id}, "body": urlencode(form),
             "headers": {"x-twilio-signature": sig}, "requestContext": {"domainName": "api.example.com"}}
    return {"/twiml": calls.twiml, "/gather": calls.gather, "/status": calls.status}[path](event, None)


@pytest.mark.parametrize("role", ["dadi", "bed", "helper", "grap"])
def test_dry_run_writes_a_full_trace_and_rings_nobody(world, role):
    person(role, vehicle={"fuel": "diesel", "bsNorm": 4}, childClass="4")
    out = calls.dialler({"personId": role, "callType": role})
    assert out["status"] == "dry-run" and out["guardrail"] == "fallback" and world["dialled"] == []
    call = calls.find_call(out["callId"])
    steps = [s["step"] for s in call["trace"]]
    assert steps[0] == "call started" and "guardrail" in steps and steps[-1] == "dry run: no call placed"
    assert PHONE not in json.dumps(call) and "Asha" not in json.dumps(call)
    assert "9 दबाएँ" in call["scriptHi"]


def test_dry_run_is_the_default(world):
    assert common.dry_run() is True


def test_number_outside_the_allowlist_is_refused(world):
    common.client("ssm").put_parameter(Name="/sardi/dry_run", Value="false", Type="String")
    person("dadi", phone=FAMILY)
    assert "allowlist" in calls.dialler({"personId": "dadi", "callType": "dadi"})["refused"] and world["dialled"] == []


def live(world, role, **kw):
    common.client("ssm").put_parameter(Name="/sardi/dry_run", Value="false", Type="String", Overwrite=True)
    common._params.clear()
    person(role, **kw)
    return calls.dialler({"personId": role, "callType": role})["callId"]


def test_unsigned_webhooks_are_rejected(world):
    cid = live(world, "dadi")
    for path in ("/twiml", "/gather", "/status"):
        assert post(path, cid, {"CallSid": "CA1"}, token="wrong")["statusCode"] == 403


def test_twilio_may_sign_the_address_with_its_port(world):
    cid = live(world, "dadi")
    assert "<Play>" in post("/twiml", cid, {"CallSid": "CA1", "CallStatus": "in-progress"}, port=":443")["body"]
    assert post("/twiml", cid, {"CallSid": "CA1"}, port=":8443")["statusCode"] == 403


def unsigned(path, call_id, key, sid):
    event = {"rawPath": path, "queryStringParameters": {"callId": call_id, "key": key}, "headers": {},
             "body": urlencode({"CallSid": "CA1", "AccountSid": sid, "Digits": "1"}), "requestContext": {"domainName": "api.example.com"}}
    return {"/twiml": calls.twiml, "/gather": calls.gather}[path](event, None)


def test_an_unsigned_request_needs_the_secret_of_that_very_call(world):
    """Twilio's trial fetches the message without a signature."""
    cid, sid = live(world, "dadi"), common.param("twilio_sid")
    key = calls.hook_key(cid)
    body = unsigned("/twiml", cid, key, sid)["body"]
    assert "<Play>" in body and f'action="https://api.example.com/gather?callId={cid}&amp;key={key}"' in body
    for k, s in ((key, "ACother"), ("", sid), (cid, sid), (calls.hook_key("other"), sid)):
        assert unsigned("/twiml", cid, k, s)["statusCode"] == 403
    assert "<Play>" in unsigned("/gather", cid, key, sid)["body"]
    assert post("/twiml", cid, {"CallSid": "CA1"}, token="wrong")["statusCode"] == 403
    assert key not in json.dumps(calls.find_call(cid))


def test_dadi_missed_twice_rings_the_family(world):
    cid = live(world, "dadi")
    post("/status", cid, {"CallSid": "CA1", "CallStatus": "no-answer"})
    post("/status", cid, {"CallSid": "CA1", "CallStatus": "no-answer"})  # a duplicate event must not schedule twice
    assert [p for _, p in world["once"]] == [{"personId": "dadi", "callType": "dadi", "attempt": 2}]
    second = calls.dialler({"personId": "dadi", "callType": "dadi", "attempt": 2})["callId"]
    post("/status", second, {"CallSid": "CA1", "CallStatus": "busy"})
    assert world["invoked"][-1][1] == {"personId": "dadi", "callType": "family"}


def test_keys(world):
    cid = live(world, "bed")
    body = post("/twiml", cid, {"CallSid": "CA1"})["body"]
    assert 'numDigits="1"' in body and "<Play>" in body and "&amp;" in body
    first = calls.find_call(cid)["options"]
    post("/gather", cid, {"CallSid": "CA1", "Digits": "2"})
    assert first[1]["name"] in world["spoken"][-1]
    post("/gather", cid, {"CallSid": "CA1", "Digits": "9"})
    assert common.get("people", {"personId": "bed"})["active"] is False
    assert "refused" in calls.dialler({"personId": "bed", "callType": "bed"})


def test_round_then_count(world):
    cid = live(world, "helper")
    post("/gather", cid, {"CallSid": "CA1", "Digits": "1"})
    r = common.query("rounds", "dateDistrict", "2026-12-18#central")[0]
    assert r["helperId"] == "helper"
    common.put("rounds", {**r, "dateDistrict": "2026-12-17#central"})
    assert dispatcher.handler({"callType": "helper_count"})["called"] == 1
    count = calls.dialler({"personId": "helper", "callType": "helper_count"})["callId"]
    assert 'numDigits="2"' in post("/twiml", count, {"CallSid": "CA1"})["body"]
    post("/gather", count, {"CallSid": "CA1", "Digits": "09"})
    assert common.query("rounds", "dateDistrict", "2026-12-17#central")[0]["countReported"] == 9
    assert common.get("people", {"personId": "helper"})["active"] is True


def test_grap_reminder_is_for_the_next_seven_am(world, monkeypatch, captured_now):
    monkeypatch.setattr(calls, "now", lambda: captured_now)
    cid = live(world, "grap")
    post("/gather", cid, {"CallSid": "CA1", "Digits": "2"})
    at, payload = world["once"][0]
    assert at.isoformat() == "2026-12-19T07:00:00+05:30" and payload["callType"] == "grap_reminder"


def test_bed_calls_wait_for_a_cold_night(world, monkeypatch):
    person("bed")
    assert dispatcher.handler({"callType": "bed"})["reason"] == "not a cold night"
    monkeypatch.setenv("COLD_MARK", "12")
    assert dispatcher.handler({"callType": "bed"})["called"] == 1


def test_agent_script_is_used_when_every_number_checks_out(world, monkeypatch):
    person("grap")
    g = facts.grap_forecast()
    text = f"नमस्ते, सर्दी साथी से बोल रही हूँ। कल दिल्ली में ग्रैप का स्टेज {g['stage']} रहने की संभावना है। पक्का आदेश सी ए क्यू एम ही देता है।"
    monkeypatch.setattr(brain, "ask_agent", lambda *a: ({"script_hi": text, "facts_used": [{"value": g["stage"]}]}, [g]))
    assert brain.handler({"personId": "grap", "callType": "grap"}, None)["guardrail"] == "passed"
    monkeypatch.setattr(brain, "ask_agent", lambda *a: ({"script_hi": text + " एक्यूआई 412 होगा।", "facts_used": [{"value": 412}]}, [g]))
    out = brain.handler({"personId": "grap", "callType": "grap"}, None)
    assert out["guardrail"] == "fallback" and "412" not in out["script_hi"]


def test_shelters_for_other_groups_are_never_offered():
    s = lambda **k: {"name": "Geeta Colony", "purpose": "General", **k}
    assert facts.suits(s(), "man") and facts.suits(s(purpose="Women"), "woman") and facts.suits(s(purpose="Families"), "family")
    assert not facts.suits(s(purpose="Women"), "man") and not facts.suits(s(purpose="Drug addicts"), "any")
    assert not facts.suits(s(purpose="Families"), "man") and not facts.suits(s(purpose="Children"), "family")


def form(**kw):
    return {"routeKey": "POST /api/register", "body": json.dumps({"role": "dadi", "name": "Asha", "phone": PHONE, "familyPhone": FAMILY,
                                                                  "district": "central", "consent": True, **kw})}


def test_registration(world):
    res = api.handler(form(), None)
    assert res["statusCode"] == 200 and PHONE[-10:] not in res["body"]
    pid = common.scan("people")[0]["personId"]
    common.table("people").update_item(Key={"personId": pid}, UpdateExpression="SET active = :f", ExpressionAttributeValues={":f": False})
    api.handler(form(), None)  # someone who pressed 9 cannot be signed up again by a stranger
    assert common.get("people", {"personId": pid})["active"] is False
    for bad in ({"consent": "yes"}, {"phone": "12345"}, {"district": "x"}, {"forSomeoneElse": True}, {"familyPhone": PHONE}):
        assert api.handler(form(**bad), None)["statusCode"] == 400


def test_site_routes_never_show_a_full_number(world):
    person("dadi")
    cid = calls.dialler({"personId": "dadi", "callType": "dadi"})["callId"]
    for route in ("GET /api/home", "GET /api/map", "GET /api/scorecard", "GET /api/calls", "GET /api/calls/{id}"):
        res = api.handler({"routeKey": route, "pathParameters": {"id": cid}}, None)
        assert res["statusCode"] == 200, route
        assert not re.search(r"(?<![\d.a-f])[6-9]\d{9}(?!\d)", res["body"]) and "Asha" not in res["body"]


def test_admin_needs_the_token(world):
    e = {"routeKey": "GET /admin/people", "headers": {"x-admin-token": "wrong"}}
    assert api.admin(e, None)["statusCode"] == 401
    assert api.admin({**e, "headers": {"X-Admin-Token": "admin"}}, None)["statusCode"] == 200


def test_fixed_scripts_stay_short(world):
    for role in ("dadi", "bed", "helper", "grap"):
        person(role, vehicle={"fuel": "diesel", "bsNorm": 4}, childClass="4")
        text = scripts_hi.TEMPLATES[role](brain.base_facts(role, common.get("people", {"personId": role})))
        print(role, len(text.split()), text)
        assert len(text.split()) <= 70


@pytest.mark.parametrize("name,want", [
    ("At Property No.1546-51/VIII.( Gali Borian, Ajmere Gate)", "Gali Borian, Ajmere Gate"),
    ("At Ist floor property no.1675/VIII, Himmat Garh", "1st floor, Himmat Garh"),
    ("Bangla Sahib Gurudwara Site-5", "Bangla Sahib Gurudwara Site-5"),
    ("Katra Maula Bux, Roshanara Road", "Katra Maula Bux, Roshanara Road"),
    ("Kalkaji Mandir (2 Tents)", "Kalkaji Mandir"), ("Geeta Colony, Third Floor (Family)", "Geeta Colony, Third Floor, Family")])
def test_names_are_made_speakable(name, want):
    assert facts.spoken_name(name) == want


def test_trial_refusal_of_extra_settings_falls_back_once(aws, monkeypatch):
    import io
    import urllib.error
    for k in ("twilio_sid", "twilio_token", "twilio_number"):
        common.client("ssm").put_parameter(Name=f"/sardi/{k}", Value="x", Type="SecureString")
    sent = []

    def urlopen(req, timeout):
        sent.append(req.data.decode())
        if "Timeout" in sent[-1]:
            raise urllib.error.HTTPError(req.full_url, 400, "Bad", {}, io.BytesIO(b"not on trial"))
        return type("R", (), {"__enter__": lambda s: s, "__exit__": lambda *a: None, "read": lambda s: b'{"sid":"CA9"}'})()
    monkeypatch.setattr(calls.urllib.request, "urlopen", urlopen)
    assert calls.twilio_call(PHONE, "c1") == "CA9" and len(sent) == 2 and "StatusCallbackEvent" not in sent[1]


def test_angithi_call_goes_only_to_cold_districts(world, monkeypatch):
    person("dadi")
    assert dispatcher.handler({"callType": "angithi"})["called"] == 0
    monkeypatch.setenv("COLD_MARK", "12")
    assert dispatcher.handler({"callType": "angithi"})["called"] == 1
    cid = live(world, "dadi")
    cid = calls.dialler({"personId": "dadi", "callType": "angithi"})["callId"]
    call = calls.find_call(cid)
    assert "अंगीठी" in call["scriptHi"] and call["guardrail"] == "fixed"
    post("/gather", cid, {"CallSid": "CA1", "Digits": "1"})
    assert world["spoken"][-1] == scripts_hi.REPLY["warned"]


def test_severe_day_is_named_from_real_readings(world):
    assert dispatcher.severe_day() == []  # 18 December was poor, not severe
    common.put("snapshots", {"districtDate": f"central#{common.day()}", "sourceTime": f"station#{common.iso()}", "fetchedAt": common.iso(), "aqi": 431})
    assert dispatcher.severe_day() == ["Central: AQI 431"]


def family_page(key):
    return json.loads(api.handler({"routeKey": "GET /api/family/{key}", "pathParameters": {"key": key}}, None)["body"])["calls"]


def test_family_page_opens_only_with_its_own_link(world):
    key = json.loads(api.handler(form(), None)["body"])["familyKey"]
    pid = key.split(".")[0]
    calls.dialler({"personId": pid, "callType": "dadi"})
    assert [c["callType"] for c in family_page(key)] == ["dadi"]
    again = json.loads(api.handler(form(), None)["body"])["familyKey"]  # same reply shape, but a link that shows nothing
    assert again != key and family_page(again) == [] and family_page(f"{pid}.wrong") == [] and family_page(pid) == []


def test_no_bed_nearby_still_gives_the_helpline():
    assert "1 4 4 6 1" in scripts_hi.bed({"shelters": {"shelters": []}})


@pytest.fixture
def button(world, monkeypatch):
    """The site's test-call button, switched on while daily calls stay dry."""
    monkeypatch.setenv("AWS_LAMBDA_FUNCTION_NAME", "sardi-saathi-api")
    common.client("ssm").put_parameter(Name="/sardi/test_calls", Value="true", Type="String", Overwrite=True)
    common._params.clear()
    return lambda **kw: json.loads(api.handler(form(ring=True, **kw), None)["body"])["ring"]


def test_the_button_places_one_real_call_while_daily_calls_stay_dry(world, button):
    assert button() == "calling" and common.dry_run() is True
    name, job = world["invoked"][-1]
    assert name == "sardi-saathi-dialler" and job["test"] is True
    assert calls.dialler(job)["status"] == "dialling" and world["dialled"] == [PHONE]
    assert calls.dialler({k: job[k] for k in ("personId", "callType")})["status"] == "dry-run"  # the same person's daily call
    assert button() == "wait"


def test_the_button_never_rings_a_number_that_is_not_allowed(world, button):
    assert button(phone=FAMILY, familyPhone=PHONE) == "unverified" and world["invoked"] == []
    common.client("ssm").put_parameter(Name="/sardi/test_calls", Value="false", Type="String", Overwrite=True)
    common._params.clear()
    assert button() == "off" and world["invoked"] == []


def test_someone_who_pressed_9_cannot_be_rung_by_the_button(world, button):
    button()
    pid = api.person_id("dadi", PHONE)
    common.table("people").update_item(Key={"personId": pid}, UpdateExpression="SET active = :f", ExpressionAttributeValues={":f": False})
    assert button() == "unverified" and len(world["invoked"]) == 1


def test_test_calls_are_limited(world, button, monkeypatch):
    monkeypatch.setattr(api, "TEST_GAP_SECONDS", -5)
    assert [button() for _ in range(api.TESTS_PER_NUMBER + 1)] == ["calling"] * api.TESTS_PER_NUMBER + ["limit"]
    monkeypatch.setattr(api, "TESTS_PER_NUMBER", 99)
    monkeypatch.setattr(api, "TESTS_IN_ALL", api.TESTS_PER_DAY - 8)
    assert button() in ("calling", "limit") and button() == "limit"
    assert dispatcher.who("dadi") == [api.person_id("dadi", PHONE)]  # the counters are not people
    ok = api.admin({"routeKey": "GET /admin/people", "headers": {"x-admin-token": "admin"}}, None)
    assert ok["statusCode"] == 200 and len(json.loads(ok["body"])["people"]) == 1


def test_a_call_cannot_run_on(world, button, monkeypatch):
    button()
    cid = calls.dialler(world["invoked"][-1][1])["callId"]
    assert 'timeout="5"' in post("/twiml", cid, {"CallSid": "CA1"})["body"]
    start = calls.now()
    monkeypatch.setattr(calls, "now", lambda: start + calls.timedelta(seconds=20))
    assert "<Gather" in post("/gather", cid, {"CallSid": "CA1", "Digits": "2"})["body"]
    monkeypatch.setattr(calls, "now", lambda: start + calls.timedelta(seconds=45))
    late = post("/gather", cid, {"CallSid": "CA1", "Digits": "2"})["body"]
    assert "time_up" in late and "<Gather" not in late


@pytest.mark.parametrize("role,key,said", [("helper", "1", "test_round"), ("grap", "2", "test_remind")])
def test_a_test_call_changes_nothing_real(world, button, role, key, said):
    button(role=role)
    cid = calls.dialler(world["invoked"][-1][1])["callId"]
    assert said in post("/gather", cid, {"CallSid": "CA1", "Digits": key})["body"]
    assert world["once"] == [] and common.query("rounds", "dateDistrict", f"{common.day()}#central") == []


def test_a_missed_test_call_is_not_tried_again(world, button):
    button()
    cid = calls.dialler(world["invoked"][-1][1])["callId"]
    post("/status", cid, {"CallSid": "CA1", "CallStatus": "no-answer"})
    assert world["once"] == []
