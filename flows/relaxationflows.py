from atomate2.vasp.jobs.core import RelaxMaker
from atomate2.vasp.flows.elastic import ElasticMaker
from atomate2.vasp.sets.core import RelaxSetGenerator
from atomate2.vasp.powerups import update_user_incar_settings
from pymatgen.io.vasp.sets import Kpoints
from jobflow import  Flow
from jfclaix.jobs.vaspjobs import import_lattice_parameters


from jfclaix.jobs.vaspjobs import import_lattice_parameters
from atomate2.vasp.flows.lobster import LobsterMaker, VaspLobsterMaker
from atomate2.vasp.powerups import update_user_incar_settings


def double_relaxation(jobname, poscar, user_incar_settings1=None, user_incar_settings2=None,metadata=None,kpoint=None):
    """
    Create Flow 1: 5 cycles of alternating rm1 and rm2 relaxations for POSCAR_53
    Returns: (flow, final_relaxation_job)
    """
    if kpoint is None:
        kpoint = Kpoints.automatic_gamma_density(structure=poscar, kppa=100)
    
    isg1 = RelaxSetGenerator( 
        user_incar_settings=user_incar_settings1,
        user_kpoints_settings=kpoint
    )
    rm1 = RelaxMaker(input_set_generator=isg1)
    
    isg2 = RelaxSetGenerator( 
        user_incar_settings=user_incar_settings2,
        user_kpoints_settings=kpoint
    )
    rm2 = RelaxMaker(input_set_generator=isg2)
    
    # Initial structure
    prev_job = None
    structure = poscar
    relaxations = []
    
    # Perform 5 cycles (currently set to 1 for testing)
    for cycle in range(5):
        # rm1 relaxation
        relax_job1 = rm1.make(
            structure,
            prev_dir=prev_job.output.dir_name if prev_job else None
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

    jobname = f"{jobname}_doublerelax"
    
    flow1 = Flow(relaxations, name=jobname, metadata=metadata)
    
    return flow1, relax_job2  # Return flow and final job


def dependent_relaxation(base_structure, compo, poscar_files, structures_folder, user_incar_settings1, metadata=None,kpoint=None):
    """
    Create Flow 2: Parallel relaxations for all other POSCAR folders
    Uses the final structure from POSCAR_53 relaxation
    """
    parallel_jobs = []
    
    for poscar_file in poscar_files:
        # Create structure using POSCAR_53's lattice
        structure_job = import_lattice_parameters(
            base_structure, 
            poscar_file, 
            compo, 
            str(structures_folder)  # Convert Path to string for serialization
        )
        
        # Create RelaxMaker with dynamic KPOINTS
        # We'll use a placeholder structure for initial KPOINTS, but the actual
        # structure will be used when the job runs
        
        if kpoint is None:
            kpoint = {"reciprocal_density": 1000}
        
        isg1 = RelaxSetGenerator( 
            user_incar_settings=user_incar_settings1,
            user_kpoints_settings = kpoint 
        )
        rm1 = RelaxMaker(input_set_generator=isg1)
        
        # Create relaxation job that will use the structure once available
        relax_job = rm1.make(structure_job.output)
        
        # Store both jobs for this POSCAR
        jobname = f"{compo}_{poscar_file.replace('.vasp', '')}"

        # Create a mini-flow for this POSCAR
        poscar_flow = Flow(
            [structure_job, relax_job], 
            name=jobname, 
            metadata=metadata
        )
        poscar_flow.update_metadata({"poscar_file": poscar_file})
        parallel_jobs.append(poscar_flow)

    # Combine all parallel jobs into Flow 2
    flow2 = Flow(parallel_jobs, name=f"{compo}_parallel_poscars")
    
    return flow2
