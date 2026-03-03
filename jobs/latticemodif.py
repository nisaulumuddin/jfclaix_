"""
Custom job functions for VASP relaxation workflows.
These must be in a separate module (not __main__) for jobflow-remote to properly serialize them.
"""
from jobflow import job
from pymatgen.core.structure import Structure
from mendeleev import element
from atomate2.vasp.jobs.core import RelaxMaker
from atomate2.vasp.sets.core import RelaxSetGenerator
from pymatgen.io.vasp.sets import Kpoints
from pathlib import Path

@job
def import_lattice_parameters(poscar53_structure, poscar_file, compo, structures_folder):
    """
    Job to create a new structure using POSCAR_53's lattice and new POSCAR's atomic positions
    
    Args:
        poscar53_structure: The final relaxed structure from POSCAR_53
        poscar_file: Name of the POSCAR file to process
        compo: Composition string (e.g., "Fe-Ta")
        structures_folder: Path to folder containing POSCAR files
    
    Returns:
        Structure with POSCAR_53's lattice and new atomic positions
    """
    
    structures_folder = Path(structures_folder)
    
    compo_symbols = compo.split("-")
    compo_sorted = sorted(
        ((sym, element(sym).atomic_weight) for sym in compo_symbols),
        key=lambda x: x[1],
        reverse=True
    )
    compo_symbols_sorted, compo_mass_sorted = zip(*compo_sorted)
    
    # Load the new POSCAR
    poscar_path = structures_folder / poscar_file
    poscar = Structure.from_file(poscar_path).copy()
    
    # Copy lattice from POSCAR_53 final structure
    poscar._lattice = poscar53_structure.lattice.copy()
    
    
    # Update composition
    poscar["Nb"] = compo_symbols_sorted[0] 
    poscar["Ta"] = compo_symbols_sorted[0] 
    poscar["Fe"] = compo_symbols_sorted[1]
    
    return poscar
