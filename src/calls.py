"""Placing calls and answering Twilio. Nothing rings unless the number is on the allowlist and dry run is off."""
import base64
import hashlib
import hmac
import json
import os
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta
from xml.sax.saxutils import escape

from boto3.dynamodb.conditions import Key

import scripts_hi
from common import (alert, allowed_numbers, client, day, dry_run, event_log, from_db, get, iso, mask, normalise_phone, now,
                    param, put, query, table, test_calls_on, to_db)

MAX_SECONDS, MAX_TEST_SECONDS = 100, 55  # Twilio's trial refuses its own TimeLimit setting, so the length is kept here
FINAL = {"completed", "busy", "no-answer", "failed", "canceled"}


# ---------- call records ----------
def find_call(call_id):
    items = table("calls").query(IndexName="byCallId", KeyConditionExpression=Key("callId").eq(call_id))["Items"]
    return from_db(items[0]) if items else None


def update_call(call, steps=(), **fields):
    """Set fields and append trace steps in one write, so parallel webhooks don't overwrite each other."""
    names, values, sets = {"#t": "trace"}, {":s": list(steps), ":e": []}, ["#t = list_append(if_not_exists(#t, :e), :s)"]
    for i, (k, v) in enumerate(fields.items()):
        names[f"#{i}"], values[f":{i}"] = k, v
        sets.append(f"#{i} = :{i}")
    table("calls").update_item(Key={"personId": call["personId"], "startedAt": call["startedAt"]},
                               UpdateExpression="SET " + ", ".join(sets), ExpressionAttributeNames=names,
                               ExpressionAttributeValues=to_db(values))


def step(name, **detail):
    event_log(name, **detail)
    return {"step": name, "at": iso(), **detail}


# ---------- voice ----------
def speak(text, key):
    audio = client("polly").synthesize_speech(Text=text, VoiceId="Kajal", Engine="neural", LanguageCode="hi-IN", OutputFormat="mp3")
    client("s3").put_object(Bucket=os.environ["BUCKET"], Key=key, Body=audio["AudioStream"].read(), ContentType="audio/mpeg")
    return key


def link(key):
    """Signed when Twilio asks for it: a link signed by a Lambda role dies with the role's session, well before 48 hours."""
    return client("s3").generate_presigned_url("get_object", Params={"Bucket": os.environ["BUCKET"], "Key": key}, ExpiresIn=900)


def hook_key(call_id):
    """A secret for one call's webhook addresses. Only Twilio is given them; call ids alone are public on the pipeline page."""
    return hmac.new(param("twilio_token").encode(), f"webhook:{call_id}".encode(), hashlib.sha256).hexdigest()


# ---------- dialler ----------
def twilio_call(to, call_id):
    sid, token, base = param("twilio_sid"), param("twilio_token"), os.environ["PUBLIC_URL"]
    asked = f"callId={call_id}&key={hook_key(call_id)}"
    basic = [("To", to), ("From", param("twilio_number")), ("Url", f"{base}/twiml?{asked}"),
             ("StatusCallback", f"{base}/status?{asked}")]
    full = [*basic, ("Timeout", "25"), *[("StatusCallbackEvent", e) for e in ("initiated", "ringing", "answered", "completed")]]
    for form in (full, basic):  # a free trial may refuse the optional settings; a refused request rings nobody
        req = urllib.request.Request(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Calls.json",
                                     data=urllib.parse.urlencode(form).encode(),
                                     headers={"Authorization": "Basic " + base64.b64encode(f"{sid}:{token}".encode()).decode()})
        try:
            with urllib.request.urlopen(req, timeout=15) as res:
                return json.loads(res.read())["sid"]
        except urllib.error.HTTPError as err:
            why = f"Twilio said {err.code}: {err.read().decode('utf-8', 'replace')[:200]}"
            event_log("twilio_refused", reason=why, optionalSettings=form is full)
            if err.code != 400 or form is basic:
                raise RuntimeError(why) from None


