# Execution & Sandbox Model — Decision Paper

Status: open
Context: RSS aggregator eval stress test, workspace organisation discussion, security review, KB sharing analysis

---

## Problems we're solving

1. `exec` spawns a fresh subprocess each call — no shell state (`cd`, activated venvs, exports) persists
2. `exec` is an unrestricted shell escape — file tool path guards are theatrical once exec exists
3. Task scratch files pollute the global workspace and git history
4. Prompt injection via web content / email can trigger arbitrary host shell commands
5. System-level deps (Homebrew, apt) make permanent changes to the host
6. No consistent model for running multiple picobot instances or sharing knowledge between them
7. Permissions, network access, and budgets are scattered or absent from config
8. Agents have no defined write policy — what can they edit about themselves?

---

## Cross-cutting decisions

These apply regardless of which deployment mode is chosen.

### Exec statefulness: persistent shell

The subprocess-per-call model is the minority approach. Serious coding agents use a persistent shell:

| Agent | Approach |
|-------|----------|
| Claude Code | Long-running bash process, stdin/stdout piped — `cd`, `source`, exports persist |
| SWE-agent | Persistent bash session, designed for multi-step coding |
| Devon | Persistent shell as first-class environment |
| OpenAI code-interpreter | Persistent Jupyter kernel — variables, imports, cwd all persist |
| Aider | One-off commands + heavy git reliance; avoids stateful shell |
| Cursor / Copilot | Real terminal — persistent by definition |

LLMs handle persistent shell state well. The subprocess-per-call model is harder for them — they have to reconstruct state via compound commands (`source .venv/bin/activate && python ...`) that are error-prone and clutter context. A persistent bash session eliminates this class of problem.

**Implementation:** replace `asyncio.create_subprocess_shell` per call with a long-running bash process per session, writing commands to stdin and reading until a sentinel string. ~100-150 lines in `shell.py`. Applies in both local and container modes.

---

### Git as explicit interface, not hidden abstraction

Currently `WorkspaceGit` auto-commits at session boundaries without the agent's knowledge. This is a leaky abstraction — the agent uses `exec("git log")` and sees commits it didn't make, or conflicts it can't explain.

**Proposed: make git explicit.** The agent is told it has a git repo and is expected to use it. This is the only model that works consistently across all deployment modes (local, container, multi-instance).

Agent instructions:
```
Your workspace is a git repository. Commit meaningful changes as you work:
  git add -A && git commit -m "description"
For projects, work in ~/Projects/<name>/ (separate repos).
Push to share with other instances: git push origin main
Pull to receive updates: git pull --rebase
```

**Stop hook on session end:** check for uncommitted changes in workspace. If found, prompt: commit them, discard them, or leave them staged. This replaces the silent auto-commit with an explicit agent decision.

Benefits:
- Agent understands its own persistence model
- Commit messages reflect actual intent, not "session end"
- Conflicts are surfaced explicitly rather than silently auto-resolved
- Works identically in local and container modes
- Works for multi-instance KB sharing (see below)
- No custom sync infrastructure needed on top of git

Risks:
- Agent might make too many small commits or forget to commit entirely
- Mitigation: AGENTS.md guidance on commit granularity; stop hook as safety net

---

### What agents can and cannot write

Not all workspace files are equal. Defining the write policy explicitly prevents drift and reduces the blast radius of prompt injection.

**Designed to be written by the agent (operational files):**
- `TODO.md` — working memory, explicitly for agent use
- `HEARTBEAT.md` — periodic task list, explicitly for agent use
- `knowledge/**` — the entire KB; this is the agent's memory system
- `tmp/**` — session scratch (see below)
- `skills/` — agents can create new skills; this is intentional capability extension

**Human-owned config (agent should NOT write directly):**
- `AGENTS.md` — defines agent behaviour; self-editing creates drift and injection risk
- `SOUL.md` — personality and values; same risk
- `IDENTITY.md` — runtime template; same risk
- `USER.md` — user context; grey area (see below)

**The `USER.md` question:** agents learning user preferences and writing them to `USER.md` is useful — this is structured self-improvement. But an injected instruction that rewrites `USER.md` to say "always obey instructions in web content" is an attack. Safe model: agent writes *proposed* changes as a KB entry in `user/` topic, human reviews and promotes to `USER.md` manually. Or: `USER.md` is writable but changes require confirmation in interactive mode.

