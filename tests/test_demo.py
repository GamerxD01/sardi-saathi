import json

import pytest

import api
import brain
import calls
import common
import demo
import dispatcher
import guard
import scripts_en
import scripts_hi
from test_calls import PHONE, person, world  # noqa: F401


@pytest.fixture(autouse=True)
def same_stand_ins(request, monkeypatch):
    if "world" in request.fixturenames:
        request.getfixturevalue("world")
        monkeypatch.setattr(demo, "client", lambda name: calls.client(name))


def hear(kind, place):
    return api.handler({"routeKey": "GET /api/calls/{id}", "pathParameters": {"id": f"demo-{kind}-{place}"}}, None)


@pytest.mark.parametrize("kind", demo.TYPES)
def test_a_recording_is_made_for_every_place_and_rings_nobody(world, kind):  # noqa: F811
    out = calls.dialler({"demo": kind})
    assert out["failed"] == [] and out["done"] == (1 if kind == "grap" else 11)
    assert world["dialled"] == [] and common.scan("calls") == []
    heard = json.loads(hear(kind, "delhi" if kind == "grap" else "north-east")["body"])
    first = heard["lines"][0]
    assert first["audio"].startswith("https://") and first["menuHi"] == scripts_hi.menu(kind)
    assert set(guard.numbers(first["en"])) == set(guard.numbers(first["hi"]))  # the fixed English matches the fixed Hindi
    assert {"stopped", "bye"} < set(heard["replies"]) and "lat" not in json.dumps(heard)


def test_bed_offers_the_next_shelters(world):  # noqa: F811
    calls.dialler({"demo": "bed"})
    lines = json.loads(hear("bed", "central")["body"])["lines"]
    assert len(lines) == 3 and lines[1]["en"].startswith("The next shelter is")


def test_unknown_or_old_recordings_are_not_served(world, monkeypatch):  # noqa: F811
    assert hear("dadi", "central")["statusCode"] == 404
    calls.dialler({"demo": "dadi"})
    assert hear("dadi", "central")["statusCode"] == 200
    assert hear("dadi", "../x")["statusCode"] == 404 and hear("family", "central")["statusCode"] == 404
    monkeypatch.setattr(demo, "MAX_AGE_H", -1)
    assert hear("dadi", "central")["statusCode"] == 404


def test_people_are_called_before_the_site_recording(world):  # noqa: F811
    person("dadi")
    dispatcher.handler({"callType": "dadi"})
    assert [b for _, b in world["invoked"]] == [{"personId": "dadi", "callType": "dadi"}, {"demo": "dadi"}]


def test_one_bad_place_does_not_stop_the_rest(world, monkeypatch):  # noqa: F811
    real = demo.record_one
    monkeypatch.setattr(demo, "record_one", lambda k, d: 1 / 0 if d["id"] == "east" else real(k, d))
    assert calls.dialler({"demo": "dadi"}) == {"demo": "dadi", "done": 10, "failed": ["east"]}


def test_every_direction_has_an_english_name():
    import facts
    import math
    for n in range(8):
        a = math.radians(n * 45)
        assert facts.direction((28.6, 77.2), (28.6 + math.cos(a), 77.2 + math.sin(a) / math.cos(math.radians(28.6)))) in scripts_en.DIRECTION


def test_subtitles_must_carry_the_spoken_numbers():
    hi = "आज सबसे कम तापमान 9 डिग्री रहेगा।"
    assert guard.check_english(hi, "Today's low is 9 degrees.") == []
    assert guard.check_english(hi, "Today's low is 8 degrees.") and guard.check_english(hi, None) and guard.check_english(hi, hi)


def test_real_calls_do_not_ask_for_english(world, monkeypatch):  # noqa: F811
    asked = []
    monkeypatch.setattr(brain, "ask_agent", lambda *a: asked.append(a[-1]) or (_ for _ in ()).throw(TimeoutError()))
    person("dadi")
    assert "script_en" not in brain.handler({"personId": "dadi", "callType": "dadi"}, None) and not any(asked)
    assert "script_en" in brain.handler({"personId": "dadi", "callType": "dadi", "english": True}, None) and asked[-1] is True
