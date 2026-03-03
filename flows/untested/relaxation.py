"""Sequential and cyclic relaxation flow definitions."""

from __future__ import annotations

from jobflow import Flow
from atomate2.vasp.jobs.core import RelaxMaker, StaticMaker
from atomate2.vasp.sets.core import RelaxSetGenerator, StaticSetGenerator
from pymatgen.core import Structure

from jobflowclaix.utils.incar import get_incar_settings


def sequential_relax_flow(
    structure: Structure,
    name: str = "sequential_relax",
    kppa: int = 1000,
    incar_overrides: dict | None = None,
    include_static: bool = True,
) -> Flow:
    """Two-step relaxation (volume → position) with optional static calculation.

    This is the standard workhorse flow: ISIF=3 volume relax followed by
    ISIF=2 position relax, then a static calculation for accurate energies.

    Args:
        structure: Input pymatgen Structure
        name: Flow name for tracking in jobflow-remote
        kppa: K-points per atom density
        incar_overrides: Additional INCAR settings to override defaults
        include_static: Whether to append a static calculation

    Returns:
        Flow containing [vol_relax, posn_relax, (static)]
    """
    vol_incar = get_incar_settings("volume_relax", incar_overrides)
    posn_incar = get_incar_settings("position_relax", incar_overrides)

    kpoints = {"reciprocal_density": kppa}

    vol_relax = RelaxMaker(
        name=f"{name}_vol_relax",
        input_set_generator=RelaxSetGenerator(
            user_incar_settings=vol_incar,
            user_kpoints_settings=kpoints,
        ),
    ).make(structure)

    posn_relax = RelaxMaker(
        name=f"{name}_posn_relax",
        input_set_generator=RelaxSetGenerator(
            user_incar_settings=posn_incar,
            user_kpoints_settings=kpoints,
        ),
    ).make(vol_relax.output.structure)

    jobs = [vol_relax, posn_relax]

    if include_static:
        static = StaticMaker(
            name=f"{name}_static",
            input_set_generator=StaticSetGenerator(
                user_incar_settings=get_incar_settings("static", incar_overrides),
                user_kpoints_settings=kpoints,
            ),
        ).make(posn_relax.output.structure)
        jobs.append(static)

    return Flow(jobs, name=name, output=jobs[-1].output)


def magnetic_relax_flow(
    structure: Structure,
    name: str = "magnetic_relax",
    kppa: int = 1000,
) -> Flow:
    """Relaxation flow for magnetic systems (ISPIN=2).

    Uses magnetic_relax preset with appropriate SIGMA and convergence settings.
    """
    mag_incar = get_incar_settings("magnetic_relax")

    relax = RelaxMaker(
        name=f"{name}_relax",
        input_set_generator=RelaxSetGenerator(
            user_incar_settings=mag_incar,
            user_kpoints_settings={"reciprocal_density": kppa},
        ),
    ).make(structure)

    static_incar = get_incar_settings("static", {"ISPIN": 2})
    static = StaticMaker(
        name=f"{name}_static",
        input_set_generator=StaticSetGenerator(
            user_incar_settings=static_incar,
            user_kpoints_settings={"reciprocal_density": kppa},
        ),
    ).make(relax.output.structure)

    return Flow([relax, static], name=name, output=static.output)
