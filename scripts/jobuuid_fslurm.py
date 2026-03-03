from jobflow_remote import get_jobstore
from pymongo import MongoClient
import sys

# Connect to your jobflow DB
client = MongoClient("mongodb://localhost:27017")
db = client["Materials01"]  # adjust name
jobs_collection = db["jobs"]

# Find jobs that have a specific SLURM job ID
slurm_id = sys.argv[1]  # example: one of your running jobs
job = jobs_collection.find_one({"remote.process_id": slurm_id})
if job:
    print(f"Flow: {job.get('job', {}).get('name')}")
    print(f"Flow UUID: {job.get('flow_uuid')}")
    print(f"Job UUID: {job.get('uuid')}")
    print(f"run_dir: {job.get('run_dir')}")
