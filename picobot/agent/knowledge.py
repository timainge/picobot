"""WorkspaceIndex: search and sync infrastructure for the workspace knowledge tree."""

import math
import re
import sqlite3
import subprocess
import time
from datetime import datetime
from pathlib import Path

import yaml

from picobot.agent.knowledge_embeddings import EmbeddingIndex
from picobot.utils.helpers import ensure_dir


class WorkspaceIndex:
    """
    Search and sync index for the workspace knowledge tree.

    Indexes markdown files with YAML frontmatter using three retrievers:
    frontmatter tags/title match, FTS5 BM25 full-text search, and embedding
    cosine similarity. Results are fused with Reciprocal Rank Fusion (RRF).

    Does NOT handle CRUD — the agent uses file tools (write_file, read_file,
    edit_file) directly. This class is responsible for: search, git sync,
    index rebuild, context summary injection, and directory bootstrapping.
    """

    DEFAULT_TOPICS = ["self", "user", "projects", "domains", "journal", "tools"]

    def __init__(self, base_path: Path | None = None, workspace: Path | None = None,
                 data_dir: Path | None = None, inference_mode: str = "local",
                 hype_enabled: bool = False, hype_model: str | None = None):
        if base_path:
            self.base = Path(base_path)
            self._workspace_root = self.base.parent
        elif workspace:
            self.base = Path(workspace) / "knowledge"
            self._workspace_root = Path(workspace)
        else:
            raise ValueError("Either base_path or workspace must be provided")
        self._fts_db = None
        self._scope_fts_cache: dict[str, sqlite3.Connection] = {}
        cache_dir = data_dir or Path("~/.picobot/data").expanduser()
        self._embedding_index = EmbeddingIndex(
            cache_path=cache_dir / "embeddings.npz",
            inference_mode=inference_mode,
            hype_enabled=hype_enabled,
            hype_model=hype_model,
        )
        self._indexes_ready = False

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def search(self, query: str, topic: str | None = None, scope: str = "knowledge") -> str:
        """
        Search the knowledge base using three-retriever hybrid search with RRF fusion.

        Retrievers: frontmatter tags/title, FTS5 BM25, and embedding cosine similarity.
        Results fused with Reciprocal Rank Fusion, with type boosts and recency decay.

        Args:
            query: Plain text search query.
            topic: Optional topic filter (knowledge scope only).
            scope: Search scope — ``"knowledge"`` (default) searches only the
                ``knowledge/`` subtree with full hybrid search; ``"workspace"``
                searches the entire workspace root; any other value is treated as
                a relative directory path under the workspace root.
        """
        self._ensure_indexes(scope=scope)

        if scope != "knowledge":
            # Broader scope: FTS-only search over the resolved directory
            search_root = self._resolve_scope(scope)
            fts_conn = self._scope_fts_cache.get(scope)
            fts_results = self._search_fts_conn(query, fts_conn) if fts_conn else []
            doc_ids = [r["path"] for r in fts_results]
            return self._format_results_from_root(doc_ids[:10], search_root)

        # Knowledge scope: full hybrid search (frontmatter + FTS5 + embeddings)
        fm_results = self._search_frontmatter(query, topic)
        fts_results = self._search_fts(query, topic)
        vec_results = self._embedding_index.search(query, top_k=20)

        # Filter embedding results: minimum relevance threshold + optional topic filter
        vec_results = [(doc_id, s) for doc_id, s in vec_results if s > 0.1]
        if topic:
            vec_results = [(doc_id, s) for doc_id, s in vec_results if doc_id.startswith(topic + "/")]

        entry_meta = self._collect_entry_meta()

        fused = self._rrf_fuse(
            [
                [r["path"] for r in fm_results],
                [r["path"] for r in fts_results],
                [doc_id for doc_id, _ in vec_results],
            ],
            entry_meta=entry_meta,
        )

        return self._format_results(fused[:10])

    def get_context_summary(self) -> str:
        """Return root README.md content for inclusion in system prompt."""
        readme = self.base / "README.md"
        if readme.exists():
            return readme.read_text(encoding="utf-8")
        return ""

    def ensure_structure(self) -> None:
        """Create default directories and README.md files."""
        ensure_dir(self.base)

        # Root README
        root_readme = self.base / "README.md"
        if not root_readme.exists():
            root_readme.write_text(self._root_readme_content(), encoding="utf-8")

        # Per-topic directories + READMEs
        for topic in self.DEFAULT_TOPICS:
            topic_dir = ensure_dir(self.base / topic)
            readme = topic_dir / "README.md"
            if not readme.exists():
                readme.write_text(self._topic_readme_content(topic), encoding="utf-8")

    # ------------------------------------------------------------------
    # Sync
    # ------------------------------------------------------------------

    DEFAULT_SHARING = {
        "topics": {
            "self": {"access": "private"},
            "user": {"access": "private"},
            "projects": {"access": "shared"},
            "domains": {"access": "shared"},
            "journal": {"access": "private"},
            "tools": {"access": "shared"},
        }
    }

    def sync(self, remote: str | None = None) -> str:
        """
        Sync the knowledge base with a git remote.

        Workflow:
        1. Ensure KB has its own git repo (separate from workspace git).
        2. Update .gitignore based on sharing.yaml.
        3. Commit any local changes.
        4. If remote is configured, pull (with conflict resolution) then push.

        Returns a human-readable status message.
        """
        if not self.base.exists():
            return "Error: knowledge base not initialized. Run `picobot init` first."

        lines = []

        # 1. Ensure KB has its own git repo
        git_dir = self.base / ".git"
        if not git_dir.exists():
            self._git("init")
            lines.append("Initialized git repo in knowledge/")

        # 2. Update .gitignore from sharing.yaml
        self.update_gitignore()
        lines.append("Updated .gitignore from sharing.yaml")

        # 3. Commit local changes
        status = self._git("status", "--porcelain")
        if status:
            self._git("add", "-A")
            now = datetime.now().isoformat(timespec="seconds")
            self._git("commit", "-m", f"kb sync {now}")
            lines.append("Committed local changes")
            self._invalidate_fts()
        else:
            lines.append("No local changes to commit")

        # 4. Remote sync
        effective_remote = remote
        if not effective_remote:
            # Check if origin is already configured
            existing = self._git("remote", "get-url", "origin")
            if existing:
                effective_remote = existing

        if not effective_remote:
            lines.append("No remote configured — local sync only")
            return "\n".join(lines)

        # Set/update remote
        existing_remote = self._git("remote", "get-url", "origin")
        if not existing_remote:
            self._git("remote", "add", "origin", effective_remote)
            lines.append(f"Added remote: {effective_remote}")
        elif existing_remote != effective_remote:
            self._git("remote", "set-url", "origin", effective_remote)
            lines.append(f"Updated remote: {effective_remote}")

        # Determine current branch
        branch = self._git("rev-parse", "--abbrev-ref", "HEAD") or "main"

        # Fetch from remote (fetch all refs, not a specific branch)
        fetch_result = self._git("fetch", "origin")
        if fetch_result is None:
            # Remote may be empty (no commits) or unreachable.
            # Try pushing directly — if remote is empty, this will work.
            push_ok = self._git("push", "-u", "origin", branch)
            if push_ok is not None:
                lines.append("Pushed to remote (first push)")
            else:
                lines.append("Warning: remote may be unreachable")
            return "\n".join(lines)

        # Check if remote branch exists
        remote_ref = self._git("rev-parse", "--verify", f"origin/{branch}")
        if not remote_ref:
            # Remote branch doesn't exist yet — just push
            push_ok = self._git("push", "-u", "origin", branch)
            if push_ok is not None:
                lines.append("Pushed to remote (first push)")
            else:
                lines.append("Warning: push failed")
            return "\n".join(lines)

        # Merge with conflict resolution
        merge_result = self._git("merge", f"origin/{branch}", "--no-edit")
        if merge_result is None:
            # Merge conflict — attempt resolution
            resolved = self._resolve_conflicts()
            if resolved:
                lines.append(f"Resolved {resolved} conflict(s) using last-write-wins")
            else:
                # Abort merge if resolution failed
                self._git("merge", "--abort")
                lines.append("Warning: merge conflicts could not be resolved automatically")
                return "\n".join(lines)

        # Push
        push_ok = self._git("push", "origin", branch)
        if push_ok is not None:
            lines.append("Pushed to remote")
        else:
            lines.append("Warning: push failed")

        self._invalidate_fts()
        self._indexes_ready = False
        self._embedding_index._vectors = None
        return "\n".join(lines)

    def reindex(self, force: bool = False) -> str:
        """Rebuild all search indexes (FTS5 + embeddings + HyPE) from scratch.

        Args:
            force: If True, delete cached embeddings and regenerate everything
                   including HyPE questions. If False, only rebuild what's stale.
        Returns:
            Human-readable status message.
        """
        if not self.base.exists():
            return "Error: knowledge base not initialized. Run `picobot init` first."

        lines = []

        # 1. Rebuild FTS
        self._invalidate_fts()
        self._build_fts_index()
        entry_count = len(self._iter_entries())
        lines.append(f"FTS5 index rebuilt ({entry_count} entries)")

        # 2. Rebuild embeddings (+ HyPE if enabled)
        if force and self._embedding_index.cache_path.exists():
            self._embedding_index.cache_path.unlink()
            lines.append("Cleared embedding cache")

        entries = self._collect_entries_for_embedding()
        if entries:
            self._embedding_index._vectors = None
            self._embedding_index._doc_ids = []
            self._embedding_index._content_hashes = []
            self._embedding_index._hype_vectors = None
            self._embedding_index._hype_doc_ids = []
            self._embedding_index._hype_questions = []
            self._embedding_index._hype_content_hashes = {}

            hype_override = True if force else None  # force=True means re-HyPE everything
            self._embedding_index.build(entries, hype=hype_override)
            lines.append(f"Embedding index rebuilt ({len(entries)} entries)")

            hype_count = len(self._embedding_index._hype_doc_ids)
            if hype_count > 0:
                unique_docs = len(set(self._embedding_index._hype_doc_ids))
                lines.append(f"HyPE questions generated ({hype_count} questions for {unique_docs} docs)")
            elif self._embedding_index.hype_enabled:
                lines.append("HyPE enabled but no questions generated (check LLM config)")
        else:
            lines.append("No entries found to embed")

        self._indexes_ready = True
        return "\n".join(lines)

    def update_gitignore(self) -> None:
        """
        Read sharing.yaml and generate .gitignore to exclude private topics.

        If sharing.yaml doesn't exist, creates it with defaults.
        """
        sharing_path = self.base / "sharing.yaml"
        if not sharing_path.exists():
            self.ensure_sharing_yaml()

        sharing = yaml.safe_load(sharing_path.read_text(encoding="utf-8")) or {}
        topics = sharing.get("topics", {})

        private_topics = []
        for topic_name, config in topics.items():
            if config.get("access") == "private":
                private_topics.append(topic_name)

        # Build .gitignore
        gitignore_lines = [
            "# Auto-generated by picobot kb sync",
            "# Private topics (from sharing.yaml)",
        ]
        for topic in sorted(private_topics):
            gitignore_lines.append(f"{topic}/")

        gitignore_lines.append("")
        gitignore_path = self.base / ".gitignore"
        gitignore_path.write_text("\n".join(gitignore_lines), encoding="utf-8")

    def ensure_sharing_yaml(self) -> None:
        """Create default sharing.yaml if it doesn't exist."""
        sharing_path = self.base / "sharing.yaml"
        if not sharing_path.exists():
            content = yaml.dump(self.DEFAULT_SHARING, default_flow_style=False, sort_keys=False)
            sharing_path.write_text(content, encoding="utf-8")

    def _resolve_conflicts(self) -> int:
        """
        Resolve merge conflicts using last-write-wins on YAML frontmatter `updated` timestamp.

        For each conflicting file:
        - Parse both versions' YAML frontmatter
        - Compare `updated` timestamps
        - Keep the version with the newer timestamp
        - If no frontmatter or no updated field, keep ours (local)

        Returns the number of conflicts resolved, or 0 if resolution failed.
        """
        # Get list of conflicting files
        status = self._git("diff", "--name-only", "--diff-filter=U")
        if not status:
            return 0

        conflicting_files = [f.strip() for f in status.splitlines() if f.strip()]
        resolved_count = 0

        for rel_path in conflicting_files:
            file_path = self.base / rel_path

            # Get ours and theirs versions
            ours = self._git("show", f":2:{rel_path}")  # stage 2 = ours
            theirs = self._git("show", f":3:{rel_path}")  # stage 3 = theirs

            if ours is None or theirs is None:
                continue

            # Parse frontmatter from both
            ours_fm, _ = self._parse_frontmatter(ours)
            theirs_fm, _ = self._parse_frontmatter(theirs)

            ours_updated = ours_fm.get("updated", "")
            theirs_updated = theirs_fm.get("updated", "")

            # Pick winner: newer timestamp wins, default to ours
            if theirs_updated > ours_updated:
                # Accept theirs
                file_path.write_text(theirs, encoding="utf-8")
            else:
                # Accept ours (or equal)
                file_path.write_text(ours, encoding="utf-8")

            self._git("add", rel_path)
            resolved_count += 1

        if resolved_count > 0:
            self._git("commit", "--no-edit", "-m", "resolved conflicts (last-write-wins)")

        return resolved_count

    def _git(self, *args: str) -> str | None:
        """
        Run a git command in the knowledge base directory.

        Returns stdout on success, empty string on success with no output,
        or None on failure.
        """
        try:
            result = subprocess.run(
                ["git", "-C", str(self.base), *args],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if result.returncode != 0:
                return None
            return result.stdout.strip()
        except Exception:
            return None

    # ------------------------------------------------------------------
    # Internal: parsing
    # ------------------------------------------------------------------

    def _parse_frontmatter(self, content: str) -> tuple[dict, str]:
        """Parse YAML frontmatter from markdown content."""
        match = re.match(r"^---\n(.*?)\n---\n?(.*)", content, re.DOTALL)
        if not match:
            return {}, content
        try:
            fm = yaml.safe_load(match.group(1)) or {}
        except yaml.YAMLError:
            fm = {}
        return fm, match.group(2).strip()

    def _render_template(self, template: str, variables: dict) -> str:
        """Render a Handlebars-style template with {{var}} replacement."""
        def replacer(m):
            key = m.group(1).strip()
            val = variables.get(key, m.group(0))
            if isinstance(val, list):
                return ", ".join(str(v) for v in val)
            return str(val)
        return re.sub(r"\{\{(\w+)\}\}", replacer, template)

    def _render_from_template(self, topic: str, **variables) -> str | None:
        """Try to render an entry using the topic README's write template."""
        readme_path = self.base / topic / "README.md"
        if not readme_path.exists():
            return None

        readme = readme_path.read_text(encoding="utf-8")

        # Extract template from code block after "## Write Template"
        match = re.search(
            r"## Write Template\s*\n```\s*\n(.*?)```",
            readme,
            re.DOTALL,
        )
        if not match:
            return None

        template = match.group(1)
        return self._render_template(template, variables)

    # ------------------------------------------------------------------
    # Internal: search
    # ------------------------------------------------------------------

    def _ensure_indexes(self, scope: str = "knowledge") -> None:
        """Lazily build FTS and embedding indexes for the given scope.

        For ``"knowledge"`` scope: builds both FTS5 and embedding indexes over
        the ``knowledge/`` directory tree (existing behaviour).

        For any other scope: builds an FTS-only in-memory index over the
        resolved directory, cached by scope string so subsequent calls are free.
        Embeddings are skipped for non-knowledge scopes (too expensive on-the-fly).
        """
        if scope == "knowledge":
            if self._indexes_ready:
                return
            if self._fts_db is None:
                self._build_fts_index()
            if self._embedding_index._vectors is None:
                if not self._embedding_index.load():
                    entries = self._collect_entries_for_embedding()
                    if entries:
                        self._embedding_index.build(entries)
            self._indexes_ready = True
        else:
            if scope not in self._scope_fts_cache:
                search_root = self._resolve_scope(scope)
                self._scope_fts_cache[scope] = self._build_fts_for_root(search_root)

    def _collect_entries_for_embedding(self) -> list[dict]:
        """Collect all KB entries as dicts suitable for EmbeddingIndex."""
        entries = []
        for entry_path in self._iter_entries():
            content = entry_path.read_text(encoding="utf-8")
            fm, body = self._parse_frontmatter(content)
            rel_path = str(entry_path.relative_to(self.base))
            entries.append({
                "doc_id": rel_path,
                "title": fm.get("title", entry_path.stem),
                "tags": fm.get("tags", []),
                "body": body,
            })
        return entries

    def _collect_entry_meta(self) -> dict[str, dict]:
        """Collect metadata (updated timestamps) for type boosting and recency decay."""
        meta = {}
        for entry_path in self._iter_entries():
            content = entry_path.read_text(encoding="utf-8")
            fm, _ = self._parse_frontmatter(content)
            rel_path = str(entry_path.relative_to(self.base))
            updated = fm.get("updated")
            ts = None
            if updated:
                try:
                    if isinstance(updated, datetime):
                        ts = updated.timestamp()
                    elif isinstance(updated, str):
                        ts = datetime.fromisoformat(updated).timestamp()
                except (ValueError, TypeError, OSError):
                    pass
            meta[rel_path] = {"updated": ts}
        return meta

    def _rrf_fuse(self, ranked_lists: list[list[str]], k: int = 60,
                  entry_meta: dict[str, dict] | None = None) -> list[str]:
        """Reciprocal Rank Fusion with optional type boosts and recency decay."""
        scores: dict[str, float] = {}
        for ranked in ranked_lists:
            for rank, doc_id in enumerate(ranked):
                scores[doc_id] = scores.get(doc_id, 0) + 1.0 / (k + rank + 1)

        if entry_meta:
            for doc_id in scores:
                if "SKILL.md" in doc_id:
                    scores[doc_id] *= 1.2
                elif doc_id.startswith("tools/"):
                    scores[doc_id] *= 1.2
                elif doc_id.startswith("journal/"):
                    scores[doc_id] *= 0.8
                    meta = entry_meta.get(doc_id, {})
                    updated = meta.get("updated")
                    if updated:
                        scores[doc_id] *= _recency_weight(updated)

        return sorted(scores, key=lambda d: scores[d], reverse=True)

    def _format_results(self, doc_ids: list[str]) -> str:
        """Format a list of doc_ids into a human-readable search result string."""
        if not doc_ids:
            return "No results found."

        found = []
        for doc_id in doc_ids:
            file_path = self.base / doc_id
            if not file_path.exists():
                continue
            content = file_path.read_text(encoding="utf-8")
            fm, _ = self._parse_frontmatter(content)
            title = fm.get("title", file_path.stem)
            tags_str = ", ".join(fm.get("tags", []))
            entry_line = f"- **{title}** ({doc_id})"
            if tags_str:
                entry_line += f"\n  Tags: {tags_str}"
            found.append(entry_line)

        if not found:
            return "No results found."

        lines = [f"Found {len(found)} result(s):\n"]
        lines.extend(found)
        return "\n".join(lines)

    def _search_frontmatter(self, query: str, topic: str | None = None) -> list[dict]:
        """Phase 1: search by frontmatter title and tags."""
        terms = self._query_terms(query)
        if not terms:
            return []

        results = []
        for entry_path in self._iter_entries(topic):
            content = entry_path.read_text(encoding="utf-8")
            fm, _ = self._parse_frontmatter(content)
            if not fm:
                continue

            title = fm.get("title", "").lower()
            tags = [t.lower() for t in fm.get("tags", [])]
            searchable = title.split() + tags

            overlap = sum(1 for t in terms if any(t in w for w in searchable))
            if overlap > 0:
                score = overlap / len(terms)
                rel_path = str(entry_path.relative_to(self.base))
                results.append({
                    "path": rel_path,
                    "title": fm.get("title", entry_path.stem),
                    "tags": fm.get("tags", []),
                    "score": score,
                    "snippet": "",
                })

        results.sort(key=lambda r: r["score"], reverse=True)
        return results

    def _build_fts_index(self) -> None:
        """Build in-memory SQLite FTS5 index over all KB entries."""
        conn = sqlite3.connect(":memory:")
        conn.execute(
            "CREATE VIRTUAL TABLE kb_fts USING fts5(doc_id UNINDEXED, title, tags, body, tokenize='porter')"
        )
        for entry_path in self._iter_entries():
            content = entry_path.read_text(encoding="utf-8")
            fm, body = self._parse_frontmatter(content)
            doc_id = str(entry_path.relative_to(self.base))
            title = fm.get("title", entry_path.stem)
            tags = ",".join(fm.get("tags", []))
            conn.execute(
                "INSERT INTO kb_fts(doc_id, title, tags, body) VALUES (?, ?, ?, ?)",
                (doc_id, title, tags, body),
            )
        conn.commit()
        self._fts_db = conn

    def _invalidate_fts(self) -> None:
        """Invalidate the FTS index so it is rebuilt on next search."""
        self._fts_db = None

    def invalidate(self) -> None:
        """Invalidate all search indexes so they are rebuilt on the next search.

        Called after file write/edit operations to keep search results fresh.
        Embeddings are intentionally preserved (expensive to rebuild); only FTS
        and scope caches are cleared.
        """
        self._fts_db = None
        self._indexes_ready = False
        self._scope_fts_cache.clear()

    def _search_fts(self, query: str, topic: str | None = None) -> list[dict]:
        """Phase 2: FTS5 full-text search with BM25 ranking and Porter stemming."""
        if self._fts_db is None:
            self._build_fts_index()

        # Sanitize query: strip FTS5 special characters
        safe_query = re.sub(r"[^\w\s]", " ", query).strip()
        terms = safe_query.split()
        if not terms:
            return []

        fts_query = " ".join(terms)

        try:
            if topic:
                cursor = self._fts_db.execute(
                    "SELECT doc_id, title, tags, snippet(kb_fts, 3, '', '', '...', 20), rank "
                    "FROM kb_fts WHERE kb_fts MATCH ? AND doc_id LIKE ? "
                    "ORDER BY rank",
                    (fts_query, f"{topic}/%"),
                )
            else:
                cursor = self._fts_db.execute(
                    "SELECT doc_id, title, tags, snippet(kb_fts, 3, '', '', '...', 20), rank "
                    "FROM kb_fts WHERE kb_fts MATCH ? "
                    "ORDER BY rank",
                    (fts_query,),
                )

            results = []
            for row in cursor:
                doc_id, title, tags_str, snippet, rank = row
                tags = [t for t in tags_str.split(",") if t] if tags_str else []
                results.append({
                    "path": doc_id,
                    "title": title,
                    "tags": tags,
                    "score": -rank,  # rank is negative BM25; flip so higher = better
                    "snippet": snippet or "",
                })
            return results
        except sqlite3.OperationalError:
            return []

    def _resolve_scope(self, scope: str) -> Path:
        """Resolve a scope string to an absolute directory Path.

        ``"knowledge"`` → ``self.base``
        ``"workspace"`` → workspace root (``self.base.parent``)
        any other string → treated as a relative path under the workspace root;
        falls back to ``self.base`` if the resolved directory doesn't exist.
        """
        if scope == "knowledge":
            return self.base
        if scope == "workspace":
            return self._workspace_root
        candidate = self._workspace_root / scope
        return candidate if candidate.is_dir() else self.base

    def _iter_files_from(self, root: Path) -> list[Path]:
        """Recursively yield all .md files under *root*, skipping hidden dirs."""
        if not root.is_dir():
            return []
        results = []
        for p in sorted(root.rglob("*.md")):
            # Skip files inside hidden directories (e.g. .git)
            rel_parts = p.parts[len(root.parts):]
            if any(part.startswith(".") for part in rel_parts):
                continue
            results.append(p)
        return results

    def _build_fts_for_root(self, root: Path) -> sqlite3.Connection:
        """Build an in-memory FTS5 index for all .md files under *root*."""
        conn = sqlite3.connect(":memory:")
        conn.execute(
            "CREATE VIRTUAL TABLE kb_fts USING fts5(doc_id UNINDEXED, title, tags, body, tokenize='porter')"
        )
        for file_path in self._iter_files_from(root):
            try:
                content = file_path.read_text(encoding="utf-8")
            except OSError:
                continue
            fm, body = self._parse_frontmatter(content)
            doc_id = str(file_path.relative_to(root))
            title = fm.get("title", file_path.stem)
            tags = ",".join(fm.get("tags", []))
            conn.execute(
                "INSERT INTO kb_fts(doc_id, title, tags, body) VALUES (?, ?, ?, ?)",
                (doc_id, title, tags, body),
            )
        conn.commit()
        return conn

    def _search_fts_conn(self, query: str, conn: sqlite3.Connection) -> list[dict]:
        """Run an FTS5 query against an arbitrary *conn*, returning ranked rows."""
        safe_query = re.sub(r"[^\w\s]", " ", query).strip()
        terms = safe_query.split()
        if not terms:
            return []
        fts_query = " ".join(terms)
        try:
            cursor = conn.execute(
                "SELECT doc_id, title, tags, snippet(kb_fts, 3, '', '', '...', 20), rank "
                "FROM kb_fts WHERE kb_fts MATCH ? ORDER BY rank",
                (fts_query,),
            )
            results = []
            for row in cursor:
                doc_id, title, tags_str, snippet, rank = row
                tags = [t for t in tags_str.split(",") if t] if tags_str else []
                results.append({
                    "path": doc_id,
                    "title": title,
                    "tags": tags,
                    "score": -rank,
                    "snippet": snippet or "",
                })
            return results
        except sqlite3.OperationalError:
            return []

    def _format_results_from_root(self, doc_ids: list[str], root: Path) -> str:
        """Format search results where paths are relative to *root* (not self.base)."""
        if not doc_ids:
            return "No results found."
        found = []
        for doc_id in doc_ids:
            file_path = root / doc_id
            if not file_path.exists():
                continue
            try:
                content = file_path.read_text(encoding="utf-8")
            except OSError:
                continue
            fm, _ = self._parse_frontmatter(content)
            title = fm.get("title", file_path.stem)
            tags_str = ", ".join(fm.get("tags", []))
            entry_line = f"- **{title}** ({doc_id})"
            if tags_str:
                entry_line += f"\n  Tags: {tags_str}"
            found.append(entry_line)
        if not found:
            return "No results found."
        lines = [f"Found {len(found)} result(s):\n"]
        lines.extend(found)
        return "\n".join(lines)

    def _list_entries(self, topic: str) -> list[Path]:
        """List all .md files in a topic, excluding README.md."""
        topic_dir = self.base / topic
        if not topic_dir.is_dir():
            return []
        return [f for f in topic_dir.glob("*.md") if f.name != "README.md"]

    def _iter_entries(self, topic: str | None = None) -> list[Path]:
        """Iterate over entries, optionally scoped to a topic."""
        if topic:
            return self._list_entries(topic)

        entries = []
        for item in self.base.iterdir():
            if item.is_dir() and not item.name.startswith("."):
                entries.extend(self._list_entries(item.name))
        return entries

    def _query_terms(self, query: str) -> list[str]:
        """Split query into lowercase search terms."""
        return [t for t in query.lower().split() if len(t) >= 2]

    # ------------------------------------------------------------------
    # Internal: template content
    # ------------------------------------------------------------------

    def _root_readme_content(self) -> str:
        return """# Knowledge Base

Your structured memory. Use the `kb` tool to search, read, and store knowledge.

## Topics

| Topic | Description |
|-------|-------------|
| self/ | Stable self-knowledge: identity, capabilities, learned behaviors, evaluation scores, improvement records |
| user/ | User preferences, context, working style |
| projects/ | Project-specific knowledge, architectures, decisions |
| domains/ | Domain expertise, technical references, patterns |
| journal/ | Raw temporal observations, unprocessed notes, things to revisit — write here first, promote later |

## Quick Reference

| Action | Example |
|--------|---------|
| Search | `kb(action="search", query="user preferences")` |
| Read   | `kb(action="read", path="user/dark-mode.md")` |
| Store  | `kb(action="store", topic="user", title="Prefers dark mode", content="...", tags=["preference", "ui"])` |
| Topics | `kb(action="topics")` |

**Always search before storing** to avoid duplicates.
"""

    def _topic_readme_content(self, topic: str) -> str:
        descriptions = {
            "self": "Stable, processed self-knowledge: identity, capabilities, learned behaviors, evaluation scores, improvement records. The distilled layer — if it's here, trust and act on it.",
            "user": "Information about the user: preferences, communication style, context, and working patterns.",
            "projects": "Project-specific knowledge: architectures, key decisions, file structures, and conventions.",
            "domains": "Domain expertise: technical references, patterns, best practices, and learned techniques.",
            "journal": "Raw temporal observations, unprocessed notes, things to revisit. The capture layer — write here first, promote later.",
            "tools": "Tool group descriptors for discoverable tools: MCP servers, entry-point plugins, optional built-in tools. Indexed alongside KB entries for unified search.",
        }
        desc = descriptions.get(topic, f"Knowledge entries for the {topic} topic.")

        return f"""# {topic.title()}

{desc}

## Write Template
```
---
title: "{{{{title}}}}"
topic: {topic}
tags: [{{{{tags}}}}]
created: {{{{now}}}}
updated: {{{{now}}}}
---

# {{{{title}}}}

{{{{content}}}}
```
"""


def _recency_weight(updated_timestamp: float, half_life_days: int = 30) -> float:
    """Exponential recency decay. 30-day half-life by default."""
    age_days = (time.time() - updated_timestamp) / 86400
    return math.exp(-0.693 * age_days / half_life_days)


# Backward-compat alias — remove once all imports are updated (task: update-imports)
KnowledgeBase = WorkspaceIndex
