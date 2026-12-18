"""Compares each hand-set district point with Amazon Location's answer for its landmark. Look over anything above 3 km."""
import json
import math
from pathlib import Path

import boto3

places = boto3.client("geo-places", region_name="ap-south-1")
for d in json.loads(Path("src/data/districts.json").read_text(encoding="utf-8")):
    hit = places.geocode(QueryText=f"{d['anchor']}, Delhi, India", BiasPosition=[77.209, 28.6139], MaxResults=1)["ResultItems"]
    if not hit:
        print(f"{d['name']:12} {d['anchor']:16} not found")
        continue
    lng, lat = hit[0]["Position"]
    km = 111 * math.hypot(lat - d["lat"], (lng - d["lng"]) * math.cos(math.radians(lat)))
    print(f"{d['name']:12} {d['anchor']:16} {km:4.1f} km apart{'  <-- check' if km > 3 else ''}")
