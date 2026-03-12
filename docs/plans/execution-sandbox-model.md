# Execution & Sandbox Model — Implementation Plan

Decision paper: `.dev/execution-sandbox-model.md`
Roadmap phase: post-9D (or interleaved — Phase 1 tasks are low-risk and high-value now)

---

## Overview

Three phases of increasing scope. Each is independently shippable and adds value without the next.

```
Phase 1: Local improvements      — persistent shell, session tmp, git-explicit, env context, write policy
Phase 2: Container sandbox        — depends on Phase 1 (persistent shell interface already abstracted)
Phase 3: Multi-instance / hosted  — depends on Phase 1 (git model) and Phase 2 (container per instance)
```

---

## Phase 1: Local improvements

Seven tasks. Tasks 1–4 are independent and can be done in parallel. Tasks 5–7 depend on 1 and 4 respectively.

```
T1 (persistent shell) ──────────────────────────────────┐
T2 (session tmp)  ──────────────────────────────────────┤
T3 (env context block) ─────────────────────────────────┤── T5 (agent instructions + AGENTS.md)
T4 (unified sandbox config) ────────────────────────────┘
T6 (git-explicit + stop hook) — depends on T1 (shell must exist before stop hook wires in)
T7 (write policy enforcement) — depends on T4 (config defines protected_files)
```

---

### T1: Persistent bash session

**Why:** every `exec` call currently spawns a fresh subprocess. `cd`, `source .venv/bin/activate`, and `export` die immediately. LLMs have to compound-chain commands to work around this, which is error-prone. All serious coding agents use a persistent shell.

**What changes:** `picobot/agent/tools/shell.py`

Replace `asyncio.create_subprocess_shell` per call with a long-running bash process per session. Commands are written to stdin; output is read until a sentinel line.

```python
SENTINEL = "__PICOBOT_CMD_DONE__"

class PersistentShell:
    """A single long-running bash process shared across exec calls in a session."""

    def __init__(self, cwd: str, timeout: int = 60):
        self._cwd = cwd
        self._timeout = timeout
        self._proc: asyncio.subprocess.Process | None = None

    async def start(self):
        self._proc = await asyncio.create_subprocess_shell(
            "bash",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            cwd=self._cwd,
        )

    async def run(self, command: str) -> str:
        """Run a command and return combined stdout+stderr."""
        if self._proc is None:
            await self.start()
        payload = f"{command}\necho {SENTINEL}\n"
        self._proc.stdin.write(payload.encode())
        await self._proc.stdin.drain()
        lines = []
        async for line in self._read_until_sentinel():
            lines.append(line)
        return "".join(lines).rstrip()

    async def _read_until_sentinel(self):
        async with asyncio.timeout(self._timeout):
            while True:
                line = await self._proc.stdout.readline()
                decoded = line.decode(errors="replace")
                if decoded.strip() == SENTINEL:
                    return
                yield decoded

    async def close(self):
        if self._proc and self._proc.returncode is None:
            self._proc.stdin.write(b"exit 0\n")
            await self._proc.stdin.drain()
            await self._proc.wait()
```

`ExecTool` holds a `PersistentShell` instance. `AgentLoop` creates it at session start and closes it at session end (in the `finally` block of `process_direct`).

Working directory changes (`cd`) now persist across calls. Env vars (`export`) persist. Venv activation (`source .venv/bin/activate`) persists.

**Shell parameter:**

Add `exec.persistent_shell: bool = True` to config (T4). The `PersistentShell` is only used when enabled; fallback to current subprocess model when disabled. This makes the behaviour configurable and allows gradual rollout.

**ExecTool changes:**
- Accept optional `PersistentShell` in constructor
- `execute()` routes to shell if present, subprocess if not
- `_guard_command()` is unchanged — runs on every call regardless

**AgentLoop changes:**
- `process_direct()`: create `PersistentShell(cwd=str(workspace))` at start, inject into `ExecTool`, `await shell.close()` in `finally`
- Sub-agents get their own `PersistentShell` (same as they get their own tool instances)

