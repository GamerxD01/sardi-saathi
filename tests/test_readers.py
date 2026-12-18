import re

import pytest
from conftest import fixture, fixture_json

import readers


def test_shelter_report_matches_the_boards_own_totals():
    rows = readers.parse_report(fixture("shelter_report_2026-12-18.html"))
    s = readers.summarise(rows)
    assert len(rows) == 383 and sum(r["capacity"] for r in rows) == 20900
    assert (s["date"], s["reporting"], s["night"]) == ("2026-12-17", 284, 6856)  # the page's own summary row
    assert s["capacity"] == 17714 and s["free"] == 11181


def test_missing_night_stays_missing():
    rows = {r["code"]: r for r in readers.parse_report(fixture("shelter_report_2026-12-18.html"))}
    assert rows["789"]["days"]["2026-12-17"]["night"] is None


def test_layout_change_is_loud():
    with pytest.raises(StopIteration):
        readers.parse_report("<table><tr><td>hello</td></tr></table>")


def test_swapped_coordinates_are_put_right():
    d = readers.parse_detail(fixture("shelter_detail_2_2026-12-18.html"))
    assert (round(d["lat"], 3), round(d["lng"], 3)) == (28.670, 77.201)
    assert d["district"] == "central" and d["purpose"] == "General"


def test_shelter_without_a_position():
    d = readers.parse_detail(fixture("shelter_detail_197_2026-12-18.html"))
    assert d["lat"] is None and d["purpose"] == "Families" and d["district"] == "east"


def test_staff_numbers_never_reach_storage():
    phone = "98" + "1" * 8
    html = f"<table><tr><th>Name</th><th>Contact No.</th></tr><tr><td>A</td><td>{phone}</td></tr></table><p>{phone}</p>"
    assert phone not in readers.strip_contacts(html)


@pytest.mark.parametrize("title,want", [
    ("CAQM Revokes GRAP III in Delhi-NCR, Moves to GRAP II as AQI improves", 2),
    ("CAQM invokes Stage-III of GRAP in Delhi-NCR with immediate effect as AQI worsens", 3),
    ("CAQM revokes GRAP Stage-I across Delhi-NCR as AQI improves to 'Moderate'", 0),
    ("CAQM Revokes Stage IV of GRAP in Delhi-NCR as Air Quality Shows Improvement", 3),
    ("CAQM Approves Revised GRAP Schedule; Tightens Measures for Vehicles, Dust and Pollution Control", None),
    ("CAQM's 145th Enforcement Task Force Meeting Reviews Compliance Status and Enforcement Actions Across NCR", None),
    ("Cabinet approves Stage II of a metro line", None)])
def test_real_release_titles(title, want):
    assert readers.parse_title(title) == want


def test_release_list_is_read():
    found = readers.releases(fixture("pib_releases_2026-12-18.html"))
    assert len(found) > 20 and all(r["prid"] > 2_000_000 and r["title"] for r in found)


def test_weather_from_real_recording():
    v = readers.weather_values(fixture_json("open_meteo_weather_2026-12-18.json")[0], "2026-12-18")
    assert v["todayLow"] == 9.3 and v["tonightLow"] is not None and v["tonightVisibilityM"] > 0


def test_stage_kept_when_nothing_new(loaded):
    s = readers.current_stage()
    assert s["stage"] == 2 and s["since"] == "2026-11-17" and s["checkedAt"].startswith("2026-12-18T23:40")


def test_disagreement_between_rule_and_nova_changes_nothing(loaded, monkeypatch):
    monkeypatch.setattr(readers, "releases", lambda html: [{"prid": 9999999, "title": "CAQM invokes Stage-III of GRAP", "url": "https://x"}])
    monkeypatch.setattr(readers, "nova_reads", lambda t: 4)
    assert readers.grap_stage()["stage"] == 2
    monkeypatch.setattr(readers, "nova_reads", lambda t: 3)
    assert readers.grap_stage()["stage"] == 3


def test_raw_copy_has_no_phone_numbers(loaded):
    from common import client
    body = client("s3").get_object(Bucket="test-bucket", Key="raw/shelters/2026-12-18.html")["Body"].read().decode()
    assert not re.search(r"(?<!\d)[6-9]\d{9}(?!\d)", body)


def test_empty_release_day_is_fine_but_a_changed_page_is_not(loaded, monkeypatch):
    monkeypatch.setattr(readers, "fetch", lambda url: '<select id="ContentPlaceHolder1_ddlMonth"></select>')
    assert readers.grap_stage()["stage"] == 2
    monkeypatch.setattr(readers, "fetch", lambda url: "<html>maintenance</html>")
    with pytest.raises(ValueError):
        readers.grap_stage()


def test_far_off_positions_are_dropped():
    near = {"lat": 28.6448, "lng": 77.24, "district": "central", "positionFrom": "Amazon Location"}
    assert readers.believable(near)
    # Real case from the first live run: a north-east shelter that was placed in the south-east.
    assert not readers.believable({**near, "lat": 28.54517, "lng": 77.31158, "district": "north-east"})
    assert not readers.believable({**near, "district": None})


def after_midnight(reported):
    """The recorded report as it looks after midnight: a new column that only a few shelters have filled."""
    rows = readers.parse_report(fixture("shelter_report_2026-12-18.html"))
    for i, r in enumerate(rows):
        r["days"]["2026-12-18"] = {"day": None, "night": 11 if i < reported else None}
    return rows


@pytest.mark.parametrize("reported", [0, 5])
def test_blank_new_column_does_not_hide_every_shelter(reported):
    rows = after_midnight(reported)
    s = readers.summarise(rows)
    assert (s["date"], s["night"], s["free"]) == ("2026-12-17", 6856, 11181)
    assert [n["date"] for n in readers.last_two_nights(rows[200], s["date"])] == ["2026-12-16", "2026-12-17"]
    if reported:
        assert readers.last_two_nights(rows[0], s["date"])[-1] == {"date": "2026-12-18", "night": 11}


def test_new_column_takes_over_once_most_have_reported():
    assert readers.summarise(after_midnight(250))["date"] == "2026-12-18"


def test_week_compares_only_shelters_that_reported_every_night():
    rows = [{"capacity": 50, "days": {"2026-12-16": {"night": 20}, "2026-12-17": {"night": 30}}},
            {"capacity": 80, "days": {"2026-12-16": {"night": None}, "2026-12-17": {"night": 10}}}]
    assert readers.week(rows, {"2026-12-17": 8.4}) == [{"date": "2026-12-16", "free": 30, "shelters": 1, "low": None},
                                                       {"date": "2026-12-17", "free": 20, "shelters": 1, "low": 8.4}]
