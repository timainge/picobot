# Enquiry 1: SwiftUI MenuBarExtra — API Stability, Capabilities, Limitations

**Question**: What is the current state of SwiftUI MenuBarExtra — API stability, capabilities, limitations, macOS version requirements?

## Findings

```json
{
  "confidence": "high",
  "relevance": "critical",
  "freshness": "2025-current",
  "consensus": "strong — well-documented API with known limitations"
}
```

### API Overview

MenuBarExtra is a SwiftUI scene type introduced in macOS 13 Ventura (2022) that renders a persistent control in the system menu bar. It is the first-party SwiftUI replacement for the older AppKit NSStatusItem/NSStatusBar pattern. As of macOS 15 Sequoia, the API is stable but has significant gaps that require workarounds.

### Two Styles

MenuBarExtra supports two rendering styles via `.menuBarExtraStyle()`:

1. **`.menu` (PullDownMenuBarExtraStyle)** — Default. Renders content as a standard pull-down menu. Limited to text, buttons, and dividers. Button styles and images are ignored to match macOS menu conventions. The menu blocks the runloop while open, which means state observation bindings do not fire during presentation.

2. **`.window` (WindowMenuBarExtraStyle)** — Renders content in a popover-like window. Supports arbitrary SwiftUI views including sliders, toggles, and custom layouts. However: lacks fade-out animation on dismiss, does not persist selection state between openings, and uses a suboptimal resizing mechanism.

### macOS Version Requirements

- MenuBarExtra: macOS 13.0+ (Ventura)
- Both styles available from macOS 13.0+
- The `isInserted` binding parameter for programmatic show/hide: macOS 13.0+

### Capabilities

- Can be initialized with title-only or title+image (system image or custom NSImage)
- Supports dynamic icon updates via `@State` bindings to SF Symbols
- Can use `LSUIElement = YES` in Info.plist to hide dock icon (agent app mode)
- Supports multiple MenuBarExtra instances per app
- Content sizing via `.frame()` modifier on the content view
- Can coexist with WindowGroup and Settings scenes

### Known Limitations and Bugs

1. **SettingsLink unreliability**: `SettingsLink` and `@Environment(\.openSettings)` fail silently in MenuBarExtra context. The workaround requires a hidden 1x1 window providing SwiftUI environment context, plus activation policy toggling between `.accessory` and `.regular`.

2. **Scene declaration order matters**: On macOS 15 Sequoia, the order must be: Hidden Window -> MenuBarExtra -> Settings. Reversing this causes silent failures.

3. **No right-click menu support**: SwiftUI provides no built-in way to add a right-click context menu to a menu bar item.

4. **No programmatic show/hide**: There is no first-party API to programmatically open, close, or toggle the MenuBarExtra popover. The third-party library MenuBarExtraAccess (orchetect/MenuBarExtraAccess) provides this via a Bool binding.

5. **No access to underlying NSStatusItem**: Cannot customize the status item directly (e.g., for custom drawing, variable width, or drag-and-drop).

6. **Window focus issues**: Menu bar apps using `.accessory` activation policy cannot reliably bring windows to the foreground. macOS does not allow a window to become selected when there is no Dock icon.

7. **Deprecated workarounds removed**: Private selectors (`showSettingsWindow:`, `showPreferencesWindow:`) that worked until macOS 14 Sonoma were removed. Apple enforces scene-based approaches without fully accounting for menu bar constraints.

### Third-Party Libraries That Fill Gaps

- **FluidMenuBarExtra** (wadetregaskis/FluidMenuBarExtra) — Drop-in replacement using NSWindow instead of NSMenu. Adds animated resizing, scene phase access, button state persistence, fade-out animation, and screen-edge repositioning. MIT licensed. Tradeoff: slightly wider corner radius than native menus.

- **MenuBarExtraAccess** (orchetect/MenuBarExtraAccess) — Adds programmatic show/hide/toggle via Bool binding and window introspection.

### Recommendation for Picobot

Use MenuBarExtra with `.window` style for the popover content. Target macOS 13+ minimum. Consider FluidMenuBarExtra if animated content resizing is needed (e.g., expanding/collapsing agent detail panels). Use MenuBarExtraAccess if programmatic popover control is required (e.g., auto-showing on notification). For settings, implement the hidden-window workaround pattern documented by Peter Steinberger.

## Sources

- https://developer.apple.com/documentation/SwiftUI/MenuBarExtra
- https://developer.apple.com/documentation/swiftui/menubarextrastyle
- https://steipete.me/posts/2025/showing-settings-from-macos-menu-bar-items
- https://nilcoalescing.com/blog/BuildAMacOSMenuBarUtilityInSwiftUI/
- https://github.com/wadetregaskis/FluidMenuBarExtra
- https://github.com/orchetect/MenuBarExtraAccess
- https://levelup.gitconnected.com/swiftui-macos-menu-bar-apps-eecad19e749d
- https://sarunw.com/posts/swiftui-menu-bar-app/
- https://blog.schurigeln.com/menu-bar-apps-swift-ui/
- https://juniperphoton.substack.com/p/swiftui-2025-whats-fixed-whats-not

## Evaluation

The MenuBarExtra API is stable and suitable for production use. The window style provides sufficient flexibility for a monitoring popover. Key limitations (settings integration, programmatic control) have established workarounds. The minimum macOS 13 requirement is acceptable — macOS 13 Ventura was released in 2022 and adoption is high. The API surface is unlikely to break in future macOS releases given Apple's commitment to SwiftUI.
