"""Registers the first allowlisted number (your own) in all four roles, so every call can be tried. Usage: add_self.py [stack] [district]"""
import hashlib
import hmac
import json
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import boto3

stack, where = (sys.argv[1:] + ["sardi-saathi", "central"][len(sys.argv) - 1:])[:2]
ssm = boto3.client("ssm", region_name="ap-south-1")
read = lambda n: ssm.get_parameter(Name=f"/sardi/{n}", WithDecryption=True)["Parameter"]["Value"].strip()
phone, token = read("allowed_numbers").split(",")[0].strip(), read("admin_token")
name = boto3.client("cloudformation", region_name="ap-south-1").describe_stack_resource(
    StackName=stack, LogicalResourceId="People")["StackResourceDetail"]["PhysicalResourceId"]
place = next(d for d in json.loads(Path("src/data/districts.json").read_text(encoding="utf-8")) if d["id"] == where)
now = datetime.now(timezone(timedelta(hours=5, minutes=30))).isoformat(timespec="seconds")
for role in ("dadi", "bed", "helper", "grap"):
    item = {"personId": hmac.new(token.encode(), f"{role}:{phone}".encode(), hashlib.sha256).hexdigest()[:20], "role": role, "name": "Me",
            "phone": phone, "language": "hi", "district": where, "lat": Decimal(str(place["lat"])), "lng": Decimal(str(place["lng"])),
            "active": True, "consentAt": now, "consentBy": "self"}
    if role == "dadi":
        item["viewKey"] = hmac.new(token.encode(), f"view:{phone}".encode(), hashlib.sha256).hexdigest()[:24]
        print(f"Family page: #/family/{item['personId']}.{item['viewKey']}", file=sys.stderr)
    if role == "bed":
        item["group"] = "any"
    if role == "grap":
        item.update(vehicle={"fuel": "diesel", "bsNorm": 4}, childClass="4")
    boto3.resource("dynamodb", region_name="ap-south-1").Table(name).put_item(Item=item)
    print(item["personId"], role)