def refuse(person_id, call_type, why):
    alert("Sardi Saathi: a call was refused", f"{call_type} call for person {person_id}: {why}")
    return {"refused": why}


def dialler(event, context=None):
    if event.get("demo"):  # recordings for the site: no person, no number, nothing rings
        import demo
        return demo.record(event["demo"], context)
    person_id, call_type, attempt = event["personId"], event["callType"], int(event.get("attempt", 1))
    person = get("people", {"personId": person_id})
    if not person or not person.get("active"):
        return refuse(person_id, call_type, "not registered or has stopped calls")
    phone = normalise_phone(person.get("familyPhone") if call_type == "family" else person["phone"])
    if not phone or phone not in allowed_numbers():  # checked before any money is spent
        return refuse(person_id, call_type, f"number {mask(phone)} is not on the allowlist")

    test, call_id = event.get("test") is True, uuid.uuid4().hex
    dry = dry_run() and not (test and test_calls_on())
    call = {"personId": person_id, "startedAt": now().isoformat(timespec="milliseconds"), "callId": call_id, "day": day(),
            "callType": call_type, "role": person["role"], "attempt": attempt, "to": mask(phone), "dryRun": dry, "test": test, "status": "preparing",
            "trace": [step("call started", callType=call_type, attempt=attempt, to=mask(phone), dryRun=dry)]}
    put("calls", call)
    try:
        res = client("lambda").invoke(FunctionName=os.environ["BRAIN_FUNCTION"],
                                      Payload=json.dumps({"personId": person_id, "callType": call_type}).encode())
        brain = json.loads(res["Payload"].read())
        if res.get("FunctionError"):
            raise RuntimeError(f"script writer failed: {brain.get('errorMessage')}")
        spoken = f"{brain['script_hi']} {scripts_hi.menu(call_type)}"
        key = speak(spoken, f"audio/{call_id}/0.mp3")
        options = brain.get("options", [])
        update_call(call, [*brain["trace"], step("voice ready", voice="Amazon Polly Kajal (neural, hi-IN)", s3Key=key)],
                    scriptHi=spoken, factsUsed=brain["facts_used"], guardrail=brain["guardrail"], s3Key=key, options=options,
                    optionIndex=0, status="ready")
        if dry:
            update_call(call, [step("dry run: no call placed")], status="dry-run")
            return {"callId": call_id, "status": "dry-run", "guardrail": brain["guardrail"], "script": spoken}
        update_call(call, status="dialling")  # set first: Twilio's own status can arrive before the next line runs
        sid = twilio_call(phone, call_id)
        update_call(call, [step("Twilio accepted the call")], twilioSid=sid)
        return {"callId": call_id, "status": "dialling", "guardrail": brain["guardrail"]}
    except Exception as err:
        update_call(call, [step("failed", error=f"{type(err).__name__}: {str(err)[:200]}")], status="error")
        alert("Sardi Saathi: a call could not be placed", f"{call_type} call {call_id}: {type(err).__name__}: {err}")
        raise


# ---------- webhooks ----------
def form_of(event):
    body = event.get("body") or ""
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body).decode()
    return dict(urllib.parse.parse_qsl(body, keep_blank_values=True))


def signed(event, form):
    """Twilio signs the full URL plus the sorted form fields with our auth token."""
    token = param("twilio_token")
    given = {k.lower(): v for k, v in (event.get("headers") or {}).items()}.get("x-twilio-signature", "")
    if not token:
        return False
    if not given:  # a trial account fetches the message unsigned (seen on 19 Dec), so the call's own secret has to be in the address
        asked = event.get("queryStringParameters") or {}
        return (hmac.compare_digest(str(asked.get("key", "")).encode(), hook_key(asked.get("callId", "")).encode())
                and hmac.compare_digest(form.get("AccountSid", "").encode(), param("twilio_sid").encode()))
    raw = event.get("rawQueryString") or ""
    rest = event["rawPath"] + (f"?{raw}" if raw else "") + "".join(k + form[k] for k in sorted(form))
    ok = False
    for port in ("", ":443"):  # Twilio signs some requests with the port and some without; its own library checks both
        text = f"https://{event['requestContext']['domainName']}{port}{rest}"
        good = base64.b64encode(hmac.new(token.encode(), text.encode(), hashlib.sha1).digest()).decode()
        ok |= hmac.compare_digest(good.encode(), given.encode())
    return ok


