# Tutorial: Building Your Own Jobflow-Remote Workflows

This tutorial walks you through creating custom Jobs, Flows, and utility scripts
for your computational materials science research.

---

## Table of Contents

1. [Key Concepts](#1-key-concepts)
2. [Creating Custom Jobs](#2-creating-custom-jobs)
3. [Creating Custom Flows](#3-creating-custom-flows)
4. [Writing Utility Functions](#4-writing-utility-functions)
5. [HPC Configuration & Submission](#5-hpc-configuration--submission)
6. [Querying Results](#6-querying-results)
7. [Best Practices](#7-best-practices)

---

## 1. Key Concepts

### Job vs Flow

- **Job**: A single computational task (e.g., one VASP relaxation). Created with `@job` decorator or using atomate2 Makers.
- **Flow**: A collection of Jobs that run together, potentially with dependencies between them. Created with `Flow([job1, job2, ...])`.
- **Maker**: A factory class (from atomate2) that creates Jobs with preconfigured settings (e.g., `RelaxMaker`, `StaticMaker`).

### How Output References Work

Jobs communicate through **output references**. When you write `job2 = StaticMaker().make(job1.output.structure)`, jobflow doesn't run job1 immediately — it creates a *reference* that gets resolved at runtime.

```python
# This does NOT run job1 — it creates a reference
relax_job = RelaxMaker().make(structure)

# This tells jobflow: "when relax_job finishes, pass its output structure here"
static_job = StaticMaker().make(relax_job.output.structure)

# The Flow knows the dependency order automatically
flow = Flow([relax_job, static_job])
```

---

## 2. Creating Custom Jobs

### 2.1 Simple Custom Job with `@job` Decorator

The `@job` decorator turns any function into a jobflow Job:

```python
# src/my_workflows/jobs/substitution.py

from jobflow import job, Flow
from pymatgen.core import Structure, Element
import copy

@job
def substitute_elements(
    structure: Structure,
    substitution_map: dict,
    name: str = "substituted"
) -> Structure:
    """Substitute elements in a structure.
    
    Args:
        structure: Input pymatgen Structure
        substitution_map: e.g., {"Fe": "Co", "Ta": "Nb"}
        name: Label for the output
    
    Returns:
        Modified Structure with substituted elements
    """
    new_struct = copy.deepcopy(structure)
    for old_el, new_el in substitution_map.items():
        new_struct.replace_species({old_el: new_el})
    return new_struct
```

### 2.2 Job That Returns Multiple Outputs

Use a dataclass or dictionary to return structured outputs:

```python
from jobflow import job
from dataclasses import dataclass

@dataclass
class FormationEnergyResult:
    formation_energy_per_atom: float
    energy_above_hull: float
    is_stable: bool

@job
def compute_formation_energy(
    total_energy: float,
    composition: dict,
    reference_energies: dict,
    n_atoms: int,
) -> FormationEnergyResult:
    """Compute formation energy from DFT total energy and elemental references."""
    ref_energy_sum = sum(
        reference_energies[el] * count 
        for el, count in composition.items()
    )
    e_form = (total_energy - ref_energy_sum) / n_atoms
    
    return FormationEnergyResult(
        formation_energy_per_atom=e_form,
        energy_above_hull=0.0,  # placeholder
        is_stable=e_form < 0.0
    )
```

### 2.3 Job That Generates More Jobs (Dynamic Workflows)

A powerful pattern — a job that returns a `Flow` or list of jobs based on runtime results:

```python
from jobflow import job, Flow
from atomate2.vasp.jobs.core import RelaxMaker, StaticMaker

@job
def converge_relaxation(
    structure: Structure,
    max_iterations: int = 5,
    energy_tol: float = 0.001,
    prev_energy: float = None,
    iteration: int = 0,
) -> Flow:
    """Cyclically relax until energy converges."""
    relax = RelaxMaker(name=f"relax_iter_{iteration}").make(structure)
    
    # After this relaxation, check convergence and maybe do another
    check = check_and_resubmit(
        structure=relax.output.structure,
        energy=relax.output.output.energy,
        prev_energy=prev_energy,
        energy_tol=energy_tol,
        max_iterations=max_iterations,
        iteration=iteration + 1,
    )
    
    return Flow([relax, check], name=f"converge_iter_{iteration}")


@job
def check_and_resubmit(structure, energy, prev_energy, energy_tol, max_iterations, iteration):
    """Check convergence; if not converged, create another relaxation."""
    if prev_energy is not None and abs(energy - prev_energy) < energy_tol:
        # Converged — return final static
        return StaticMaker(name="final_static").make(structure)
    
    if iteration >= max_iterations:
        # Max iterations reached — return static anyway
        return StaticMaker(name="final_static_max_iter").make(structure)
    
    # Not converged — do another cycle
    return converge_relaxation(
        structure=structure,
        max_iterations=max_iterations,
        energy_tol=energy_tol,
        prev_energy=energy,
        iteration=iteration,
    )
```

---

## 3. Creating Custom Flows

### 3.1 Basic Sequential Flow Function

```python
# src/my_workflows/flows/relaxation.py

from jobflow import Flow
from atomate2.vasp.jobs.core import RelaxMaker, StaticMaker
from atomate2.vasp.sets.core import RelaxSetGenerator, StaticSetGenerator
from pymatgen.core import Structure
from my_workflows.configs.hpc import get_incar_settings


def sequential_relax_flow(
    structure: Structure,
    name: str = "sequential_relax",
    kppa: int = 1000,
) -> Flow:
    """Two-step relaxation (volume → position) followed by static calculation.
    
    Args:
        structure: Input structure
        name: Flow name for tracking
        kppa: k-points per atom density
    
    Returns:
        Flow with [vol_relax, posn_relax, static]
    """
    vol_incar = get_incar_settings("volume_relax")
    posn_incar = get_incar_settings("position_relax")
    
    vol_relax = RelaxMaker(
        name=f"{name}_vol_relax",
        input_set_generator=RelaxSetGenerator(
            user_incar_settings=vol_incar,
            user_kpoints_settings={"reciprocal_density": kppa},
        )
    ).make(structure)
    
    posn_relax = RelaxMaker(
        name=f"{name}_posn_relax",
        input_set_generator=RelaxSetGenerator(
            user_incar_settings=posn_incar,
            user_kpoints_settings={"reciprocal_density": kppa},
        )
    ).make(vol_relax.output.structure)
    
    static = StaticMaker(
        name=f"{name}_static",
    ).make(posn_relax.output.structure)
    
    return Flow(
        [vol_relax, posn_relax, static],
        name=name,
        output=static.output,
    )
```

### 3.2 Parallel Variants Flow

```python
# src/my_workflows/flows/hea.py

from jobflow import Flow
from atomate2.vasp.jobs.core import RelaxMaker
from atomate2.vasp.sets.core import RelaxSetGenerator
from pymatgen.core import Structure
from itertools import permutations
import copy


def hea_permutation_flow(
    reference_structure: Structure,
    elements: list[str],
    target_sites: list[int],
    name: str = "hea_permutations",
    kppa: int = 1000,
) -> Flow:
    """Create parallel relaxation jobs for all element permutations on target sites.
    
    Args:
        reference_structure: Base structure with sites to substitute
        elements: List of elements to permute, e.g. ["Co", "Cr", "Fe", "Ni"]
        target_sites: Indices of sites to substitute
        name: Flow name
        kppa: k-points per atom
    
    Returns:
        Flow with parallel relaxation jobs for each permutation
    """
    jobs = []
    
    for perm in permutations(elements, len(target_sites)):
        struct = copy.deepcopy(reference_structure)
        label_parts = []
        
        for site_idx, element in zip(target_sites, perm):
            struct[site_idx] = element
            label_parts.append(f"{element}@{site_idx}")
        
        perm_label = "_".join(label_parts)
        
        relax = RelaxMaker(
            name=f"{name}_{perm_label}",
            input_set_generator=RelaxSetGenerator(
                user_incar_settings={
                    "ENCUT": 550, "EDIFF": 1e-7,
                    "ISIF": 3, "NSW": 100,
                },
                user_kpoints_settings={"reciprocal_density": kppa},
            )
        ).make(struct)
        
        jobs.append(relax)
    
    return Flow(jobs, name=name)


def two_stage_hea_flow(
    reference_structure: Structure,
    variant_structures: list[Structure],
    variant_labels: list[str],
    name: str = "two_stage_hea",
) -> Flow:
    """Stage 1: Relax reference. Stage 2: Parallel relax all variants.
    
    This is the optimal pattern for reference + variant calculations.
    """
    from my_workflows.flows.relaxation import sequential_relax_flow
    
    # Stage 1: Reference relaxation
    ref_flow = sequential_relax_flow(
        reference_structure,
        name=f"{name}_reference",
    )
    
    # Stage 2: Parallel variant relaxations
    # Note: These don't depend on ref_flow output in this example,
    # but you could connect them with ref_flow.output if needed
    variant_jobs = []
    for struct, label in zip(variant_structures, variant_labels):
        relax = RelaxMaker(name=f"{name}_{label}").make(struct)
        variant_jobs.append(relax)
    
    variant_flow = Flow(variant_jobs, name=f"{name}_variants")
    
    return Flow([ref_flow, variant_flow], name=name)
```

### 3.3 Full Characterization Flow

```python
# src/my_workflows/flows/characterization.py

from jobflow import Flow
from atomate2.vasp.jobs.core import RelaxMaker, StaticMaker
from atomate2.vasp.flows.elastic import ElasticMaker
from atomate2.lobster.flows import LobsterMaker
from pymatgen.core import Structure
from my_workflows.flows.relaxation import sequential_relax_flow


def full_characterization_flow(
    structure: Structure,
    name: str = "full_characterization",
    include_elastic: bool = True,
    include_lobster: bool = True,
) -> Flow:
    """Relax → Static → Parallel (Elastic + LOBSTER).
    
    Args:
        structure: Input structure
        name: Flow name
        include_elastic: Whether to include elastic tensor calc
        include_lobster: Whether to include LOBSTER bonding analysis
    
    Returns:
        Flow with complete characterization
    """
    # Sequential relaxation + static
    relax_flow = sequential_relax_flow(structure, name=f"{name}_relax")
    
    # Property calculations (run in parallel after relaxation)
    property_jobs = []
    
    if include_elastic:
        elastic = ElasticMaker(
            name=f"{name}_elastic",
            bulk_relax_maker=None,  # already relaxed
        ).make(relax_flow.output.structure)
        property_jobs.append(elastic)
    
    if include_lobster:
        lobster = LobsterMaker(
            name=f"{name}_lobster",
            delete_wavecars=True,
            user_lobsterin_settings={
                "COHPstartEnergy": -15.0,
                "COHPendEnergy": 5.0,
                "basisSet": "pbeVaspFit2015",
            }
        ).make(relax_flow.output.structure)
        property_jobs.append(lobster)
    
    all_steps = [relax_flow] + property_jobs
    
    return Flow(all_steps, name=name)
```

---

## 4. Writing Utility Functions

### 4.1 Structure Utilities

```python
# src/my_workflows/utils/structures.py

from pymatgen.core import Structure, Element
from pathlib import Path
import copy


def load_reference_structure(filepath: str | Path) -> Structure:
    """Load a structure from a POSCAR/CIF file with validation."""
    struct = Structure.from_file(str(filepath))
    print(f"Loaded: {struct.composition.reduced_formula}")
    print(f"  Sites: {len(struct)}, Space group: {struct.get_space_group_info()[0]}")
    return struct


def substitute_by_atomic_weight(
    structure: Structure,
    site_index: int,
    element: str,
) -> Structure:
    """Substitute an element at a given site, sorting by atomic weight convention."""
    new_struct = copy.deepcopy(structure)
    new_struct[site_index] = element
    return new_struct


def generate_sqs_variants(
    structure: Structure,
    sublattice_elements: dict[int, list[str]],
    n_structures: int = 10,
) -> list[Structure]:
    """Generate SQS structures for given sublattice occupancies.
    
    Args:
        structure: Parent structure
        sublattice_elements: {site_index: [possible_elements]}
        n_structures: Number of SQS structures to generate
    
    Returns:
        List of SQS structures
    """
    # Placeholder — integrate with ATAT or icet for real SQS generation
    raise NotImplementedError("Integrate with your preferred SQS generator")


def batch_load_structures(directory: str | Path, pattern: str = "POSCAR*") -> dict[str, Structure]:
    """Load all structures from a directory matching a pattern."""
    structures = {}
    for filepath in sorted(Path(directory).glob(pattern)):
        struct = Structure.from_file(str(filepath))
        structures[filepath.stem] = struct
    print(f"Loaded {len(structures)} structures from {directory}")
    return structures
```

### 4.2 INCAR Template Management

```python
# src/my_workflows/utils/incar.py

"""Centralized INCAR settings management.

Keep all your INCAR presets here so they're versioned and consistent.
"""

# Base settings shared across most calculations
_BASE_INCAR = {
    "NPAR": 16,
    "ENCUT": 550,
    "PREC": "Accurate",
    "LASPH": True,
    "GGA": "PE",
    "LORBIT": 10,
    "NELM": 200,
    "LREAL": "Auto",
}

# Named presets
INCAR_PRESETS = {
    "position_relax": {
        **_BASE_INCAR,
        "ISPIN": 1,
        "SIGMA": 0.005,
        "ISMEAR": 1,
        "EDIFF": 1e-7,
        "EDIFFG": -0.001,
        "ISIF": 2,
        "IBRION": 2,
        "POTIM": 0.1,
        "NSW": 100,
    },
    "volume_relax": {
        **_BASE_INCAR,
        "ISPIN": 1,
        "SIGMA": 0.005,
        "ISMEAR": 1,
        "EDIFF": 1e-7,
        "EDIFFG": -0.001,
        "ISIF": 3,
        "IBRION": 2,
        "POTIM": 0.2,
        "NSW": 100,
    },
    "static": {
        **_BASE_INCAR,
        "ISPIN": 1,
        "SIGMA": 0.005,
        "ISMEAR": -5,
        "EDIFF": 1e-8,
        "NSW": 0,
        "IBRION": -1,
    },
    "magnetic_relax": {
        **_BASE_INCAR,
        "ISPIN": 2,
        "SIGMA": 0.05,
        "ISMEAR": 1,
        "EDIFF": 1e-6,
        "EDIFFG": -0.01,
        "ISIF": 3,
        "IBRION": 2,
        "NSW": 100,
    },
}


def get_incar_settings(preset: str, overrides: dict = None) -> dict:
    """Get INCAR settings by preset name with optional overrides.
    
    Args:
        preset: One of 'position_relax', 'volume_relax', 'static', 'magnetic_relax'
        overrides: Additional settings to override defaults
    
    Returns:
        Complete INCAR settings dictionary
    
    Example:
        settings = get_incar_settings("volume_relax", {"ENCUT": 600, "ISPIN": 2})
    """
    if preset not in INCAR_PRESETS:
        available = ", ".join(INCAR_PRESETS.keys())
        raise ValueError(f"Unknown preset '{preset}'. Available: {available}")
    
    settings = INCAR_PRESETS[preset].copy()
    if overrides:
        settings.update(overrides)
    return settings
```

### 4.3 HPC Submission Helpers

```python
# src/my_workflows/utils/submission.py

from jobflow import Flow
from jobflow_remote import submit_flow
from qtoolkit import QResources


# === Resource Presets ===

RESOURCE_PRESETS = {
    "small": QResources(
        job_name="small_calc",
        account="p0020330",
        nodes=2,
        processes_per_node=48,
        time_limit=7200,  # 2 hours
    ),
    "medium": QResources(
        job_name="medium_calc",
        account="p0020330",
        nodes=4,
        processes_per_node=48,
        time_limit=28800,  # 8 hours
    ),
    "large": QResources(
        job_name="large_calc",
        account="p0020330",
        nodes=8,
        processes_per_node=48,
        time_limit=86400,  # 24 hours
    ),
}


DEFAULT_EXEC_CONFIG = "vasp_5.4.4_cecam"


def submit_to_claix(
    flow: Flow,
    project: str = "example_tutorial",
    worker: str = "example_worker",
    resources: str | QResources = "medium",
    exec_config: str | dict = DEFAULT_EXEC_CONFIG,
    max_failures: int = 3,
) -> str:
    """Submit a flow to the CLAIX HPC cluster.
    
    Args:
        flow: The jobflow Flow to submit
        project: jobflow-remote project name
        worker: jobflow-remote worker name
        resources: Preset name ('small', 'medium', 'large') or QResources object
        exec_config: Named exec config or dict
        max_failures: Maximum retry attempts per job
    
    Returns:
        Flow UUID string
    
    Example:
        uuid = submit_to_claix(flow, resources="large")
        print(f"Submitted: {uuid}")
    """
    if isinstance(resources, str):
        if resources not in RESOURCE_PRESETS:
            available = ", ".join(RESOURCE_PRESETS.keys())
            raise ValueError(f"Unknown preset '{resources}'. Available: {available}")
        resources = RESOURCE_PRESETS[resources]
    
    flow_uuid = submit_flow(
        flow,
        project=project,
        worker=worker,
        resources=resources,
        exec_config=exec_config,
    )
    
    print(f"✓ Submitted flow '{flow.name}' → UUID: {flow_uuid}")
    return flow_uuid


def submit_batch(
    flows: list[Flow],
    project: str = "example_tutorial",
    resources: str = "medium",
    dry_run: bool = False,
) -> list[str]:
    """Submit multiple flows with a summary.
    
    Args:
        flows: List of flows to submit
        project: Project name
        resources: Resource preset
        dry_run: If True, print what would be submitted without actually submitting
    
    Returns:
        List of flow UUIDs
    """
    print(f"{'[DRY RUN] ' if dry_run else ''}Submitting {len(flows)} flows:")
    for i, flow in enumerate(flows):
        print(f"  {i+1}. {flow.name} ({len(flow.jobs)} jobs)")
    
    if dry_run:
        print("\nDry run complete. No flows submitted.")
        return []
    
    uuids = []
    for flow in flows:
        uuid = submit_to_claix(flow, project=project, resources=resources)
        uuids.append(uuid)
    
    print(f"\n✓ All {len(flows)} flows submitted successfully.")
    return uuids
```

### 4.4 Query Utilities

```python
# src/my_workflows/utils/query.py

"""Helpers for querying jobflow-remote database and extracting results."""

from jobflow_remote import get_jobstore
import pandas as pd


def get_flow_results(
    project: str = "example_tutorial",
    flow_name: str = None,
    state: str = "COMPLETED",
) -> pd.DataFrame:
    """Query completed flows and return results as a DataFrame.
    
    Args:
        project: jobflow-remote project
        flow_name: Filter by flow name (supports regex)
        state: Filter by state (COMPLETED, FAILED, RUNNING, etc.)
    
    Returns:
        DataFrame with flow results
    """
    store = get_jobstore(project)
    store.connect()
    
    query = {}
    if flow_name:
        query["name"] = {"$regex": flow_name}
    if state:
        query["state"] = state
    
    docs = list(store.query(query))
    
    if not docs:
        print("No matching results found.")
        return pd.DataFrame()
    
    # Extract useful fields
    records = []
    for doc in docs:
        record = {
            "uuid": doc.get("uuid"),
            "name": doc.get("name"),
            "formula": doc.get("output", {}).get("structure", {}).get("composition", ""),
            "energy": doc.get("output", {}).get("energy"),
            "energy_per_atom": doc.get("output", {}).get("energy_per_atom"),
        }
        records.append(record)
    
    return pd.DataFrame(records)


def get_formation_energies(
    project: str,
    flow_name_pattern: str,
    reference_energies: dict[str, float],
) -> pd.DataFrame:
    """Compute formation energies for a set of completed calculations.
    
    Args:
        project: jobflow-remote project
        flow_name_pattern: Regex pattern to match flow names
        reference_energies: {element: energy_per_atom} for pure elements
    
    Returns:
        DataFrame with formation energies
    """
    df = get_flow_results(project, flow_name_pattern)
    
    # You would add formation energy calculation logic here
    # based on your specific needs
    
    return df
```

---

## 5. HPC Configuration & Submission

### 5.1 Configuration Presets

```python
# src/my_workflows/configs/hpc.py

from my_workflows.utils.incar import get_incar_settings

# Re-export for convenience
__all__ = ["get_incar_settings"]

# HPC-specific constants
CLAIX_ACCOUNT = "p0020330"
CLAIX_CORES_PER_NODE = 48
DEFAULT_PROJECT = "example_tutorial"
DEFAULT_WORKER = "example_worker"
DEFAULT_EXEC_CONFIG = "vasp_5.4.4_cecam"

# Storage paths
POTCAR_DIR = "/work/wz300646/copied_POTCAR"
WORK_DIR = "/work/wz300646"
```

### 5.2 Submission Script Example

```python
# scripts/submit_workflow.py
"""
Example script: Submit a sequential relaxation workflow.

Usage:
    python scripts/submit_workflow.py POSCAR --name my_calc --resources medium
"""

import argparse
from pathlib import Path
from pymatgen.core import Structure
from my_workflows.flows.relaxation import sequential_relax_flow
from my_workflows.utils.submission import submit_to_claix


def main():
    parser = argparse.ArgumentParser(description="Submit a relaxation workflow")
    parser.add_argument("poscar", type=Path, help="Path to POSCAR file")
    parser.add_argument("--name", default="relax", help="Flow name")
    parser.add_argument("--resources", default="medium", choices=["small", "medium", "large"])
    parser.add_argument("--dry-run", action="store_true", help="Print flow without submitting")
    args = parser.parse_args()
    
    structure = Structure.from_file(str(args.poscar))
    print(f"Structure: {structure.composition.reduced_formula} ({len(structure)} atoms)")
    
    flow = sequential_relax_flow(structure, name=args.name)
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
```

---

## 6. Querying Results

```python
# scripts/check_status.py
"""
Check status of submitted workflows.

Usage:
    python scripts/check_status.py --project example_tutorial --state RUNNING
"""

import subprocess
import argparse


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", default="example_tutorial")
    parser.add_argument("--state", default=None, help="Filter: RUNNING, COMPLETED, FAILED")
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()
    
    cmd = f"jf flow list --limit {args.limit}"
    if args.state:
        cmd += f" --state {args.state}"
    
    print(f"Running: {cmd}")
    subprocess.run(cmd, shell=True)


if __name__ == "__main__":
    main()
```

---

## 7. Best Practices

### Project Organization
- **One function per flow type** — keep `relaxation.py`, `characterization.py`, `hea.py` separate
- **Centralize INCAR settings** in `utils/incar.py` so they're versioned and consistent
- **Use preset resource configs** instead of hardcoding node counts everywhere
- **Add metadata** to flows for easier querying later

### Code Quality
- **Type hints everywhere** — pymatgen and jobflow work well with them
- **Docstrings on all public functions** — your future self will thank you
- **Test with dry_run=True** before submitting large batches
- **Start with 1-2 structures** before scaling to hundreds

### HPC Management
- **Monitor storage quota** — VASP generates large files (WAVECAR, CHG)
- **Use `delete_wavecars=True`** in LobsterMaker and similar
- **Set reasonable time limits** — overestimate by 2x for safety
- **Check `jf flow list --state FAILED`** regularly

### Version Control
- **Never commit POTCARs** or other VASP proprietary files
- **Track your INCAR presets** — these define your computational methodology
- **Use meaningful flow names** — `CoCrFeNi_C14_vol_relax` not `test_1`
- **Document your element substitution conventions** in the README

---

## Appendix: Adding to This Repository

When you create a new workflow:

1. Add the flow function to the appropriate file in `src/my_workflows/flows/`
2. If it needs new INCAR settings, add a preset in `utils/incar.py`
3. Add a submission script in `scripts/` if it's frequently used
4. Write a test in `tests/`
5. Update `README.md` with usage examples
