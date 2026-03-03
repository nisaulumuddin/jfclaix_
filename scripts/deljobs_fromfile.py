import shutil
import sys
import os

filepath = sys.argv[1]

with open(filepath, "r") as f:
    for line in f:
        run_dir = line.strip()
        if not run_dir or run_dir == "N/A" or run_dir == "None":
            continue
        if os.path.isdir(run_dir):
            shutil.rmtree(run_dir)
            print(f"Deleted: {run_dir}")
        else:
            print(f"Not found: {run_dir}")
