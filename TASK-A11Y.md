# TASK: Accessibility Testing Skill

## Summary

Build an a11y testing skill that combines axe-core static analysis with agent-driven behavioral testing (keyboard navigation, focus management, interactive patterns). Reports WCAG compliance with severity ratings and remediation guidance.

**Phase:** 7 (Application Skills)
**Dependencies:** Phase 6 Browser Tool (TASK-BROWSER.md)
**Complexity:** Medium-High

---

## Scope

### In Scope

- SKILL.md protocol teaching the agent how to conduct a11y audits
- axe-core injection and scan via browser tool's `evaluate` action
- Keyboard navigation testing (Tab order, focus visibility, skip links)
- ARIA role and attribute validation
- Interactive pattern testing (dropdowns, modals, accordions, tabs)
- Color contrast checking via axe-core rules
- WCAG 2.2 AA compliance report generation
- Baseline storage in KB for regression detection
- Remediation suggestions per finding

### Out of Scope

- Screen reader simulation (requires OS-level assistive tech)
- Mobile accessibility testing
- PDF accessibility
- Custom axe-core rule authoring
- WCAG AAA compliance
- Automated fix generation (report only)

---

## Implementation Plan

### Step 1: axe-core Integration

No new Python code needed — use the browser tool's `evaluate` action to inject and run axe-core:

```javascript
// Injected via browser.evaluate()
(async () => {
    const script = document.createElement('script');
    script.src = 'https://cdnjs.cloudflare.com/ajax/libs/axe-core/4.10.0/axe.min.js';
    document.head.appendChild(script);
    await new Promise(r => script.onload = r);
    const results = await axe.run();
    return JSON.stringify({
        violations: results.violations.map(v => ({
            id: v.id, impact: v.impact, description: v.description,
            help: v.help, helpUrl: v.helpUrl,
            nodes: v.nodes.map(n => ({
                html: n.html.substring(0, 200),
                target: n.target,
                failureSummary: n.failureSummary
            }))
        })),
        passes: results.passes.length,
        incomplete: results.incomplete.length
    });
})()
```

### Step 2: Behavioral Test Protocol

The SKILL.md instructs the agent to perform these tests using the browser tool:

**Keyboard Navigation:**
1. Navigate to target URL
2. Press Tab repeatedly, tracking focus order via `document.activeElement`
3. Verify every interactive element is reachable
4. Check focus indicators are visible (screenshot + evaluate `getComputedStyle`)
5. Test Escape key dismisses modals/dropdowns
6. Test Enter/Space activates buttons and links

**Focus Management:**
1. Open modal/dialog → verify focus moves into it
2. Close modal → verify focus returns to trigger
3. Tab within modal → verify focus is trapped
4. Dynamic content (AJAX) → verify focus announcement

**Interactive Patterns (ARIA Authoring Practices):**
1. Tabs: Arrow keys switch tabs, Tab moves into panel
2. Accordion: Enter/Space toggles, aria-expanded updates
3. Menu: Arrow keys navigate, Escape closes
4. Combobox: Type filters, arrow keys navigate options
5. Dialog: Focus trap, Escape closes

### Step 3: SKILL.md

**File:** `picobot/skills/a11y/SKILL.md` (new)

Frontmatter:
```yaml
---
title: Accessibility Testing
description: Conduct WCAG 2.2 AA accessibility audits combining automated scanning with behavioral testing
tags: [a11y, testing, wcag, accessibility]
tools: [browser]
---
```

Skill protocol sections:
1. **Quick Scan** — axe-core injection + results summary
2. **Full Audit** — axe-core + keyboard nav + focus management + interactive patterns
3. **Regression Check** — compare current scan against KB baseline
4. **Report Format** — structured output with severity, element, issue, remediation

### Step 4: Report Generation

The skill instructs the agent to produce a structured report:

```markdown
# Accessibility Audit Report
**URL:** https://example.com
**Date:** 2026-02-21
**Standard:** WCAG 2.2 AA

## Summary
- Critical: 3 | Serious: 7 | Moderate: 12 | Minor: 4
- Automated (axe-core): 18 findings
- Behavioral (agent): 8 findings

## Critical Issues
### 1. Images missing alt text (axe: image-alt)
- **Impact:** Critical
- **Elements:** `<img src="hero.jpg">` (line ~45)
- **Remediation:** Add descriptive `alt` attribute

## Keyboard Navigation
- Tab order: 23 elements reachable, 2 skipped
- Focus visible: 21/23 elements have visible focus indicator
- Skip link: Not present (recommended)

## Comparison to Baseline
- New issues: 3 (since 2026-02-14 scan)
- Resolved: 1
- Unchanged: 22
```

### Step 5: KB Baseline Storage

Store audit results in `knowledge/projects/{project}/a11y-baseline.md` with YAML frontmatter:
```yaml
---
title: "a11y baseline: example.com"
topic: projects
tags: [a11y, baseline, example.com]
created: 2026-02-21
updated: 2026-02-21
---
```

On subsequent audits, the skill instructs the agent to search KB for the baseline and diff results.

---

## Files to Create/Modify

| File | Action | Description |
|------|--------|-------------|
| `picobot/skills/a11y/SKILL.md` | Create | Skill protocol for a11y testing |
| `picobot/skills/a11y/references/axe-rules.md` | Create | Quick reference for common axe-core rules |
| `picobot/skills/a11y/references/keyboard-patterns.md` | Create | ARIA authoring practices keyboard patterns |
| `picobot/skills/a11y/references/report-template.md` | Create | Report output template |

---

## Testing

This is a pure-skill implementation (no new Python code). Testing approach:

- Verify SKILL.md parses correctly (frontmatter + content)
- Verify skill appears in `SkillsLoader` output
- Verify `tools: [browser]` dependency is declared
- Integration test: run skill against a test HTML page with known violations
  - Page with missing alt text, no skip link, broken tab order
  - Verify axe-core injection returns violations
  - Verify keyboard nav detects unreachable elements

---

## Acceptance Criteria

- [ ] SKILL.md loads and appears in skills list
- [ ] axe-core can be injected via browser tool evaluate action
- [ ] Agent can complete a quick scan (axe-core only) on a target URL
- [ ] Agent can complete a full audit (axe-core + keyboard + focus + patterns)
- [ ] Report includes severity ratings and remediation guidance
- [ ] Baseline can be stored in and retrieved from KB
- [ ] Regression comparison works between scans
- [ ] All existing tests still pass
- [ ] Ruff lint clean
