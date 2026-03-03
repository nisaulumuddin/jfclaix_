"""Centralized INCAR settings management.

Keep all your INCAR presets here so they're versioned and consistent.
Modify the values to match your specific computational methodology.
"""

from __future__ import annotations

# Base settings shared across most calculations
_BASE_INCAR: dict = {
    "NPAR": 16,
    "ENCUT": 550,
    "PREC": "Accurate",
    "LASPH": True,
    "GGA": "PE",
    "LORBIT": 10,
    "NELM": 200,
    "LREAL": "Auto",
    "LMAXMIX": 2,
    "LMIXTAU": False,
    "LAECHG": False,
    "LVTOT": False,
}

# Named presets
INCAR_PRESETS: dict[str, dict] = {
    "position_relax": {
        **_BASE_INCAR,
        "ISPIN": 1,
        "SIGMA": 0.005,
        "ISMEAR": 1,
        "EDIFF": 1e-7,
        "EDIFFG": -0.001,
        "ISIF": 2,
        "IBRION": 2,
        "POTIM": 0.1,
        "NSW": 100,
    },
    "volume_relax": {
        **_BASE_INCAR,
        "ISPIN": 1,
        "SIGMA": 0.005,
        "ISMEAR": 1,
        "EDIFF": 1e-7,
        "EDIFFG": -0.001,
        "ISIF": 3,
        "IBRION": 2,
        "POTIM": 0.2,
        "NSW": 100,
    },
    "static": {
        **_BASE_INCAR,
        "ISPIN": 1,
        "SIGMA": 0.005,
        "ISMEAR": -5,
        "EDIFF": 1e-8,
        "NSW": 0,
        "IBRION": -1,
    },
    "magnetic_relax": {
        **_BASE_INCAR,
        "ISPIN": 2,
        "SIGMA": 0.05,
        "ISMEAR": 1,
        "EDIFF": 1e-6,
        "EDIFFG": -0.01,
        "ISIF": 3,
        "IBRION": 2,
        "NSW": 100,
    },
}


def get_incar_settings(preset: str, overrides: dict | None = None) -> dict:
    """Get INCAR settings by preset name with optional overrides.

    Args:
        preset: One of 'position_relax', 'volume_relax', 'static', 'magnetic_relax'
        overrides: Additional settings to override defaults

    Returns:
        Complete INCAR settings dictionary

    Example:
        >>> settings = get_incar_settings("volume_relax", {"ENCUT": 600, "ISPIN": 2})
    """
    if preset not in INCAR_PRESETS:
        available = ", ".join(INCAR_PRESETS.keys())
        raise ValueError(f"Unknown preset '{preset}'. Available: {available}")

    settings = INCAR_PRESETS[preset].copy()
    if overrides:
        settings.update(overrides)
    return settings


def list_presets() -> list[str]:
    """Return list of available INCAR preset names."""
    return list(INCAR_PRESETS.keys())
