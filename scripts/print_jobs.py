from pymongo import MongoClient
import sys

# provide the uuid of flow as argv1 

# Connect to MongoDB
client = MongoClient("mongodb://localhost:27017")  # adjust connection string

# Databases
db = client["Materials01"]  # adjust name

# Your flow UUID
flow_uuid = str(sys.argv[1])

# Step 1: Get the flow document and its jobs array
flow_doc = db["flows"].find_one({"uuid": flow_uuid})

if not flow_doc:
    print(f"No flow found with uuid: {flow_uuid}")
else:
    jobs_array = flow_doc.get("jobs", [])
    print(f"Found {len(jobs_array)} jobs in flow\n")

    # Step 2: For each job UUID, get the run_dir from jobs collection
    for job_uuid in jobs_array:
        job_doc = db["jobs"].find_one({"uuid": job_uuid})
        if job_doc:
            run_dir = job_doc.get("run_dir", "N/A")
            state = job_doc.get("state","N/A")

            print(f"Job UUID: {job_uuid}")
            print(f"  run_dir: {run_dir}")
            print(f"  state: {state}\n")
        else:
            print(f"Job UUID: {job_uuid} — not found in jobs DB\n")
