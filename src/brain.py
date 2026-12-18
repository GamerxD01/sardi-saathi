"""Strands agent on Amazon Nova 2 Lite. It writes the Hindi script; guard.py decides whether it may be spoken."""
import json
import os
import re

import facts
import guard
import scripts_hi
from common import event_log, get, iso

AGENT_CALLS = ("dadi", "bed", "helper", "grap")

SYSTEM = """You write short phone-call scripts in Hindi (Devanagari) for Sardi Saathi, a winter helper for Delhi.
Listeners are often elderly or on a basic keypad phone. Be warm, plain and respectful, and say "aap". Never pity anyone.
Rules:
- Call the tools first. Use only what they return. Never estimate, add or round a number yourself.
- Write every number as digits (9, 1.2), never as words. Use the unit डिग्री, किलोमीटर, मीटर or बिस्तर straight after it.
- Under 50 words. No keypad instructions: they are added for you. No names of people, no emoji, no English sentences.
- Start with: नमस्ते, सर्दी साथी से बोल रही हूँ।
- If a tool says something is missing, leave it out or say plainly that it is not available.
Reply with one JSON object only: {"script_hi": "...", "facts_used": [{"value": 9, "source": "Open-Meteo", "at": "..."}]}
facts_used must list every number you wrote, with the source and at given by the tool."""

TASKS = {
    "dadi": "Morning call to a grandparent. Tools: get_person, then get_snapshot for their district. Say today's low, whether fog is "
            "expected, the AQI (as एक्यूआई), the GRAP stage in force (as ग्रैप का स्टेज) and one gentle tip.",
    "bed": "Evening call to a person who needs a bed tonight. Tools: get_person, then find_shelters near them with k=3. Name the FIRST "
           "shelter exactly as the tool writes it (रैन बसेरा), its direction, distance_km and free_beds. Say the beds were free by "
           "last night's count (पिछली रात की गिनती) or the latest count (सबसे ताज़ा गिनती), as count_is_from says.",
    "helper": "Evening call to a volunteer. Tools: get_person, get_coldest_areas, then find_shelters near them with k=2. Say the "
              "coldest areas with tonight_low_c and the shelters with space, named exactly as the tool writes them.",
    "grap": "Evening call to a family about tomorrow's GRAP stage in Delhi. Tools: get_person, then get_grap_forecast. Say the stage is "
            "likely (संभावना), how sure we are (high = भरोसा ज़्यादा, medium = ठीक-ठाक, low = कम), and what it means for their car "
            "and child using car_restricted and school_hybrid. Say the official order comes from सी ए क्यू एम.",
}


def person_view(person):
    """What the agent may know about someone. Name and phone are never passed to the model."""
    return {k: person.get(k) for k in ("role", "district", "lat", "lng", "group", "vehicle", "childClass") if person.get(k) is not None}


def base_facts(call_type, person):
    """The same facts, read in code, for the fixed script."""
    f = {}
    if call_type in ("dadi", "angithi"):
        f["snapshot"] = facts.snapshot(person["district"])
    if call_type == "bed":
        f["shelters"] = facts.find_shelters(person["lat"], person["lng"], 3, person.get("group", "any"))
    if call_type == "helper":
        f["shelters"] = facts.find_shelters(person["lat"], person["lng"], 2)
        f["areas"] = facts.coldest_areas()
    if call_type in ("grap", "grap_reminder"):
        from common import day
        f["forecast"] = facts.grap_forecast(day() if call_type == "grap_reminder" else day(1))
        f["rules"] = facts.rules_for(f["forecast"].get("stage"), person.get("vehicle"), person.get("childClass"))
    return f


