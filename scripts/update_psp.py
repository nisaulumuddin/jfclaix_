from pymongo import MongoClient
import sys

flow_uuid = sys.argv[1]

client = MongoClient("mongodb://localhost:27017")
db = client["Materials01"]

# get all job uuids from the flow
flow = db["flows"].find_one({"uuid": flow_uuid})
if not flow:
    print(f"Flow {flow_uuid} not found")
    sys.exit(1)

job_uuids = flow.get("jobs", [])

result = db["jobs"].update_many(
    {
        "uuid": {"$in": job_uuids},
        "exec_config.export.VASP_PSP_DIR": "/work/wz300646/copied_POTCAR"
    },
    {"$set": {"exec_config.export.VASP_PSP_DIR": "/hpcwork/wz300646/copied_POTCAR"}}
)
print(f"Modified: {result.modified_count} jobs in flow {flow_uuid[:8]}...")
