from pymongo import MongoClient
import sys

client = MongoClient("mongodb://localhost:27017")
db = client["Materials01"]
flow_uuid = str(sys.argv[1])

flow_doc = db["flows"].find_one({"uuid": flow_uuid})
if not flow_doc:
    print(f"No flow found with uuid: {flow_uuid}")
    sys.exit(1)

jobs_array = flow_doc.get("jobs", [])

with open(f"run_dirs_{flow_uuid[:8]}.txt", "w") as f:
    for job_uuid in jobs_array:
        job_doc = db["jobs"].find_one({"uuid": job_uuid, "state": {"$in": ["REMOTE_ERROR"]} })
        if job_doc:
            run_dir = job_doc.get("run_dir", "N/A")
            f.write(f"{run_dir}\n")

print(f"Wrote REMOTE_ERROR run_dirs with flow uuid {flow_uuid} to run_dirs_{flow_uuid[:8]}.txt")

