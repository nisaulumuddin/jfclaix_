"""Structure generation, loading, and manipulation utilities."""

from __future__ import annotations

import copy
from pathlib import Path

from pymatgen.core import Element, Structure


def load_reference_structure(filepath: str | Path) -> Structure:
    """Load a structure from a POSCAR/CIF file with validation.

    Args:
        filepath: Path to structure file (POSCAR, CIF, etc.)

    Returns:
        Loaded pymatgen Structure
    """
    struct = Structure.from_file(str(filepath))
    print(f"Loaded: {struct.composition.reduced_formula}")
    print(f"  Sites: {len(struct)}, Space group: {struct.get_space_group_info()[0]}")
    return struct


def batch_load_structures(
    directory: str | Path,
    pattern: str = "POSCAR*",
) -> dict[str, Structure]:
    """Load all structures from a directory matching a glob pattern.

    Args:
        directory: Directory to search
        pattern: Glob pattern for filenames

    Returns:
        Dict of {filename_stem: Structure}
    """
    structures = {}
    for filepath in sorted(Path(directory).glob(pattern)):
        struct = Structure.from_file(str(filepath))
        structures[filepath.stem] = struct
    print(f"Loaded {len(structures)} structures from {directory}")
    return structures


def substitute_element(
    structure: Structure,
    site_index: int,
    new_element: str,
) -> Structure:
    """Substitute an element at a specific site.

    Args:
        structure: Input structure
        site_index: Index of the site to substitute
        new_element: Element symbol to place at the site

    Returns:
        New structure with substitution applied
    """
    new_struct = copy.deepcopy(structure)
    new_struct[site_index] = new_element
    return new_struct


def substitute_by_species(
    structure: Structure,
    substitution_map: dict[str, str],
) -> Structure:
    """Replace all atoms of one species with another.

    Args:
        structure: Input structure
        substitution_map: e.g., {"Fe": "Co", "Ta": "Nb"}

    Returns:
        New structure with all substitutions applied
    """
    new_struct = copy.deepcopy(structure)
    for old_el, new_el in substitution_map.items():
        new_struct.replace_species({old_el: new_el})
    return new_struct


def sort_by_atomic_weight(structure: Structure) -> Structure:
    """Sort structure sites by atomic weight (convention for intermetallics).

    Returns:
        Sorted copy of the structure
    """
    new_struct = copy.deepcopy(structure)
    new_struct.sort(key=lambda site: Element(site.specie.symbol).atomic_mass)
    return new_struct


def get_composition_label(structure: Structure) -> str:
    """Generate a concise composition label for naming flows/files.

    Example: Fe2Ta → "Fe2Ta", Co0.5Cr0.5Fe → "Co0.5Cr0.5Fe"
    """
    return structure.composition.reduced_formula
