---
name: test-automation
description: "Write and run browser tests from natural language specifications. Supports functional tests, visual regression, and self-healing selectors. Use when asked to test a website, verify UI behavior, check for regressions, create a test suite, run automated tests, or validate that a page works correctly."
metadata: "{}"
---

# Test Automation

Write, manage, and execute browser-based tests from natural language specifications. Tests use the `browser` tool for navigation, interaction, and assertions, with the `kb` tool for baseline storage and result tracking.

## Workflow Overview

| Mode | What it does | When to use |
|------|-------------|-------------|
| **Single Test** | Translate a spec into browser actions, run, report | Ad-hoc verification of one behavior |
| **Visual Regression** | Screenshot baseline + comparison via vision | Detect layout/style drift |
| **Suite Run** | Execute all (or tagged) test files, produce summary | CI-style batch testing |

---

## Single Test

Translate a natural language spec into a three-phase browser test: setup, actions, assertions.

### 1. Parse the Spec

User says something like: "Verify the login form accepts valid credentials."

Break it down:
- **Setup:** Navigate to the login page
- **Actions:** Fill email, fill password, click submit
- **Assertions:** Verify redirect to dashboard, verify welcome message visible

### 2. Setup (Navigate)

```
browser(action="navigate", url="<target-url>")
```

Wait for page load if needed:

```
browser(action="wait_for", selector="<ready-indicator>")
```

### 3. Actions (Interact)

Use self-healing selectors (see [references/selector-strategies.md](references/selector-strategies.md) for the full fallback chain).

Prefer semantic selectors over brittle CSS:

```
browser(action="type", selector="input[name='email']", text="user@example.com")
browser(action="type", selector="input[name='password']", text="secret")
browser(action="click", selector="button:has-text('Sign in')")
```

If a selector fails, try alternatives in this order:
1. `[name]` or `[id]` attribute
2. `[role]` + accessible name: `[role="button"][aria-label="Submit"]`
3. Text content: `button:has-text("Submit")`
4. Placeholder: `input[placeholder="Email address"]`
5. Label association: `input` linked by `<label>`

### 4. Assertions (Verify)

Read page state and compare against expected values:

```
browser(action="get_text", selector="h1.welcome")
```

Expected: contains "Welcome back". If mismatch, the test fails.

For URL checks:

```
browser(action="evaluate", expression="window.location.pathname")
```

Expected: `/dashboard`.

For element existence:

```
browser(action="get_elements", selector=".success-banner")
```

Expected: at least one element returned.

### 5. Screenshot on Failure

On any assertion failure, capture evidence:

```
browser(action="screenshot")
```

### 6. Report Result

Output a structured result per test:

```
## Test: <test name>
- **Status:** PASS | FAIL
- **URL:** <tested url>
- **Steps completed:** <n>/<total>
- **Failed step:** <description> (if FAIL)
- **Expected:** <expected value>
- **Actual:** <actual value>
- **Screenshot:** <attached if FAIL>
```

---

## Visual Regression

Detect layout and style drift by comparing screenshots across runs using vision.

### 1. Capture Baseline

Navigate to the target page and take a screenshot:

```
browser(action="navigate", url="<target-url>")
browser(action="wait_for", selector="<ready-indicator>")
browser(action="screenshot")
```

Store baseline metadata in KB:

```
kb(action="store", topic="projects", title="test baseline: <page-name>", content="URL: <url>\nCaptured: <date>\nViewport: <width>x<height>\nDescription: <what the page should look like>", tags=["test-baseline", "<project>"])
```

### 2. Run Regression Check

Navigate to the same page and screenshot again:

```
browser(action="navigate", url="<target-url>")
browser(action="screenshot")
```

### 3. Compare via Vision

Use the current screenshot and the baseline description to assess differences. Compare:

- **Layout:** Are elements in the same positions? Any overlapping or misaligned items?
- **Content:** Is text the same? Any missing or extra elements?
- **Styling:** Are colors, fonts, spacing consistent?

Report differences with specifics:
- "The navigation bar has shifted 20px down"
- "The CTA button color changed from blue to green"
- "A new banner element appeared above the hero section"

### 4. Update Baseline

If changes are intentional, update the KB entry:

```
kb(action="search", query="test baseline: <page-name>", topic="projects")
kb(action="store", topic="projects", title="test baseline: <page-name>", content="<updated metadata>", tags=["test-baseline", "<project>"])
```

---

## Test Suite Management

Tests are stored as markdown files in `~/.picobot/workspace/tests/`. Each file defines one or more test cases.

### Test File Format

```markdown
---
name: Login Flow
url: https://example.com/login
tags: [auth, smoke]
---

## Test: Valid credentials

1. Navigate to {{url}}
2. Type "user@example.com" into the email field
3. Type "validpass123" into the password field
4. Click "Sign in"
5. Verify URL is /dashboard
6. Verify page contains "Welcome back"

## Test: Invalid credentials

1. Navigate to {{url}}
2. Type "user@example.com" into the email field
3. Type "wrongpass" into the password field
4. Click "Sign in"
5. Verify page contains "Invalid credentials"
6. Verify URL is still /login
```

### Running Tests

**Run all tests:**

```
read_file(path="~/.picobot/workspace/tests/")
```

List all `.md` files, parse each, execute every test case.

**Run by tag:**

Parse frontmatter of each test file. If `tags` includes the requested tag, execute that file.

**Execution loop per test:**

1. Parse steps from markdown
2. Map each step to a browser action (see [references/test-patterns.md](references/test-patterns.md))
3. Execute sequentially; stop on first failure within a test
4. Record result (pass/fail, failed step, screenshot)
5. Continue to next test

### Creating Test Files

When the user describes tests in natural language, create the test file:

```
write_file(path="~/.picobot/workspace/tests/<name>.md", content="<formatted test>")
```

Use the format above: YAML frontmatter + numbered step lists.

---

## Test Report Generation

After a suite run, compile results into a structured report. See [references/report-template.md](references/report-template.md) for the full template.

Summary format:

```
# Test Report — <date>

## Summary
- **Total:** <n> tests
- **Passed:** <n>
- **Failed:** <n>
- **Pass rate:** <n>%

## Failed Tests
### <test name>
- **File:** <path>
- **Failed at step:** <n> — <description>
- **Expected:** <value>
- **Actual:** <value>
- **Screenshot:** attached

## Passed Tests
<list of passed test names>
```

Store the report in KB for tracking over time:

```
kb(action="store", topic="projects", title="test report: <project> <date>", content="<report>", tags=["test-report", "<project>"])
```

---

## Self-Healing Selector Strategy

When a primary selector fails (element not found), do not immediately fail the test. Instead, attempt the fallback chain defined in [references/selector-strategies.md](references/selector-strategies.md):

1. Try the next selector strategy in the chain
2. If all strategies fail, fail the test with all attempted selectors listed
3. If an alternative succeeds, log which selector worked and continue

This prevents flaky tests from brittle selectors while still providing clear failure messages when elements genuinely do not exist.

---

## Tips

- **Timeouts:** Use `browser(action="wait_for", ...)` before assertions that depend on async content
- **SPAs:** After navigation actions (click a link), wait for URL change or content load before asserting
- **Forms:** Clear fields before typing if they may have default values
- **Flaky tests:** If a test fails intermittently, add explicit waits and use more resilient selectors
- **Large suites:** Group tests by tag (smoke, regression, full) to enable targeted runs
- **Baseline freshness:** Re-capture visual baselines after intentional design changes
