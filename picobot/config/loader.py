"""Configuration loading utilities."""

import json
from pathlib import Path
from typing import Any

from picobot.config.schema import Config


def get_config_path() -> Path:
    """Get the default configuration file path."""
    return Path.home() / ".picobot" / "config.json"


def get_data_dir() -> Path:
    """Get the picobot data directory."""
    from picobot.utils.helpers import get_data_path
    return get_data_path()


def _migrate_config(data: dict) -> dict:
    """Migrate old config fields to sandbox section if not already present."""
    if "sandbox" in data:
        return data  # already migrated
    sandbox = {}
    # tools.exec.timeout -> sandbox.exec.timeout_seconds
    tools = data.get("tools", {})
    exec_cfg = tools.get("exec", {})
    if "timeout" in exec_cfg:
        sandbox.setdefault("exec", {})["timeout_seconds"] = exec_cfg["timeout"]
    # tools.restrict_to_workspace -> sandbox.filesystem.restrict_to_workspace
    # Handle both camelCase (raw JSON) and snake_case keys
    restrict = tools.get("restrict_to_workspace", tools.get("restrictToWorkspace"))
    if restrict is not None:
        sandbox.setdefault("filesystem", {})["restrict_to_workspace"] = restrict
    allow = tools.get("allow_paths", tools.get("allowPaths"))
    if allow is not None:
        sandbox.setdefault("filesystem", {})["allow_paths"] = allow
    block = tools.get("block_paths", tools.get("blockPaths"))
    if block is not None:
        sandbox.setdefault("filesystem", {})["block_paths"] = block
    # agents.defaults.max_tool_iterations -> sandbox.budget.max_tool_iterations
    agents = data.get("agents", {})
    defaults = agents.get("defaults", {})
    max_iters = defaults.get("max_tool_iterations", defaults.get("maxToolIterations"))
    if max_iters is not None:
        sandbox.setdefault("budget", {})["max_tool_iterations"] = max_iters
    if sandbox:
        data = dict(data)
        data["sandbox"] = sandbox
    return data


def load_config(config_path: Path | None = None) -> Config:
    """Load configuration from file or create default."""
    path = config_path or get_config_path()

    if path.exists():
        try:
            with open(path) as f:
                data = json.load(f)
            data = _migrate_config(data)
            return Config.model_validate(convert_keys(data))
        except (json.JSONDecodeError, ValueError) as e:
            print(f"Warning: Failed to load config from {path}: {e}")
            print("Using default configuration.")

    return Config()


def save_config(config: Config, config_path: Path | None = None) -> None:
    """Save configuration to file."""
    path = config_path or get_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    data = config.model_dump()
    data = convert_to_camel(data)

    with open(path, "w") as f:
        json.dump(data, f, indent=2)


def convert_keys(data: Any) -> Any:
    """Convert camelCase keys to snake_case for Pydantic."""
    if isinstance(data, dict):
        return {camel_to_snake(k): convert_keys(v) for k, v in data.items()}
    if isinstance(data, list):
        return [convert_keys(item) for item in data]
    return data


def convert_to_camel(data: Any) -> Any:
    """Convert snake_case keys to camelCase."""
    if isinstance(data, dict):
        return {snake_to_camel(k): convert_to_camel(v) for k, v in data.items()}
    if isinstance(data, list):
        return [convert_to_camel(item) for item in data]
    return data


def camel_to_snake(name: str) -> str:
    """Convert camelCase to snake_case."""
    result = []
    for i, char in enumerate(name):
        if char.isupper() and i > 0:
            result.append("_")
        result.append(char.lower())
    return "".join(result)


def snake_to_camel(name: str) -> str:
    """Convert snake_case to camelCase."""
    components = name.split("_")
    return components[0] + "".join(x.title() for x in components[1:])