**Files changed:**
- `picobot/agent/tools/shell.py` — `PersistentShell` class, `ExecTool` routing (~120 LOC)
- `picobot/agent/loop.py` — create/close shell in `process_direct` (~15 LOC)
- `picobot/agent/subagent.py` — same for sub-agent loop (~10 LOC)

**Tests:**
- Unit: `PersistentShell.run()` — single command, multiline output, sentinel not in output
- Unit: state persistence — `cd /tmp` then `pwd` returns `/tmp`
- Unit: `export FOO=bar` then `echo $FOO` returns `bar`
- Unit: `source .venv/bin/activate` then `which python` returns venv python
- Unit: timeout fires after `exec.timeout` seconds
- Unit: process crash — next `run()` call restarts shell
- Integration: `ExecTool.execute()` with persistent shell enabled/disabled

---

### T2: Session-scoped tmp directory

**Why:** task scratch files land at the workspace root and get git-committed. Parallel sessions clobber each other's scratch. The workspace should stay clean between tasks.

**What changes:** `picobot/agent/tools/filesystem.py`, `picobot/agent/loop.py`, `picobot/agent/context.py`, `~/.picobot/workspace/.gitignore`

**Routing:** when any file tool receives a path starting with `tmp/`, resolve it to `~/.picobot/sessions/<session-id>/tmp/<rest>` instead of `workspace/tmp/<rest>`. This keeps session scratch off the workspace entirely.

```python
def _resolve_path(self, path: str) -> Path:
    p = Path(path)
    # Session-scoped scratch
    if not p.is_absolute() and (p.parts[0] == "tmp" if p.parts else False):
        return self._session_tmp / Path(*p.parts[1:])
    # Existing logic: relative → workspace, absolute/~ → as-is
    ...
```

`ExecTool` receives the same `session_tmp` path and resolves `working_dir="tmp/"` identically.

