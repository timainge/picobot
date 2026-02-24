# Research Plan: Federated Knowledge Base with Multiple Remotes

**Date**: 2026-02-22
**Mode**: deep
**Agent count**: 7

## Lines of Enquiry

1. What federated/multi-source knowledge systems exist in developer tools (Obsidian vaults, Notion databases, Foam, BMAD) and how do they handle source priority and conflict resolution?
2. How should multiple git remotes work for a markdown KB — git submodules, multiple remotes on one repo, separate repos with merge strategy, monorepo with CODEOWNERS-style access?
3. How does `age` encryption work for file-level encryption in git repos? How do git-crypt and age compare? What are the UX patterns for encrypted topics?
4. What priority/overlay systems exist (Nix overlays, CSS cascade, BMAD priority, Kubernetes ConfigMap merge) and which pattern best fits a KB with local > project > org > community layers?
5. How should conflict resolution work when the same topic exists in multiple remotes — last-write-wins, manual merge, priority-based shadowing, content deduplication?
6. What are the sharing and access control patterns — topic-level permissions, sharing.yaml manifests, git branch-per-audience, encryption-based access control?
7. Counter-perspective: Is federation worth the complexity? What are simpler alternatives (single shared repo, copy-on-read, bookmarks/links to external KBs)? When does federation become necessary vs premature?

## Project Context Detected

Picobot KB: markdown + YAML frontmatter, topic dirs (self/, user/, projects/, domains/, journal/), git-tracked with auto-commit, sharing.yaml for topic-level privacy, git sync via `picobot kb sync`.
