"""Ponytail mode configuration resolver.

Resolution order for default mode:
  1. PONYTAIL_DEFAULT_MODE environment variable
  2. Config file defaultMode field:
     - $XDG_CONFIG_HOME/ponytail/config.json (any platform, if set)
     - ~/.config/ponytail/config.json (Linux/macOS fallback)
     - %APPDATA%\\ponytail\\config.json (Windows fallback)
  3. 'full'
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

DEFAULT_MODE = "full"
VALID_MODES = frozenset({"off", "lite", "full", "ultra", "review"})
RUNTIME_MODES = frozenset({"off", "lite", "full", "ultra"})


def normalize_mode(mode: object) -> Optional[str]:
    """Normalize to a runtime mode name, or None if invalid."""
    if not isinstance(mode, str):
        return None
    normalized = mode.strip().lower()
    return normalized if normalized in RUNTIME_MODES else None


def normalize_config_mode(mode: object) -> Optional[str]:
    """Normalize to any valid mode (including 'review'), or None."""
    if not isinstance(mode, str):
        return None
    normalized = mode.strip().lower()
    return normalized if normalized in VALID_MODES else None


def get_config_dir() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg) / "ponytail"
    if os.name == "nt":
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
        return base / "ponytail"
    return Path.home() / ".config" / "ponytail"


def get_config_path() -> Path:
    return get_config_dir() / "config.json"


def get_default_mode() -> str:
    """Resolve the default ponytail mode from env → config → built-in default."""
    # 1. Environment variable (highest priority)
    env_mode = os.environ.get("PONYTAIL_DEFAULT_MODE")
    if env_mode:
        normalized = normalize_config_mode(env_mode)
        if normalized:
            return normalized

    # 2. Config file
    try:
        config = json.loads(get_config_path().read_text(encoding="utf-8"))
        file_mode = config.get("defaultMode")
        if file_mode:
            normalized = normalize_config_mode(file_mode)
            if normalized:
                return normalized
    except (FileNotFoundError, json.JSONDecodeError, KeyError):
        pass

    # 3. Built-in default
    return DEFAULT_MODE


def write_default_mode(mode: str) -> Optional[str]:
    """Persist a new default mode to the config file. Returns the normalized mode or None."""
    normalized = normalize_config_mode(mode)
    if not normalized:
        return None
    config_path = get_config_path()
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(
        json.dumps({"defaultMode": normalized}, indent=2) + "\n",
        encoding="utf-8",
    )
    return normalized
