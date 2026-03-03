from class_IsingDataSetup import create_category_files, build_unit_dict, extract_dataset, reorder_compo, load_and_tag_datasets
import os 
from pymatgen.core.structure import Structure
from pathlib import Path
from mendeleev import element
import numpy as np 
from atomate2.vasp.jobs.core import RelaxMaker
from atomate2.vasp.sets.core import RelaxSetGenerator
from atomate2.vasp.powerups import update_user_incar_settings
from pymatgen.io.vasp.sets import Kpoints

from jobflow import run_locally, Flow, JobStore, job
from jobflow_remote import submit_flow
from qtoolkit import QResources
from qtoolkit.io.slurm import SlurmIO
from qtoolkit.host.local import LocalHost

from jobflow_remote import SETTINGS
from jobflow_remote.config.manager import ConfigManager

import gzip
import shutil

# Import the job functions from the separate module
from vaspjobs import import_lattice_parameters
from vaspflows import create_flow1_poscar53 , create_flow2_parallel

def prepare_job_dir(root_folder, composition, poscar_folder, chmod=0o777):
    """
    Prepare the directory for a given composition and POSCAR folder.
    Returns (jobname, job_dir)
    """
    jobname = f"{composition}_{poscar_folder}"
    compo_folder = root_folder / f"{composition}_dft_posn"
    compo_folder.mkdir(parents=True, exist_ok=True)
    
    job_dir = compo_folder / poscar_folder
    job_dir.mkdir(parents=True, exist_ok=True)
    
    os.chmod(job_dir, chmod)
    return jobname, job_dir


# ============================================================================
# Configuration
# ============================================================================
material_systems = load_and_tag_datasets(['muphase_icsd.txt'], delimiter="\t")
# exceptions = ['Fe-Ta','Fe-Nb','Nb-Co','Nb-Ni', 'Co-Nb', 'Ta-Fe','Nb-Fe','Ni-Nb']
exceptions = []
unique_material_systems = [system[0] for system in material_systems if system[0] not in exceptions]
MPIEXEC = os.environ.get("MPIEXEC")
FLAGS_MPI_BATCH = os.environ.get("FLAGS_MPI_BATCH", "")

root_folder = Path("/work/p0020330/05_siteocc_muphase/AB")
structures_folder = root_folder / "sample/vasp"
poscar_files = [f for f in os.listdir(structures_folder) if (f.endswith('.vasp')) and (f!='deduplicated__0.vasp')]

# INCAR settings
user_incar_settings1 = {
    "NPAR": 16, 
    "ISPIN": 1,
    "ENCUT": 550,
    "SIGMA": 0.005,
    "ISMEAR": 1,
    "EDIFF": 1E-7,
    "EDIFFG": -0.001,
    "ISIF": 2,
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
    "LAECHG": "False",
    "AMIN": 0.01,
}

user_incar_settings2 = {
    "NPAR": 16, 
    "ISPIN": 1,
    "ENCUT": 550,
    "SIGMA": 0.005,
    "ISMEAR": 1,
    "EDIFF": 1E-7,
    "EDIFFG": -0.001,
    "ISIF": 3,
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
    "LAECHG": "False",
    "AMIN": 0.01,
}

# ============================================================================
# MAIN: Combine Flow 1 and Flow 2
# ============================================================================

for compo in unique_material_systems:
    
    # Extract composition symbols
    compo_symbols = compo.split("-")
    compo_sorted = sorted(
        ((sym, element(sym).atomic_weight) for sym in compo_symbols),
        key=lambda x: x[1],
        reverse=True
    )
    compo_symbols_sorted, compo_mass_sorted = zip(*compo_sorted)

    # Load POSCAR_53
    poscar_path = structures_folder / "deduplicated__0.vasp"
    poscar53 = Structure.from_file(poscar_path).copy()
    poscar53["Ta"] = compo_symbols_sorted[0]
    poscar53["Nb"] = compo_symbols_sorted[0]
    poscar53["Fe"] = compo_symbols_sorted[1]
    
    kpoint = Kpoints.automatic_gamma_density(structure=poscar53, kppa=5000)
    
    jobname = f"{compo}_poscar0"
    
    metadata_flow1 = {
        "project": "mu_phase",
        "label": "site-occupancy",
        "chemical_system": compo,
        "stoichiometry": 'AB',
        "phase": "Fe7W6",
        "job_name": jobname,
    }

    # ========================================================================
    # Create Flow 1: POSCAR_53 cyclic relaxation
    # ========================================================================
    flow1, poscar53_final_job = create_flow1_poscar53(
        jobname, 
        poscar53, 
        user_incar_settings1=user_incar_settings1, 
        user_incar_settings2=user_incar_settings2,
        metadata=metadata_flow1,
        kpoint=kpoint
    )

    # ========================================================================
    # Create Flow 2: Parallel relaxations using POSCAR_53's final structure
    # ========================================================================
    flow2 = create_flow2_parallel(
        poscar53_final_job.output.structure,
        compo, 
        poscar_files, 
        structures_folder, 
        user_incar_settings1=user_incar_settings1, 
        metadata=metadata_flow1,
        kpoint=kpoint
    )

    # ========================================================================
    # Combine both flows
    # ========================================================================
    complete_flow = Flow(
        [flow1, flow2], 
        name=f"{compo}_AB_siteocc",
        metadata={
            "project": "mu_phase",
            "label": "site-occupancy-AB-binary",
            "composition": compo,
        }
    )

    # ========================================================================
    # Submit to jobflow-remote
    # ========================================================================
    qresources = QResources(
        job_name=f"{compo}_complete",
        account="p0020330",
        nodes=3,
        processes_per_node=48,
        time_limit=48*3600,
        error_filepath="error_$\j.out",
        output_filepath="output_$\j.out",
    )
    
    exec_config = {
        "modules": ["intel-compilers/2024.2.0", "impi/2021.13.0", "VASP/5.4.4pl2"],
        "export": {
            "atomate2_VASP_CMD": "'srun vasp_std'",
            "atomate2_VASP_GAMMA_CMD": "'srun vasp_gam'",
            "atomate2_VASP_NCL_CMD": "'srun vasp_ncl'",
            "VASP_PSP_DIR": "/work/wz300646/copied_POTCAR",
            "PYTHONPATH": "/hpcwork/wz300646/Scripts/atomate2_jobs:$PYTHONPATH"
        }
    }

    submit_flow(
        complete_flow, 
        project="example_tutorial",
        worker="example_worker",
        resources=qresources,
        exec_config=exec_config,
    )