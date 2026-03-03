"""Helpers for querying jobflow-remote database and extracting results."""

from __future__ import annotations

from jobflow_remote import get_jobstore
import pandas as pd


def get_flow_results(
    project: str = "example_tutorial",
    flow_name: str | None = None,
    state: str = "COMPLETED",
) -> pd.DataFrame:
    """Query completed flows and return results as a DataFrame.

    Args:
        project: jobflow-remote project name
        flow_name: Filter by flow name (supports regex)
        state: Filter by state (COMPLETED, FAILED, RUNNING, etc.)

    Returns:
        DataFrame with uuid, name, formula, energy, energy_per_atom
    """
    store = get_jobstore(project)
    store.connect()

    query: dict = {}
    if flow_name:
        query["name"] = {"$regex": flow_name}
    if state:
        query["state"] = state

    docs = list(store.query(query))

    if not docs:
        print("No matching results found.")
        return pd.DataFrame()

    records = []
    for doc in docs:
        output = doc.get("output", {})
        record = {
            "uuid": doc.get("uuid"),
            "name": doc.get("name"),
            "formula": output.get("structure", {}).get("composition", ""),
            "energy": output.get("energy"),
            "energy_per_atom": output.get("energy_per_atom"),
        }
        records.append(record)

    return pd.DataFrame(records)


def get_failed_flows(project: str = "example_tutorial") -> pd.DataFrame:
    """Quick check for failed flows."""
    return get_flow_results(project=project, state="FAILED")
