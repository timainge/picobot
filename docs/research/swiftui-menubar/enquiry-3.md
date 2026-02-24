# Enquiry 3: Communication Patterns Between Swift Menubar App and Python Backend

**Question**: What are the communication patterns between a Swift menubar app and a Python backend — REST polling, WebSocket, Server-Sent Events, Unix domain sockets?

## Findings

```json
{
  "confidence": "high",
  "relevance": "critical",
  "freshness": "2024-2025",
  "consensus": "strong — clear tradeoffs between approaches"
}
```

### Option 1: REST Polling

**Swift side**: Use `URLSession` with `async/await` (Swift 5.5+). Set up a `Timer` or SwiftUI `.task` modifier with a loop and `Task.sleep` for periodic polling.

```swift
// Conceptual pattern
.task {
    while !Task.isCancelled {
        let status = try await fetchStatus()
        self.agentStatus = status
        try await Task.sleep(for: .seconds(2))
    }
}
```

**Python/FastAPI side**: Standard REST endpoints returning JSON. Already exists in Picobot's web dashboard.

**Pros**:
- Simplest to implement — no new server infrastructure
- Works with existing FastAPI endpoints
- Stateless — resilient to connection drops
- Easy to debug (standard HTTP)

**Cons**:
- Latency proportional to poll interval (1-5 second delay)
- Unnecessary network traffic when nothing has changed
- Not suitable for instant notification delivery

**Verdict**: Good baseline. Acceptable for status dashboard, insufficient alone for real-time notifications.

### Option 2: WebSocket

**Swift side**: Foundation provides `URLSessionWebSocketTask` (macOS 10.15+). Also available: Starscream (daltoniam/Starscream), a mature third-party WebSocket library.

URLSessionWebSocketTask provides:
- `send()` and `receive()` methods with async/await
- `sendPing()` for keep-alive with automatic PONG detection
- `URLSessionWebSocketDelegate` for connection/disconnection callbacks

**Reconnection pattern**: Implement ping every 5 seconds. On PONG failure, teardown and reconnect with exponential backoff. Must retain URLSession task references to prevent deallocation.

**Python/FastAPI side**: FastAPI has built-in WebSocket support via the `websockets` library. Endpoint pattern:

```python
@app.websocket("/ws/events")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    while True:
        event = await event_queue.get()
        await websocket.send_json(event)
```

**Pros**:
- Full-duplex: client can also send commands back
- Real-time event delivery (sub-second latency)
- Efficient — no repeated HTTP overhead

**Cons**:
- Connection management complexity (reconnection, keep-alive)
- Stateful — server must track connections
- More complex error handling
- macOS background app behavior may interfere with long-lived connections

**Verdict**: Best for bidirectional communication. Moderate complexity. Worth it if the menubar app needs to send commands to Picobot.

### Option 3: Server-Sent Events (SSE)

**Swift side**: Multiple libraries available:
- **LDSwiftEventSource** (launchdarkly/swift-eventsource) — Most mature. macOS 10.13+. SPM/CocoaPods/Carthage. Full EventSource spec compliance.
- **EventSource** (Recouse/EventSource) — Modern Swift concurrency (AsyncSequence). Clean API.
- **EventSource** (mattt/EventSource) — Lightweight, AsyncSequence support.

**Python/FastAPI side**: Two approaches:
1. Built-in `StreamingResponse` with `media_type="text/event-stream"` and async generator
2. `sse-starlette` library providing `EventSourceResponse`
3. `fastapi-sse` for Pydantic model serialization as SSE events

SSE format: each message prefixed with `data:` and terminated by `\n\n`. Supports event types, IDs, and retry intervals.

**Pros**:
- Simpler than WebSocket — unidirectional (server -> client), which matches monitoring use case
- Automatic reconnection built into SSE spec (client retries on disconnect)
- Standard HTTP — works through proxies, firewalls
- Efficient — single long-lived connection, events pushed as they occur
- No repeated polling overhead

