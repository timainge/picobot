# Test Patterns

Common browser test patterns with step-by-step browser tool actions. Each pattern includes setup, actions, assertions, and error handling.

## Table of Contents

- [Form Submission](#form-submission)
- [Authentication](#authentication)
- [Navigation Flow](#navigation-flow)
- [CRUD Operations](#crud-operations)
- [Search and Filter](#search-and-filter)
- [Pagination](#pagination)
- [File Upload](#file-upload)
- [Modal and Dialog](#modal-and-dialog)
- [Error Handling Patterns](#error-handling-patterns)

---

## Form Submission

Test that a form accepts input and processes it correctly.

### Steps

```
# 1. Navigate to the form page
browser(action="navigate", url="<form-url>")
browser(action="wait_for", selector="form")

# 2. Fill in fields
browser(action="type", selector="input[name='name']", text="Jane Doe")
browser(action="type", selector="input[name='email']", text="jane@example.com")
browser(action="type", selector="textarea[name='message']", text="Hello, this is a test message.")

# 3. Select dropdown values (if present)
browser(action="evaluate", expression="document.querySelector('select[name=\"category\"]').value = 'support'")

# 4. Check checkboxes (if present)
browser(action="evaluate", expression="document.querySelector('input[name=\"agree\"]').checked = true")

# 5. Submit
browser(action="click", selector="button[type='submit']")

# 6. Assert success
browser(action="wait_for", selector=".success-message")
browser(action="get_text", selector=".success-message")
# Expected: contains "Thank you" or "submitted"
```

### Assertions to check

- Success message appears
- Form fields are cleared (or page redirects)
- No error messages visible
- Data persisted (if verifiable via the UI)

---

## Authentication

### Login (Valid Credentials)

```
# 1. Navigate to login
browser(action="navigate", url="<login-url>")
browser(action="wait_for", selector="input[name='email']")

# 2. Enter credentials
browser(action="type", selector="input[name='email']", text="user@example.com")
browser(action="type", selector="input[name='password']", text="validpassword")

# 3. Submit
browser(action="click", selector="button:has-text('Sign in')")

# 4. Assert authenticated state
browser(action="wait_for", selector="<dashboard-element>")
browser(action="evaluate", expression="window.location.pathname")
# Expected: /dashboard or /home

browser(action="get_text", selector="<user-greeting>")
# Expected: contains username or "Welcome"
```

### Login (Invalid Credentials)

```
# 1-2. Same navigation and fill steps as above, but with wrong password

# 3. Submit
browser(action="click", selector="button:has-text('Sign in')")

# 4. Assert error state
browser(action="wait_for", selector=".error-message, [role='alert']")
browser(action="get_text", selector=".error-message, [role='alert']")
# Expected: contains "invalid" or "incorrect"

browser(action="evaluate", expression="window.location.pathname")
# Expected: still /login (no redirect)
```

### Logout

```
# 1. Click user menu / logout button
browser(action="click", selector="<user-menu-trigger>")
browser(action="click", selector="a:has-text('Log out')")

# 2. Assert logged out
browser(action="evaluate", expression="window.location.pathname")
# Expected: /login or /

browser(action="get_elements", selector="<dashboard-element>")
# Expected: no elements (dashboard not accessible)
```

---

## Navigation Flow

Test multi-page navigation sequences.

```
# 1. Start at home
browser(action="navigate", url="<home-url>")

# 2. Click a nav link
browser(action="click", selector="nav a:has-text('Products')")
browser(action="wait_for", selector="<products-content>")

# 3. Verify URL changed
browser(action="evaluate", expression="window.location.pathname")
# Expected: /products

# 4. Verify page content
browser(action="get_text", selector="h1")
# Expected: "Products" or similar

# 5. Click a product
browser(action="click", selector=".product-card:first-child a")
browser(action="wait_for", selector=".product-detail")

# 6. Verify detail page
browser(action="get_text", selector="h1.product-name")
# Expected: product name is present

# 7. Test back navigation
browser(action="evaluate", expression="window.history.back()")
browser(action="wait_for", selector="<products-content>")
browser(action="evaluate", expression="window.location.pathname")
# Expected: /products
```

---

## CRUD Operations

Test create, read, update, and delete workflows.

### Create

```
# 1. Navigate to creation form
browser(action="navigate", url="<resource-url>/new")

# 2. Fill in details
browser(action="type", selector="input[name='title']", text="Test Item")
browser(action="type", selector="textarea[name='description']", text="Created by automated test")

# 3. Save
browser(action="click", selector="button:has-text('Save')")

# 4. Assert created
browser(action="wait_for", selector=".success-message, .item-detail")
browser(action="get_text", selector="<title-element>")
# Expected: "Test Item"
```

### Read

```
# 1. Navigate to list
browser(action="navigate", url="<resource-url>")

# 2. Find the item
browser(action="get_text", selector="<list-container>")
# Expected: contains "Test Item"

# 3. Click to view detail
browser(action="click", selector="a:has-text('Test Item')")
browser(action="wait_for", selector=".item-detail")

# 4. Verify all fields
browser(action="get_text", selector="<title-element>")
browser(action="get_text", selector="<description-element>")
```

### Update

```
# 1. Navigate to item edit page
browser(action="click", selector="button:has-text('Edit')")
browser(action="wait_for", selector="form")

# 2. Modify a field
browser(action="evaluate", expression="document.querySelector('input[name=\"title\"]').value = ''")
browser(action="type", selector="input[name='title']", text="Updated Item")

# 3. Save
browser(action="click", selector="button:has-text('Save')")

# 4. Assert updated
browser(action="wait_for", selector=".success-message, .item-detail")
browser(action="get_text", selector="<title-element>")
# Expected: "Updated Item"
```

### Delete

```
# 1. Click delete
browser(action="click", selector="button:has-text('Delete')")

# 2. Confirm dialog (if present)
browser(action="click", selector="button:has-text('Confirm')")

# 3. Assert deleted
browser(action="wait_for", selector="<list-container>")
browser(action="get_text", selector="<list-container>")
# Expected: does NOT contain "Updated Item"
```

---

## Search and Filter

```
# 1. Navigate to page with search
browser(action="navigate", url="<page-url>")

# 2. Enter search query
browser(action="type", selector="input[type='search'], input[name='q'], input[placeholder*='Search']", text="test query")

# 3. Submit search (Enter key or click button)
browser(action="evaluate", expression="document.querySelector('input[type=\"search\"]').form?.submit() || document.querySelector('button[type=\"submit\"]')?.click()")

# 4. Wait for results
browser(action="wait_for", selector=".search-results, [role='list']")

# 5. Assert results
browser(action="get_text", selector=".search-results")
# Expected: contains items matching "test query"

browser(action="evaluate", expression="document.querySelectorAll('.search-result, .result-item').length")
# Expected: > 0

# 6. Test empty search
browser(action="evaluate", expression="document.querySelector('input[type=\"search\"]').value = ''")
browser(action="type", selector="input[type='search']", text="xyznonexistent999")
browser(action="evaluate", expression="document.querySelector('input[type=\"search\"]').form?.submit()")
browser(action="wait_for", selector=".no-results, .empty-state")
browser(action="get_text", selector=".no-results, .empty-state")
# Expected: contains "no results" or similar
```

---

## Pagination

```
# 1. Navigate to a paginated list
browser(action="navigate", url="<list-url>")

# 2. Verify first page content
browser(action="get_text", selector="<list-container>")
browser(action="evaluate", expression="document.querySelectorAll('<item-selector>').length")
# Expected: page size (e.g., 10, 20)

# 3. Click next page
browser(action="click", selector="a:has-text('Next'), button:has-text('Next'), [aria-label='Next page']")
browser(action="wait_for", selector="<list-container>")

# 4. Verify page changed
browser(action="evaluate", expression="window.location.search")
# Expected: contains page=2 or similar

browser(action="get_text", selector="<list-container>")
# Expected: different items than page 1

# 5. Click previous page
browser(action="click", selector="a:has-text('Previous'), button:has-text('Previous'), [aria-label='Previous page']")

# 6. Verify back on page 1
browser(action="evaluate", expression="window.location.search")
# Expected: page=1 or no page param
```

---

## File Upload

```
# 1. Navigate to upload page
browser(action="navigate", url="<upload-url>")

# 2. Upload a file (if the browser tool supports file input)
browser(action="evaluate", expression="document.querySelector('input[type=\"file\"]') ? 'file input found' : 'no file input'")

# 3. For drag-and-drop zones, check they exist
browser(action="get_elements", selector=".dropzone, [data-testid='file-upload']")

# Note: Actual file upload may require tool-specific support.
# If unavailable, document as a manual test step.
```

---

## Modal and Dialog

```
# 1. Open the modal
browser(action="click", selector="<trigger-selector>")
browser(action="wait_for", selector="[role='dialog'], .modal, dialog")

# 2. Verify modal content
browser(action="get_text", selector="[role='dialog'] h2, .modal-title")
# Expected: modal title

# 3. Interact with modal content
browser(action="type", selector="[role='dialog'] input[name='field']", text="value")
browser(action="click", selector="[role='dialog'] button:has-text('Save')")

# 4. Verify modal closes
browser(action="evaluate", expression="!document.querySelector('[role=\"dialog\"]:not([hidden])') ? 'closed' : 'still open'")
# Expected: "closed"

# 5. Test dismiss via Escape
browser(action="click", selector="<trigger-selector>")
browser(action="wait_for", selector="[role='dialog']")
browser(action="evaluate", expression="document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))")
browser(action="evaluate", expression="!document.querySelector('[role=\"dialog\"]:not([hidden])') ? 'closed' : 'still open'")
# Expected: "closed"
```

---

## Error Handling Patterns

### Element Not Found

When a selector returns no matches:

1. Wait briefly (async content may still be loading):
   ```
   browser(action="wait_for", selector="<selector>", timeout=5000)
   ```

2. If still not found, try the fallback chain from selector-strategies.md

3. If all selectors fail, capture the current page state:
   ```
   browser(action="screenshot")
   browser(action="evaluate", expression="document.title + ' | ' + window.location.href")
   ```

4. Report failure with context: URL, page title, all attempted selectors

### Timeout

When an action takes too long:

1. Increase the timeout for known slow operations
2. Check if the page is still loading:
   ```
   browser(action="evaluate", expression="document.readyState")
   ```
3. Look for loading indicators:
   ```
   browser(action="get_elements", selector=".loading, .spinner, [aria-busy='true']")
   ```
4. If the page is stuck, screenshot and fail the test

### Unexpected Navigation

When the page URL changes unexpectedly:

1. Check current URL:
   ```
   browser(action="evaluate", expression="window.location.href")
   ```
2. If redirected to an error page (404, 500), capture and report
3. If redirected to login, the session may have expired -- note in the report

### Stale Element

When an element exists at lookup time but is gone when acted on (common in SPAs):

1. Re-query the element before acting on it
2. Add a short wait after page mutations:
   ```
   browser(action="evaluate", expression="new Promise(r => setTimeout(r, 500))")
   ```
3. Use `wait_for` to ensure the element is present and stable
