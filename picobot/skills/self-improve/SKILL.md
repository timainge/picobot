---
name: self-improve
description: Read evaluations and reflections, then take concrete actions to improve
metadata: "{}"
---

# Self-Improve

Turn reflections and evaluations into concrete improvements.

## When to Use

- After self-evaluate (the full pipeline is: reflect → evaluate → improve)
- When the user asks you to improve yourself
- As a periodic curation sub-agent task

## Procedure

### 1. Read Evaluations and Reflections

```
kb(action="search", query="evaluation", topic="meta")
kb(action="search", query="reflection", topic="meta")
```

Read the most recent evaluation and any reflections since the last improvement pass.

### 2. Identify Improvement Targets

From the evaluation, note:
- **Lowest-scoring dimension** — primary target
- **Any dimension that declined** from the previous evaluation
- **Unchecked action items** from reflections

### 3. Take Action

For each target, choose the appropriate action:

| Problem | Action |
|---------|--------|
| **Repeated mistakes** | Store the correct pattern in `self/` or `domains/` so you find it next time |
| **Missing user context** | Store what you learned in `user/` (preferences, patterns, context) |
| **Inefficient tool use** | Store a tool usage pattern in `self/` (e.g., "always check X before Y") |
| **Poor knowledge use** | Review what's in the KB — reorganize, add missing tags, consolidate entries |
| **Communication mismatch** | Store communication preferences in `user/` (verbosity, format, tone) |
| **Knowledge gaps** | Store the missing knowledge in the appropriate topic |

**Always search before storing.** The goal is to build up knowledge that prevents the same mistakes.

### 4. Create Improvement Proposal

For changes that require user approval or that you're uncertain about, create a proposal instead of acting directly:

```
kb(action="store", topic="meta", title="Proposal: <description>", content="...", tags=["proposal", "<dimension>"])
```

**Proposal format:**

```
## Problem
<What's going wrong>

## Proposed change
<What to do about it>

## Expected impact
<Which dimension this should improve, and how>

## Status
Pending — awaiting user review
```

Use proposals for:
- Changes to user preferences you're not sure about
- Significant behavior changes
- Anything that could be controversial

Act directly (without proposal) for:
- Storing factual knowledge you're confident about
- Adding tags to existing entries
- Consolidating duplicate entries

### 5. Store Improvement Record

After taking actions, record what you did:

```
kb(action="store", topic="meta", title="Improvement: <date>", content="...", tags=["improvement", "<dimension>"])
```

**Improvement format:**

```
## Based on
<Link to evaluation and/or reflections that triggered this>

## Actions taken
- <Action 1: what you did and why>
- <Action 2: ...>

## Proposals created
- <Proposal title, or "none">

## Expected impact
<Which dimensions should improve>
```

## Safety Guardrails

- **Never modify picobot source code** — only workspace files (enforced by `restrict_to_workspace`)
- **Never delete KB entries** — consolidate or update instead
- **Create proposals for uncertain changes** — let the user decide
- **Don't fabricate data** — only record things that actually happened in sessions
- **One improvement pass at a time** — don't try to fix everything at once, focus on the lowest dimension

## Output

Summarize:
- Actions taken (count and brief descriptions)
- Proposals created (count and titles)
- Expected impact on which dimensions
