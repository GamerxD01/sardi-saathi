"""Drives the real Strands agent loop and our real tools. Only Bedrock's replies are scripted."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import boto3
import pytest
from test_calls import person, world  # noqa: F401

import brain
import common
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


TEXT = "नमस्ते, सर्दी साथी से बोल रही हूँ। कल दिल्ली में ग्रैप का स्टेज {} रहने की संभावना है। पक्का आदेश सी ए क्यू एम ही देता है।"


def test_agent_calls_tools_and_its_script_is_spoken(world, monkeypatch, real_agent):  # noqa: F811
    person("grap")
    stage = facts.grap_forecast()["stage"]
    seen = run(monkeypatch, TEXT.format(stage), [{"value": stage, "source": "CAMS", "at": "x"}])
    out = brain.handler({"personId": "grap", "callType": "grap"}, None)
    assert out["guardrail"] == "passed", out["trace"]
    assert \
        {s["step"] for s in out["trace"]} == {"tool: get_person", "tool: get_grap_forecast", "writer: Amazon Nova 2 Lite", "guardrail"}
    sent = json.dumps(seen, ensure_ascii=False)
    assert "Asha" not in sent and "99999" not in sent  # the model never sees a name or a phone number


def test_agent_with_a_wrong_number_is_overruled(world, monkeypatch, real_agent):  # noqa: F811
    person("grap")
    run(monkeypatch, TEXT.format(4), [{"value": 4, "source": "CAMS", "at": "x"}])
    out = brain.handler({"personId": "grap", "callType": "grap"}, None)
    assert out["guardrail"] == "fallback" and "स्टेज 4" not in out["script_hi"]


@pytest.fixture
def nvidia_server(monkeypatch):
    """A local stand-in for NVIDIA's API, so the real Strands provider and its wire format are exercised.
    A reply is a list of tool calls, a text, or an HTTP error code."""
    replies, seen = [], []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            seen.append(self.rfile.read(int(self.headers["content-length"])).decode())
            said = replies[len(seen) - 1]
            if isinstance(said, int):
                return self.send_error(said)
            calls = isinstance(said, list)
            delta = {"role": "assistant", "content": None if calls else said}
            if calls:
                delta["tool_calls"] = [{"index": i, "id": f"c{i}", "type": "function", "function": {"name": n, "arguments": json.dumps(args)}}
                                       for i, (n, args) in enumerate(said)]
            frame = {"id": "x", "object": "chat.completion.chunk", "created": 1, "model": "m"}
            chunks = [{**frame, "choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
                      {**frame, "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls" if calls else "stop"}]}]
            body = ("".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n").encode()
            self.send_response(200)
            self.send_header("content-type", "text/event-stream")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(brain, "NVIDIA", f"http://127.0.0.1:{server.server_port}/v1")
    for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.delenv(k, raising=False)
    refuse_bedrock(monkeypatch)
    common.client("ssm").put_parameter(Name="/sardi/nvidia_key", Value="test-key", Type="SecureString")
    common._params.clear()
    yield replies, seen
    server.shutdown()


def refuse_bedrock(monkeypatch):
    real = boto3.Session.client

    def client(self, service_name, *a, **kw):
        c = real(self, service_name, *a, **kw)
        if service_name == "bedrock-runtime":
            def converse(**request):
                raise c.exceptions.ValidationException({"Error": {"Code": "ValidationException", "Message": "Operation not allowed"}}, "Converse")
            c.converse = converse
        return c
    monkeypatch.setattr(boto3.Session, "client", client)


def bed_script():
    first = facts.find_shelters(28.645, 77.241, 3, "man")["shelters"][0]
    text = (f"नमस्ते, सर्दी साथी से बोल रही हूँ। आपके सबसे पास का रैन बसेरा {first['name']} है। यह क़रीब {first['distance_km']} किलोमीटर दूर है। "
            f"सबसे ताज़ा गिनती में वहाँ {first['free_beds']} बिस्तर ख़ाली थे।")
    return json.dumps({"script_hi": text, "facts_used": [{"value": first["distance_km"]}, {"value": first["free_beds"]}]}, ensure_ascii=False)


def test_nvidia_stands_in_when_bedrock_refuses(world, monkeypatch, real_agent, nvidia_server):  # noqa: F811
    replies, seen = nvidia_server
    person("bed", group="man")
    replies += [[("get_person", {}), ("find_shelters", {"k": 3})], bed_script()]
    out = brain.handler({"personId": "bed", "callType": "bed"}, None)
    assert out["guardrail"] == "passed" and out["writer"] == "nvidia/nemotron-3-ultra-550b-a55b (NVIDIA)", out["trace"]
    assert out["trace"][0]["step"] == "writer: Amazon Nova 2 Lite" and out["trace"][0]["result"] == "unavailable"
    sent = " ".join(seen)
    assert json.loads(seen[0])["chat_template_kwargs"] == {"enable_thinking": False}  # thinking takes longer than a caller should wait
    assert "Asha" not in sent and "99999" not in sent and "77.241" not in sent and "28.645" not in sent


def test_second_nvidia_model_is_tried_when_the_first_is_down(world, monkeypatch, real_agent, nvidia_server):  # noqa: F811
    replies, _ = nvidia_server
    person("bed", group="man")
    replies += [404, [("find_shelters", {"k": 3})], bed_script()]
    out = brain.handler({"personId": "bed", "callType": "bed"}, None)
    assert out["guardrail"] == "passed" and out["writer"].startswith("nvidia/nemotron-3.5-super"), out["trace"]


def test_nvidia_is_held_to_the_same_number_check(world, monkeypatch, real_agent, nvidia_server):  # noqa: F811
    replies, _ = nvidia_server
    person("grap")
    wrong = json.dumps({"script_hi": TEXT.format(4), "facts_used": [{"value": 4}]}, ensure_ascii=False)
    replies += [[("get_grap_forecast", {})], wrong] * 2
    out = brain.handler({"personId": "grap", "callType": "grap"}, None)
    assert out["guardrail"] == "fallback" and "स्टेज 4" not in out["script_hi"]
    assert sum(s["step"] == "number check" and s["result"] == "rejected" for s in out["trace"]) == 2


def test_a_slow_writer_cannot_hold_up_the_call(world, monkeypatch, real_agent):  # noqa: F811
    import asyncio

    from strands import Agent

    async def forever(self, *a, **kw):
        await asyncio.sleep(60)
    monkeypatch.setattr(Agent, "invoke_async", forever)
    monkeypatch.setattr(brain, "WRITER_SECONDS", 0.1)
    person("grap")
    out = brain.handler({"personId": "grap", "callType": "grap"}, None)
    assert out["guardrail"] == "fallback" and "TimeoutError" in out["trace"][0]["problems"][0]
