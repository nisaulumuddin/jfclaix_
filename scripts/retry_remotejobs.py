import csv
import subprocess
import sys

csvfile = sys.argv[1]
batch_size = 10

failed_ids = []
waiting_ids = []

with open(csvfile, "r") as f:
    reader = csv.DictReader(f)
    for row in reader:
        if row["state"] == "REMOTE_ERROR":
            failed_ids.append(row["db_id"])

print(f"Found {len(failed_ids)} REMOTE_ERROR")

for label, ids, extra_args in [("REMOTE_ERROR", failed_ids, [])]:
    for i in range(0, len(ids), batch_size):
        batch = ids[i:i+batch_size]
        cmd = ["jf", "job", "retry"] + extra_args
        for did in batch:
            cmd.extend(["-did", did])
        print(' '.join(cmd))
        result = subprocess.run(cmd, capture_output=True, text=True)
        print(result.stdout.strip())
