"""
Mu-phase A7B6 cyclic relaxation workflow - PARALLEL VERSION.
All compositions run in parallel within a single master workflow.

Uses tested workflow functions from jobflow-atomate2 skill.
"""
from class_IsingDataSetup import create_category_files, build_unit_dict, extract_dataset, reorder_compo, load_and_tag_datasets
from pymatgen.core.structure import Structure
from mendeleev import element
from atomate2.vasp.jobs.core import RelaxMaker
from atomate2.vasp.sets.core import RelaxSetGenerator
from pymatgen.io.vasp.sets import Kpoints
from jobflow import Flow
from jobflow_remote import submit_flow
from qtoolkit import QResources
from pathlib import Path


# ============================================================================
# Production Workflow Functions (from your skill)
# ============================================================================

def create_flow1_poscar53(jobname, poscar, 
                         user_incar_settings1=None, 
                         user_incar_settings2=None,
                         metadata=None, 
                         kpoint=None,
                         n_cycles=5):
    """
    Create cyclic relaxation workflow: n cycles of (settings1 → settings2).
    
    From: references/production-workflows.md
    
    Typical use: volume-relax → posn-relax cycles for thorough optimization.
    """
    # Setup k-points
    if kpoint is None:
        kpoint = Kpoints.automatic_gamma_density(structure=poscar, kppa=1000)
    
    # Create first relaxation maker (e.g., volume-relax)
    isg1 = RelaxSetGenerator(
        user_incar_settings=user_incar_settings1,
        user_kpoints_settings=kpoint
    )
    rm1 = RelaxMaker(input_set_generator=isg1)
    
    # Create second relaxation maker (e.g., posn-relax)
    isg2 = RelaxSetGenerator(
        user_incar_settings=user_incar_settings2,
        user_kpoints_settings=kpoint
    )
    rm2 = RelaxMaker(input_set_generator=isg2)
    
    # Track previous job and structure
    prev_job = None
    structure = poscar
    relaxations = []
    
    # Perform n cycles
    for cycle in range(n_cycles):
        # First relaxation (volume-relax)
        relax_job1 = rm1.make(
            structure,
            prev_dir=prev_job.output.dir_name if prev_job else None
        )
        relaxations.append(relax_job1)
        prev_job = relax_job1
        structure = relax_job1.output.structure

        # Second relaxation (posn-relax)
        relax_job2 = rm2.make(
            structure,
            prev_dir=prev_job.output.dir_name if prev_job else None
        )
        relaxations.append(relax_job2)
        prev_job = relax_job2
        structure = relax_job2.output.structure

    jobname = f"{jobname}_doublerelax"
    
    # Create flow
    flow1 = Flow(relaxations, name=jobname, metadata=metadata)
    
    return flow1, relax_job2  # Return flow and final job


# ============================================================================
# Configuration
# ============================================================================

material_systems = load_and_tag_datasets(['muphase_icsd.txt'], delimiter="\t")
material_systems = [ system[0] for system in material_systems ]

# Prototype structure
prototype_file = "sample_poscar.vasp"

# Number of relaxation cycles
n_cycles = 5

# K-point density
kppa = 5000

# HPC configuration
account = "p0020330"
worker = "example_worker"
project = "example_tutorial"

# ============================================================================
# INCAR Templates (from references/incar-templates.md)
# ============================================================================

# Position relaxation (ISIF=2)
posn_relax_incar = {
    "NPAR": 16, 
    "ISPIN": 1,
    "ENCUT": 550,
    "SIGMA": 0.005,
    "ISMEAR": 1,
    "EDIFF": 1E-7,
    "EDIFFG": -0.001,
    "ISIF": 2,          # Relax ions only
    "IBRION": 2,
    "POTIM": 0.1,
    "NSW": 100,
    "LORBIT": 10,
    "NELM": 200,
    "LASPH": "T",
    "PREC": "Accurate",
    "GGA": "PE",
    "LREAL": "False",
    "LVTOT": "False",
    "LMAXMIX": 2,
    "LMIXTAU": "False",
    "LAECHG": "False"
}

# Volume relaxation (ISIF=3)
volume_relax_incar = {
    "NPAR": 16, 
    "ISPIN": 1,
    "ENCUT": 550,
    "SIGMA": 0.005,
    "ISMEAR": 1,
    "EDIFF": 1E-7,
    "EDIFFG": -0.001,
    "ISIF": 3,          # Relax ions + cell shape + volume
    "IBRION": 2,
    "POTIM": 0.2,
    "NSW": 50,
    "LORBIT": 10,
    "NELM": 200,
    "LASPH": "T",
    "PREC": "Accurate",
    "GGA": "PE",
    "LREAL": "False",
    "LVTOT": "False",
    "LMAXMIX": 2,
    "LMIXTAU": "False",
    "LAECHG": "False"
}

# ============================================================================
# Element Substitution (from references/intermetallic-workflows.md)
# ============================================================================

