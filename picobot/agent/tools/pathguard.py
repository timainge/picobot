"""Centralized path access control for agent tools."""

from pathlib import Path


class PathGuard:
    """
    Path access control with allow/block lists.

    When restrict_to_workspace is True:
      - Only paths under workspace are allowed
      - allow_paths grants exceptions (paths outside workspace that are OK)

    When restrict_to_workspace is False:
      - All paths are allowed by default
      - block_paths denies access to specific paths

    If a path matches both allow and block, block wins.
    """

    def __init__(
        self,
        workspace: Path | None = None,
        restrict_to_workspace: bool = False,
        allow_paths: list[str | Path] | None = None,
        block_paths: list[str | Path] | None = None,
    ):
        self.workspace = workspace.resolve() if workspace else None
        self.restrict_to_workspace = restrict_to_workspace
        self.allow_paths = [Path(p).expanduser().resolve() for p in (allow_paths or [])]
        self.block_paths = [Path(p).expanduser().resolve() for p in (block_paths or [])]

    def check(self, path: str | Path) -> str | None:
        """
        Check if a path is accessible.

        Returns None if allowed, or an error message if blocked.
        """
        resolved = Path(path).expanduser().resolve()

        # Block list always wins
        if self._matches_any(resolved, self.block_paths):
            return f"Access denied: {path} is in the block list"

        if self.restrict_to_workspace:
            # Must be under workspace OR on the allow list
            if self._is_under(resolved, self.workspace):
                return None
            if self._matches_any(resolved, self.allow_paths):
                return None
            return f"Access denied: {path} is outside workspace {self.workspace}"

        # Unrestricted mode — everything not blocked is fine
        return None

    def _is_under(self, path: Path, parent: Path | None) -> bool:
        """Check if path is equal to or under parent."""
        if parent is None:
            return False
        try:
            path.relative_to(parent)
            return True
        except ValueError:
            return False

    def _matches_any(self, path: Path, patterns: list[Path]) -> bool:
        """Check if path is equal to or under any of the pattern paths."""
        return any(self._is_under(path, p) for p in patterns)