def xml(*parts):
    return {"statusCode": 200, "headers": {"Content-Type": "text/xml; charset=utf-8"},
            "body": '<?xml version="1.0" encoding="UTF-8"?><Response>' + "".join(parts) + "</Response>"}


def play(key):
    return f"<Play>{escape(link(key))}</Play>"


def ask(call, key, times=1):
    digits = 2 if call["callType"] == "helper_count" else 1
    return (f'<Gather numDigits="{digits}" action="{call["base"]}/gather?callId={call["callId"]}&amp;key={hook_key(call["callId"])}" method="POST" timeout="{5 if call.get("test") else 8}">' + play(key) * times
            + "</Gather><Hangup/>")


def fits(call, text):
    """Is there time left to speak this? Every call ends by itself, so a forgotten phone cannot use up the Twilio minutes."""
    started = datetime.fromisoformat(call["answeredAt"]) if call.get("answeredAt") else now()
    used = (now() - started).total_seconds()
    return used + len(text) / 12 + 5 <= (MAX_TEST_SECONDS if call.get("test") else MAX_SECONDS)  # Kajal speaks about 12 characters a second


def say_once(call, reply):
    key = speak(scripts_hi.REPLY[reply], f"audio/{call['callId']}/{reply}.mp3")
    return xml(play(key), "<Hangup/>")


def webhook(fn):
    def run(event, context):
        form = form_of(event)
        if not signed(event, form):
            heads = {k.lower(): v for k, v in (event.get("headers") or {}).items()}  # names only: the values hold phone numbers
            event_log("webhook_rejected", path=event.get("rawPath"), signed="x-twilio-signature" in heads,
                      keyed="x-twilio-webhooks-signature-settings" in heads, fields=sorted(form),
                      asked=sorted(event.get("queryStringParameters") or {}))
            return {"statusCode": 403, "body": "invalid signature"}
        call = find_call((event.get("queryStringParameters") or {}).get("callId", ""))
        if not call or (call.get("twilioSid") and form.get("CallSid") != call["twilioSid"]):
            return {"statusCode": 404, "body": "unknown call"}
        # A trial account reads our TwiML through Twilio's own proxy, where a relative address leads nowhere.
        return fn({**call, "base": f"https://{event['requestContext']['domainName']}"}, form)
    return run


@webhook
def twiml(call, form):
    update_call(call, [step("answered: playing the message")], answeredAt=now().isoformat())
    return xml(ask(call, call["s3Key"]))


@webhook
def gather(call, form):
    pressed, kind = form.get("Digits", ""), call["callType"]
    update_call(call, [step("key pressed", digits=pressed)], digits=pressed)
    if pressed == ("99" if kind == "helper_count" else "9"):
        table("people").update_item(Key={"personId": call["personId"]}, UpdateExpression="SET active = :f, optedOutAt = :t",
                                    ExpressionAttributeValues={":f": False, ":t": iso()})
        return say_once(call, "stopped")
    if kind == "helper_count":
        return save_count(call, pressed)
    if (kind, pressed) == ("dadi", "1"):
        return say_once(call, "fine")
    if (kind, pressed) == ("angithi", "1"):
        return say_once(call, "warned")
    if (kind, pressed) == ("helper", "1"):
        return say_once(call, "test_round") if call.get("test") else take_round(call)
    if (kind, pressed) == ("grap", "2"):
        return say_once(call, "test_remind") if call.get("test") else remind(call)
    if (kind, pressed) == ("bed", "2"):
        return next_shelter(call)
    if pressed == {"dadi": "2", "angithi": "2"}.get(kind, "1") and int(call.get("repeats", 0)) < 3:
        if not fits(call, call["scriptHi"]):
            return say_once(call, "time_up")
        update_call(call, repeats=int(call.get("repeats", 0)) + 1)
        return xml(ask(call, call["s3Key"]))
    return say_once(call, "bye")


