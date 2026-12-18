"""Prints one row per data table with its source time, and writes the shelters that still need a position."""
import json
import sys
from pathlib import Path

import boto3
from boto3.dynamodb.conditions import Attr

stack = boto3.client("cloudformation").describe_stack_resources(StackName=sys.argv[1])["StackResources"]
name = {r["LogicalResourceId"]: r["PhysicalResourceId"] for r in stack}
db = boto3.resource("dynamodb")
for t in ("Snapshots", "Shelters", "GrapLog"):
    item = db.Table(name[t]).scan(Limit=1)["Items"]
    print(f"\n{t}:", json.dumps(item, default=str, ensure_ascii=False)[:600])
latest = json.loads(boto3.client("s3").get_object(Bucket=name["Bucket"], Key="derived/shelters_latest.json")["Body"].read())
print("\nEmpty beds:", latest["summary"], "read at", latest["fetchedAt"])
misses, args = [], {"FilterExpression": Attr("date").eq("META") & Attr("lat").not_exists()}
while True:
    page = db.Table(name["Shelters"]).scan(**args)
    misses += page["Items"]
    if "LastEvaluatedKey" not in page:
        break
    args["ExclusiveStartKey"] = page["LastEvaluatedKey"]
lines = [f"- {m['nsCode']}: {m['name']} ({m.get('district') or 'district unknown'})" for m in sorted(misses, key=lambda m: m["nsCode"])]
Path("docs/geocode_misses.md").write_text(
    "# Shelters without a position\n\nNeither the shelter board's page nor Amazon Location gave a position, so these are left out of "
    "calls and the map.\nTo fix one, set `lat` and `lng` on its `META` row in the Shelters table.\n\n" + ("\n".join(lines) or "None.") + "\n", encoding="utf-8")
print(f"{len(misses)} shelters have no position; listed in docs/geocode_misses.md")
