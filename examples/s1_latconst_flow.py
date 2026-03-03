import os 
from pymatgen.core.structure import Structure
from pathlib import Path
from mendeleev import element
import numpy as np 
from atomate2.vasp.jobs.core import RelaxMaker
from atomate2.vasp.sets.core import RelaxSetGenerator
from atomate2.vasp.powerups import update_user_incar_settings
from pymatgen.io.vasp.sets import Kpoints

from jobflow import run_locally, Flow, JobStore
from jobflow_remote import submit_flow
from qtoolkit import QResources
from qtoolkit.io.slurm import SlurmIO
from qtoolkit.host.local import LocalHost

from jobflow_remote import SETTINGS
from jobflow_remote.config.manager import ConfigManager
import os


MPIEXEC = os.environ.get("MPIEXEC")
FLAGS_MPI_BATCH = os.environ.get("FLAGS_MPI_BATCH", "")

root_folder = Path("/work/p0020330/06_HEA_Laves/convexhull_db/mp_hfcocrfeni_data/stable_only")
stable_str = [f for f in os.listdir(root_folder) if f.endswith('.vasp')]

for str in stable_str: 
    
    strpath = root_folder / str
    poscar = Structure.from_file(strpath).copy()

    user_incar_settings1 =  {"NPAR": 8, 
                        "ISPIN":1,
                        "ENCUT": 550,
                        "SIGMA":0.005,
                        "ISMEAR":1,
                        "EDIFF":1E-7,
                        "EDIFFG":-0.001,
                        "ISIF":2,
                        "IBRION":2,
                        "POTIM":0.1,
                        "NSW":100,
                        "LORBIT":10,
                        "NELM":200,
                        "LASPH":"T",
                        "PREC":"Accurate",
                        "GGA":"PE",
                        "LREAL":"False",
                        "LVTOT":"False",
                        "LMAXMIX":2,
                        "LMIXTAU":"False",
                        "LAECHG" :"False"}
    
    user_incar_settings2 =  {"NPAR": 8, 
                        "ISPIN":1,
                        "ENCUT": 550,
                        "SIGMA":0.005,
                        "ISMEAR":1,
                        "EDIFF":1E-7,
                        "EDIFFG":-0.001,
                        "ISIF":3,
                        "IBRION":2,
                        "POTIM":0.2,
                        "NSW":50,
                        "LORBIT":10,
                        "NELM":200,
                        "LASPH":"T",
                        "PREC":"Accurate",
                        "GGA":"PE",
                        "LREAL":"False",
                        "LVTOT":"False",
                        "LMAXMIX":2,
                        "LMIXTAU":"False",
                        "LAECHG" :"False"}
    
    isg1 = RelaxSetGenerator( 
                            user_incar_settings= user_incar_settings1,
                            user_kpoints_settings=Kpoints.automatic_gamma_density(structure=poscar,kppa=20000)
                            )
    rm1 = RelaxMaker(input_set_generator=isg1)
    
    isg2 = RelaxSetGenerator( 
                            user_incar_settings= user_incar_settings2,
                            user_kpoints_settings=Kpoints.automatic_gamma_density(structure=poscar,kppa=20000)
                            )
    rm2 = RelaxMaker(input_set_generator=isg2)
    
    # initial structure
    prev_dir = None
    structure = poscar  # starting structure
    relaxations = []
    
    # perform 5 cycles
    for cycle in range(5):
        # rm1 relaxation
        relax_job1 = rm1.make(
            structure,
            prev_dir=prev_job.output.dir_name if prev_dir else None
        )
        relaxations.append(relax_job1)
        prev_job = relax_job1
        structure = relax_job1.output.structure

        # rm2 relaxation
        relax_job2 = rm2.make(
            structure,
            prev_dir=prev_job.output.dir_name if prev_job else None
        )
        relaxations.append(relax_job2)
        prev_job = relax_job2
        structure = relax_job2.output.structure
    prefix = str.split('.')[0]
    metadata={
        "project": "hea_lavesphase",
        "label": "stable_structures",
        "job_name": prefix,
        }
    flow = Flow(relaxations, name=prefix, metadata = metadata)
    
    qresources = QResources(
        job_name=prefix,
        account="p0020330",
        nodes=2,
        processes_per_node=48,
        time_limit=2*24*3600,
        error_filepath="error_$\j.out",
        output_filepath="output_$\j.out",
    )
    
    exec_config = {
    "modules": ["intel-compilers/2024.2.0", "impi/2021.13.0", "VASP/5.4.4pl2"],
    "export": {
        "atomate2_VASP_CMD": "'srun vasp_std'",
        "atomate2_VASP_GAMMA_CMD": "'srun vasp_gam'",
        "atomate2_VASP_NCL_CMD": "'srun vasp_ncl'",
        "VASP_PSP_DIR": "/work/wz300646/copied_POTCAR"}}


    submit_flow(flow, 
                project="example_tutorial",
                worker="example_worker",
                resources=qresources,
                exec_config=exec_config,
                )


