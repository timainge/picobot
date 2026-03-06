"""@ context reference extraction and resolution for REPL input."""

import re
from pathlib import Path

# Match @kb/..., @./..., @~/..., @/... — stop at whitespace, comma, semicolon, paren
REF_PATTERN = re.compile(r'@((?:kb/|[.~/])[^\s,;)]+)')


def extract_references(text: str) -> list[str]:
    """Extract @references from user input. Returns ref strings without the @ prefix."""
    return REF_PATTERN.findall(text)


async def resolve_references(
    refs: list[str],
    workspace: Path,
    kb=None,
    path_guard=None,
    max_bytes_per_ref: int = 100_000,
    max_total_bytes: int = 500_000,
) -> list[tuple[str, str]]:
    """Resolve refs to (ref, content) pairs. Errors become error messages."""
    results = []
    total = 0
    for ref in refs:
        try:
            if ref.startswith("kb/"):
                if kb is None:
                    content = "(KB not available)"
                else:
                    content = kb.read(ref[3:])  # strip "kb/" prefix
                    if content.startswith("Error:"):
                        content = f"(KB entry not found: {ref})"
            else:
                path = _resolve_ref_path(ref, workspace)
                if path_guard:
                    err = path_guard.check(path)
                    if err:
                        content = f"(Access denied: {err})"
                        results.append((ref, content))
                        total += len(content)
                        continue
                if not path.is_file():
                    content = f"(File not found: {ref})"
                elif path.stat().st_size > max_bytes_per_ref:
                    content = f"(File too large: {ref}, {path.stat().st_size:,} bytes)"
                else:
                    content = path.read_text(encoding="utf-8", errors="replace")
        except PermissionError as e:
            content = f"(Access denied: {e})"
        except Exception as e:
            content = f"(Error reading {ref}: {e})"

        if total + len(content) > max_total_bytes:
            results.append((ref, "(Skipped: total context limit reached)"))
            break
        results.append((ref, content))
        total += len(content)
    return results


def format_context_blocks(resolved: list[tuple[str, str]], user_input: str) -> str:
    """Prepend resolved reference content blocks to user input."""
    if not resolved:
        return user_input
    blocks = []
    for ref, content in resolved:
        blocks.append(f"--- @{ref} ---\n{content}\n--- end @{ref} ---")
    return "\n".join(blocks) + "\n\n" + user_input


def _resolve_ref_path(ref: str, workspace: Path) -> Path:
    """Resolve a file reference to an absolute Path."""
    if ref.startswith("./"):
        return (workspace / ref[2:]).resolve()
    elif ref.startswith("~/"):
        return Path(ref).expanduser().resolve()
    elif ref.startswith("/"):
        return Path(ref).resolve()
    # Shouldn't reach here given the regex, but fallback
    return (workspace / ref).resolve()
