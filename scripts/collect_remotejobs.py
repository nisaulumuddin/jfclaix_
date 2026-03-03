from pymongo import MongoClient
import csv
import sys

client = MongoClient("mongodb://localhost:27017")
db = client["Materials01"]
flow_uuid = str(sys.argv[1])
flow_doc = db["flows"].find_one({"uuid": flow_uuid})

if not flow_doc:
    print(f"No flow found with uuid: {flow_uuid}")
    sys.exit(1)

jobs_array = flow_doc.get("jobs", [])
flow_name = flow_doc.get("name", "N/A")

with open(f"jobs_{flow_uuid[:8]}.csv", "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["flow_name", "flow_uuid", "job_uuid","db_id", "state", "run_dir"])

    for job_uuid in jobs_array:
        job_doc = db["jobs"].find_one({"uuid": job_uuid, "state": {"$in": ["REMOTE_ERROR"]}})
        if job_doc:
            writer.writerow([
                flow_name,
                flow_uuid,
                job_uuid,
                job_doc.get("db_id","N/A"),
                job_doc.get("state", "N/A"),
                job_doc.get("run_dir", "N/A"),
            ])

print(f"Wrote REMOTE_ERROR jobs to jobs_{flow_uuid[:8]}.csv")
