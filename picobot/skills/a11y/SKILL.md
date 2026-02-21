---
name: a11y
description: "Conduct WCAG 2.2 AA accessibility audits combining automated scanning with behavioral testing. Use when asked to test accessibility, audit a11y compliance, check WCAG conformance, scan for accessibility issues, test keyboard navigation, or verify ARIA patterns on a web page."
metadata: "{}"
---

# Accessibility Testing

Audit web pages for WCAG 2.2 AA compliance using automated scanning (axe-core) and agent-driven behavioral testing (keyboard navigation, focus management, interactive ARIA patterns).

## Audit Modes

| Mode | What it does | When to use |
|------|-------------|-------------|
| **Quick Scan** | Inject axe-core, return violations summary | Fast check, CI gate, initial triage |
| **Full Audit** | axe-core + keyboard nav + focus mgmt + ARIA patterns | Thorough compliance review |
| **Regression Check** | Quick Scan + diff against KB baseline | Verify fixes, catch regressions |

## Quick Scan

Inject axe-core into the page and collect violations.

### 1. Navigate to target

```
browser(action="navigate", url="<target-url>")
```

### 2. Inject axe-core and run scan

```
browser(action="evaluate", expression="(async () => { const s = document.createElement('script'); s.src = 'https://cdnjs.cloudflare.com/ajax/libs/axe-core/4.10.0/axe.min.js'; document.head.appendChild(s); await new Promise(r => s.onload = r); const results = await axe.run(); return JSON.stringify({ violations: results.violations.map(v => ({ id: v.id, impact: v.impact, description: v.description, help: v.help, helpUrl: v.helpUrl, nodes: v.nodes.map(n => ({ html: n.html.substring(0, 200), target: n.target, failureSummary: n.failureSummary })) })), passes: results.passes.length, incomplete: results.incomplete.length, inapplicable: results.inapplicable.length }); })()")
```

### 3. Parse results

The returned JSON has this shape:

```json
{
  "violations": [
    {
      "id": "image-alt",
      "impact": "critical",
      "description": "Images must have alternate text",
      "help": "Images must have alternate text",
      "helpUrl": "https://dequeuniversity.com/rules/axe/4.10/image-alt",
      "nodes": [
        {
          "html": "<img src=\"hero.jpg\">",
          "target": ["img"],
          "failureSummary": "Fix any of the following: ..."
        }
      ]
    }
  ],
  "passes": 42,
  "incomplete": 3,
  "inapplicable": 15
}
```

Map impact levels to severity: `critical` and `serious` are high priority, `moderate` is medium, `minor` is low.

### 4. Scan specific regions (optional)

To scope axe to a particular part of the page:

```
browser(action="evaluate", expression="(async () => { const results = await axe.run('#main-content'); return JSON.stringify({ violations: results.violations.map(v => ({ id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.map(n => ({ html: n.html.substring(0, 200), target: n.target, failureSummary: n.failureSummary })) })) }); })()")
```

### 5. Generate report

Format results using the report template. See [references/report-template.md](references/report-template.md).

---

## Full Audit

Combines Quick Scan with three behavioral test phases. Perform them in order.

### Phase 1: Automated Scan

Run the Quick Scan procedure above. Record all violations.

### Phase 2: Keyboard Navigation

Test that every interactive element is reachable and operable via keyboard alone.

#### Tab order walkthrough

Press Tab repeatedly and track where focus goes:

```
browser(action="evaluate", expression="document.activeElement.tagName + '|' + (document.activeElement.id || '') + '|' + (document.activeElement.className || '') + '|' + (document.activeElement.textContent || '').substring(0, 50)")
```

Then send Tab:

```
browser(action="type", selector="body", text="\t")
```

Re-check `document.activeElement` after each Tab. Repeat 20-30 times or until focus cycles back to the start. Record the sequence.

**Check for:**
- Interactive elements skipped (buttons, links, inputs not in tab sequence)
- Non-interactive elements receiving focus unnecessarily
- Focus trapped in a region without an escape path
- Tab order that does not follow visual layout (left-to-right, top-to-bottom)

#### Focus visibility

After each Tab press, check whether the focused element has a visible indicator:

```
browser(action="evaluate", expression="(() => { const el = document.activeElement; const s = getComputedStyle(el); const outline = s.outlineStyle + ' ' + s.outlineWidth + ' ' + s.outlineColor; const boxShadow = s.boxShadow; return JSON.stringify({ tag: el.tagName, id: el.id, outline, boxShadow, hasFocusStyle: s.outlineStyle !== 'none' || s.boxShadow !== 'none' }); })()")
```

If `hasFocusStyle` is false, flag it as a focus-visibility issue (WCAG 2.4.7).

#### Skip link

Check if a skip-to-content link exists:

```
browser(action="evaluate", expression="(() => { const links = Array.from(document.querySelectorAll('a[href^=\"#\"]')); const skip = links.find(l => /skip|jump|main/i.test(l.textContent)); return skip ? { found: true, text: skip.textContent.trim(), href: skip.href, visible: getComputedStyle(skip).position !== 'absolute' || getComputedStyle(skip).clip !== 'rect(0px, 0px, 0px, 0px)' } : { found: false }; })()")
```

