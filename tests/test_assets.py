"""Pure tests for uploaded asset ID resolution."""

import pytest

from eetools import _config
from eetools.constants import VECEA_REPRODUCE_STEPS
from eetools.sensors.assets import resolve_asset_id


@pytest.fixture(autouse=True)
def clear_asset_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Clear project and asset overrides from the environment."""
    for var in (
        "EE_PROJECT",
        "GOOGLE_CLOUD_PROJECT",
        "EETOOLS_VECEA_ASSET",
        "EETOOLS_SOILGRIDS_WRB_ASSET",
    ):
        monkeypatch.delenv(var, raising=False)


@pytest.mark.parametrize(
    ("key", "expected"),
    [
        ("vecea", "projects/p/assets/pnv_vecea_v2_0_Kenya"),
        ("soilgrids_wrb", "projects/p/assets/soilgrids_wrb_mostprobable_kenya"),
    ],
)
def test_resolve_asset_id_uses_configured_project(key: str, expected: str) -> None:
    _config.configure(project="p")

    assert resolve_asset_id(key) == expected


@pytest.mark.parametrize(
    ("key", "env_var"),
    [
        ("vecea", "EETOOLS_VECEA_ASSET"),
        ("soilgrids_wrb", "EETOOLS_SOILGRIDS_WRB_ASSET"),
    ],
)
def test_resolve_asset_id_requires_project_for_default(key: str, env_var: str) -> None:
    with pytest.raises(ValueError) as exc_info:
        resolve_asset_id(key)

    message = str(exc_info.value)
    assert "configure(project=...)" in message
    assert env_var in message
    assert "asset_id=" in message
    if key == "vecea":
        assert VECEA_REPRODUCE_STEPS in message


@pytest.mark.parametrize(
    ("key", "env_var"),
    [
        ("vecea", "EETOOLS_VECEA_ASSET"),
        ("soilgrids_wrb", "EETOOLS_SOILGRIDS_WRB_ASSET"),
    ],
)
def test_resolve_asset_id_overrides_without_project(
    key: str, env_var: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    explicit = "projects/p/assets/explicit"
    assert resolve_asset_id(key, asset_id=explicit) == explicit

    env_asset = "projects/p/assets/from_env"
    monkeypatch.setenv(env_var, env_asset)
    assert resolve_asset_id(key) == env_asset
    assert resolve_asset_id(key, asset_id=explicit) == explicit
