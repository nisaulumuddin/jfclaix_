"""Post-processing and analysis jobs."""

from __future__ import annotations

from dataclasses import dataclass

from jobflow import job


@dataclass
class FormationEnergyResult:
    """Result of a formation energy calculation."""

    formation_energy: float
    formation_energy_per_atom: float
    is_stable: bool
    composition: dict[str, float]


@job
def compute_formation_energy(
    total_energy: float,
    composition: dict[str, float],
    reference_energies: dict[str, float],
    n_atoms: int,
) -> FormationEnergyResult:
    """Compute formation energy from DFT total energy and elemental references.

    Args:
        total_energy: Total DFT energy of the compound
        composition: Element counts, e.g. {"Fe": 2, "Ta": 1}
        reference_energies: Per-atom energies of pure elements, e.g. {"Fe": -8.31, "Ta": -11.85}
        n_atoms: Total number of atoms in the cell

    Returns:
        FormationEnergyResult with formation energy and stability flag
    """
    ref_energy_sum = sum(
        reference_energies[el] * count for el, count in composition.items()
    )
    e_form = total_energy - ref_energy_sum
    e_form_per_atom = e_form / n_atoms

    return FormationEnergyResult(
        formation_energy=e_form,
        formation_energy_per_atom=e_form_per_atom,
        is_stable=e_form_per_atom < 0.0,
        composition=composition,
    )
