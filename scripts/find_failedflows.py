from pymongo import MongoClient
import csv

client = MongoClient("mongodb://localhost:27017")
db = client["Materials01"]

failed_flows = db["flows"].find({"state": "FAILED"})

with open("failed_flows_rundirs.csv", "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["flow_name", "flow_uuid", "job_uuid", "run_dir"])

    for flow in failed_flows:
        flow_uuid = flow.get("uuid")
        flow_name = flow.get("name", "N/A")
        jobs_array = flow.get("jobs", [])

        for job_uuid in jobs_array:
            job_doc = db["jobs"].find_one({"uuid": job_uuid})
            if job_doc:
                run_dir = job_doc.get("run_dir", "N/A")
                writer.writerow([flow_name, flow_uuid, job_uuid, run_dir])

print("Written to failed_flows_rundirs.csv")