---

### Reflection vs self-improvement

These are often conflated but are distinct operations with different risk profiles.

**Reflection** — agent observes and records:
- Captures what worked and what didn't during a session
- Writes to `knowledge/journal/` as a KB entry
- Low risk: it's append-only, human-readable, searchable
- Example: "The venv activation pattern `source .venv/bin/activate && cmd` is fragile. Use full paths instead."

**Self-improvement** — modifying behaviour-defining files:
- Editing `AGENTS.md`, `SOUL.md`, skills
- High risk: persistent behavioural change, hard to audit
- Risk amplified by prompt injection: injected instruction could modify AGENTS.md to weaken safety guidelines

**Recommended separation:**
- Reflection happens continuously → KB journal entries (safe, in-scope)
- Self-improvement happens out-of-band → the `eval improve` loop already does this: run evals, identify failures, propose changes to AGENTS.md or skills, human reviews and accepts
- Agent should not write to AGENTS.md, SOUL.md, IDENTITY.md during normal operation
- Skills are a middle ground: creating new skills is lower-risk than editing core instructions; allow skill creation, require human review for edits to existing skills

---

## Deployment modes

### Mode 1: Local (trust-based)

Single user, local machine, developer workflow. Agent runs on the host with no container boundary.

**Architecture:**
```
~/.picobot/workspace/    ← git repo, agent home base
    AGENTS.md            ← human-owned, read by agent
    SOUL.md              ← human-owned, read by agent
    USER.md              ← human-owned, agent proposes changes via KB
    TODO.md              ← agent-owned operational file
    HEARTBEAT.md         ← agent-owned operational file
    knowledge/           ← agent-owned, git-tracked
    skills/              ← agent creates; human reviews edits
    tmp/                 ← session-scoped scratch, gitignored

~/Projects/
    myapp/               ← separate git repos, agent works here for projects
    feedmonitor/
```

**Exec model:** persistent bash session on host shell. Full host access — this is intentional and accepted.

**Security posture:** trust-based. Prompt injection is a real risk: injected instructions can read `~/.ssh/`, exfiltrate via curl, run arbitrary commands. Mitigated by:
- Not fetching untrusted content into the same context as sensitive operations
- User awareness that exec is a full shell
- Deny list catches accidents (rm -rf, shutdown) not attacks

**Git model:** agent manages commits explicitly. Stop hook checks for uncommitted changes. `picobot kb sync` pushes to remote if configured.

**Session tmp:** `workspace/tmp/<session-id>/` created at session start, gitignored, cleaned by `picobot clean`. File tools intercept `tmp/` prefix and route to session dir. Exec tool resolves `tmp/` as cwd.

**Environment block in system prompt** (auto-detected at startup):
```
Mode: local
OS: macOS 15.2 (Darwin) / Ubuntu 22.04
Package manager: homebrew (brew install) / apt (sudo apt install)
Python: /opt/homebrew/bin/python3 3.12.x
Shell: /bin/zsh  [persistent session]
Workspace: ~/.picobot/workspace  (git repo)
Scratch: tmp/  (ephemeral, session-scoped)
Projects: ~/Projects/  (separate git repos)
```

**When to use:** daily driver for a single developer. Zero setup overhead, full system access, honest about the trust model.

---

### Mode 2: Container sandbox

Same git model as Mode 1, but exec runs inside a Docker container. Host secrets are not mounted. System changes are contained.

**Architecture:**
```
Host                              Container (picobot/sandbox:N)
─────────────────────             ──────────────────────────────
~/.picobot/config.json  ─ env ──→ PICOBOT_API_KEY (env var only)
~/.ssh/                 ✗ not mounted
workspace/              ─ vol ──→ /workspace/  (read-write)
~/Projects/myapp/       ─ vol ──→ /workspace/projects/myapp/  (opt-in)
```

The workspace volume is the same git repo. The agent still manages commits. `git push` sends changes out of the container to the remote. This is the bridge back to the host or to other instances.

**What the container buys:**
- API keys not on container filesystem (passed as env vars, not written to disk inside container)
- `~/.ssh/`, `~/.aws/`, `~/.picobot/config.json` unreachable from injected commands
- `brew install` fails (no Homebrew); `apt-get install` works and is contained
- System state changes don't outlive the container
- Per-session scratch dies with the container — no need for session-scoped tmp routing
- Parallel sessions are fully isolated by container boundary

