# Enquiry 2: Existing AI/Dev Tool Menubar App UX Patterns

**Question**: How do existing AI/dev tools implement macOS menubar apps (Ollama, Raycast, GitHub Desktop, Docker Desktop)? What UX patterns work?

## Findings

```json
{
  "confidence": "high",
  "relevance": "high",
  "freshness": "2024-2025",
  "consensus": "moderate — varied approaches reflecting different architectural philosophies"
}
```

### Ollama macOS Menu Bar Apps

Multiple community-built Ollama menu bar apps exist, revealing common architectural patterns:

**MyMacLLAMA** (carlosmbe/MyMacLLAMA):
- Pure SwiftUI menu bar app using MenuBarExtra with `.window` style
- Connects to Ollama's localhost:11434 API via REST
- Uses `@StateObject` for a data model passed as `@EnvironmentObject`
- Brain icon (SF Symbol) in the menu bar
- Chat interface directly in the popover window

**macLlama** (hellotunamayo/macLlama):
- SwiftUI-based with ability to start/stop Ollama server from the app
- User-friendly popover interface for model interaction

**OllamaGUI** (enoch1118/ollamaGUI):
- Full GUI app with SwiftUI, showing that even richer interfaces work when attached to a menu bar entry point

**Common Pattern**: All use REST HTTP to communicate with a local service (Ollama at localhost:11434). The menu bar icon serves as the always-available entry point, and the popover provides quick interaction without a full window.

### Raycast

Raycast uses a sophisticated hybrid architecture:

- **Not SwiftUI**: Raycast chose AppKit for the native UI layer, explicitly avoiding SwiftUI due to concerns about crash rates and performance degradation.
- **React reconciler pattern**: Extensions are written in React (Node.js), but Raycast implemented a custom React reconciler that translates React's render tree into AppKit component updates via JSON Patch diffing.
- **Cross-process bridge**: The render tree is serialized as JSON, sent from the Node.js process to the Raycast process, and mapped to custom AppKit components.
- **Result**: Declarative UI development (React) with native performance (AppKit), achieving "v = f(s) across process boundaries."

**Key UX insight**: Raycast's activation behavior (Spotlight-like overlay) required careful management of NSApplication activation policies. A companion blog post from Multi.app documents the complexity of getting activation behavior right for Spotlight/Raycast-like command palettes on macOS.

### Docker Desktop

Docker Desktop's menu bar implementation details are less documented publicly, but observable patterns include:

- Whale icon in the macOS menu bar as the primary access point
- Pull-down menu with quick actions (Dashboard, Settings, Quit)
- Separate Dashboard window for full monitoring UI
- The menu bar acts as a lightweight status indicator and launcher, not a full monitoring surface
- Uses Apple's Virtualization framework on the backend

**UX Pattern**: Simple status indicator + menu launcher. Full UI lives in a separate window.

### Broader Patterns Observed Across Tools

**Pattern 1: Status Icon + Simple Menu** (Docker Desktop, traditional apps)
- Icon shows status (running/stopped/error)
- Click opens a short menu with actions
- Full UI in a separate window
- Lowest development effort, most familiar to users

**Pattern 2: Status Icon + Rich Popover** (Ollama apps, many indie apps)
- Icon in menu bar
- Click opens a popover with interactive content (forms, lists, controls)
- No separate window needed for primary workflows
- Uses MenuBarExtra `.window` style or FluidMenuBarExtra
- Good for quick-glance monitoring dashboards

**Pattern 3: Hybrid Native + Web** (Raycast, some Electron apps)
- Native shell for system integration (menu bar, keyboard shortcuts, notifications)
- Web technology for extension/plugin UI
- Most complex architecture, best for extensible platforms

### UX Best Practices Observed

1. **Dynamic icon reflects status**: Apps use different SF Symbols or icon states (filled/outlined, colored) to communicate status at a glance without opening the popover.

2. **Minimal popover surface**: Successful menu bar apps keep the popover focused — typically one primary view with drill-down, not a full application UI.

3. **Agent app mode**: All menu bar-only apps set `LSUIElement = YES` to hide from Dock and app switcher.

4. **Quit button visible**: Since there is no Dock icon, a Quit option must be accessible in the menu or popover.

5. **Launch at login**: Most monitoring/daemon companion apps offer a "Launch at Login" toggle using SMAppService.

### Recommendation for Picobot

The Ollama menu bar pattern is the closest analog to what Picobot needs: a SwiftUI popover connected to a local HTTP API (FastAPI). Docker Desktop's pattern (simple menu + separate dashboard window) is the fallback if the popover proves too limiting.

Recommended UX:
- SF Symbol icon that reflects daemon status (running/idle/error/agent-active)
- Click opens a popover with: daemon status, active agent count, recent completions, quick actions
- "Open Dashboard" button that launches the web dashboard in the default browser
- Settings accessible via a separate window (using the hidden-window workaround)
- Launch at login toggle

## Sources

- https://github.com/carlosmbe/MyMacLLAMA
- https://github.com/hellotunamayo/macLlama
- https://github.com/enoch1118/ollamaGUI
- https://github.com/kghandour/Ollama-SwiftUI
- https://www.raycast.com/blog/how-raycast-api-extensions-work
- https://multi.app/blog/nailing-the-activation-behavior-of-a-spotlight-raycast-like-command-palette
- https://www.docker.com/blog/the-magic-behind-the-scenes-of-docker-desktop/
- https://docs.docker.com/desktop/use-desktop/
- https://capgemini.github.io/development/macos-development-with-swift/
- https://medium.com/codex/building-a-local-llama-3-app-for-your-mac-with-swift-e96f3a77c0bb

## Evaluation

The research confirms that the "Status Icon + Rich Popover" pattern is the right fit for Picobot. It is well-established in the macOS ecosystem, has multiple reference implementations to draw from, and maps naturally to Picobot's monitoring use case. SwiftUI MenuBarExtra with `.window` style provides sufficient capability for this pattern. Raycast's approach is instructive but over-engineered for Picobot's needs — the custom React reconciler pattern only makes sense for extensible platforms with third-party developers.
