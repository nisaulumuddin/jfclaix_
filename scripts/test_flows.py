"""Basic tests for custom workflows.

Run with: pytest tests/ -v
"""

from my_workflows.utils.incar import get_incar_settings, list_presets


def test_incar_presets_exist():
    """All expected presets should be available."""
    presets = list_presets()
    assert "position_relax" in presets
    assert "volume_relax" in presets
    assert "static" in presets
    assert "magnetic_relax" in presets


def test_get_incar_settings_defaults():
    """Default settings should have expected keys."""
    settings = get_incar_settings("volume_relax")
    assert settings["ISIF"] == 3
    assert settings["ENCUT"] == 550
    assert settings["EDIFF"] == 1e-7


def test_get_incar_settings_overrides():
    """Overrides should replace default values."""
    settings = get_incar_settings("volume_relax", {"ENCUT": 600, "ISPIN": 2})
    assert settings["ENCUT"] == 600
    assert settings["ISPIN"] == 2
    # Other settings should be unchanged
    assert settings["ISIF"] == 3


def test_get_incar_settings_invalid_preset():
    """Invalid preset should raise ValueError."""
    import pytest
    with pytest.raises(ValueError, match="Unknown preset"):
        get_incar_settings("nonexistent_preset")


def test_position_vs_volume_relax():
    """Position and volume relax should differ in ISIF and POTIM."""
    posn = get_incar_settings("position_relax")
    vol = get_incar_settings("volume_relax")
    assert posn["ISIF"] == 2
    assert vol["ISIF"] == 3
    assert posn["POTIM"] == 0.1
    assert vol["POTIM"] == 0.2
