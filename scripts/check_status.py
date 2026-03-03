#!/usr/bin/env python3
import sys
import csv
import re
from pymongo import MongoClient

pattern_arg = sys.argv[1]

client = MongoClient("mongodb://localhost:27017")
db = client["Materials01"]
flows_collection = db["flows"]
jobs_collection = db["jobs"]

matching_flows = list(flows_collection.find({"name": {"$regex": pattern_arg}}))

if not matching_flows:
    print(f"No flows matching '{pattern_arg}' found.")
    sys.exit(0)

print(f"Found {len(matching_flows)} matching flows.")

safe_pattern = re.sub(r'[^\w\-]', '_', pattern_arg)
outfile = f"flow_status_{safe_pattern}.csv"

with open(outfile, "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["flow_name", "flow_uuid", "job_name", "job_uuid", "state", "run_dir"])

    for flow in matching_flows:
        flow_name = flow.get("name")
        flow_uuid = flow.get("uuid")
        job_uuids = flow.get("jobs", [])

        for job_uuid in job_uuids:
            job_doc = jobs_collection.find_one({"uuid": job_uuid})
            if not job_doc:
                writer.writerow([flow_name, flow_uuid, "NOT FOUND", job_uuid, "N/A", "N/A"])
                continue

            state = job_doc.get("state", "N/A")
            run_dir = job_doc.get("run_dir", "N/A")
            job_name = job_doc.get("job", {}).get("name", "N/A")

            writer.writerow([flow_name, flow_uuid, job_name, job_uuid, state, run_dir])

print(f"Written to {outfile}")
