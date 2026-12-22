"""`.advertcaferc`: where the `advertcafe` command and `AdvertcafeApiClient.from_rc()` find the key.

Search order: the path given (`--config`), `$ADVERTCAFE_CONFIG`, `./.advertcaferc`, `~/.advertcaferc`. INI;
bare `key: value` lines (no section) are enough:

    api_key: advertcafe-key_…
    api_url: http://api.advertcafe.local     # optional: production when left out
    client_id: …                             # optional: the client used when no --client is given

With sections, `[default]` is read unless `target` names another. `ADVERTCAFE_API_KEY`, `_API_URL` and `_CLIENT_ID`
in the environment win over the file. Values are returned, never printed.
"""

from __future__ import annotations

import configparser
import os
from pathlib import Path

from advertcafe_sdk import config
from advertcafe_sdk.errors import AdvertcafeError

FILE_NAME = ".advertcaferc"
CONFIG_ENV = f"{config.ENV_PREFIX}_CONFIG"

#: The keys the SDK reads; any other key in the file is left alone.
KEYS = ("api_key", "api_url", "client_id")


def find(explicit: str | None = None) -> Path | None:
    """The rc to read, or None when there is none. A path given (or in $ADVERTCAFE_CONFIG) must exist."""
    for given in (explicit, os.environ.get(CONFIG_ENV)):
        if given:
            path = Path(given).expanduser()
            if not path.is_file():
                raise AdvertcafeError(f"no such config file: {path}")
            return path
    for candidate in (Path.cwd() / FILE_NAME, Path.home() / FILE_NAME):
        if candidate.is_file():
            return candidate
    return None


def load(explicit: str | None = None, target: str = "default") -> dict:
    """{"api_key", "api_url", "client_id", "path"}: a value is None when neither the file nor the environment
    sets it; "path" is the file read (None when only the environment was used)."""
    path = find(explicit)
    values: dict = {key: None for key in KEYS}
    if path is not None:
        values.update(_read(path, target))
    for key in KEYS:
        env = os.environ.get(f"{config.ENV_PREFIX}_{key.upper()}", "").strip()
        if env:
            values[key] = env
    values["path"] = str(path) if path else None
    return values


def _read(path: Path, target: str) -> dict:
    raw = path.read_text()
    if not any(line.strip().startswith("[") for line in raw.splitlines()):
        raw = f"[{target}]\n" + raw
    parser = configparser.ConfigParser(interpolation=None)
    try:
        parser.read_string(raw, source=str(path))
    except configparser.Error as exc:
        raise AdvertcafeError(f"{path} is not a valid rc file: {exc.__class__.__name__}") from None
    if parser.has_section(target):
        section = dict(parser[target])
    elif target == "default":
        section = dict(parser.defaults())
    else:
        raise AdvertcafeError(f"{path} has no [{target}] section")
    found = {}
    for key in KEYS:
        value = (section.get(key) or "").strip().strip('"').strip("'")
        if value:
            found[key] = value
    return found
