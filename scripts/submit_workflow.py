#!/usr/bin/env python
"""Submit a sequential relaxation workflow from the command line.

Usage:
    python scripts/submit_workflow.py POSCAR --name my_calc --resources medium
    python scripts/submit_workflow.py POSCAR --dry-run
"""

import argparse
from pathlib import Path

from pymatgen.core import Structure

from my_workflows.flows.relaxation import sequential_relax_flow
from my_workflows.utils.submission import submit_to_claix


def main():
    parser = argparse.ArgumentParser(description="Submit a relaxation workflow")
    parser.add_argument("poscar", type=Path, help="Path to POSCAR / CIF file")
    parser.add_argument("--name", default="relax", help="Flow name prefix")
    parser.add_argument(
        "--resources",
        default="medium",
        choices=["small", "medium", "large"],
        help="HPC resource preset",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print flow details without submitting",
    )
    args = parser.parse_args()

    # Load structure
    structure = Structure.from_file(str(args.poscar))
    formula = structure.composition.reduced_formula
    print(f"Structure: {formula} ({len(structure)} atoms)")

    # Create flow
    flow = sequential_relax_flow(structure, name=f"{args.name}_{formula}")
    print(f"Flow: {flow.name} with {len(flow.jobs)} jobs")

    if args.dry_run:
        for job in flow.jobs:
            print(f"  → {job.name}")
        print("\nDry run — not submitted.")
        return

    uuid = submit_to_claix(flow, resources=args.resources)
    print(f"Track with: jf flow info {uuid}")


if __name__ == "__main__":
    main()
