"""Custom jobs for structure manipulation and element substitution."""

from __future__ import annotations

import copy

from jobflow import job
from pymatgen.core import Structure
from mendeleev import element

@job
def substitute_elements(
    structure: Structure,
    substitution_map: dict[str, str],
) -> Structure:
    """Substitute elements in a structure.

    Args:
        structure: Input pymatgen Structure
        substitution_map: Mapping of old → new elements, e.g. {"Fe": "Co", "Ta": "Nb"}

    Returns:
        Modified Structure with substituted elements
    """
    new_struct = copy.deepcopy(structure)
    for old_el, new_el in substitution_map.items():
        new_struct.replace_species({old_el: new_el})
    return new_struct


@job
def substitute_site(
    structure: Structure,
    site_index: int,
    new_element: str,
) -> Structure:
    """Substitute the element at a specific site index.

    Args:
        structure: Input structure
        site_index: Site index to substitute
        new_element: Element symbol to place at the site

    Returns:
        Structure with the substitution applied
    """
    new_struct = copy.deepcopy(structure)
    new_struct[site_index] = new_element
    return new_struct

def substitute_elements(structure, composition, A_element, B_element):
    """
    Substitute elements in mu-phase A7B6 structure based on atomic mass.
    Heavier element → A sites (7 atoms), Lighter element → B sites (6 atoms)
    
    Parameters
    ----------
    structure : pymatgen.core.Structure
        Reference mu-phase structure (e.g., from POSCAR) with placeholder 
        elements (A_element, B_element) to be substituted.
    composition : str
        Binary composition string in "X-Y" format (e.g., "Fe-Nb", "Co-W").
        Elements will be assigned to sites by atomic mass.
    A_element : str
        Symbol of the element currently occupying A sites (7 atoms) in the 
        reference structure (e.g., "Nb"). Will be replaced by the heavier element.
    B_element : str
        Symbol of the element currently occupying B sites (6 atoms) in the 
        reference structure (e.g., "Co"). Will be replaced by the lighter element.
    
    Returns
    -------
    new_structure : pymatgen.core.Structure
        Structure with substituted elements.
    heavier_element : str
        Element assigned to A sites (heavier by atomic mass).
    lighter_element : str
        Element assigned to B sites (lighter by atomic mass).
    """
    # Parse composition
    elements = composition.split("-")
    
    # Sort by atomic weight (heavier first)
    sorted_elements = sorted(
        [(sym, element(sym).atomic_weight) for sym in elements],
        key=lambda x: x[1],
        reverse=True
    )
    heavier_element = sorted_elements[0][0]  # A site
    lighter_element = sorted_elements[1][0]  # B site
    
    # Substitute in structure
    new_structure = structure.copy()
    new_structure[A_element] = heavier_element  # Heavier → A sites
    new_structure[B_element] = lighter_element  # Lighter → B sites
    
    return new_structure, heavier_element, lighter_element