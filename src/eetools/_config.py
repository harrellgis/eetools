import os

from dotenv import load_dotenv

# Let a local, gitignored .env supply EE_PROJECT / GOOGLE_CLOUD_PROJECT.
load_dotenv()

# Environment variables consulted, in order, when no project has been set explicitly
# via configure() / initialize(project=...).
_PROJECT_ENV_VARS = ("EE_PROJECT", "GOOGLE_CLOUD_PROJECT")

_state: dict = {"project_id": None}


def configure(project: str | None = None) -> None:
    """Set the global eetools project ID used for EE asset paths and exports.

    Args:
        project: GEE project ID string to store globally. Ignored if None.

    Returns:
        None. Updates the module-level project ID in place.
    """
    if project is not None:
        _state["project_id"] = project


def get_project() -> str | None:
    """Return the configured Earth Engine project ID.

    Prefer the value from ``configure()`` or ``initialize(project=...)``, then ``EE_PROJECT``,
    then ``GOOGLE_CLOUD_PROJECT``; the environment may be populated from a local .env file.

    Returns:
        The resolved project ID, or None if no source supplied one.
    """
    if _state["project_id"] is not None:
        return _state["project_id"]
    for var in _PROJECT_ENV_VARS:
        value = os.environ.get(var)
        if value:
            return value
    return None
