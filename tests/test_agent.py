"""Drives the real Strands agent loop and our real tools. Only Bedrock's replies are scripted."""
import json

import boto3
from test_calls import person, world  # noqa: F401

import brain
import facts


def reply(content, stop):
    return {"output": {"message": {"role": "assistant", "content": content}}, "stopReason": stop,
            "usage": {"inputTokens": 1, "outputTokens": 1, "totalTokens": 2}, "metrics": {"latencyMs": 1}}


def scripted_bedrock(monkeypatch, replies):
    seen, real = [], boto3.Session.client

    def client(self, service_name, *a, **kw):
        c = real(self, service_name, *a, **kw)
        if service_name == "bedrock-runtime":
            def converse(**request):
                seen.append(json.loads(json.dumps(request, default=str)))
                return replies[len(seen) - 1]
            c.converse = converse
        return c
    monkeypatch.setattr(boto3.Session, "client", client)
    return seen


def run(monkeypatch, text, used):
    tools = [{"toolUse": {"toolUseId": "t1", "name": "get_person", "input": {}}},
             {"toolUse": {"toolUseId": "t2", "name": "get_grap_forecast", "input": {}}}]
    answer = json.dumps({"script_hi": text, "facts_used": used}, ensure_ascii=False)
    return scripted_bedrock(monkeypatch, [reply(tools, "tool_use"), reply([{"text": answer}], "end_turn")])


TEXT = "नमस्ते, सर्दी साथी से बोल रही हूँ। कल दिल्ली में ग्रैप का स्टेज {} रहने की संभावना है। पक्का आदेश सी ए क्यू एम देता है।"


def test_agent_calls_tools_and_its_script_is_spoken(world, monkeypatch, real_agent):  # noqa: F811
    person("grap")
    stage = facts.grap_forecast()["stage"]
    seen = run(monkeypatch, TEXT.format(stage), [{"value": stage, "source": "CAMS", "at": "x"}])
    out = brain.handler({"personId": "grap", "callType": "grap"}, None)
    assert out["guardrail"] == "passed", out["trace"]
    assert \
        {s["step"] for s in out["trace"]} == {"tool: get_person", "tool: get_grap_forecast", "guardrail"}
    sent = json.dumps(seen, ensure_ascii=False)
    assert "Asha" not in sent and "99999" not in sent  # the model never sees a name or a phone number


def test_agent_with_a_wrong_number_is_overruled(world, monkeypatch, real_agent):  # noqa: F811
    person("grap")
    run(monkeypatch, TEXT.format(4), [{"value": 4, "source": "CAMS", "at": "x"}])
    out = brain.handler({"personId": "grap", "callType": "grap"}, None)
    assert out["guardrail"] == "fallback" and "स्टेज 4" not in out["script_hi"]
