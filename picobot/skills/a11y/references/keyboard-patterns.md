# ARIA Widget Keyboard Patterns

Expected keyboard interactions for common ARIA widget roles, based on the WAI-ARIA Authoring Practices Guide.

## Table of Contents

- [Tabs](#tabs)
- [Accordion](#accordion)
- [Menu / Menubar](#menu--menubar)
- [Dialog (Modal)](#dialog-modal)
- [Combobox](#combobox)
- [Listbox](#listbox)
- [Tree View](#tree-view)
- [Grid](#grid)
- [Toolbar](#toolbar)
- [Disclosure (Show/Hide)](#disclosure-showhide)

---

## Tabs

**Roles:** `tablist`, `tab`, `tabpanel`

| Key | Action |
|-----|--------|
| Tab | Move focus into the active tab; next Tab moves into the tabpanel |
| Arrow Left/Right | Move focus between tabs (horizontal tablist) |
| Arrow Up/Down | Move focus between tabs (vertical tablist) |
| Space / Enter | Activate the focused tab (if not auto-activated on focus) |
| Home | Move focus to first tab |
| End | Move focus to last tab |

**State checks:**
- Active tab: `aria-selected="true"`
- Inactive tabs: `aria-selected="false"`
- Tab panel: linked via `aria-controls` on tab and `aria-labelledby` on panel
- Only the active tabpanel should be visible

**Test procedure:**
1. Focus the tablist
2. Press Arrow Right -- verify next tab gets `aria-selected="true"` and its panel becomes visible
3. Press Arrow Left -- verify previous tab activates
4. Press Home -- verify first tab activates
5. Press End -- verify last tab activates
6. Press Tab -- verify focus moves into the active tabpanel content

---

## Accordion

**Roles:** Accordion headers are typically buttons with `aria-expanded` and `aria-controls`.

| Key | Action |
|-----|--------|
| Enter / Space | Toggle the accordion section (expand/collapse) |
| Tab | Move to next focusable element (next header or content within expanded section) |
| Arrow Down | Move focus to next accordion header (optional) |
| Arrow Up | Move focus to previous accordion header (optional) |
| Home | Move focus to first accordion header (optional) |
| End | Move focus to last accordion header (optional) |

**State checks:**
- Expanded header: `aria-expanded="true"`
- Collapsed header: `aria-expanded="false"`
- Panel linked via `aria-controls`
- Collapsed panel should be hidden (`display: none` or `hidden` attribute)

**Test procedure:**
1. Focus an accordion header
2. Press Enter -- verify `aria-expanded` toggles and panel becomes visible
3. Press Enter again -- verify it collapses
4. Tab through -- verify focus moves logically through expanded content

---

## Menu / Menubar

**Roles:** `menubar`, `menu`, `menuitem`, `menuitemcheckbox`, `menuitemradio`

| Key | Action |
|-----|--------|
| Enter / Space | Activate the focused menu item |
| Arrow Down | Move to next menu item (in vertical menu) / Open submenu (in menubar) |
| Arrow Up | Move to previous menu item (in vertical menu) |
| Arrow Right | Open submenu (in vertical menu) / Move to next item (in menubar) |
| Arrow Left | Close submenu and return to parent / Move to previous item (in menubar) |
| Escape | Close menu, return focus to trigger |
| Home | Move to first menu item |
| End | Move to last menu item |
| Type a character | Move to next item starting with that character |

**State checks:**
- Current item: `aria-activedescendant` on menu or `tabindex="0"` on active item
- Submenu open: `aria-expanded="true"` on parent item
- Checked items: `aria-checked="true"` for checkbox/radio items

**Test procedure:**
1. Activate the menu trigger
2. Verify focus moves into the menu
3. Press Arrow Down -- verify focus advances to next item
4. If submenus exist, press Arrow Right -- verify submenu opens
5. Press Escape -- verify menu closes and focus returns to trigger

---

## Dialog (Modal)

**Roles:** `dialog`, `alertdialog`

| Key | Action |
|-----|--------|
| Tab | Cycle focus within the dialog (focus trap) |
| Shift+Tab | Cycle focus backward within the dialog |
| Escape | Close the dialog |

**State checks:**
- Dialog: `role="dialog"` or `<dialog>` element
- Label: `aria-labelledby` pointing to the dialog title
- Description: `aria-describedby` (optional) pointing to dialog description
- Modal: `aria-modal="true"` -- content behind dialog should be inert

**Test procedure:**
1. Activate the dialog trigger
2. Verify focus moves to the first focusable element inside the dialog (or the dialog itself)
3. Tab forward multiple times -- verify focus stays inside the dialog (wraps from last to first)
4. Shift+Tab -- verify reverse wrap works
5. Press Escape -- verify dialog closes
6. Verify focus returns to the element that triggered the dialog

---

## Combobox

**Roles:** `combobox`, `listbox` (popup), `option`

| Key | Action |
|-----|--------|
| Arrow Down | Open listbox (if closed) / Move to next option |
| Arrow Up | Move to previous option |
| Enter | Select the focused option and close listbox |
| Escape | Close listbox without selecting, clear input (optional) |
| Type characters | Filter or search options |
| Home | Move cursor to start of input |
| End | Move cursor to end of input |
| Alt+Arrow Down | Open listbox without moving selection |

**State checks:**
- Combobox: `role="combobox"` with `aria-expanded` ("true" when open, "false" when closed)
- Active option: `aria-activedescendant` on the input pointing to the focused option
- Selected option: `aria-selected="true"`
- Autocomplete behavior: `aria-autocomplete` ("list", "inline", "both", "none")

**Test procedure:**
1. Focus the combobox input
2. Type a character -- verify listbox opens and options filter
3. Press Arrow Down -- verify `aria-activedescendant` updates
4. Press Enter -- verify the option is selected and listbox closes
5. Press Escape -- verify listbox closes

---

## Listbox

**Roles:** `listbox`, `option`

| Key | Action |
|-----|--------|
| Arrow Down | Move focus to next option |
| Arrow Up | Move focus to previous option |
| Home | Move focus to first option |
| End | Move focus to last option |
| Space | Toggle selection (multi-select) / Select (single-select) |
| Shift+Arrow | Extend selection (multi-select) |
| Ctrl+A | Select all (multi-select) |
| Type a character | Jump to next option starting with that character |

**State checks:**
- Selected option: `aria-selected="true"`
- Multi-select: `aria-multiselectable="true"` on listbox
- Active option: receives focus or `aria-activedescendant`

**Test procedure:**
1. Focus the listbox
2. Press Arrow Down -- verify next option is focused
3. Press Space or Enter -- verify selection updates
4. If multi-select, test Shift+Arrow for range selection

---

## Tree View

**Roles:** `tree`, `treeitem`, `group`

| Key | Action |
|-----|--------|
| Arrow Down | Move to next visible tree item |
| Arrow Up | Move to previous visible tree item |
| Arrow Right | Expand closed node / Move to first child (if expanded) / Do nothing (if leaf) |
| Arrow Left | Collapse open node / Move to parent (if collapsed or leaf) |
| Enter | Activate the tree item |
| Home | Move to first tree item |
| End | Move to last visible tree item |
| Type a character | Jump to next item starting with that character |

**State checks:**
- Expanded node: `aria-expanded="true"`
- Collapsed node: `aria-expanded="false"`
- Selected item: `aria-selected="true"`
- Children in `role="group"`

---

## Grid

**Roles:** `grid`, `row`, `gridcell`, `rowheader`, `columnheader`

| Key | Action |
|-----|--------|
| Arrow Right | Move to next cell in row |
| Arrow Left | Move to previous cell in row |
| Arrow Down | Move to same column in next row |
| Arrow Up | Move to same column in previous row |
| Home | Move to first cell in row |
| End | Move to last cell in row |
| Ctrl+Home | Move to first cell in first row |
| Ctrl+End | Move to last cell in last row |
| Enter | Enter edit mode for cell (if editable) |
| Tab | Move to next interactive widget in grid, or exit grid |

**State checks:**
- Active cell: `tabindex="0"` or `aria-activedescendant`
- Selected: `aria-selected="true"` on row or cell
- Sort: `aria-sort` on column headers

---

## Toolbar

**Roles:** `toolbar`

| Key | Action |
|-----|--------|
| Tab | Move focus into/out of the toolbar (toolbar acts as single tab stop) |
| Arrow Left/Right | Move between toolbar items (horizontal) |
| Arrow Up/Down | Move between toolbar items (vertical) |
| Home | Move to first toolbar item |
| End | Move to last toolbar item |

**State checks:**
- Toolbar labeled: `aria-label` or `aria-labelledby`
- Pressed buttons: `aria-pressed="true"` for toggle buttons
- Active item tracked via roving `tabindex`

---

## Disclosure (Show/Hide)

**Roles:** Button with `aria-expanded` controlling a region.

| Key | Action |
|-----|--------|
| Enter / Space | Toggle the controlled region |

**State checks:**
- Trigger: `aria-expanded="true"` (open) or `"false"` (closed)
- Controlled region: linked via `aria-controls`
- Hidden state: collapsed region should not be visible

**Test procedure:**
1. Focus the disclosure button
2. Press Enter -- verify `aria-expanded` changes to "true" and region appears
3. Press Enter again -- verify it changes back to "false" and region hides
