#!/usr/bin/env python3
import os
import sys
import csv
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

for flow in matching_flows:
    flow_name = flow.get("name")
    flow_uuid = flow.get("uuid")
    job_uuids = flow.get("jobs", [])

    folder = flow_name
    os.makedirs(folder, exist_ok=True)
    print(f"\n[{flow_name}] ({flow_uuid[:8]}...) — {len(job_uuids)} jobs")

    csv_path = os.path.join(folder, "README.csv")
    with open(csv_path, "w", newline="") as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(["index", "job_name", "job_uuid", "state", "run_dir", "symlink"])

        for i, job_uuid in enumerate(job_uuids):
            job_doc = jobs_collection.find_one({"uuid": job_uuid})
            if not job_doc:
                writer.writerow([i, "NOT FOUND", job_uuid, "N/A", "N/A", "N/A"])
                continue

            run_dir = job_doc.get("run_dir", "N/A")
            job_name = job_doc.get("job", {}).get("name", "N/A")
            state = job_doc.get("state", "N/A")

            # symlink named with index + job_name + short uuid
            link_name = os.path.join(folder, f"{i:02d}_{job_name}_{job_uuid[:8]}")
            if run_dir and run_dir != "N/A":
                if not os.path.exists(link_name) and not os.path.islink(link_name):
                    os.symlink(run_dir, link_name)
                    print(f"  -> {link_name}")
                else:
                    print(f"  SKIP (exists): {link_name}")

            writer.writerow([i, job_name, job_uuid, state, run_dir, os.path.basename(link_name)])

    print(f"  README.csv written: {csv_path}")
