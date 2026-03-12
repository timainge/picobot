"""Test helpers for creating KB entries as files.

Replaces the removed WorkspaceIndex.store() / read() / topics() methods
for use in tests that need to seed the knowledge base.
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

import yaml


def write_kb_entry(
    kb_base: Path,
    topic: str,
    title: str,
    content: str,
    tags: list[str] | None = None,
) -> str:
    """Write a KB entry as a markdown file with YAML frontmatter.

    Returns "Stored: <relative_path>" mirroring the old store() return value.
    """
    topic_dir = kb_base / topic
    topic_dir.mkdir(parents=True, exist_ok=True)

    tag_list = tags or []
    now = datetime.now().isoformat(timespec="seconds")
    frontmatter = {
        "title": title,
        "topic": topic,
        "tags": tag_list,
        "created": now,
        "updated": now,
    }

    slug = title.lower()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s_]+", "-", slug).strip("-")
    slug = slug[:60] or "entry"
    file_path = topic_dir / f"{slug}.md"

    if file_path.exists():
        counter = 2
        while file_path.exists():
            file_path = topic_dir / f"{slug}-{counter}.md"
            counter += 1

    fm_str = yaml.dump(frontmatter, default_flow_style=False, sort_keys=False).strip()
    file_content = f"---\n{fm_str}\n---\n\n# {title}\n\n{content}\n"
    file_path.write_text(file_content, encoding="utf-8")

    rel_path = file_path.relative_to(kb_base)
    return f"Stored: {rel_path}"


def read_kb_entry(kb_base: Path, path: str) -> str:
    """Read a KB entry by relative path. Returns error string if not found."""
    target = (kb_base / path).resolve()
    if not str(target).startswith(str(kb_base.resolve())):
        return "Error: path escapes knowledge base"
    if not target.exists():
        return f"Error: not found: {path}"
    return target.read_text(encoding="utf-8")


def list_kb_topics(kb_base: Path) -> str:
    """List topics in the knowledge base directory."""
    if not kb_base.exists():
        return "Knowledge base not initialized."
    lines = ["Topics:\n"]
    for item in sorted(kb_base.iterdir()):
        if item.is_dir() and not item.name.startswith("."):
            entry_count = len([f for f in item.rglob("*.md") if f.name != "README.md"])
            lines.append(f"- {item.name}/ ({entry_count} entries)")
    return "\n".join(lines)
