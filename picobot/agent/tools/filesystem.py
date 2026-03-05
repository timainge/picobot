"""File system tools: read, write, edit."""

from pathlib import Path
from typing import Any

from picobot.agent.tools.base import Tool
from picobot.agent.tools.pathguard import PathGuard


def _resolve_path(path: str, guard: PathGuard | None = None, workspace: Path | None = None) -> Path:
    """Resolve path and enforce access control.

    If *workspace* is set and *path* is relative (not absolute, not ~/…),
    it is resolved against the workspace directory so agents can use short
    paths like ``data/config.json`` instead of long absolute paths.
    """
    p = Path(path)
    if workspace and not p.is_absolute() and not path.startswith("~"):
        resolved = (workspace / p).resolve()
    else:
        resolved = p.expanduser().resolve()
    if guard:
        error = guard.check(resolved)
        if error:
            raise PermissionError(error)
    return resolved


class ReadFileTool(Tool):
    """Tool to read file contents."""

    def __init__(self, guard: PathGuard | None = None, allowed_dir: Path | None = None, workspace: Path | None = None):
        if guard:
            self._guard = guard
        elif allowed_dir:
            self._guard = PathGuard(workspace=allowed_dir, restrict_to_workspace=True)
        else:
            self._guard = None
        self._workspace = workspace

    @property
    def name(self) -> str:
        return "read_file"

    @property
    def description(self) -> str:
        return "Read the contents of a file at the given path."

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "File path (relative to workspace, or absolute)"
                }
            },
            "required": ["path"]
        }

    async def execute(self, path: str, **kwargs: Any) -> str:
        try:
            file_path = _resolve_path(path, self._guard, self._workspace)
            if not file_path.exists():
                return f"Error: File not found: {path}"
            if not file_path.is_file():
                return f"Error: Not a file: {path}"

            content = file_path.read_text(encoding="utf-8")
            return content
        except PermissionError as e:
            return f"Error: {e}"
        except Exception as e:
            return f"Error reading file: {str(e)}"


class WriteFileTool(Tool):
    """Tool to write content to a file."""

    def __init__(self, guard: PathGuard | None = None, allowed_dir: Path | None = None, workspace: Path | None = None):
        if guard:
            self._guard = guard
        elif allowed_dir:
            self._guard = PathGuard(workspace=allowed_dir, restrict_to_workspace=True)
        else:
            self._guard = None
        self._workspace = workspace

    @property
    def name(self) -> str:
        return "write_file"

    @property
    def description(self) -> str:
        return "Write content to a file at the given path. Creates parent directories if needed."

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "File path (relative to workspace, or absolute)"
                },
                "content": {
                    "type": "string",
                    "description": "The content to write"
                }
            },
            "required": ["path", "content"]
        }

    async def execute(self, path: str, content: str, **kwargs: Any) -> str:
        try:
            file_path = _resolve_path(path, self._guard, self._workspace)
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(content, encoding="utf-8")
            return f"Successfully wrote {len(content)} bytes to {path}"
        except PermissionError as e:
            return f"Error: {e}"
        except Exception as e:
            return f"Error writing file: {str(e)}"


class EditFileTool(Tool):
    """Tool to edit a file by replacing text."""

    def __init__(self, guard: PathGuard | None = None, allowed_dir: Path | None = None, workspace: Path | None = None):
        if guard:
            self._guard = guard
        elif allowed_dir:
            self._guard = PathGuard(workspace=allowed_dir, restrict_to_workspace=True)
        else:
            self._guard = None
        self._workspace = workspace

    @property
    def name(self) -> str:
        return "edit_file"

    @property
    def description(self) -> str:
        return "Edit a file by replacing old_text with new_text. The old_text must exist exactly in the file."

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "File path (relative to workspace, or absolute)"
                },
                "old_text": {
                    "type": "string",
                    "description": "The exact text to find and replace"
                },
                "new_text": {
                    "type": "string",
                    "description": "The text to replace with"
                }
            },
            "required": ["path", "old_text", "new_text"]
        }

    async def execute(self, path: str, old_text: str, new_text: str, **kwargs: Any) -> str:
        try:
            file_path = _resolve_path(path, self._guard, self._workspace)
            if not file_path.exists():
                return f"Error: File not found: {path}"

            content = file_path.read_text(encoding="utf-8")

            if old_text not in content:
                return "Error: old_text not found in file. Make sure it matches exactly."

            # Count occurrences
            count = content.count(old_text)
            if count > 1:
                return f"Warning: old_text appears {count} times. Please provide more context to make it unique."

            new_content = content.replace(old_text, new_text, 1)
            file_path.write_text(new_content, encoding="utf-8")

            return f"Successfully edited {path}"
        except PermissionError as e:
            return f"Error: {e}"
        except Exception as e:
            return f"Error editing file: {str(e)}"


class ListDirTool(Tool):
    """Tool to list directory contents."""

    def __init__(self, guard: PathGuard | None = None, allowed_dir: Path | None = None, workspace: Path | None = None):
        if guard:
            self._guard = guard
        elif allowed_dir:
            self._guard = PathGuard(workspace=allowed_dir, restrict_to_workspace=True)
        else:
            self._guard = None
        self._workspace = workspace

    @property
    def name(self) -> str:
        return "list_dir"

    @property
    def description(self) -> str:
        return "List the contents of a directory."

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Directory path (relative to workspace, or absolute)"
                }
            },
            "required": ["path"]
        }

    async def execute(self, path: str, **kwargs: Any) -> str:
        try:
            dir_path = _resolve_path(path, self._guard, self._workspace)
            if not dir_path.exists():
                return f"Error: Directory not found: {path}"
            if not dir_path.is_dir():
                return f"Error: Not a directory: {path}"

            items = []
            for item in sorted(dir_path.iterdir()):
                prefix = "📁 " if item.is_dir() else "📄 "
                items.append(f"{prefix}{item.name}")

            if not items:
                return f"Directory {path} is empty"

            return "\n".join(items)
        except PermissionError as e:
            return f"Error: {e}"
        except Exception as e:
            return f"Error listing directory: {str(e)}"