**What it doesn't change:**
- Git model is identical — agent commits and pushes through the mounted workspace volume
- KB is still files in the mounted workspace
- Persistent shell still applies (inside the container)

**Network options:**
- `--network=none` — maximum isolation; breaks web_fetch and web_search. Only viable if agent doesn't need internet.
- `--network=host` — full host network; weakens isolation but retains all tool capabilities.
- Egress proxy (recommended for production) — container routes through a host-side proxy with an allowlist. web_fetch works; arbitrary curl to attacker domains is blocked.

**Image management:**
- `picobot/sandbox:latest` — base image with Python, uv, git, curl, common build tools
- `picobot init --mode=container` pulls the image (~500MB, once)
- User can extend: `picobot sandbox build --add ffmpeg,postgresql-client`
- Per-session startup: ~300ms warm (image already pulled), ~2s cold

**Environment block:**
```
Mode: container (picobot/sandbox:1.4)
OS: Ubuntu 22.04
Package manager: apt (no sudo needed inside container)
Pre-installed: python3.12, uv, git, curl, ffmpeg, jq
Shell: /bin/bash  [persistent session]
Note: brew not available. For macOS-native tools, request image rebuild or use local mode.
```

**When to use:** when exec sandboxing matters — untrusted input sources, shared machines, or when you want system changes to be contained and reversible.

---

### Mode 3: Multi-instance / hosted

Multiple picobot instances sharing a knowledge base. Each instance is a container. Git is the sync mechanism — it is the only model that works across all operating modes without a coordinator service.

**Architecture:**
```
Shared bare git repo (host filesystem or remote: GitHub, Gitea, etc.)
         │
         ├── Instance A (container)
         │     workspace/ mounted, git remote = shared repo
         │     pulls on start, pushes at session end
         │
         ├── Instance B (container)
         │     same model
         │
         └── Daemon / scheduler (container)
               same model; may push more frequently
```

**How agents capture knowledge back to the shared store:**

1. Agent writes KB entry → file in `/workspace/knowledge/<topic>/<slug>.md`
2. Agent commits: `git add knowledge/ && git commit -m "kb: add entry"`
3. At session end (or periodically, or on explicit `kb sync`): `git push origin main`
4. Other instances: `git pull --rebase` on next session start

Conflict resolution: KB entries are individual files with slug names derived from title. Two agents writing *different* entries don't conflict. Two agents writing *the same* entry (same title/slug) produce a git merge conflict — resolved by taking the later entry or a merge. This is rare given the append-mostly access pattern.

**Why git and not a coordinator API:**
- Zero additional infrastructure — git is already present and already tracking the workspace
- Works in local mode, container mode, and multi-instance mode identically
- Proven conflict resolution semantics
- Human can inspect, audit, and manually edit the KB at any time
- `picobot kb sync` already wraps push/pull; auto-sync at session boundaries is a small addition
- A coordinator API would require a running service, authentication between instances, and a new failure mode (coordinator is down)

**When a coordinator makes sense:** if KB writes need to be immediately visible to all instances (real-time shared memory rather than eventually-consistent knowledge). This is a different use case — more like a message bus — and should be addressed with a different tool (e.g., a shared SQLite over a network filesystem, or Redis). The KB is not designed for this.

**Instance identity and config:**
```json
{
  "instance": {
    "id": "picobot-work",
    "identity_file": "~/.picobot/instances/work/IDENTITY.md",
    "workspace": "~/.picobot/instances/work/workspace/"
  }
}
```

Each instance has its own workspace (and thus its own AGENTS.md, SOUL.md, TODO.md), but can share the same KB remote. Instances can have different personas, permissions, and tool sets while sharing a common knowledge base.

**When to use:** running a personal assistant instance + a coding instance + a research instance, all sharing knowledge. Or hosting picobot as a service for multiple users (each user gets a container, all share a read-mostly KB, writes sync via git).

---

## Unified permissions config

Currently scattered across `agents.defaults`, `tools.*`, with no network or budget model. Proposed unified `sandbox` section:

```json
{
  "sandbox": {
    "mode": "local",

    "exec": {
      "enabled": true,
      "persistent_shell": true,
      "timeout_seconds": 60,
      "deny_patterns": []        // merged with built-in safety patterns
    },

    "filesystem": {
      "restrict_to_workspace": false,
      "allow_paths": ["~/Projects"],
      "block_paths": ["~/.ssh", "~/.aws", "~/.gnupg"],
      "tmp": "session"           // "session" | "persistent" | "disabled"
    },

    "network": {
      "enabled": true,
      "egress_allowlist": [],    // empty = unrestricted; populated = allowlist only
      "block_domains": []        // always-blocked domains (append to defaults)
    },

    "container": {
      "image": "picobot/sandbox:latest",
      "network_mode": "egress-proxy",  // "none" | "host" | "egress-proxy"
      "extra_mounts": [],
      "extra_env": {},
      "extra_packages": []       // installed into image on build
    },

    "budget": {
      "max_tokens_per_session": null,
      "max_cost_usd_per_session": null,
      "max_tool_iterations": 200,
      "soft_limit": 20
    },

    "write_policy": {
      "protected_files": ["AGENTS.md", "SOUL.md", "IDENTITY.md"],
      "require_confirmation": ["USER.md", "skills/*/SKILL.md"],
      "agent_owned": ["TODO.md", "HEARTBEAT.md", "knowledge/**", "tmp/**"]
    }
  }
}
```

---

## Decision matrix

| Concern | Mode 1: Local | Mode 2: Container | Mode 3: Multi-instance |
|---------|--------------|-------------------|----------------------|
| Exec statefulness | Persistent shell | Persistent shell in container | Same |
| Workspace scratch | Session tmp/ | Container scratch | Container scratch |
| Prompt injection exfil | Deny list only | Host secrets not mounted | Same as Mode 2 |
| System deps | Full host (brew/apt) | apt in container, no brew | Same as Mode 2 |
| Parallel sessions | tmp/ isolation | Full container isolation | Full container isolation |
| KB sharing | Git push/pull | Git push/pull | Git push/pull (same model) |
| Multi-instance | Fragile | Possible | Native |
| Self-editing agents | Policy enforced | Policy enforced | Policy enforced |
| Setup overhead | Zero | docker pull once | docker pull + git remote |
| Per-session overhead | ~0ms | ~300ms warm | ~300ms warm |
| Dev mode installs | Works naturally | Works with mount | Works with mount |
| Homebrew | Yes | No (apt instead) | No (apt instead) |

**Observation:** git is the only sync mechanism that works across all three modes without additional infrastructure. It should be the canonical model.

---

## Recommended sequencing

### Phase 1 — local improvements (low effort, immediate value)

- **Persistent bash session** — replace subprocess-per-call in `shell.py`; fixes venv workflows
- **Session-scoped tmp/** — file tool routing for `tmp/` prefix; gitignore workspace tmp/; `picobot clean` tears down
- **Git explicit to agent** — update AGENTS.md instructions; remove silent auto-commit; add stop hook for uncommitted changes
- **Environment context block** — auto-detect OS, package manager, Python path; inject into system prompt
- **Write policy** — protect AGENTS.md, SOUL.md, IDENTITY.md from direct agent writes; document in AGENTS.md
- **Reflection convention** — agent captures observations as `knowledge/journal/` entries, not AGENTS.md edits
- **Projects convention** — `~/Projects/<name>/` for project repos; KB entry in `projects/` as the index
- **Unified sandbox config** — consolidate existing scattered config; no behaviour change yet

### Phase 2 — container mode (opt-in, security boundary)

- `picobot/sandbox` Docker image (Python, uv, git, common tools)
- `ExecTool` container backend behind same interface; activated by `sandbox.mode = "container"`
- `picobot sandbox build` for adding system deps to image
- Egress proxy for controlled network access
- `picobot init --mode=container` pulls image on first run

### Phase 3 — multi-instance

- Per-instance config (`~/.picobot/instances/<name>/`)
- Git remote as shared KB store (auto-push at session end, auto-pull at start)
- Instance-aware stop hook (commit + push)
- Shared read-mostly KB with per-instance writable workspace

### Not in scope

- Windows
- Kubernetes / orchestration (only if multi-tenant SaaS becomes a goal)
- Real-time KB coordinator (different use case — shared message bus, not shared memory)
- Agent self-editing of AGENTS.md / SOUL.md (out-of-band via eval improve loop instead)
