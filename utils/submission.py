"""HPC submission helpers with resource presets and batch support."""

from __future__ import annotations

from jobflow import Flow
from jobflow_remote import submit_flow
from qtoolkit import QResources


# ── Resource Presets ──────────────────────────────────────────────────────────

RESOURCE_PRESETS: dict[str, QResources] = {
    "small": QResources(
        job_name="small_calc",
        account="p0020330",
        nodes=2,
        processes_per_node=48,
        time_limit=7200,  # 2 hours
    ),
    "medium": QResources(
        job_name="medium_calc",
        account="p0020330",
        nodes=4,
        processes_per_node=48,
        time_limit=28800,  # 8 hours
    ),
    "large": QResources(
        job_name="large_calc",
        account="p0020330",
        nodes=8,
        processes_per_node=48,
        time_limit=86400,  # 24 hours
    ),
}

DEFAULT_PROJECT = "example_tutorial"
DEFAULT_WORKER = "example_worker"
DEFAULT_EXEC_CONFIG = "vasp_5.4.4_cecam"


# ── Submission Functions ──────────────────────────────────────────────────────


def submit_to_claix(
    flow: Flow,
    project: str = DEFAULT_PROJECT,
    worker: str = DEFAULT_WORKER,
    resources: str | QResources = "medium",
    exec_config: str | dict = DEFAULT_EXEC_CONFIG,
) -> str:
    """Submit a flow to the CLAIX HPC cluster.

    Args:
        flow: The jobflow Flow to submit
        project: jobflow-remote project name
        worker: jobflow-remote worker name
        resources: Preset name ('small', 'medium', 'large') or QResources object
        exec_config: Named exec config string or dict

    Returns:
        Flow UUID string
    """
    if isinstance(resources, str):
        if resources not in RESOURCE_PRESETS:
            available = ", ".join(RESOURCE_PRESETS.keys())
            raise ValueError(f"Unknown preset '{resources}'. Available: {available}")
        resources = RESOURCE_PRESETS[resources]

    flow_uuid = submit_flow(
        flow,
        project=project,
        worker=worker,
        resources=resources,
        exec_config=exec_config,
    )

    print(f"✓ Submitted flow '{flow.name}' → UUID: {flow_uuid}")
    return flow_uuid


def submit_batch(
    flows: list[Flow],
    project: str = DEFAULT_PROJECT,
    resources: str = "medium",
    dry_run: bool = False,
) -> list[str]:
    """Submit multiple flows with summary output.

    Args:
        flows: List of flows to submit
        project: Project name
        resources: Resource preset name
        dry_run: If True, print summary without submitting

    Returns:
        List of flow UUIDs (empty if dry_run)
    """
    prefix = "[DRY RUN] " if dry_run else ""
    print(f"{prefix}Submitting {len(flows)} flows:")
    for i, flow in enumerate(flows, 1):
        n_jobs = len(flow.jobs) if hasattr(flow, "jobs") else "?"
        print(f"  {i}. {flow.name} ({n_jobs} jobs)")

    if dry_run:
        print("\nDry run complete. No flows submitted.")
        return []

    uuids = []
    for flow in flows:
        uuid = submit_to_claix(flow, project=project, resources=resources)
        uuids.append(uuid)

    print(f"\n✓ All {len(flows)} flows submitted successfully.")
    return uuids
