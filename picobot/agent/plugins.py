"""Entry point plugin discovery for picobot tools."""

from __future__ import annotations

from importlib.metadata import entry_points

from loguru import logger

from picobot.agent.tools.base import Tool


def discover_tool_plugins(disabled: list[str] | None = None) -> list[type[Tool]]:
    """
    Discover Tool subclasses from installed pip packages.

    Scans the 'picobot.tools' entry point group. Each entry point should
    point to a Tool subclass.

    Args:
        disabled: List of entry point names to skip.

    Returns:
        List of Tool subclasses (not instances).
    """
    disabled_set = set(disabled or [])
    tools: list[type[Tool]] = []

    try:
        eps = entry_points(group="picobot.tools")
    except Exception as e:
        logger.warning(f"Failed to scan entry points: {e}")
        return tools

    for ep in eps:
        if ep.name in disabled_set:
            logger.debug(f"Skipping disabled plugin: {ep.name}")
            continue

        try:
            tool_class = ep.load()
            if isinstance(tool_class, type) and issubclass(tool_class, Tool):
                tools.append(tool_class)
                logger.info(f"Discovered plugin tool: {ep.name} -> {tool_class.__name__}")
            else:
                logger.warning(
                    f"Plugin {ep.name} does not point to a Tool subclass, skipping"
                )
        except Exception as e:
            logger.warning(f"Failed to load plugin tool {ep.name}: {e}")

    return tools


def list_plugin_info() -> list[dict]:
    """
    List available plugin entry points with metadata.

    Returns list of dicts with: name, module, loaded (bool), error (str|None)
    Useful for diagnostics/status commands.
    """
    results = []

    try:
        eps = entry_points(group="picobot.tools")
    except Exception:
        return results

    for ep in eps:
        info = {"name": ep.name, "module": str(ep.value), "loaded": False, "error": None}
        try:
            tool_class = ep.load()
            if isinstance(tool_class, type) and issubclass(tool_class, Tool):
                info["loaded"] = True
            else:
                info["error"] = "Not a Tool subclass"
        except Exception as e:
            info["error"] = str(e)
        results.append(info)

    return results
