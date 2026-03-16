"""Shell execution tool."""

import asyncio
import os
import re
from pathlib import Path
from typing import Any

from picobot.agent.tools.base import Tool
from picobot.agent.tools.pathguard import PathGuard

_SENTINEL = "__PICOBOT_CMD_DONE__"
_OFFLOAD_THRESHOLD = 4000  # chars — outputs larger than this get saved to tmp/


class PersistentShell:
    """A single long-running bash process shared across exec calls in a session."""

    def __init__(self, cwd: str, timeout: int = 60):
        self._cwd = cwd
        self._timeout = timeout
        self._proc: asyncio.subprocess.Process | None = None
        self._lock = asyncio.Lock()

    async def start(self) -> None:
        self._proc = await asyncio.create_subprocess_shell(
            "bash",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            cwd=self._cwd,
        )

    async def run(self, command: str) -> str:
        """Run a command and return combined stdout+stderr."""
        async with self._lock:
            if self._proc is None or self._proc.returncode is not None:
                await self.start()
            payload = f"{command}\necho {_SENTINEL}\n"
            self._proc.stdin.write(payload.encode())
            await self._proc.stdin.drain()
            lines = []
            async for line in self._read_until_sentinel():
                lines.append(line)
            return "".join(lines).rstrip()

    async def _read_until_sentinel(self):
        try:
            async with asyncio.timeout(self._timeout):
                while True:
                    line = await self._proc.stdout.readline()
                    decoded = line.decode(errors="replace")
                    if decoded.strip() == _SENTINEL:
                        return
                    yield decoded
        except TimeoutError:
            yield f"\nError: Command timed out after {self._timeout} seconds"

    async def close(self) -> None:
        if self._proc and self._proc.returncode is None:
            try:
                self._proc.stdin.write(b"exit 0\n")
                await self._proc.stdin.drain()
                await asyncio.wait_for(self._proc.wait(), timeout=5.0)
            except Exception:
                self._proc.kill()


