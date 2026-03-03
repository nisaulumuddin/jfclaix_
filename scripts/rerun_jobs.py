import csv
import subprocess
import sys

csvfile = sys.argv[1]
mode = sys.argv[2] if len(sys.argv) > 2 else "both"  # "failed", "waiting", or "both"

batch_size = 10
failed_ids = []
waiting_ids = []

with open(csvfile, "r") as f:
    reader = csv.DictReader(f)
    for row in reader:
        if row["state"] == "FAILED":
            failed_ids.append(row["db_id"])
        elif row["state"] == "WAITING":
            waiting_ids.append(row["db_id"])

print(f"Found {len(failed_ids)} FAILED, {len(waiting_ids)} WAITING jobs")

targets = []
if mode in ("failed", "both"):
    targets.append(("FAILED", failed_ids, []))
if mode in ("waiting", "both"):
    targets.append(("WAITING", waiting_ids, ["--force"]))

for label, ids, extra_args in targets:
    print(f"\nProcessing {len(ids)} {label} jobs...")
    for i in range(0, len(ids), batch_size):
        batch = ids[i:i+batch_size]
        cmd = ["jf", "job", "rerun"] + extra_args
        for did in batch:
            cmd.extend(["-did", did])
        print(' '.join(cmd))
        result = subprocess.run(cmd, capture_output=True, text=True)
        print(result.stdout.strip())
