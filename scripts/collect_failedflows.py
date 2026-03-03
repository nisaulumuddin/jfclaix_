from pymongo import MongoClient
import csv
import sys
import re

client = MongoClient("mongodb://localhost:27017")
db = client["Materials01"]

# Get optional name pattern from argv, e.g. "*_POSCAR_*"
name_pattern = sys.argv[1] if len(sys.argv) > 1 else None
state_filter = sys.argv[2] if len(sys.argv) > 2 else "FAILED"

query = {"state": state_filter}
if name_pattern:
    # Convert wildcard to regex
    regex = re.escape(name_pattern).replace(r"\*", ".*").replace(r"\?", ".")
    query["name"] = {"$regex": f"^{regex}$", "$options": "i"}

failed_flows = db["flows"].find(query)

outfile = f"flows_rundirs_{name_pattern or state_filter}.csv".replace("*", "x")
with open(outfile, "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["flow_name", "flow_uuid", "job_uuid", "db_id", "run_dir", "state"])
    for flow in failed_flows:
        flow_uuid = flow.get("uuid")
        flow_name = flow.get("name", "N/A")
        jobs_array = flow.get("jobs", [])
        for job_uuid in jobs_array:
            job_doc = db["jobs"].find_one({"uuid": job_uuid})
            if job_doc:
                run_dir = job_doc.get("run_dir", "N/A")
                state = job_doc.get("state", "N/A")
                db_id = job_doc.get("db_id","N/A")
                writer.writerow([flow_name, flow_uuid, job_uuid, db_id, run_dir,state])

print(f"Written to {outfile}")