class ExecTool(Tool):
    """Tool to execute shell commands."""

    def __init__(
        self,
        timeout: int = 60,
        working_dir: str | None = None,
        deny_patterns: list[str] | None = None,
        allow_patterns: list[str] | None = None,
        path_guard: PathGuard | None = None,
        shell: PersistentShell | None = None,
        session_tmp: Path | None = None,
    ):
        self.timeout = timeout
        self.working_dir = working_dir
        self.deny_patterns = deny_patterns or [
            r"\brm\s+-[rf]{1,2}\b",          # rm -r, rm -rf, rm -fr
            r"\bdel\s+/[fq]\b",              # del /f, del /q
            r"\brmdir\s+/s\b",               # rmdir /s
            r"\b(format|mkfs|diskpart)\b",   # disk operations
            r"\bdd\s+if=",                   # dd
            r">\s*/dev/sd",                  # write to disk
            r"\b(shutdown|reboot|poweroff)\b",  # system power
            r":\(\)\s*\{.*\};\s*:",          # fork bomb
        ]
        self.allow_patterns = allow_patterns or []
        self.path_guard = path_guard
        self._shell = shell
        self._session_tmp = session_tmp

    @property
    def name(self) -> str:
        return "exec"

    @property
    def description(self) -> str:
        return "Execute a shell command and return its output. Use with caution."

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "The shell command to execute"
                },
                "working_dir": {
                    "type": "string",
                    "description": "Optional working directory for the command"
                }
            },
            "required": ["command"]
        }

    async def execute(self, command: str, working_dir: str | None = None, **kwargs: Any) -> str:
        raw_cwd = working_dir or self.working_dir or os.getcwd()
        # Resolve tmp/ working dir to session_tmp
        if self._session_tmp is not None and isinstance(raw_cwd, str):
            p = Path(raw_cwd)
            if not p.is_absolute() and p.parts and p.parts[0] == "tmp":
                self._session_tmp.mkdir(parents=True, exist_ok=True)
                raw_cwd = str(self._session_tmp / Path(*p.parts[1:])) if len(p.parts) > 1 else str(self._session_tmp)
        cwd = raw_cwd
        guard_error = self._guard_command(command, cwd)
        if guard_error:
            return guard_error

        if self._shell is not None:
            try:
                result = await self._shell.run(command)
            except Exception as e:
                return f"Error executing command: {str(e)}"
        else:
            try:
                process = await asyncio.create_subprocess_shell(
                    command,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    cwd=cwd,
                )

                try:
                    stdout, stderr = await asyncio.wait_for(
                        process.communicate(),
                        timeout=self.timeout
                    )
                except asyncio.TimeoutError:
                    process.kill()
                    return f"Error: Command timed out after {self.timeout} seconds"

                output_parts = []

                if stdout:
                    output_parts.append(stdout.decode("utf-8", errors="replace"))

                if stderr:
                    stderr_text = stderr.decode("utf-8", errors="replace")
                    if stderr_text.strip():
                        output_parts.append(f"STDERR:\n{stderr_text}")

                if process.returncode != 0:
                    output_parts.append(f"\nExit code: {process.returncode}")

                result = "\n".join(output_parts) if output_parts else "(no output)"

            except Exception as e:
                return f"Error executing command: {str(e)}"

        # Offload large outputs to tmp/ file
        if self._session_tmp is not None and len(result) > _OFFLOAD_THRESHOLD:
            import hashlib
            tag = hashlib.md5(result.encode()).hexdigest()[:8]
            out_file = self._session_tmp / f"exec_{tag}.md"
            self._session_tmp.mkdir(parents=True, exist_ok=True)
            out_file.write_text(result, encoding="utf-8")
            return (
                f"[output too large ({len(result)} chars) — saved to tmp/exec_{tag}.md]\n"
                f"Preview:\n{result[:500]}...\n\n"
                f"Use read_file(\"tmp/exec_{tag}.md\") to access the full output."
            )

        # Truncate very long output
        max_len = 10000
        if len(result) > max_len:
            result = result[:max_len] + f"\n... (truncated, {len(result) - max_len} more chars)"

        return result

    def _guard_command(self, command: str, cwd: str) -> str | None:
        """Best-effort safety guard for potentially destructive commands."""
        cmd = command.strip()
        lower = cmd.lower()

        for pattern in self.deny_patterns:
            if re.search(pattern, lower):
                return "Error: Command blocked by safety guard (dangerous pattern detected)"

        if self.allow_patterns:
            if not any(re.search(p, lower) for p in self.allow_patterns):
                return "Error: Command blocked by safety guard (not in allowlist)"

        if self.path_guard:
            # Check for path traversal, but skip URL-like strings (https://...)
            for token in cmd.split():
                if ("../" in token or "..\\" in token) and "://" not in token:
                    return "Error: Command blocked by safety guard (path traversal detected)"

            win_paths = re.findall(r"[A-Za-z]:\\[^\\\"']+", cmd)
            posix_paths = re.findall(r"(?:^|[\s|>])(/[^\s\"'>]+)", cmd)

            for raw in win_paths + posix_paths:
                try:
                    p = Path(raw.strip()).resolve()
                except Exception:
                    continue
                if p.is_absolute():
                    error = self.path_guard.check(p)
                    if error:
                        return f"Error: Command blocked by safety guard ({error})"

            # Resolve relative path tokens against cwd and check via PathGuard
            cwd_path = Path(cwd).resolve()
            for token in cmd.split():
                # Skip flags, operators, URLs, absolute paths (already checked)
                if token.startswith("-") or token in ("|", ">", ">>", "<", "&&", "||", ";"):
                    continue
                if token.startswith("/") or "://" in token:
                    continue
                # Skip tokens that don't look like paths
                if "/" not in token and "\\" not in token:
                    continue
                try:
                    resolved = (cwd_path / token).resolve()
                    error = self.path_guard.check(resolved)
                    if error:
                        return f"Error: Command blocked by safety guard ({error})"
                except Exception:
                    continue

        return None
