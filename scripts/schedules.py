"""Turns every daily schedule on or off. Usage: schedules.py pause|resume [stack]"""
import sys

import boto3

state = {"pause": "DISABLED", "resume": "ENABLED"}[sys.argv[1]]
group = f"{sys.argv[2] if len(sys.argv) > 2 else 'sardi-saathi'}-daily"
s = boto3.client("scheduler", region_name="ap-south-1")
KEEP = ("Name", "GroupName", "ScheduleExpression", "ScheduleExpressionTimezone", "FlexibleTimeWindow", "Target", "Description")
for page in s.get_paginator("list_schedules").paginate(GroupName=group):
    for item in page["Schedules"]:
        full = s.get_schedule(Name=item["Name"], GroupName=group)
        s.update_schedule(**{k: full[k] for k in KEEP if k in full}, State=state)
        print(f"{item['Name']}: {state.lower()}")
