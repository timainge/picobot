# axe-core Rule Reference

Quick reference for the most commonly encountered axe-core rules. Organized by impact level.

## Critical Impact

| Rule ID | WCAG | Description | Fix |
|---------|------|-------------|-----|
| `image-alt` | 1.1.1 | Images must have alternate text | Add `alt` attribute with descriptive text; use `alt=""` for decorative images |
| `input-image-alt` | 1.1.1 | Image buttons must have alternate text | Add `alt` attribute to `<input type="image">` |
| `button-name` | 4.1.2 | Buttons must have discernible text | Add text content, `aria-label`, or `aria-labelledby` |
| `document-title` | 2.4.2 | Documents must have a title | Add a `<title>` element inside `<head>` |
| `html-has-lang` | 3.1.1 | `<html>` must have a `lang` attribute | Add `lang="en"` (or appropriate language code) to `<html>` |
| `area-alt` | 1.1.1 | `<area>` elements of image maps must have alt text | Add `alt` to each `<area>` |
| `aria-allowed-role` | 4.1.2 | ARIA role must be appropriate for the element | Use a role valid for the element type |
| `aria-required-children` | 1.3.1 | ARIA parent roles must contain required children | Add required child roles (e.g., `tablist` needs `tab` children) |
| `aria-required-parent` | 1.3.1 | ARIA child roles must have required parent | Wrap in the correct parent role (e.g., `tab` inside `tablist`) |

## Serious Impact

| Rule ID | WCAG | Description | Fix |
|---------|------|-------------|-----|
| `color-contrast` | 1.4.3 | Text must have sufficient contrast ratio | Ensure 4.5:1 for normal text, 3:1 for large text (18pt+ or 14pt+ bold) |
| `link-name` | 4.1.2 | Links must have discernible text | Add text content, `aria-label`, or `aria-labelledby`; avoid bare icon links |
| `label` | 1.3.1 | Form elements must have labels | Add `<label for="id">`, `aria-label`, or `aria-labelledby` |
| `select-name` | 4.1.2 | Select elements must have accessible name | Associate with `<label>` or add `aria-label` |
| `frame-title` | 4.1.2 | Frames must have a title | Add `title` attribute to `<iframe>` |
| `duplicate-id` | 4.1.1 | IDs must be unique | Ensure no two elements share the same `id` value |
| `list` | 1.3.1 | Lists must be structured correctly | Only `<li>`, `<script>`, `<template>` as direct children of `<ul>`/`<ol>` |
| `listitem` | 1.3.1 | `<li>` must be inside `<ul>`, `<ol>`, or `role="list"` | Wrap list items in proper list container |
| `td-headers-attr` | 1.3.1 | Table `headers` attributes must refer to valid cells | Ensure `headers` values match `id` of `<th>` elements |
| `aria-valid-attr-value` | 4.1.2 | ARIA attributes must have valid values | Check attribute value against allowed values for the attribute |
| `aria-hidden-focus` | 4.1.2 | `aria-hidden` elements must not be focusable | Remove `tabindex` or `aria-hidden` from focusable elements |

## Moderate Impact

| Rule ID | WCAG | Description | Fix |
|---------|------|-------------|-----|
| `heading-order` | 1.3.1 | Heading levels should increase by one | Do not skip levels (e.g., `h2` -> `h4`); restructure heading hierarchy |
| `landmark-one-main` | 1.3.1 | Page should have one `main` landmark | Add `<main>` or `role="main"` to the primary content area |
| `region` | 1.3.1 | All content should be in landmarks | Wrap page sections in `<header>`, `<nav>`, `<main>`, `<footer>`, etc. |
| `meta-viewport` | 1.4.4 | Zoom must not be disabled | Remove `user-scalable=no` and `maximum-scale=1` from viewport meta |
| `image-redundant-alt` | 1.1.1 | Alt text should not duplicate adjacent text | Use different wording or `alt=""` if the image is decorative next to descriptive text |
| `tabindex` | 2.4.3 | `tabindex` should not be greater than 0 | Use `tabindex="0"` or `tabindex="-1"`, not positive values |

## Minor Impact

| Rule ID | WCAG | Description | Fix |
|---------|------|-------------|-----|
| `landmark-banner-is-top-level` | 1.3.1 | Banner landmark should be top level | Do not nest `<header>` or `role="banner"` inside other landmarks |
| `landmark-no-duplicate-banner` | 1.3.1 | Only one `banner` landmark | Remove duplicate `<header>` with `role="banner"` |
| `landmark-no-duplicate-contentinfo` | 1.3.1 | Only one `contentinfo` landmark | Remove duplicate `<footer>` with `role="contentinfo"` |
| `accesskeys` | -- | `accesskey` values should be unique | Ensure no two elements share the same `accesskey` |

## Best Practice (Not WCAG)

These rules are flagged by axe but are not WCAG failures. Include them in the report as recommendations.

| Rule ID | Description | Fix |
|---------|-------------|-----|
| `landmark-complementary-is-top-level` | Complementary landmarks should be top level | Restructure `<aside>` / `role="complementary"` nesting |
| `empty-heading` | Headings should not be empty | Add text content to heading elements |
| `empty-table-header` | Table headers should not be empty | Add text content to `<th>` elements |
| `scope-attr-valid` | `scope` attribute should be used correctly | Use `scope="col"` or `scope="row"` on `<th>` elements |

## WCAG Success Criteria Quick Map

| WCAG | Name | Level |
|------|------|-------|
| 1.1.1 | Non-text Content | A |
| 1.3.1 | Info and Relationships | A |
| 1.4.3 | Contrast (Minimum) | AA |
| 1.4.4 | Resize Text | AA |
| 2.4.1 | Bypass Blocks | A |
| 2.4.2 | Page Titled | A |
| 2.4.3 | Focus Order | A |
| 2.4.7 | Focus Visible | AA |
| 3.1.1 | Language of Page | A |
| 4.1.1 | Parsing | A |
| 4.1.2 | Name, Role, Value | A |