**Session tmp lifecycle:**
- Created lazily on first `tmp/` access during a session (not at session start — most sessions won't need it)
- Path: `~/.picobot/sessions/<session-id>/tmp/`
- `picobot clean` wipes all `~/.picobot/sessions/*/tmp/` dirs
- For eval tasks: runner already uses `tempfile.mkdtemp()` per task; `session_tmp` for eval tasks points there. No change to eval isolation.

**System prompt injection** (in `context.py`):
```
Scratch directory: tmp/  — session-scoped, ephemeral, not git-tracked.
Use tmp/ for working files. Do not use it for outputs you want to keep.
```

**Workspace .gitignore:** add `tmp/` so any stray writes at the workspace root level are also ignored.

**Files changed:**
- `picobot/agent/tools/filesystem.py` — `_resolve_path()` intercept for `tmp/` (~20 LOC)
- `picobot/agent/tools/shell.py` — `working_dir="tmp/"` resolution in `ExecTool.execute()` (~10 LOC)
- `picobot/agent/loop.py` — pass `session_tmp` to tool constructors (~10 LOC)
- `picobot/agent/context.py` — inject scratch directory line (~5 LOC)
- `picobot/cli/commands.py` — pass `session_id` through to tool setup if not already (~5 LOC)
- `~/.picobot/workspace/.gitignore` — add `tmp/`
- `picobot/cli/commands.py` `_create_workspace_templates()` — add `tmp/` to .gitignore template

**Tests:**
- Unit: `_resolve_path("tmp/foo.txt")` → session tmp dir / `foo.txt`
- Unit: `_resolve_path("notmp/foo.txt")` → workspace / `notmp/foo.txt` (no false intercept)
- Unit: `_resolve_path("/abs/path")` → unchanged
- Integration: write to `tmp/`, verify file is NOT in workspace, IS in session tmp dir
- Integration: `picobot clean` removes session tmp dirs

---

### T3: Environment context block

**Why:** agents use `brew install` on Linux and `apt-get` on macOS because they have no idea what environment they're in. This causes silent failures in eval and in real use.

**What changes:** `picobot/agent/context.py`

Add `_detect_environment() -> dict` that runs once at `ContextBuilder` init:

```python
def _detect_environment(self) -> dict:
    import platform, shutil, sys
    env = {
        "mode": "local",  # overridden to "container" if PICOBOT_CONTAINER=1
        "os": platform.system(),         # "Darwin" | "Linux"
        "os_version": platform.version(),
        "python": sys.executable,
        "python_version": platform.python_version(),
        "shell": os.environ.get("SHELL", "bash"),
        "pkg_manager": None,
    }
    if shutil.which("brew"):
        env["pkg_manager"] = "homebrew"
    elif shutil.which("apt-get"):
        env["pkg_manager"] = "apt"
    elif shutil.which("dnf"):
        env["pkg_manager"] = "dnf"
    if os.environ.get("PICOBOT_CONTAINER"):
        env["mode"] = "container"
        env["pkg_manager"] = "apt"   # container image is always Debian-based
    return env
```

Injected into system prompt as a block after the identity section:

```markdown
## Execution Environment

Mode: local
OS: macOS 15.2 (Darwin)
Package manager: homebrew  →  brew install <pkg>
Python: /opt/homebrew/bin/python3  (3.12.4)
Shell: /bin/zsh  [persistent session — cd, source, export persist across exec calls]
Scratch: tmp/  (session-scoped, ephemeral, not git-tracked)
Projects: ~/Projects/  (separate git repos — use these for multi-file project work)
```

**Files changed:**
- `picobot/agent/context.py` — `_detect_environment()`, inject block in `build_system_prompt()` (~50 LOC)

**Tests:**
- Unit: `_detect_environment()` returns expected keys
- Unit: `PICOBOT_CONTAINER=1` env var overrides mode and pkg_manager
- Unit: system prompt contains environment block

---

### T4: Unified sandbox config

**Why:** permissions config is scattered across `agents.defaults.max_tool_iterations`, `tools.restrict_to_workspace`, `tools.allow_paths`, `tools.exec.timeout`. Hard to reason about, hard to extend for container mode.

**What changes:** `picobot/config/schema.py`, readers throughout

Add a `sandbox` section to `Config`. Migrate existing fields to it with backwards-compatible aliases.

```python
class ExecSandboxConfig(BaseModel):
    enabled: bool = True
    persistent_shell: bool = True
    timeout_seconds: int = 60          # replaces tools.exec.timeout
    deny_patterns: list[str] = Field(default_factory=list)  # merged with built-ins

class FilesystemSandboxConfig(BaseModel):
    restrict_to_workspace: bool = False  # replaces tools.restrict_to_workspace
    allow_paths: list[str] = Field(default_factory=list)
    block_paths: list[str] = Field(default_factory=list)
    tmp: str = "session"               # "session" | "persistent" | "disabled"

class NetworkSandboxConfig(BaseModel):
    enabled: bool = True
    egress_allowlist: list[str] = Field(default_factory=list)
    block_domains: list[str] = Field(default_factory=list)

class BudgetSandboxConfig(BaseModel):
    max_tokens_per_session: int | None = None
    max_cost_usd_per_session: float | None = None
    max_tool_iterations: int = 200     # replaces agents.defaults.max_tool_iterations
    soft_limit: int = 20

class WritePolicyConfig(BaseModel):
    protected_files: list[str] = Field(default_factory=lambda: [
        "AGENTS.md", "SOUL.md", "IDENTITY.md"
    ])
    require_confirmation: list[str] = Field(default_factory=lambda: [
        "USER.md", "skills/*/SKILL.md"
    ])

class SandboxConfig(BaseModel):
    mode: str = "local"                # "local" | "container"
    exec: ExecSandboxConfig = Field(default_factory=ExecSandboxConfig)
    filesystem: FilesystemSandboxConfig = Field(default_factory=FilesystemSandboxConfig)
    network: NetworkSandboxConfig = Field(default_factory=NetworkSandboxConfig)
    budget: BudgetSandboxConfig = Field(default_factory=BudgetSandboxConfig)
    write_policy: WritePolicyConfig = Field(default_factory=WritePolicyConfig)
```

Old field locations remain as computed properties (deprecated, removed in Phase 2):
```python
# tools.restrict_to_workspace → sandbox.filesystem.restrict_to_workspace
# agents.defaults.max_tool_iterations → sandbox.budget.max_tool_iterations
```

**Files changed:**
- `picobot/config/schema.py` — new `SandboxConfig`, deprecate old locations (~80 LOC)
- `picobot/config/loader.py` — migration: if old fields present in JSON, copy to new location (~30 LOC)
- All call sites that read old config paths — update to `config.sandbox.*`

**Tests:**
- Unit: `SandboxConfig` defaults are correct
- Unit: old config JSON with `tools.exec.timeout` migrates cleanly to `sandbox.exec.timeout_seconds`
- Unit: new config JSON with `sandbox.*` loads correctly

---

### T5: Agent instructions update

**Why:** agents currently have no guidance on projects, scratch space, git, or write boundaries. This causes workspace pollution and inconsistent behaviour.

**What changes:** `workspace/AGENTS.md`, `workspace/.gitignore`, `picobot/cli/commands.py` (`_create_workspace_templates`)

Update `AGENTS.md` with:

```markdown
## Python Projects

For any multi-file Python work, create a project in ~/Projects/:
  git init ~/Projects/<name>
  cd ~/Projects/<name> && python -m venv .venv
  .venv/bin/pip install -e ".[dev]"

Register it in KB so you can find it again:
  kb store topic=projects title="<Name>" content="Path: ~/Projects/<name>/\n<description>"

Work in the project repo, not in the workspace.

## Scratch Space

Use tmp/ for working files, intermediate outputs, and anything you don't want to keep.
tmp/ is session-scoped and not git-tracked. It is cleaned on `picobot clean`.
Do not put outputs you want to persist in tmp/.

## Git

Your workspace is a git repository. Commit meaningful changes as you work:
  git add -A && git commit -m "short description"

Commit when you: store a KB entry, finish a task, make a notable change.
Don't commit tmp/ files (they're gitignored).

For projects in ~/Projects/, commit within the project repo.
To share workspace knowledge with other instances: git push

## What you can and cannot edit

You own: TODO.md, HEARTBEAT.md, knowledge/, tmp/, skills/ (create new skills freely)
Human-owned (do not write directly): AGENTS.md, SOUL.md, IDENTITY.md
Ask before writing: USER.md

To suggest changes to AGENTS.md or SOUL.md, write a KB journal entry describing
what you'd change and why. The human will review and apply it.

## Reflection

Capture observations about what worked and what didn't as KB journal entries:
  kb store topic=journal title="Session note: <topic>" content="..."

This feeds the improvement pipeline. Do not try to edit your own core instructions.
```

**Files changed:**
- `workspace/AGENTS.md` (live workspace) — update directly
- `picobot/cli/commands.py` `_create_workspace_templates()` — update template string for new installs
- `workspace/.gitignore` — add `tmp/`, `*.pyc`, `__pycache__/`, `.venv/` (venv accidentally created at root)

**Tests:**
- None required — content change; covered by eval tasks that exercise the patterns

---

### T6: Git-explicit session lifecycle + stop hook

**Why:** the silent auto-commit hides the agent's persistence model. Agents make commits with message "session end" that don't reflect what actually happened. The stop hook gives agents (and users) visibility and control.

**What changes:** `picobot/workspace/tracker.py`, `picobot/agent/loop.py`, `picobot/cli/commands.py`

**Remove:** `WorkspaceGit` auto-commit at session boundary (or make it opt-out via config).

**Add:** stop hook that runs at end of `process_direct()` in the `finally` block.

```python
async def _session_stop_hook(self, workspace: Path, session_id: str) -> None:
    """Check for uncommitted changes and prompt the agent to handle them."""
    git = WorkspaceGit(workspace)
    if not git.has_uncommitted_changes():
        return
    # Inject a system message back to the agent before final return
    # (only in non-eval, non-sub-agent contexts)
    if self._is_eval or self._depth > 0:
        git.commit_all(f"session {session_id}: auto-commit")
        return
    # Interactive / direct mode: let agent decide
    changed_files = git.list_changed_files()
    nudge = (
        f"[System: Session ending. You have uncommitted changes:\n"
        f"{chr(10).join(changed_files)}\n"
        f"Run git commands to commit, or leave them staged for next session.]"
    )
    # Run one more agent turn with the nudge
    await self._run_nudge(nudge)
```

`WorkspaceGit` additions:
```python
def has_uncommitted_changes(self) -> bool: ...
def list_changed_files(self) -> list[str]: ...
def commit_all(self, message: str) -> None: ...
```

**Config:** `sandbox.exec.auto_commit_on_session_end: bool = False` (default off for interactive, on for eval/daemon).

**Files changed:**
- `picobot/workspace/tracker.py` — `has_uncommitted_changes()`, `list_changed_files()` (~30 LOC)
- `picobot/agent/loop.py` — stop hook in `process_direct()` finally block (~40 LOC)

**Tests:**
- Unit: `has_uncommitted_changes()` returns True/False correctly
- Unit: stop hook fires when changes present, skips when clean
- Unit: eval context uses auto-commit, not nudge
- Unit: sub-agent context (depth > 0) uses auto-commit

---

### T7: Write policy enforcement

**Why:** agents can currently write to AGENTS.md via `write_file`. A prompt injection attack that modifies AGENTS.md can permanently change agent behaviour.

**What changes:** `picobot/agent/tools/filesystem.py`

`FilesystemTool.execute()` for `write_file` and `edit_file` actions checks the path against `sandbox.write_policy`:

```python
def _check_write_policy(self, path: Path) -> str | None:
    """Returns an error string if write is not permitted, else None."""
    rel = path.relative_to(self._workspace) if path.is_relative_to(self._workspace) else path
    rel_str = str(rel)
    for pattern in self._write_policy.protected_files:
        if fnmatch(rel_str, pattern):
            return (
                f"Write blocked: {rel_str} is a protected file (human-owned config). "
                f"To suggest changes, write a KB journal entry describing what you'd change and why."
            )
    for pattern in self._write_policy.require_confirmation:
        if fnmatch(rel_str, pattern):
            # In non-interactive contexts, block. In interactive, this is a future hook.
            return (
                f"Write to {rel_str} requires human confirmation. "
                f"Describe the intended change in a KB entry for human review."
            )
    return None
```

Protected files (default): `AGENTS.md`, `SOUL.md`, `IDENTITY.md`
Require confirmation (default): `USER.md`, `skills/*/SKILL.md`
Agent-owned (unrestricted): everything else in workspace

**Note:** this does not block `exec("echo ... > AGENTS.md")`. Shell commands bypass file tool checks — this is a known limitation in local mode (exec is an escape hatch). Container mode (Phase 2) is the real defence. This policy primarily prevents *accidental* writes and makes the intent explicit.

**Files changed:**
- `picobot/agent/tools/filesystem.py` — `_check_write_policy()`, call in write/edit paths (~40 LOC)

**Tests:**
- Unit: write to `AGENTS.md` returns error, not success
- Unit: write to `knowledge/user/note.md` succeeds
- Unit: write to `USER.md` returns confirmation-required message
- Unit: `sandbox.write_policy.protected_files = []` disables protection (opt-out)

---

## Phase 2: Container sandbox

Depends on: Phase 1 complete (T1–T7). The persistent shell abstraction (T1) makes it straightforward to swap the backend.

Five tasks. T8 must precede T9. T10–T12 are parallel after T9.

```
T8 (container image) → T9 (ExecTool container backend) → T10 (filesystem mount wiring)
                                                        → T11 (network egress proxy)
                                                        → T12 (picobot sandbox CLI)
```

---

### T8: picobot/sandbox Docker image

Build a minimal Debian-based image with the tools agents need for Python project work.

**Dockerfile** (`docker/sandbox/Dockerfile`):
```dockerfile
FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends \
    git curl jq wget unzip build-essential \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir uv
# picobot itself is NOT in the image — it runs on the host, tools run in container
WORKDIR /workspace
CMD ["bash"]
```

Image is kept minimal. System deps needed by specific projects are installed by the agent at runtime (`apt-get install -y ffmpeg`) or by user extending the image.

**`picobot sandbox build`** CLI command:
```
picobot sandbox build                  # build from bundled Dockerfile
picobot sandbox build --add ffmpeg,gh  # extend with extra packages
picobot sandbox build --tag myimage    # tag as custom image
```

**`picobot init --mode=container`**: pulls image if not present.

**Files changed:**
- `docker/sandbox/Dockerfile` (new)
- `picobot/cli/commands.py` — `sandbox_app` with `build` subcommand (~60 LOC)

---

### T9: ExecTool container backend

`ExecTool` gains a `ContainerShell` that runs commands inside a Docker container via `docker exec` into a persistent container process. The interface is identical to `PersistentShell` from T1.

```python
class ContainerShell:
    """Persistent shell running inside a Docker container."""

    def __init__(self, image: str, workspace_path: Path, session_tmp: Path,
                 extra_mounts: list[tuple[Path, str]], network_mode: str):
        self._image = image
        self._container_id: str | None = None
        self._workspace_path = workspace_path
        self._session_tmp = session_tmp
        self._extra_mounts = extra_mounts
        self._network_mode = network_mode

    async def start(self):
        mounts = [
            f"-v {self._workspace_path}:/workspace:rw",
            f"-v {self._session_tmp}:/workspace/tmp:rw",
        ]
        for host_path, container_path in self._extra_mounts:
            mounts.append(f"-v {host_path}:{container_path}")
        cmd = (
            f"docker run -d --rm --network={self._network_mode} "
            f"{' '.join(mounts)} "
            f"-w /workspace {self._image} bash"
        )
        proc = await asyncio.create_subprocess_shell(
            cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        stdout, _ = await proc.communicate()
        self._container_id = stdout.decode().strip()

    async def run(self, command: str) -> str:
        # Pipe command into container's bash via docker exec
        ...

    async def close(self):
        if self._container_id:
            await asyncio.create_subprocess_shell(f"docker stop {self._container_id}")
```

`AgentLoop` creates `ContainerShell` when `sandbox.mode == "container"`, `PersistentShell` otherwise. Same interface, transparent to `ExecTool`.

**Files changed:**
- `picobot/agent/tools/shell.py` — `ContainerShell` class (~80 LOC)
- `picobot/agent/loop.py` — shell factory based on `sandbox.mode` (~15 LOC)

---

### T10: Filesystem tool mount wiring

In container mode, file tools still write to the same paths on the host — the workspace is bind-mounted, so writes go through. No change to file tool logic needed.

What does change:
- `tmp/` routing (T2) points to a host path that is bind-mounted into container at `/workspace/tmp`
- Path guard must allow paths under the mount points
- `~/Projects/` mounts must be declared in `sandbox.container.extra_mounts`

**Files changed:**
- `picobot/agent/loop.py` — pass extra mounts from config to `ContainerShell` (~10 LOC)
- `picobot/config/schema.py` — add `ContainerConfig.extra_mounts` (~5 LOC)

---

### T11: Network egress proxy

In container mode, `--network=host` leaks isolation. `--network=none` breaks web tools. The right answer is a simple local proxy with an allowlist.

A lightweight proxy runs on the host (not in the container). The container's traffic is routed through it. The proxy checks each request against `sandbox.network.egress_allowlist`.

```
container ──HTTP→ localhost:8877 (egress proxy) ──→ internet (if allowed)
                                                ──→ blocked (if not on allowlist)
```

For the initial implementation, use a Docker network with explicit routing rather than a full proxy:

```
docker network create picobot-sandbox
# container joins this network; host proxy port is accessible via host-gateway
```

**Files changed:**
- `picobot/sandbox/proxy.py` (new) — simple asyncio HTTP proxy with allowlist (~120 LOC)
- `picobot/cli/commands.py` — start proxy alongside container in sandbox mode (~30 LOC)

**Tests:**
- Unit: proxy passes requests to allowlisted domains
- Unit: proxy blocks requests to non-allowlisted domains
- Unit: `sandbox.network.enabled = false` blocks all container network access

---

### T12: picobot sandbox CLI

User-facing interface for container management.

```
picobot sandbox build [--add pkg1,pkg2] [--tag name]  — build/extend image
picobot sandbox status                                  — show running containers
picobot sandbox clean                                   — remove stopped containers, dangling images
```

**Files changed:**
- `picobot/cli/commands.py` — `sandbox_app` subcommands (~80 LOC)

---

## Phase 3: Multi-instance / hosted

Depends on: Phase 1 (git-explicit model), Phase 2 (container per instance).

Three tasks, sequential.

---

### T13: Per-instance config and workspace

Allow multiple named picobot instances with separate identities, workspaces, and configs, sharing a common git remote for KB sync.

```
~/.picobot/
    config.json                    ← default instance
    instances/
        work/
            config.json            ← work instance (overrides defaults)
            workspace/             ← work workspace (own AGENTS.md, etc.)
        research/
            config.json
            workspace/
```

`picobot --instance work agent -m "..."` — run the work instance.

Each instance has its own:
- AGENTS.md / SOUL.md / IDENTITY.md (separate persona)
- TODO.md, HEARTBEAT.md (separate task lists)
- Session history
- knowledge/ (separate local clone, same remote → shared KB)

**Files changed:**
- `picobot/config/loader.py` — instance resolution from `--instance` flag (~40 LOC)
- `picobot/cli/commands.py` — `--instance` global option (~20 LOC)
- `picobot/cli/commands.py` — `picobot instance create <name>` command (~40 LOC)

---

### T14: Git-based KB sync at session boundaries

Automate push/pull around sessions when a remote is configured. This is the multi-instance knowledge sharing mechanism.

On session start:
```python
if config.knowledge.remote:
    git.pull_rebase(remote=config.knowledge.remote)
```

On session end (in stop hook from T6):
```python
if config.knowledge.remote and git.has_new_commits_to_push():
    git.push(remote=config.knowledge.remote)
```

Conflict resolution: KB entries are individual files. Two instances writing different entries don't conflict. Same entry conflicts use "theirs" strategy (later timestamp wins) as a default; user can resolve manually.

`picobot kb sync` already exists and wraps this. T14 makes it automatic at session boundaries when `knowledge.remote` is set.

**Files changed:**
- `picobot/workspace/tracker.py` — `pull_rebase()`, `push()`, `has_new_commits_to_push()` (~40 LOC)
- `picobot/agent/loop.py` — call pull at session start, push in stop hook (~20 LOC)

---

### T15: picobot instance CLI + documentation

```
picobot instance create <name> [--remote git-url]  — scaffold new instance
picobot instance list                              — list instances and status
picobot instance sync <name>                       — manual push/pull for instance
```

Document the multi-instance pattern in `docs/multi-instance.md`.

**Files changed:**
- `picobot/cli/commands.py` — `instance_app` commands (~100 LOC)
- `docs/multi-instance.md` (new)

---

## Summary table

| Task | Phase | Depends on | Files changed | Effort |
|------|-------|-----------|---------------|--------|
| T1: Persistent shell | 1 | — | shell.py, loop.py, subagent.py | M |
| T2: Session tmp | 1 | — | filesystem.py, shell.py, loop.py, context.py | S |
| T3: Env context block | 1 | — | context.py | S |
| T4: Unified sandbox config | 1 | — | schema.py, loader.py, call sites | M |
| T5: Agent instructions | 1 | T1,T2,T3 | AGENTS.md, templates | S |
| T6: Git-explicit + stop hook | 1 | T1 | tracker.py, loop.py | M |
| T7: Write policy | 1 | T4 | filesystem.py | S |
| T8: Container image | 2 | Phase 1 | Dockerfile, commands.py | S |
| T9: Container shell backend | 2 | T8 | shell.py, loop.py | M |
| T10: Mount wiring | 2 | T9 | loop.py, schema.py | S |
| T11: Egress proxy | 2 | T9 | sandbox/proxy.py, commands.py | L |
| T12: sandbox CLI | 2 | T9 | commands.py | S |
| T13: Per-instance config | 3 | Phase 1+2 | config/loader.py, commands.py | M |
| T14: KB sync at boundaries | 3 | T6, T13 | tracker.py, loop.py | S |
| T15: Instance CLI + docs | 3 | T13, T14 | commands.py, docs/ | S |

Effort: S = ~1 day, M = 2–3 days, L = 3–5 days

## Recommended start

T1 (persistent shell) is the highest-value single task — it fixes the most painful agent workflow issue and has zero user-visible breaking changes. T2 and T3 can be done in parallel by a second track. T4 is the foundation for Phase 2 and should follow immediately after T1–T3.
