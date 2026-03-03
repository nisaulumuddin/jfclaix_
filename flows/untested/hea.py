"""High-entropy alloy (HEA) specific workflow definitions.

Patterns for site occupancy permutations, SQS variant screening,
and two-stage reference + variant workflows.
"""

from __future__ import annotations

import copy
from itertools import permutations

from jobflow import Flow
from atomate2.vasp.jobs.core import RelaxMaker
from atomate2.vasp.sets.core import RelaxSetGenerator
from pymatgen.core import Structure

from my_workflows.flows.relaxation import sequential_relax_flow
from my_workflows.utils.incar import get_incar_settings


def hea_permutation_flow(
    reference_structure: Structure,
    elements: list[str],
    target_sites: list[int],
    name: str = "hea_permutations",
    kppa: int = 1000,
    incar_overrides: dict | None = None,
) -> Flow:
    """Create parallel relaxation jobs for all element permutations on target sites.

    Generates all permutations of `elements` across `target_sites` and creates
    an independent relaxation job for each.

    Args:
        reference_structure: Base structure with sites to substitute
        elements: List of elements to permute, e.g. ["Co", "Cr", "Fe", "Ni"]
        target_sites: Indices of sites to substitute
        name: Flow name
        kppa: K-points per atom density
        incar_overrides: Additional INCAR overrides

    Returns:
        Flow with parallel relaxation jobs for each permutation
    """
    vol_incar = get_incar_settings("volume_relax", incar_overrides)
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
                user_incar_settings=vol_incar,
                user_kpoints_settings={"reciprocal_density": kppa},
            ),
        ).make(struct)

        jobs.append(relax)

    print(f"Created {len(jobs)} permutation jobs for {name}")
    return Flow(jobs, name=name)


def two_stage_hea_flow(
    reference_structure: Structure,
    variant_structures: list[Structure],
    variant_labels: list[str],
    name: str = "two_stage_hea",
    kppa: int = 1000,
) -> Flow:
    """Stage 1: Relax reference structure. Stage 2: Parallel relax all variants.

    This is the optimal pattern for HEA studies where you first optimize the
    reference structure, then screen multiple compositions.

    Args:
        reference_structure: The base/reference structure to relax first
        variant_structures: List of variant structures to relax in parallel
        variant_labels: Labels for each variant (must match length of variant_structures)
        name: Flow name
        kppa: K-points per atom density

    Returns:
        Flow containing [reference_flow, variant_flow]
    """
    if len(variant_structures) != len(variant_labels):
        raise ValueError("variant_structures and variant_labels must have same length")

    # Stage 1: Reference relaxation
    ref_flow = sequential_relax_flow(
        reference_structure,
        name=f"{name}_reference",
        kppa=kppa,
    )

    # Stage 2: Parallel variant relaxations
    vol_incar = get_incar_settings("volume_relax")
    variant_jobs = []

    for struct, label in zip(variant_structures, variant_labels):
        relax = RelaxMaker(
            name=f"{name}_{label}",
            input_set_generator=RelaxSetGenerator(
                user_incar_settings=vol_incar,
                user_kpoints_settings={"reciprocal_density": kppa},
            ),
        ).make(struct)
        variant_jobs.append(relax)

    variant_flow = Flow(variant_jobs, name=f"{name}_variants")

    return Flow([ref_flow, variant_flow], name=name)
