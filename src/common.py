"""Shared helpers: time, storage, secrets, HTTP, masking, alerts."""
import json
import logging
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

import boto3
from boto3.dynamodb.conditions import Key
from botocore.config import Config

IST = timezone(timedelta(hours=5, minutes=30))
REGION = os.environ.get("AWS_REGION", "ap-south-1")
USER_AGENT = "SardiSaathi/1.0 (student hackathon project; github.com/GamerxD01/sardi-saathi)"
log = logging.getLogger("sardi")
log.setLevel(logging.INFO)

PHONE_RE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)")


def now():
    return datetime.now(IST)


def iso(dt=None):
    return (dt or now()).isoformat(timespec="seconds")


def day(offset=0, base=None):
    return ((base or now()) + timedelta(days=offset)).date().isoformat()


def age_hours(stamp):
    return (now() - datetime.fromisoformat(stamp)).total_seconds() / 3600


def mask(phone):
    return "••••••••" + str(phone)[-2:] if phone else "none"


def scrub(text):
    return PHONE_RE.sub(lambda m: mask(m.group(0)), str(text))


def event_log(step, **fields):
    """One JSON line per step, with any phone number masked."""
    log.info(scrub(json.dumps({"step": step, **fields}, ensure_ascii=False, default=str)))


# ---------- AWS clients ----------
@lru_cache(maxsize=None)
def client(name):
    # The script writer can take over a minute. boto3 would give up at 60 seconds and start it again.
    slow = Config(read_timeout=130, retries={"total_max_attempts": 1}) if name == "lambda" else None
    return boto3.client(name, region_name=REGION, config=slow)


@lru_cache(maxsize=None)
def table(name):
    return boto3.resource("dynamodb", region_name=REGION).Table(os.environ[f"{name.upper()}_TABLE"])


def to_db(value):
    """DynamoDB wants Decimal, never float, and no None keys."""
    return json.loads(json.dumps(value, default=str), parse_float=Decimal)


def from_db(value):
    if isinstance(value, list):
        return [from_db(v) for v in value]
    if isinstance(value, dict):
        return {k: from_db(v) for k, v in value.items()}
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    return value


def put(name, item):
    table(name).put_item(Item=to_db({k: v for k, v in item.items() if v is not None}))


def get(name, key):
    return from_db(table(name).get_item(Key=key).get("Item"))


def query(name, pk, value, **kw):
    out, args = [], {"KeyConditionExpression": Key(pk).eq(value), **kw}
    while True:
        page = table(name).query(**args)
        out += page["Items"]
        if "Limit" in args or "LastEvaluatedKey" not in page:
            return from_db(out)
        args["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def scan(name, **kw):
    out, args = [], dict(kw)
    while True:
        page = table(name).scan(**args)
        out += page["Items"]
        if "LastEvaluatedKey" not in page:
            return from_db(out)
        args["ExclusiveStartKey"] = page["LastEvaluatedKey"]


# ---------- S3 ----------
def s3_put(key, body, content_type="application/json"):
    body = body if isinstance(body, bytes) else body.encode("utf-8")
    client("s3").put_object(Bucket=os.environ["BUCKET"], Key=key, Body=body, ContentType=content_type)


def s3_json(key):
    try:
        return json.loads(client("s3").get_object(Bucket=os.environ["BUCKET"], Key=key)["Body"].read())
    except client("s3").exceptions.NoSuchKey:
        return None


# ---------- SSM ----------
_params = {}


def param(name, default=None, ttl=60):
    """Read /sardi/<name>, cached for a minute so a switch takes effect quickly."""
    hit = _params.get(name)
    if hit and time.time() - hit[0] < ttl:
        return hit[1]
    try:
        value = client("ssm").get_parameter(Name=f"/sardi/{name}", WithDecryption=True)["Parameter"]["Value"].strip()
    except client("ssm").exceptions.ParameterNotFound:
        value = default
    _params[name] = (time.time(), value)
    return value


def dry_run():
    """Anything except an explicit 'false' means: do not place real calls."""
    return (param("dry_run", "true", ttl=5) or "true").lower() != "false"


def test_calls_on():
    """Its own switch for the site's test-call button, so people can try a call while the daily calls stay dry."""
    return (param("test_calls", "false", ttl=5) or "false").lower() == "true"


def allowed_numbers():
    raw = param("allowed_numbers", "", ttl=5) or ""
    return {normalise_phone(p) for p in re.split(r"[,\s]+", raw) if normalise_phone(p)}


def normalise_phone(raw):
    digits = re.sub(r"\D", "", str(raw or ""))
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return f"+91{digits}" if re.fullmatch(r"[6-9]\d{9}", digits) else None


# ---------- HTTP ----------
def fetch(url, headers=None, timeout=25, tries=2):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as res:
                return res.read().decode("utf-8", "replace")
        except (urllib.error.URLError, TimeoutError) as err:
            retryable = not isinstance(err, urllib.error.HTTPError) or err.code >= 500 or err.code == 429
            if attempt + 1 == tries or not retryable:
                raise
            time.sleep(2)


def fetch_json(url, **kw):
    return json.loads(fetch(url, **kw))


# ---------- alerts ----------
def alert(subject, message):
    event_log("alert", subject=subject, message=message)
    try:
        client("sns").publish(TopicArn=os.environ["ALERT_TOPIC"], Subject=scrub(subject)[:99], Message=scrub(message))
    except Exception as err:  # an alert must never break the job it reports on
        event_log("alert_failed", error=str(err))


# ---------- static data ----------
DATA = Path(__file__).parent / "data"


@lru_cache(maxsize=None)
def data_file(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def districts():
    return data_file("districts.json")


def district(district_id):
    return next((d for d in districts() if d["id"] == district_id), None)


def district_id(name):
    slug = re.sub(r"[^a-z]+", "-", str(name or "").lower()).strip("-")
    slug = {"northeast": "north-east", "northwest": "north-west", "southeast": "south-east",
            "southwest": "south-west", "newdelhi": "new-delhi"}.get(slug.replace("-", ""), slug)
    return slug if district(slug) else None
