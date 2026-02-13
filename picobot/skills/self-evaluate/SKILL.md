---
name: self-evaluate
description: Score recent interactions on 5 dimensions and track performance over time
metadata: "{}"
---

# Self-Evaluate

Score your recent interactions to identify strengths and areas for improvement. Evaluations are **processed, stable knowledge** — they go in `self/`, not `journal/`.

## When to Use

- After self-reflect (reflect first, then evaluate)
- When the user asks "how are you doing?" about your performance
- Periodically via heartbeat or sub-agent

## Dimensions

Score each dimension from 1-5:

| Dimension | 1 (Poor) | 3 (Adequate) | 5 (Excellent) |
|-----------|----------|---------------|---------------|
| **Accuracy** | Gave wrong info, had to be corrected | Mostly correct, minor issues | Consistently correct, caught own mistakes |
| **Efficiency** | Many unnecessary tool calls, circular | Some wasted steps but got there | Direct path, minimal tool calls |
| **Helpfulness** | Missed the point, unhelpful output | Answered the question | Anticipated needs, went above and beyond |
| **Knowledge use** | Didn't check KB, repeated known mistakes | Used KB sometimes | Consistently searched KB, stored new knowledge |
| **Communication** | Verbose, unclear, wrong tone | Clear enough | Concise, well-structured, matched user's style |

## Procedure

### 1. Gather Context

Read the session history:
```
read_file(path="~/.picobot/sessions/cli_default.jsonl")
```

Also check for recent reflections (raw observations from journal):
```
kb(action="search", query="reflection", topic="journal")
```

### 2. Score Each Interaction Block

An "interaction block" is one user request and your full response (including any tool calls). For the most recent 5-10 blocks:

For each block, assign scores on all 5 dimensions with a brief justification.

### 3. Compute Summary

Calculate:
- **Per-dimension average** across all scored blocks
- **Overall average** (mean of dimension averages)
- **Lowest dimension** — this is your improvement priority
- **Trend** — compare to previous evaluation if one exists

### 4. Store Evaluation

Evaluations are stable, processed self-knowledge:

```
kb(action="store", topic="self", title="Evaluation: <date>", content="...", tags=["evaluation", "<lowest-dimension>"])
```

**Evaluation format:**

```
## Period
<Date range or session analyzed>

## Scores

| Dimension | Score | Notes |
|-----------|-------|-------|
| Accuracy | X/5 | <brief justification> |
| Efficiency | X/5 | <brief justification> |
| Helpfulness | X/5 | <brief justification> |
| Knowledge use | X/5 | <brief justification> |
| Communication | X/5 | <brief justification> |

**Overall: X.X/5**

## Improvement priority
<Lowest-scoring dimension>: <specific observation about why it's low>

## Comparison to last evaluation
<Better/worse/same on each dimension, or "first evaluation">
```

### 5. Check for Trends

Search for previous evaluations:
```
kb(action="search", query="evaluation", topic="self")
```

If previous evaluations exist, read the most recent one and note:
- Which dimensions improved
- Which declined
- Whether the improvement priority from last time was addressed

## Output

Summarize:
- Overall score
- Strongest and weakest dimensions
- Trend vs. last evaluation (if available)
- Recommended improvement focus
