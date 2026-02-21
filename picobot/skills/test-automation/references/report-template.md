# Test Report Template

Use this template to format test execution results. Adapt sections based on the run type (single test, visual regression, or suite run).

---

```markdown
# Test Report

**Date:** <YYYY-MM-DD HH:MM>
**Project:** <project name>
**Run type:** <Single Test | Visual Regression | Suite Run>
**Duration:** <total execution time>

## Summary

| Metric | Count |
|--------|-------|
| Total tests | <n> |
| Passed | <n> |
| Failed | <n> |
| Skipped | <n> |
| Pass rate | <n>% |

## Failed Tests

### <test-name>

- **File:** `<path/to/test.md>` (if from suite)
- **URL:** <tested url>
- **Failed at step:** <step number> — <step description>
- **Expected:** <expected value>
- **Actual:** <actual value>
- **Selector used:** `<selector>`
- **Selector fallbacks tried:** `<list of selectors attempted>`
- **Screenshot:** <reference to failure screenshot>
- **Error:** <error message if any>

## Visual Regression Results

### <page-name>

- **URL:** <tested url>
- **Baseline date:** <date of baseline capture>
- **Status:** Match | Drift detected
- **Differences:**
  - <description of visual difference 1>
  - <description of visual difference 2>
- **Recommendation:** <update baseline | investigate | fix>

## Passed Tests

| # | Test Name | URL | Steps |
|---|-----------|-----|-------|
| 1 | <name> | <url> | <n>/<n> |
| 2 | <name> | <url> | <n>/<n> |

## Skipped Tests

| # | Test Name | Reason |
|---|-----------|--------|
| 1 | <name> | <reason for skip> |

## Environment

- **Browser tool version:** <version if available>
- **Viewport:** <width>x<height>
- **User agent:** <if relevant>
```

---

## Usage Notes

- **Single Test:** Include Summary (1 test), the result section (Failed or Passed), and Environment.
- **Visual Regression:** Include Summary and Visual Regression Results. Omit Failed/Passed test sections unless functional tests were also run.
- **Suite Run:** Include all sections. Order failed tests by severity (blocking failures first).
- If a test was skipped (e.g., prerequisite failed, page unavailable), list it under Skipped Tests with a reason.
- Always include screenshots for failed tests. Attach the screenshot directly after the failure details.

---

## KB Storage Format

### Test Report

When storing a test report in KB:

```
kb(action="store", topic="projects", title="test report: <project> <YYYY-MM-DD>", content="<report content>", tags=["test-report", "<project>"])
```

Content should include the full report markdown above.

### Visual Baseline

When storing or updating a visual baseline:

```
kb(action="store", topic="projects", title="test baseline: <page-name>", content="<baseline content>", tags=["test-baseline", "<project>"])
```

Baseline content format:

```
URL: <target-url>
Captured: <YYYY-MM-DD HH:MM>
Viewport: <width>x<height>

## Expected Layout
- <description of header/nav>
- <description of main content area>
- <description of key UI elements and their positions>
- <description of footer>

## Key Elements
- Logo: <position, size>
- Navigation: <items, layout>
- CTA button: <text, color, position>
- Hero section: <content description>

## Notes
- <any special conditions: logged in/out, feature flags, etc.>
```

### Test Result History

To track results over time, search for previous reports before storing:

```
kb(action="search", query="test report: <project>", topic="projects")
```

This allows comparing pass rates across runs and identifying recurring failures.
