"""Resolve IDs and check read access for uploaded VECEA and SoilGrids WRB assets.
IDs resolve in order from explicit argument to environment variable to constant default.
"""

import os

import ee

from eetools._config import get_project
from eetools.constants import UPLOADED_ASSETS, VECEA_REPRODUCE_STEPS


class SiteSelectionAssetError(RuntimeError):
    """Raised when a required uploaded asset cannot be read by the current session."""


def resolve_asset_id(key: str, asset_id: str | None = None) -> str:
    """Resolve the Earth Engine ID of an uploaded asset.

    Args:
        key: Asset key in ``constants.UPLOADED_ASSETS`` ('vecea' or 'soilgrids_wrb').
        asset_id: Optional explicit asset ID; wins over the environment and the default.

    Returns:
        The explicit ID, environment override, or default path under the configured project.

    Raises:
        KeyError: If ``key`` is not a known uploaded asset.
        ValueError: If the default path is needed and no project is configured.
    """
    if key not in UPLOADED_ASSETS:
        raise KeyError(
            f"Unknown uploaded asset key '{key}'. Expected one of "
            f"{sorted(UPLOADED_ASSETS)}."
        )
    if asset_id:
        return asset_id
    default, env_var = UPLOADED_ASSETS[key]
    if env_asset := os.environ.get(env_var):
        return env_asset
    project = get_project()
    if not project:
        hint = (
            f"Cannot resolve the '{key}' asset without a project. "
            f"Use configure(project=...), set {env_var}, or pass asset_id=."
        )
        if key == "vecea":
            hint = f"{hint} {VECEA_REPRODUCE_STEPS}"
        raise ValueError(hint)
    return f"projects/{project}/{default}"


def check_required_assets(
    asset_overrides: dict[str, str] | None = None,
    keys: tuple[str, ...] = ("vecea", "soilgrids_wrb"),
) -> dict[str, str]:
    """Check read access to required uploaded assets before running reductions.
    Call ee.data.getAsset once per requested asset.

    Args:
        asset_overrides: Overrides keyed by asset name (e.g. {"vecea": ...}); None uses normal ID resolution.
        keys: Asset keys to check, defaulting to VECEA and SoilGrids WRB.

    Returns:
        Resolved, readable asset IDs keyed by asset name.

    Raises:
        SiteSelectionAssetError: If an asset is missing or unreadable, naming it and the session project;
            share the asset or copy it with ee.data.copyAsset and override its ID.
    """
    overrides = asset_overrides or {}
    unknown = sorted(set(overrides) - set(UPLOADED_ASSETS))
    if unknown:
        raise KeyError(
            f"Unknown asset_overrides key(s) {unknown}; expected {sorted(UPLOADED_ASSETS)}."
        )
    resolved: dict[str, str] = {}
    for key in keys:
        asset_id = resolve_asset_id(key, overrides.get(key))
        try:
            ee.data.getAsset(asset_id)
        except Exception as exc:  # noqa: BLE001 - EE raises a generic EEException
            project = get_project() or "<default project>"
            hint = (
                f" To rebuild VECEA yourself: {VECEA_REPRODUCE_STEPS}"
                if key == "vecea"
                else ""
            )
            raise SiteSelectionAssetError(
                f"Cannot read the '{key}' asset '{asset_id}' from Earth Engine project "
                f"'{project}' ({exc}). Remedies: (a) ask the owner to share it "
                f"('Anyone can read' or your account), or (b) copy it with "
                f"ee.data.copyAsset(src, dst) and pass asset_overrides={{'{key}': dst}} "
                f"(or set the {UPLOADED_ASSETS[key][1]} environment variable).{hint}"
            ) from exc
        resolved[key] = asset_id
    return resolved
