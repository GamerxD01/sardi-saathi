import guard

TOOL = [{"weather": {"low_c": 9, "visibility_m": 800, "source": "Open-Meteo", "at": "2026-12-18T06:00:00+05:30"}, "air": {"aqi": 221}}]
FACTS = [{"value": 9}, {"value": 221}, {"value": 800}]
GOOD = "नमस्ते, सर्दी साथी से बोल रही हूँ। आज सबसे कम तापमान 9 डिग्री रहेगा और एक्यूआई 221 है। गरम कपड़े पहनिए।"


def test_true_script_passes():
    assert guard.check("dadi", GOOD, FACTS, TOOL) == []


def test_invented_number_is_caught():
    assert guard.check("dadi", GOOD.replace("221", "350"), [*FACTS, {"value": 350}], TOOL)


def test_devanagari_digits_are_read():
    assert guard.check("dadi", GOOD.replace("221", "३५०"), [*FACTS, {"value": 350}], TOOL)
    assert guard.check("dadi", GOOD.replace("221", "२२१"), FACTS, TOOL) == []


def test_number_written_as_a_word_is_caught():
    assert guard.check("dadi", GOOD.replace("9 डिग्री", "सात डिग्री"), FACTS, TOOL)
    assert guard.check("dadi", GOOD.replace("9 डिग्री", "दो डिग्री"), FACTS, TOOL)


def test_right_number_with_the_wrong_unit_is_caught():
    assert guard.check("dadi", GOOD.replace("9 डिग्री", "221 डिग्री"), FACTS, TOOL)


def test_timestamps_do_not_count_as_facts():
    assert guard.check("dadi", GOOD + " 18 लोग", [*FACTS, {"value": 18}], TOOL)


def test_unlisted_fact_is_caught():
    assert guard.check("dadi", GOOD, [{"value": 9}], TOOL)


def test_forecast_must_sound_like_one():
    tool = [{"stage": 2}]
    sure = "नमस्ते, सर्दी साथी से बोल रही हूँ। कल दिल्ली में ग्रैप का स्टेज 2 रहेगा।"
    assert guard.check("grap", sure, [{"value": 2}], tool)
    assert guard.check("grap", sure.replace("रहेगा", "रहने की संभावना है"), [{"value": 2}], tool) == []


def test_bed_call_must_name_the_first_shelter():
    tool = [{"shelters": [{"name": "Bangla Sahib Gurudwara Site-5", "free_beds": 14, "distance_km": 1.2}]}]
    ok = "नमस्ते, सर्दी साथी से बोल रही हूँ। रैन बसेरा है Bangla Sahib Gurudwara Site-5, 1.2 किलोमीटर दूर, वहाँ 14 बिस्तर ख़ाली थे।"
    used = [{"value": 1.2}, {"value": 14}]
    assert guard.check("bed", ok, used, tool) == []
    assert guard.check("bed", ok.replace("Site-5", "Site-4"), used, tool)
