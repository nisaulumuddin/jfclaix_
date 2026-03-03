from pymongo import MongoClient
import json
from pathlib import Path
import shutil
import os

# Create main output directory
output_base = Path('./job_outputs')
output_base.mkdir(exist_ok=True)

# Connect to MongoDB
client = MongoClient('mongodb://localhost:27017/')
db = client['Materials01']  # replace with your DB name

# Get the flow and job UUIDs
flow_uuid = "240aebe5-7b2c-43b2-a817-489622b8ed0d"

folder_path = f"flow_{flow_uuid}"
flow_path = output_base / folder_path
flow_path.mkdir(exist_ok=True)

flow = db.flows.find_one({"uuid": flow_uuid})
job_uuids = flow['jobs']

print(f"Found {len(job_uuids)} jobs in flow")

count = 0
# Get all jobs and their remote_job_data
for job_uuid in job_uuids:
    job = db.jobs.find_one({"uuid": job_uuid})
    
    # Save each job's remote_job_data to individual file
    run_dir = job['run_dir']
    json_path = Path(run_dir) / 'remote_job_data.json'
    print(json_path)
    # Read the file
    if json_path.exists():
        # Just copy the file directly instead of loading/dumping
        filename = f"{count}_{job_uuid}_remote_job_data.json"
        job_path = flow_path / filename
        shutil.copy(json_path, job_path)
        
        with open(json_path, 'r') as f:
            data = json.load(f)
            
        # Get the structure (it's in the first element of the array)
        output = data[0]['output']
        structure = output['structure']
        lattice = structure['lattice']
        
        incar = data[0]['output']['input']['incar']
        isif = incar.get('ISIF')
        potim = incar.get('POTIM')
        kpoints = output['input']['kpoints']
        mesh = kpoints['kpoints'][0]
        nkpts = output['input']['nkpoints']   
        # Extract just key info
        summary = {
            'uuid': job_uuid,
            'name': job.get('name'),
            'state': job.get('state'),
            'formula': data[0]['output']['formula_pretty'] if data else None,
            'energy': data[0]['output'].get('energy_per_atom') if data else None,
            'completed_at': data[0]['output'].get('completed_at') if data else None,
            'ISIF':isif,
            'POTIM':potim,
            'lattice': lattice,
            'kpoints':kpoints,
            'mesh':mesh,
            'nkpts':nkpts,
        }
        
        filename = f"{count}_{job_uuid[:8]}_summary.json"
        summary_path = flow_path / filename
        with open(summary_path, 'w') as f:
            json.dump(summary, f, indent=2)
        
        print(f"Copied: {filename}")
        print(f"  Name: {job.get('name')}")
        print(f"  State: {job.get('state')}")
        print(f"  Size: {json_path.stat().st_size / 1024:.1f} KB")
    else:
        print(f"✗ Missing: {json_path}")
    
    count+=1
    