If not found, note as recommendation (WCAG 2.4.1).

#### Keyboard activation

For a sample of buttons and links, verify Enter and Space work:

```
browser(action="click", selector="<button-selector>")
```

After clicking, check the page state changed as expected via `get_text` or `evaluate`.

### Phase 3: Focus Management

Test dynamic focus behavior around modals, dialogs, and dynamic content.

#### Modal / dialog test

1. Identify a trigger that opens a modal:
   ```
   browser(action="get_elements", selector="[aria-haspopup='dialog'], [data-toggle='modal'], button")
   ```

2. Activate the trigger:
   ```
   browser(action="click", selector="<trigger-selector>")
   ```

3. Verify focus moved into the modal:
   ```
   browser(action="evaluate", expression="(() => { const active = document.activeElement; const dialog = document.querySelector('[role=\"dialog\"], dialog, .modal'); if (!dialog) return { hasDialog: false }; return { hasDialog: true, focusInDialog: dialog.contains(active), activeTag: active.tagName, activeId: active.id }; })()")
   ```

4. Test focus trap -- Tab should cycle within the modal:
   ```
   browser(action="type", selector="body", text="\t")
   ```
   Repeat several times and verify `document.activeElement` stays inside the dialog container.

5. Dismiss with Escape:
   ```
   browser(action="evaluate", expression="document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))")
   ```

6. Verify focus returns to the trigger element:
   ```
   browser(action="evaluate", expression="document.activeElement.tagName + '#' + document.activeElement.id")
   ```

#### Dynamic content

When new content loads (AJAX, SPA route change), check for:
- `aria-live` regions that announce changes
- Focus management to the new content section

```
browser(action="evaluate", expression="Array.from(document.querySelectorAll('[aria-live]')).map(el => ({ role: el.getAttribute('role'), ariaLive: el.getAttribute('aria-live'), text: el.textContent.substring(0, 100) }))")
```

### Phase 4: Interactive ARIA Patterns

Test common widget patterns against expected keyboard behavior.

For each pattern detected on the page, verify the expected keyboard interactions. See [references/keyboard-patterns.md](references/keyboard-patterns.md) for the full reference of expected behaviors per widget role.

**Detection:** identify widgets by their ARIA roles:

```
browser(action="evaluate", expression="(() => { const roles = ['tablist', 'menu', 'menubar', 'tree', 'listbox', 'combobox', 'dialog', 'alertdialog', 'grid', 'toolbar']; const found = {}; roles.forEach(r => { const els = document.querySelectorAll('[role=\"' + r + '\"]'); if (els.length) found[r] = els.length; }); return JSON.stringify(found); })()")
```

**For each detected widget:**

1. Focus the widget
2. Execute the expected keyboard sequence from the patterns reference
3. Verify state changes via `aria-selected`, `aria-expanded`, `aria-activedescendant`, etc.
4. Log pass/fail for each interaction

### Generate Full Report

After all phases, compile findings into the report format. See [references/report-template.md](references/report-template.md).

---

## Regression Check

Compare a current scan against a stored baseline to detect new issues and verify fixes.

### 1. Run Quick Scan

Follow the Quick Scan procedure. Collect the violations array.

### 2. Load baseline from KB

```
kb(action="search", query="a11y baseline <domain>", topic="projects")
```

If found, read the full entry:

```
kb(action="read", path="<path-from-search>")
```

### 3. Diff results

Compare the current violations list against the baseline:
- **New issues:** violation IDs in current but not in baseline
- **Resolved:** violation IDs in baseline but not in current
- **Unchanged:** violation IDs in both

Count by severity for the summary.

### 4. Store updated baseline

```
kb(action="store", topic="projects", title="a11y baseline: <domain>", content="<structured baseline data>", tags=["a11y", "baseline", "<domain>"])
```

The baseline content should include:
- Scan date
- Target URL
- List of violation IDs with impact and node count
- Total passes / incomplete / inapplicable counts

### 5. Report with comparison

Add a "Comparison to Baseline" section to the report showing new, resolved, and unchanged counts.

---

## Common axe-core Rules

See [references/axe-rules.md](references/axe-rules.md) for a quick reference of the most common axe-core rule IDs, their WCAG criteria, impact levels, and fix guidance. Use this when interpreting scan results to provide accurate remediation advice.

---

## Tips

- **Large pages:** scope axe to sections (`axe.run('#main')`) to reduce noise and processing time
- **SPAs:** re-run the scan after route changes; axe only analyzes the current DOM
- **Dynamic content:** wait for content to load before scanning (`browser(action="wait_for", selector="<content-selector>")`)
- **False positives:** axe may flag items that have accessible names through `aria-label` or `aria-labelledby` -- verify manually with `get_elements` before reporting
- **Screenshots:** use `browser(action="screenshot")` to capture visual evidence of focus indicator issues
