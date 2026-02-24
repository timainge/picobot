# Research Plan: SwiftUI Menubar App for AI Agent Monitoring

**Date**: 2026-02-22
**Mode**: deep
**Agent count**: 6

## Lines of Enquiry

1. What is the current state of SwiftUI MenuBarExtra — API stability, capabilities, limitations, macOS version requirements?
2. How do existing AI/dev tools implement macOS menubar apps (Ollama, Raycast, GitHub Desktop, Docker Desktop)? What UX patterns work?
3. What are the communication patterns between a Swift menubar app and a Python backend — REST polling, WebSocket, Server-Sent Events, Unix domain sockets?
4. How should native macOS notifications (UserNotifications framework) be implemented for sub-agent completion events? Rich notifications with actions?
5. What is the build/distribution story — Xcode project structure, code signing, notarization, Homebrew cask distribution, auto-update (Sparkle)?
6. Counter-perspective: Is a native SwiftUI app worth the maintenance burden vs alternatives (Electron/Tauri menubar, web-only dashboard, pure CLI notifications)?

## Project Context Detected

Picobot has FastAPI web dashboard, TUI dashboard, daemon process. The menubar app would be an additional UI layer communicating with the existing FastAPI server.
