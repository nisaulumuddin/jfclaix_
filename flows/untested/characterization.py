"""Full property characterization workflows.

Combines relaxation with elastic, LOBSTER, phonon, and other property calculations.
"""

from __future__ import annotations

from jobflow import Flow
from atomate2.vasp.flows.elastic import ElasticMaker
from atomate2.lobster.flows import LobsterMaker
from pymatgen.core import Structure

from my_workflows.flows.relaxation import sequential_relax_flow


def full_characterization_flow(
    structure: Structure,
    name: str = "full_characterization",
    include_elastic: bool = True,
    include_lobster: bool = True,
    kppa: int = 1000,
) -> Flow:
    """Relax → Static → Parallel property calculations.

    Creates a complete characterization workflow: sequential relaxation
    followed by parallel elastic tensor and/or LOBSTER bonding analysis.

    Args:
        structure: Input structure
        name: Flow name for tracking
        include_elastic: Include elastic tensor calculation
        include_lobster: Include LOBSTER bonding analysis
        kppa: K-points per atom density

    Returns:
        Flow with complete characterization
    """
    # Sequential relaxation + static
    relax_flow = sequential_relax_flow(
        structure,
        name=f"{name}_relax",
        kppa=kppa,
    )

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
            },
        ).make(relax_flow.output.structure)
        property_jobs.append(lobster)

    all_steps = [relax_flow] + property_jobs

    return Flow(all_steps, name=name)
