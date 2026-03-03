"""HPC and calculation configuration constants.

Centralize all cluster-specific paths and settings here.
Update these values when you change HPC systems or accounts.
"""

from jfclaix.utils.incar import get_incar_settings  # noqa: F401 (re-export)

# CLAIX HPC cluster specifics
CLAIX_ACCOUNT = "p0020330"
CLAIX_CORES_PER_NODE = 48

# jobflow-remote defaults
DEFAULT_PROJECT = "example_tutorial"
DEFAULT_WORKER = "example_worker"
DEFAULT_EXEC_CONFIG = "vasp_5.4.4_cecam"

# Storage paths on CLAIX
POTCAR_DIR = "/work/wz300646/copied_POTCAR"
WORK_DIR = "/work/wz300646"