def substitute_elements(structure, composition):
    """
    Substitute elements in mu-phase A7B6 structure based on atomic mass.
    Heavier element → Nb sites (A, 7 atoms)
    Lighter element → Co sites (B, 6 atoms)
    
    From: references/intermetallic-workflows.md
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
    new_structure["Nb"] = heavier_element  # Heavier → A sites
    new_structure["Co"] = lighter_element  # Lighter → B sites
    
    return new_structure, heavier_element, lighter_element




# ============================================================================
# Execution Configuration
# ============================================================================

# Exec config with modules explicitly loaded
exec_config = {
    "modules": ["intel-compilers/2024.2.0", "impi/2021.13.0", "VASP/5.4.4pl2"],
    "export": {
        "atomate2_VASP_CMD": "'srun vasp_std'",
        "atomate2_VASP_GAMMA_CMD": "'srun vasp_gam'",
        "atomate2_VASP_NCL_CMD": "'srun vasp_ncl'",
        "VASP_PSP_DIR": "/work/wz300646/copied_POTCAR"
    }
}


# ============================================================================
# Main Workflow Creation
# ============================================================================

def create_muphase_workflow(composition, prototype, n_cycles=5, kppa=1000):
    """
    Create complete mu-phase workflow for a composition.
    
    Uses production function: create_flow1_poscar53()
    
    Args:
        composition: "Element1-Element2" (e.g., "Fe-W")
        prototype: Prototype structure
        n_cycles: Number of relax cycles
        kppa: K-point density
    
    Returns:
        (flow, final_job)
    """
    # Substitute elements
    structure, heavy, light = substitute_elements(prototype, composition)
    
    # Setup k-points
    kpoint = Kpoints.automatic_gamma_density(structure=structure, kppa=kppa)
    
    # Metadata
    metadata = {
        "composition": composition,
        "phase": "mu_phase",
        "stoichiometry": "A6B7",
        "project": "site_occupancy",
        "heavy_element": heavy,
        "light_element": light,
    }
    
    # Create cyclic relaxation workflow using production function
    flow, final_job = create_flow1_poscar53(
        jobname=f"{composition}_muphase",
        poscar=structure,
        user_incar_settings1=volume_relax_incar,  # ISIF=3
        user_incar_settings2=posn_relax_incar,    # ISIF=2
        metadata=metadata,
        kpoint=kpoint,
        n_cycles=n_cycles
    )
    
    return flow, final_job


# ============================================================================
# Main Execution - PARALLEL VERSION
# ============================================================================

if __name__ == "__main__":
    
    print("="*80)
    print("MU-PHASE A6B7 PARALLEL WORKFLOW")
    print("All compositions run in parallel within a single workflow")
    print("="*80)
    print()
    
    # Load prototype structure
    print(f"Loading prototype: {prototype_file}")
    prototype = Structure.from_file(prototype_file)
    print(f"  Formula: {prototype.composition.reduced_formula}")
    print(f"  Sites: {len(prototype)}")
    print()
    
    print(f"Creating workflows for {len(material_systems)} compositions:")
    print(f"  Cycles per composition: {n_cycles}")
    print(f"  Jobs per composition: {n_cycles * 2}")
    print(f"  K-point density: {kppa}")
    print(f"  Total jobs: {len(material_systems) * n_cycles * 2}")
    print()
    print("-"*80)
    
    # Collect all composition workflows
    all_flows = []
    
    # Process each composition
    for i, composition in enumerate(material_systems, 1):
        print(f"{i}. {composition}")
        
        # Create workflow using production function
        flow, final_job = create_muphase_workflow(
            composition=composition,
            prototype=prototype,
            n_cycles=n_cycles,
            kppa=kppa
        )
        
        # Extract elements for display
        structure, heavy, light = substitute_elements(prototype, composition)
        print(f"   {heavy}7{light}6 → {len(flow)} jobs ({n_cycles} cycles)")
        
        # Add to collection
        all_flows.append(flow)
    
    print()
    print("-"*80)
    print()
    print("Creating master parallel workflow...")
    
    # Create master flow containing all composition flows
    # These will execute in parallel
    master_flow = Flow(
        all_flows,
        name="muphase_A6B7_parallel_all",
        metadata={
            "project": "site_occupancy",
            "phase": "mu_phase",
            "n_compositions": len(material_systems),
            "n_cycles": n_cycles,
            "total_jobs": len(material_systems) * n_cycles * 2,
        }
    )

    
    # HPC resources
    qresources = QResources(
        job_name=f"{composition}_{n_cycles}cycles",
        account="p0020330",
        nodes=2,
        processes_per_node=48,
        time_limit=2*24*3600,  # 2 hours per cycle
    )
    
    # Submit entire workflow as one job
    print("Submitting master workflow...")
    submit_flow(
        master_flow,
        project=project,
        worker=worker,
        resources=qresources,
        exec_config=exec_config,
    )
    
    print(f"✓ Submitted to {project}/{worker}")
    print()
    print("="*80)
    print("WORKFLOW SUBMITTED SUCCESSFULLY")
    print("="*80)
    print()
    print("Summary:")
    print(f"  Compositions: {len(material_systems)} (ALL IN PARALLEL)")
    print(f"  Cycles per composition: {n_cycles}")
    print(f"  Jobs per composition: {n_cycles * 2}")
    print(f"  Total jobs: {len(material_systems) * n_cycles * 2}")
    print()
    print("Execution structure:")
    print(f"  ├─ Master Flow: muphase_A6B7_parallel_all")
    for i, comp in enumerate(material_systems[:3], 1):  # Show first 3
        print(f"  │  ├─ {comp}: Cycle 1→{n_cycles} (PARALLEL)")
    if len(material_systems) > 3:
        print(f"  │  ├─ ... ({len(material_systems) - 3} more compositions)")
    print(f"  │  └─ All {len(material_systems)} compositions run simultaneously")
    print()
    print("Each composition internally:")
    for cycle in range(1, min(3, n_cycles) + 1):
        print(f"  Cycle {cycle}: volume-relax (ISIF=3) → posn-relax (ISIF=2)")
    if n_cycles > 3:
        print(f"  ... (cycles 4-{n_cycles})")
    print()
    print("Monitor with:")
    print(f"  jf flow list")
    print(f"  jf flow info <flow_id>")
    print("="*80)