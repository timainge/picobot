# Accessibility Audit Report Template

Use this template to format audit output. Fill in sections based on the audit mode performed. Omit sections that were not tested.

---

```markdown
# Accessibility Audit Report

**URL:** <target-url>
**Date:** <YYYY-MM-DD>
**Standard:** WCAG 2.2 AA
**Audit mode:** <Quick Scan | Full Audit | Regression Check>

## Summary

| Severity | Count |
|----------|-------|
| Critical | <n> |
| Serious  | <n> |
| Moderate | <n> |
| Minor    | <n> |
| **Total** | **<n>** |

- Automated findings (axe-core): <n>
- Behavioral findings (agent): <n>
- Rules passed: <n>
- Incomplete (needs review): <n>

## Critical Issues

### <n>. <rule description> (axe: <rule-id>)
- **Impact:** Critical
- **WCAG:** <criterion>
- **Elements:** `<truncated HTML>` (<CSS selector>)
- **Remediation:** <specific fix guidance>

## Serious Issues

### <n>. <rule description> (axe: <rule-id>)
- **Impact:** Serious
- **WCAG:** <criterion>
- **Elements:** `<truncated HTML>` (<CSS selector>)
- **Remediation:** <specific fix guidance>

## Moderate Issues

### <n>. <rule description> (axe: <rule-id>)
- **Impact:** Moderate
- **WCAG:** <criterion>
- **Elements:** `<truncated HTML>` (<CSS selector>)
- **Remediation:** <specific fix guidance>

## Minor Issues

### <n>. <rule description> (axe: <rule-id>)
- **Impact:** Minor
- **Elements:** `<truncated HTML>` (<CSS selector>)
- **Remediation:** <specific fix guidance>

## Keyboard Navigation
<!-- Full Audit only -->

| Metric | Result |
|--------|--------|
| Interactive elements found | <n> |
| Reachable via Tab | <n> |
| Skipped (not in tab order) | <n> |
| Focus indicator visible | <n>/<n> |
| Skip-to-content link | <Present / Not present> |
| Tab order follows visual layout | <Yes / No — details> |

### Unreachable Elements
<!-- List elements that could not be reached via keyboard -->

| Element | Selector | Issue |
|---------|----------|-------|
| <description> | `<selector>` | Not in tab order |

### Focus Visibility Issues
<!-- Elements with no visible focus indicator -->

| Element | Selector | Computed Style |
|---------|----------|---------------|
| <description> | `<selector>` | outline: none, box-shadow: none |

## Focus Management
<!-- Full Audit only -->

### Modal / Dialog Tests

| Dialog | Focus moves in | Focus trapped | Escape closes | Focus returns |
|--------|---------------|---------------|---------------|---------------|
| <name> | <Pass/Fail> | <Pass/Fail> | <Pass/Fail> | <Pass/Fail> |

### Live Regions

| Region | aria-live | Role | Content updates announced |
|--------|-----------|------|--------------------------|
| <selector> | <polite/assertive> | <role> | <Yes/No> |

## ARIA Patterns
<!-- Full Audit only -->

### Detected Widgets

| Widget | Role | Count |
|--------|------|-------|
| <name> | <role> | <n> |

### Pattern Test Results

| Widget | Keyboard nav | State management | Overall |
|--------|-------------|-----------------|---------|
| <name> | <Pass/Fail: details> | <Pass/Fail: details> | <Pass/Fail> |

## Comparison to Baseline
<!-- Regression Check only -->

| Metric | Count |
|--------|-------|
| New issues | <n> |
| Resolved | <n> |
| Unchanged | <n> |

**Baseline date:** <YYYY-MM-DD>

### New Issues Since Baseline

| # | Rule | Impact | Elements |
|---|------|--------|----------|
| 1 | <rule-id> | <impact> | <selector> |

### Resolved Since Baseline

| # | Rule | Impact |
|---|------|--------|
| 1 | <rule-id> | <impact> |

## Recommendations

1. **<Priority fix>:** <actionable recommendation>
2. **<Next fix>:** <actionable recommendation>
3. ...
```

---

## Usage Notes

- **Quick Scan:** Include Summary, Issues by severity, and Recommendations. Omit Keyboard, Focus, ARIA, and Comparison sections.
- **Full Audit:** Include all sections except Comparison to Baseline.
- **Regression Check:** Include Summary, Issues by severity, Comparison to Baseline, and Recommendations.
- Group multiple instances of the same rule into a single entry; list all affected elements.
- Order issues within each severity by number of affected elements (most first).
- Remediation guidance should be specific and actionable, not generic. Reference the axe-rules reference for standard fixes.
- If an issue was flagged by both axe-core and behavioral testing, note it in the issue entry.

## KB Baseline Format

When storing a baseline in KB, use this structure in the content field:

```
Scan date: <YYYY-MM-DD>
URL: <target-url>
axe-core version: 4.10.0

## Violations
- <rule-id> | <impact> | <node-count> nodes
- <rule-id> | <impact> | <node-count> nodes

## Counts
- Violations: <n>
- Passes: <n>
- Incomplete: <n>
- Inapplicable: <n>
```

This compact format enables diffing between scans.