def next_shelter(call):
    index = int(call.get("optionIndex", 0)) + 1
    if index >= len(call.get("options", [])):
        return say_once(call, "no_more")
    text = scripts_hi.bed({"shelters": {"shelters": call["options"]}}, index)
    if not fits(call, f"{text} {scripts_hi.menu('bed')}"):
        return say_once(call, "time_up")
    key = speak(f"{text} {scripts_hi.menu('bed')}", f"audio/{call['callId']}/{index}.mp3")
    update_call(call, [step("next shelter read out", shelter=call["options"][index]["name"])], optionIndex=index, s3Key=key)
    return xml(ask(call, key))


def take_round(call):
    person = get("people", {"personId": call["personId"]})
    put("rounds", {"dateDistrict": f"{day()}#{person['district']}", "helperId": person["personId"], "date": day(),
                   "district": person["district"], "sheltersSuggested": [o["name"] for o in call.get("options", [])], "takenAt": iso()})
    return say_once(call, "thanks_round")


def save_count(call, pressed):
    if not pressed.isdigit():
        return say_once(call, "bye")
    person = get("people", {"personId": call["personId"]})
    for r in query("rounds", "dateDistrict", f"{day(-1)}#{person['district']}"):
        if r["helperId"] == person["personId"]:
            put("rounds", {**r, "countReported": int(pressed), "countAt": iso()})
    return say_once(call, "count_saved")


def remind(call):
    at = now().replace(hour=7, minute=0, second=0, microsecond=0)
    at += timedelta(days=1) if at <= now() else timedelta(0)
    try:
        once(at, {"personId": call["personId"], "callType": "grap_reminder"}, f"remind-{call['callId']}")
        return say_once(call, "remind")
    except Exception as err:
        alert("Sardi Saathi: a reminder could not be set", f"{type(err).__name__}: {err}")
        return say_once(call, "remind_failed")


def once(at, payload, name):
    """A single future call that deletes its own schedule afterwards."""
    client("scheduler").create_schedule(
        Name=name[:64], GroupName=os.environ["SCHEDULE_GROUP"], ScheduleExpression=f"at({at.strftime('%Y-%m-%dT%H:%M:%S')})",
        ScheduleExpressionTimezone="Asia/Kolkata", FlexibleTimeWindow={"Mode": "OFF"}, ActionAfterCompletion="DELETE",
        Target={"Arn": os.environ["DIALLER_ARN"], "RoleArn": os.environ["SCHEDULER_ROLE_ARN"], "Input": json.dumps(payload),
                "RetryPolicy": {"MaximumRetryAttempts": 0}})


@webhook
def status(call, form):
    state = form.get("CallStatus", "unknown")
    if call.get("status") in FINAL:  # Twilio may deliver an event twice
        return {"statusCode": 204}
    update_call(call, [step(f"phone: {state}", seconds=form.get("CallDuration"))], status=state)
    if call["callType"] == "dadi" and not call.get("test") and state in ("no-answer", "busy", "failed"):
        person = get("people", {"personId": call["personId"]})
        if int(call.get("attempt", 1)) == 1:
            once(now() + timedelta(minutes=10), {"personId": call["personId"], "callType": "dadi", "attempt": 2}, f"retry-{call['callId']}")
            update_call(call, [step("will try again in 10 minutes")])
        elif person.get("familyPhone"):
            client("lambda").invoke(FunctionName=os.environ["DIALLER_ARN"], InvocationType="Event",
                                    Payload=json.dumps({"personId": call["personId"], "callType": "family"}).encode())
            update_call(call, [step("second miss: calling the family")])
            alert("Sardi Saathi: two morning calls were missed", f"Both calls to {call['to']} went unanswered. The family number is being called.")
    return {"statusCode": 204}