def ask_agent(call_type, person, trace):
    from botocore.config import Config
    from strands import Agent, tool
    from strands.models import BedrockModel

    results = []

    def record(name, args, value):
        results.append(value)
        trace.append({"step": f"tool: {name}", "at": iso(), "detail": args, "source": value.get("source"), "dataAt": value.get("at")})
        event_log("agent_tool", tool=name, args=args, result=value)
        return value

    @tool
    def get_person() -> dict:
        """Facts about the person being called: district id, position, and vehicle or child class if given."""
        view = {k: v for k, v in person_view(person).items()}
        trace.append({"step": "tool: get_person", "at": iso()})
        return view

    @tool
    def get_snapshot(district: str) -> dict:
        """Today's low, fog, AQI and GRAP stage in force for a district id such as 'north-east'."""
        return record("get_snapshot", {"district": district}, facts.snapshot(person["district"]))

    @tool
    def get_grap_forecast() -> dict:
        """Tomorrow's likely GRAP stage with its confidence, and what it means for this family."""
        g = facts.grap_forecast()
        return record("get_grap_forecast", {}, {**g, **facts.rules_for(g.get("stage"), person.get("vehicle"), person.get("childClass"))})

    @tool
    def find_shelters(lat: float, lng: float, k: int = 3) -> dict:
        """Nearest shelters with free beds that suit this person, nearest first."""
        # The position always comes from the stored record, so a mistyped coordinate cannot misdirect anyone.
        return record("find_shelters", {"k": k}, facts.find_shelters(person["lat"], person["lng"], min(max(k, 1), 4), person.get("group", "any")))

    @tool
    def get_coldest_areas() -> dict:
        """The two coldest districts tonight."""
        found = facts.coldest_areas()
        return record("get_coldest_areas", {}, {k: found[k] for k in ("available", "areas", "source", "at")})

    model = BedrockModel(model_id=os.environ["MODEL_ID"], region_name=os.environ.get("AWS_REGION", "ap-south-1"), streaming=False,
                         max_tokens=700, temperature=0.2,
                         boto_client_config=Config(connect_timeout=3, read_timeout=8, retries={"max_attempts": 1}))
    agent = Agent(model=model, system_prompt=SYSTEM, callback_handler=None,
                  tools=[get_person, get_snapshot, get_grap_forecast, find_shelters, get_coldest_areas])
    text = str(agent(TASKS[call_type]))
    found = re.search(r"\{.*\}", text, re.S)
    if not found:
        raise ValueError("the agent did not return JSON")
    return json.loads(found.group(0)), results


def write(call_type, person):
    """Returns the script to speak, the facts behind it, and how the guardrail ruled."""
    trace, base = [], base_facts(call_type, person)
    out = {"options": base.get("shelters", {}).get("shelters", [])}
    if call_type in AGENT_CALLS:
        try:
            draft, results = ask_agent(call_type, person, trace)
            problems = guard.check(call_type, draft.get("script_hi"), draft.get("facts_used"), results)
            if not problems:
                event_log("guardrail", result="passed", call=call_type)
                trace.append({"step": "guardrail", "at": iso(), "result": "passed"})
                return {**out, "script_hi": draft["script_hi"].strip(), "facts_used": draft["facts_used"], "guardrail": "passed",
                        "trace": trace}
        except Exception as err:
            problems = [f"{type(err).__name__}: {str(err)[:160]}"]
        event_log("guardrail", result="fallback", call=call_type, problems=problems)
        trace.append({"step": "guardrail", "at": iso(), "result": "fallback", "problems": problems})
        verdict = "fallback"
    else:
        trace.append({"step": "fixed script", "at": iso()})
        verdict = "fixed"
    sources = [{"value": {k: v for k, v in part.items() if k not in ("source", "at", "shelters")}, "source": part.get("source"), "at": part.get("at")}
               for group in base.values() for part in (group.values() if "weather" in group or "air" in group or "grap_now" in group else [group])
               if isinstance(part, dict) and part.get("source")]
    return {**out, "script_hi": scripts_hi.TEMPLATES[call_type](base), "facts_used": sources, "guardrail": verdict, "trace": trace}


def handler(event, context):
    person = event.get("person") or get("people", {"personId": event["personId"]})
    return write(event["callType"], person)
