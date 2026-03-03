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

def get_lobsterflow(jobname, structure,incar_setting=None,metadata=None):
    
    job = VaspLobsterMaker(
        lobster_maker=LobsterMaker(
            user_lobsterin_settings={
                "COHPstartEnergy": -20.0,
                "COHPEndEnergy": 20.0,
                "cohpGenerator": "from 0.1 to 6.0 orbitalwise",
            },
        ),
        delete_wavecars=True,
    ).make(structure)
    
    job = update_user_incar_settings(job, incar_setting)
    jobname = f"{jobname}_lobster"

    flow = Flow([job], name=jobname, metadata=metadata)
    flow.update_metadata({'calc_type':'lobster'})
    return flow 


def get_flow_elastcon(jobname, poscar, incar_bulk_setting=None,metadata=None):
    """
    Create Flow 1: use elastic constant maker from atomate2
    """
    jobname = f"{jobname}_elastcon"
    isg1 = RelaxSetGenerator( 
        user_incar_settings=incar_bulk_setting,
        user_kpoints_settings = {"reciprocal_density": 5000} # Use auto_kspacing instead of pre-computing KPOINTS
    )
    bulk_relax_maker = RelaxMaker(input_set_generator=isg1)
    em1 = ElasticMaker(name=jobname,
                       bulk_relax_maker=bulk_relax_maker) # using the default BaseElasticMaker
    
    # Create relaxation job that will use the structure once available
    elastic_job = em1.make(poscar)
    
    # Create a mini-flow for this POSCAR
    flow = Flow([elastic_job], name=jobname, metadata=metadata)
    return flow