# Sources: Federated Knowledge Base Research

**Date**: 2026-02-22

---

## Line 1: Federated/Multi-Source Knowledge Systems

- [Dendron Multi Vault Setup](https://wiki.dendron.so/notes/24b176f1-685d-44e1-a1b0-1704b1a92ca0/) -- Dendron's multi-vault architecture documentation, cross-vault links, and sync configuration.
- [Dendron Cross Vault Link](https://wiki.dendron.so/notes/wb1k8li6r5kfzhla7p3ty80/) -- Syntax and behavior of cross-vault references (`dendron://vault-name/note`).
- [Dendron Multi Vault Support](https://wiki.dendron.so/notes/45cfb9f2-46cf-4f67-a41e-834818fbd06e/) -- Overview of multi-vault features including per-vault sync and privacy.
- [Obsidian: One vault vs multiple vaults](https://forum.obsidian.md/t/one-vault-vs-multiple-vaults/1445) -- Community discussion on tradeoffs of single vs multi-vault Obsidian setups.
- [Working with multiple vaults - Obsidian Help](https://help.obsidian.md/How+to/Working+with+multiple+vaults) -- Official Obsidian documentation on multi-vault workflows.
- [Relay - Team collaboration in Obsidian](https://relay.md/) -- CRDT-based real-time collaboration plugin for Obsidian vaults.
- [Collaboration and Shared Vaults - Obsidian Help DeepWiki](https://deepwiki.com/obsidianmd/obsidian-help/2.4-collaboration-and-shared-vaults) -- Analysis of Obsidian Sync conflict resolution and shared vault patterns.
- [BMAD-METHOD Federated Knowledge Architecture (Medium)](https://medium.com/@visrow/bmad-method-and-agent-as-code-scaling-federated-knowledge-architecture-d85e5fe682cb) -- Design rationale for BMAD's federated knowledge system.
- [Scaling AI Development with BMAD-METHOD (Medium)](https://medium.com/@visrow/scaling-ai-development-with-bmad-method-how-federated-knowledge-architecture-transforms-7b76531913c6) -- How BMAD applies federation to distributed AI development collaboration.

## Line 2: Git Strategies for Multi-Remote KB

- [GitHub Discussion: Submodules vs Remotes](https://github.com/orgs/community/discussions/22550) -- Community explanation of the difference between git submodules and remotes.
- [Git - Submodules (git-scm.com)](https://git-scm.com/book/en/v2/Git-Tools-Submodules) -- Official git documentation on submodules.
- [Git Subtree: Alternative to Git Submodule (Atlassian)](https://www.atlassian.com/git/tutorials/git-subtree) -- Atlassian's guide to git subtree as an alternative to submodules.
- [Git Submodule vs Subtree (adam-p)](https://adam-p.ca/blog/2022/02/git-submodule-subtree/) -- Detailed comparison of submodule and subtree approaches.
- [Handling Dependencies with Submodules and Subtrees (GitHub Cheatsheets)](https://training.github.com/downloads/submodule-vs-subtree-cheat-sheet/) -- GitHub's official comparison cheat sheet.
- [Managing Git Projects: Git Subtree vs. Submodule (GitProtect)](https://gitprotect.io/blog/managing-git-projects-git-subtree-vs-submodule/) -- Practical comparison of subtree and submodule.
- [Git - git-sparse-checkout Documentation](https://git-scm.com/docs/git-sparse-checkout) -- Official sparse checkout documentation for selective directory checkout.
- [bmad-federated-knowledge (GitHub)](https://github.com/vishalmysore/bmad-federated-knowledge) -- BMAD's reference implementation of federated knowledge using git repos.

## Line 3: Encryption (age, git-crypt, SOPS)

- [age - A simple, modern encryption tool (GitHub)](https://github.com/FiloSottile/age) -- FiloSottile's age encryption tool, X25519 and SSH key support.
- [agebox - Age-based repository file encryption (GitHub)](https://github.com/slok/agebox) -- GitOps-focused age encryption tool with file registry.
- [git-agecrypt (GitHub)](https://github.com/vlaci/git-agecrypt) -- Transparent git encryption using age with smudge/clean filters.
- [git-crypt - Transparent file encryption in git (GitHub)](https://github.com/AGWA/git-crypt) -- GPG-based transparent git encryption.
- [Storing secrets in git repositories with age (Felix's Page)](https://blog.9wd.eu/posts/git-encryption-age/) -- Practical guide to using age for git-stored secrets.
- [SOPS - Simple and flexible tool for managing secrets (GitHub)](https://github.com/getsops/sops) -- Mozilla's SOPS tool for structured secret management.
- [Using SOPS with Age and Git like a Pro](https://devops.datenkollektiv.de/using-sops-with-age-and-git-like-a-pro.html) -- Integration guide for SOPS + age + git workflows.
- [Secure Your Environment Files with Git, SOPS, and age](https://blog.cmmx.de/2025/08/27/secure-your-environment-files-with-git-sops-and-age/) -- Practical setup for SOPS + age in git repos.
- [Using age as a git clean/smudge filter? (GitHub Discussion)](https://github.com/FiloSottile/age/discussions/507) -- Community discussion on age as a git filter.
- [End-to-End Encrypted Git Services (ACM 2025)](https://dl.acm.org/doi/10.1145/3719027.3744815) -- Academic paper on end-to-end encrypted git services.
- [age and Authenticated Encryption (Filippo Valsorda)](https://words.filippo.io/dispatches/age-authentication/) -- Discussion of age's authenticated encryption properties.
- [Changing recipients of existing encrypted files (age Issue #136)](https://github.com/FiloSottile/age/issues/136) -- Discussion on re-encryption workflow when recipients change.

## Line 4: Priority/Overlay Systems

- [Overlays - NixOS Wiki](https://nixos.wiki/wiki/Overlays) -- Nix overlay system documentation and composability.
- [Overlays (NixOS & Flakes Book)](https://nixos-and-flakes.thiscute.world/nixpkgs/overlays) -- Practical guide to Nix overlays with examples.
- [Mastering Nixpkgs Overlays (Nixcademy)](https://nixcademy.com/posts/mastering-nixpkgs-overlays-techniques-and-best-practice/) -- Advanced overlay techniques and best practices.
- [How to Learn Nix, Part 24: Overlays](https://ianthehenry.com/posts/how-to-learn-nix/overlays/) -- Detailed walkthrough of Nix overlay mechanics.
- [CSS Cascade Layers Guide (CSS-Tricks)](https://css-tricks.com/css-cascade-layers/) -- CSS @layer system for explicit priority ordering.
- [Introduction to the CSS cascade (MDN)](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Cascade/Introduction) -- Mozilla's cascade documentation covering origin, specificity, and order.
- [Specificity (MDN)](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Cascade/Specificity) -- CSS specificity rules and priority resolution.
- [How to use Kustomize strategic merge patches](https://oneuptime.com/blog/post/2026-02-09-kustomize-strategic-merge-patches/view) -- Kustomize overlay and patch patterns for Kubernetes.
- [patchesStrategicMerge (SIG CLI)](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/patchesstrategicmerge/) -- Official strategic merge patch documentation.
- [bmadcode/BMAD-METHOD (DeepWiki)](https://deepwiki.com/bmadcode/BMAD-METHOD) -- BMAD priority system and knowledge resolution architecture.

## Line 5: Conflict Resolution Strategies

- [CRDT Dictionary (Ian Duncan)](https://www.iankduncan.com/engineering/2025-11-27-crdt-dictionary/) -- Comprehensive guide to Conflict-free Replicated Data Types.
- [Conflict-free replicated data type (Wikipedia)](https://en.wikipedia.org/wiki/Conflict-free_replicated_data_type) -- Overview of state-based and operation-based CRDTs.
- [About CRDTs (crdt.tech)](https://crdt.tech/) -- CRDT research community and resources.
- [Conflict resolution using OT and CRDT algorithms](https://www.nitinkumargove.com/blog/conflict-resolution-using-ot-crdt) -- Comparison of Operational Transform and CRDT approaches.
- [Priority-Based Conflict Resolution in Inconsistent Relational Databases (ResearchGate)](https://www.researchgate.net/publication/1855188_Priority-Based_Conflict_Resolution_in_Inconsistent_Relational_Databases) -- Academic work on priority-based conflict resolution.
- [Claude Agent Skills Landing Guide](https://claudecn.com/en/blog/claude-agent-skills-landing-guide/) -- Priority hierarchy for agent skill conflicts (Enterprise > Personal > Project > Plugin).
- [Knowledge Base Duplication (Ariglad)](https://www.ariglad.com/blogs/knowledge-base-duplication) -- Impact of duplicate entries on knowledge base quality.

## Line 6: Sharing and Access Control

- [Everything about GitHub Access Control (ConductorOne)](https://www.conductorone.com/guides/everything_you_wanted_to_know_about_github_access_control/) -- Comprehensive GitHub RBAC guide.
- [Managing Permissions, Security, and Repository Settings](https://hei1sme.github.io/git-github-book/09-chapter-08-permissions-security/) -- Git platform permission models.
- [Access Control and Permissions (GitLab DeepWiki)](https://deepwiki.com/gitlabhq/gitlabhq/7-access-control-and-permissions) -- GitLab's hierarchical role-based permission system.
- [age - chezmoi](https://www.chezmoi.io/user-guide/encryption/age/) -- chezmoi's integration with age for encrypted dotfile management.
- [Direct age Encryption (mise-en-place)](https://mise.jdx.dev/environments/secrets/age.html) -- age encryption for environment secrets.

## Line 7: Federation Complexity vs Simplicity

- [Benefits and challenges of monorepo development practices (CircleCI)](https://circleci.com/blog/monorepo-dev-practices/) -- Monorepo tradeoffs and when to choose monorepo vs polyrepo.
- [Monorepo Explained (monorepo.tools)](https://monorepo.tools/) -- Comprehensive guide to monorepo architecture.
- [Choosing Between Monorepo and Multi-Repo (Medium)](https://medium.com/@kazimozkabadayi/choosing-between-monorepo-and-multi-repo-architectures-in-software-development-5b9357334ed2) -- Decision framework for repository architecture.
- [Monorepo vs Polyrepo (Earthly)](https://earthly.dev/blog/monorepo-vs-polyrepo/) -- Practical comparison with use case analysis.
- [What is monorepo? (Semaphore)](https://semaphore.io/blog/what-is-monorepo) -- When monorepo makes sense and when it does not.