**Cons**:
- Unidirectional only (server to client) — commands back to server require separate REST calls
- Less widely used in Swift ecosystem than WebSocket
- Text-based protocol (no binary frames)

**Verdict**: Best fit for Picobot's monitoring use case. The data flow is primarily server -> client (status updates, agent completions). Commands back (if needed) can use separate REST endpoints.

### Option 4: Unix Domain Sockets

**Swift side**: Apple's Network framework provides `NWConnection` with `NWEndpoint.unix(path:)`. Also possible with raw BSD sockets. Demo project available (jerrykrinock/UnixDomainSocketsDemo).

**Important caveat**: App Sandbox restricts Unix domain socket access. The `com.apple.security.network.client` entitlement allows outgoing connections. However, the socket file path must be accessible — sandboxed apps have limited filesystem access. For non-sandboxed distribution (outside App Store), this is not an issue.

**Python side**: FastAPI/Uvicorn supports Unix domain sockets via `--uds` flag.

**Pros**:
- Highest performance for local IPC (no TCP overhead)
- No port conflicts
- Implicit security — only local processes can connect

**Cons**:
- macOS-only (not cross-platform even in theory)
- Sandbox restrictions complicate App Store distribution
- Less tooling support for debugging
- More complex than HTTP-based approaches
- No ecosystem of client libraries

**Verdict**: Over-engineered for this use case. The performance difference over localhost HTTP is negligible for a monitoring dashboard. Only justified if Picobot's daemon is redesigned to use Unix sockets as its primary IPC mechanism.

### Hybrid Approach: SSE + REST

The recommended architecture combines two patterns:

1. **SSE connection** for real-time event streaming (agent status changes, sub-agent completions, error alerts)
2. **REST endpoints** for on-demand queries (full agent details, configuration) and commands (stop agent, clear notifications)

This mirrors how web dashboards work (EventSource for live updates + fetch() for interactions) and leverages FastAPI's existing REST API.

### Sandbox and Entitlements

For any network communication, a sandboxed macOS app needs the `com.apple.security.network.client` entitlement enabled in the `.entitlements` file. This is a simple checkbox in Xcode under Capabilities > App Sandbox > Network > Outgoing Connections (Client).

For distribution outside the App Store (the likely path for Picobot), sandboxing is optional. However, notarization still requires hardened runtime.

### Recommendation for Picobot

**Primary**: SSE for event streaming + REST for queries/commands

**Implementation plan**:
1. Add an SSE endpoint to Picobot's FastAPI server: `/api/events` streaming agent lifecycle events
2. Use LDSwiftEventSource or mattt/EventSource in the Swift app for SSE consumption
3. Use URLSession async/await for REST calls to existing API endpoints
4. Fall back to REST polling (2-second interval) if SSE connection fails

## Sources

- https://developer.apple.com/documentation/foundation/urlsessionwebsockettask
- https://ably.com/topic/websockets-swift
- https://github.com/daltoniam/Starscream
- https://github.com/launchdarkly/swift-eventsource
- https://github.com/Recouse/EventSource
- https://github.com/mattt/EventSource
- https://github.com/inaka/EventSource
- https://fastapi.tiangolo.com/advanced/websockets/
- https://medium.com/@nandagopal05/server-sent-events-with-python-fastapi-f1960e0c8e4b
- https://pypi.org/project/fastapi-sse/
- https://github.com/jerrykrinock/UnixDomainSocketsDemo
- https://developer.apple.com/forums/thread/756756
- https://developer.apple.com/documentation/bundleresources/entitlements/com.apple.security.network.client
- https://kristaps.me/blog/websockets-ios-13-swift/
- https://developer.apple.com/forums/thread/681892

## Evaluation

SSE + REST is the clear winner for Picobot's architecture. The monitoring use case is fundamentally unidirectional (server pushes updates to client). SSE provides real-time delivery with automatic reconnection, built on standard HTTP that works with FastAPI's existing infrastructure. The Swift ecosystem has mature SSE client libraries. WebSocket would be the choice only if bidirectional real-time communication were needed (e.g., interactive agent control from the menubar), but REST covers the command path adequately.
