import json
import os
import sys
from datetime import datetime
from pathlib import Path

import boto3
import pytest
from moto import mock_aws

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))
TABLES = {"people": ("personId",), "snapshots": ("districtDate", "sourceTime"), "shelters": ("nsCode", "date"),
          "graplog": ("date",), "calls": ("personId", "startedAt"), "rounds": ("dateDistrict", "helperId")}
os.environ.update(AWS_DEFAULT_REGION="ap-south-1", AWS_REGION="ap-south-1", AWS_ACCESS_KEY_ID="test", AWS_SECRET_ACCESS_KEY="test",
                  BUCKET="test-bucket", MODEL_ID="global.amazon.nova-2-lite-v1:0", BACKUP_MODEL_IDS="nvidia/nemotron-3-ultra-550b-a55b,nvidia/nemotron-3.5-super-vl-120b-a12b", COLD_MARK="8", FOG_MARK_M="500",
                  PUBLIC_URL="https://api.example.com", BRAIN_FUNCTION="brain", DIALLER_ARN="arn:dialler", SCHEDULE_GROUP="one-off",
                  SCHEDULER_ROLE_ARN="arn:role", ALERT_TOPIC="arn:aws:sns:ap-south-1:123456789012:alerts",
                  **{f"{t.upper()}_TABLE": t for t in TABLES})
os.environ.pop("AWS_CA_BUNDLE", None)
import brain as _brain  # noqa: E402

ASK_AGENT = _brain.ask_agent
FIXTURES = Path(__file__).parent / "fixtures"
CAPTURED = "2026-12-18"


def fixture(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


def fixture_json(name):
    return json.loads(fixture(name))


@pytest.fixture
def captured_now(monkeypatch):
    """Freeze our clock at the moment the fixtures were recorded."""
    import common
    import facts
    import grap
    import readers
    at = datetime(2026, 12, 18, 23, 40, tzinfo=common.IST)
    for module in (common, readers):
        monkeypatch.setattr(module, "now", lambda: at)
    assert facts and grap
    return at


@pytest.fixture
def aws(captured_now):
    import common
    with mock_aws():
        common.client.cache_clear()
        common.table.cache_clear()
        common._params.clear()
        db = boto3.client("dynamodb", region_name="ap-south-1")
        for name, keys in TABLES.items():
            attrs = list(keys) + (["callId", "day"] if name == "calls" else [])
            extra = {"GlobalSecondaryIndexes": [
                {"IndexName": "byCallId", "KeySchema": [{"AttributeName": "callId", "KeyType": "HASH"}], "Projection": {"ProjectionType": "ALL"}},
                {"IndexName": "byDay", "KeySchema": [{"AttributeName": "day", "KeyType": "HASH"}, {"AttributeName": "startedAt", "KeyType": "RANGE"}],
                 "Projection": {"ProjectionType": "ALL"}}]} if name == "calls" else {}
            db.create_table(TableName=name, BillingMode="PAY_PER_REQUEST",
                            AttributeDefinitions=[{"AttributeName": a, "AttributeType": "S"} for a in attrs],
                            KeySchema=[{"AttributeName": k, "KeyType": t} for k, t in zip(keys, ("HASH", "RANGE"), strict=False)], **extra)
        boto3.client("s3", region_name="ap-south-1").create_bucket(
            Bucket="test-bucket", CreateBucketConfiguration={"LocationConstraint": "ap-south-1"})
        boto3.client("sns", region_name="ap-south-1").create_topic(Name="alerts")
        yield
        common.client.cache_clear()
        common.table.cache_clear()
        common._params.clear()


@pytest.fixture
def loaded(aws, monkeypatch):
    """Every table filled by running the real readers over the recorded responses."""
    import grap
    import readers

    def fake_fetch(url, **kw):
        if "ns-detail" in url:
            n = url.split("=")[-1]
            return fixture(f"shelter_detail_{n}_2026-12-18.html")
        return fixture("shelter_report_2026-12-18.html" if "shelterboard" in url else "pib_releases_2026-12-18.html")
    monkeypatch.setattr(readers, "fetch", fake_fetch)
    monkeypatch.setattr(readers, "fetch_json", lambda url, **kw: fixture_json(
        "open_meteo_air_2026-12-18.json" if "air-quality" in url else "open_meteo_weather_2026-12-18.json"))
    monkeypatch.setattr(readers, "nova_reads", readers.parse_title)
    readers.weather()
    readers.air()
    readers.shelters()
    readers.grap_stage()
    grap.forecast()
    return readers


@pytest.fixture
def real_agent(monkeypatch):
    """Undo the stand-in that the call tests put in front of the agent."""
    import brain
    monkeypatch.setattr(brain, "ask_agent", ASK_AGENT)
