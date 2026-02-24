# Enquiry 4: Native macOS Notifications for Sub-Agent Completion Events

**Question**: How should native macOS notifications (UserNotifications framework) be implemented for sub-agent completion events? Rich notifications with actions?

## Findings

```json
{
  "confidence": "high",
  "relevance": "high",
  "freshness": "2024-2025",
  "consensus": "strong — well-documented framework with clear macOS patterns"
}
```

### UserNotifications Framework Overview

The UserNotifications framework (UNUserNotificationCenter) is the standard API for scheduling and managing local and remote notifications on macOS. It supports alert style, sound, and badge notifications. Available since macOS 10.14 Mojave.

### Permission Request

Notifications require explicit user authorization. The request should happen at app launch or first meaningful moment:

```swift
func requestNotificationPermission() {
    let center = UNUserNotificationCenter.current()
    center.requestAuthorization(options: [.alert, .sound, .badge]) { granted, error in
        if granted {
            print("Notification permission granted")
        }
    }
}
```

Authorization options for macOS: `.alert` (banner/alert display), `.sound` (notification sound), `.badge` (badge count on dock icon — less relevant for agent apps).

### Scheduling Local Notifications

For sub-agent completion events, use `UNTimeIntervalNotificationTrigger` with `timeInterval: 1` (near-immediate) or `nil` trigger for instant delivery:

```swift
func notifyAgentCompletion(agentId: String, taskSummary: String, status: String) {
    let content = UNMutableNotificationContent()
    content.title = "Sub-agent Completed"
    content.subtitle = "Agent: \(agentId)"
    content.body = taskSummary
    content.sound = .default
    content.categoryIdentifier = "AGENT_COMPLETION"

    let trigger = UNTimeIntervalNotificationTrigger(timeInterval: 1, repeats: false)
    let request = UNNotificationRequest(
        identifier: "agent-\(agentId)-\(UUID().uuidString)",
        content: content,
        trigger: trigger
    )

    UNUserNotificationCenter.current().add(request)
}
```

### Actionable Notifications with Categories

Categories define action buttons that appear on the notification. For Picobot, useful actions include viewing agent results, opening the dashboard, or dismissing.

**Defining categories**:

```swift
func registerNotificationCategories() {
    let viewAction = UNNotificationAction(
        identifier: "VIEW_RESULTS",
        title: "View Results",
        options: .foreground  // brings app to foreground
    )

    let openDashboard = UNNotificationAction(
        identifier: "OPEN_DASHBOARD",
        title: "Open Dashboard",
        options: .foreground
    )

    let dismiss = UNNotificationAction(
        identifier: "DISMISS",
        title: "Dismiss",
        options: .destructive
    )

    let completionCategory = UNNotificationCategory(
        identifier: "AGENT_COMPLETION",
        actions: [viewAction, openDashboard, dismiss],
        intentIdentifiers: [],
        options: []
    )

    let failureCategory = UNNotificationCategory(
        identifier: "AGENT_FAILURE",
        actions: [viewAction, openDashboard],
        intentIdentifiers: [],
        options: []
    )

    UNUserNotificationCenter.current().setNotificationCategories([
        completionCategory,
        failureCategory
    ])
}
```

**Handling action responses**:

Implement `UNUserNotificationCenterDelegate`:

```swift
func userNotificationCenter(
    _ center: UNUserNotificationCenter,
    didReceive response: UNNotificationResponse,
    withCompletionHandler completionHandler: @escaping () -> Void
) {
    switch response.actionIdentifier {
    case "VIEW_RESULTS":
        // Navigate to agent results in popover
        showAgentResults(response.notification.request.content.userInfo)
    case "OPEN_DASHBOARD":
        // Open web dashboard in browser
        NSWorkspace.shared.open(dashboardURL)
    default:
        break
    }
    completionHandler()
}
```

### Foreground Notification Handling

By default, macOS does not display notifications when the app is in the foreground. To show notifications while the menubar app's popover is open:

```swift
func userNotificationCenter(
    _ center: UNUserNotificationCenter,
    willPresent notification: UNNotification,
    withCompletionHandler completionHandler: @escaping (UNNotificationPresentationOptions) -> Void
) {
    completionHandler([.banner, .sound])  // .banner on macOS 11+, .alert on older
}
```

### Rich Notifications (Notification Content Extensions)

macOS supports UNNotificationContentExtension for custom notification UI. However, there are significant caveats for macOS:

1. **App Extension target required**: Must add a separate "Notification Content Extension" target to the Xcode project.
2. **UIKit bridge needed**: The extension uses NSViewController/UIViewController, requiring a bridge to embed SwiftUI views.
3. **macOS support is limited**: Users have reported difficulties getting UNNotificationContentExtension to work on macOS, with the system falling back to default notification rendering.
4. **Sandboxing**: The extension runs in its own sandbox, separate from the main app.
5. **Complexity vs. benefit**: For a monitoring app, standard notifications with action buttons provide sufficient functionality. Rich notifications (custom UI with progress bars, charts) add significant complexity for marginal UX benefit.

**Recommendation**: Skip rich notification content extensions. Use standard notifications with actionable buttons (UNNotificationAction). This covers the primary use cases:
- "Sub-agent X completed: [View Results] [Open Dashboard]"
- "Sub-agent X failed: [View Details] [Retry]"
- "Agent budget exceeded: [View Details]"

### Notification Grouping

Use `threadIdentifier` to group related notifications:

```swift
content.threadIdentifier = "picobot-agents"  // groups all agent notifications
// or per-agent:
content.threadIdentifier = "agent-\(agentId)"  // groups per specific agent
```

### Integration with SSE Event Stream

The notification system should be driven by the SSE event stream (Enquiry 3):

1. SSE endpoint streams events: `{"type": "agent_completed", "agent_id": "abc123", "summary": "..."}`
2. Swift SSE client receives event
3. Event handler creates UNNotificationRequest
4. UNUserNotificationCenter delivers notification
5. User taps action button -> delegate handles response

### Notification Settings

Provide user-configurable notification preferences:
- Enable/disable notifications entirely
- Toggle by event type (completions, failures, warnings)
- Quiet hours / Do Not Disturb integration (automatic via macOS)
- Sound on/off

These can be stored in `UserDefaults` and exposed in the app's settings view.

### SwiftUI App Delegate Integration

For a pure SwiftUI menubar app, use `@NSApplicationDelegateAdaptor` to integrate the notification delegate:

```swift
class AppDelegate: NSObject, NSApplicationDelegate, UNUserNotificationCenterDelegate {
    func applicationDidFinishLaunching(_ notification: Notification) {
        UNUserNotificationCenter.current().delegate = self
        registerNotificationCategories()
        requestNotificationPermission()
    }

    // ... delegate methods
}

@main
struct PicobotMenuBarApp: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) var appDelegate

    var body: some Scene {
        MenuBarExtra("Picobot", systemImage: "brain.head.profile") {
            ContentView()
        }
        .menuBarExtraStyle(.window)
    }
}
```

### Recommendation for Picobot

1. Use standard UNUserNotificationCenter with local notifications (no push notification infrastructure needed)
2. Define two categories: `AGENT_COMPLETION` (View Results, Open Dashboard, Dismiss) and `AGENT_FAILURE` (View Details, Open Dashboard)
3. Drive notifications from SSE events received by the menubar app
4. Skip rich notification content extensions — standard banners with actions are sufficient
5. Group notifications by `threadIdentifier = "picobot-agents"`
6. Allow user to configure notification preferences in settings

## Sources

- https://developer.apple.com/documentation/usernotifications/unusernotificationcenter
- https://reintech.io/blog/building-rich-user-notifications-ios
- https://peerdh.com/blogs/programming-insights/integrating-swiftui-with-macos-notifications-for-real-time-updates-1
- https://medium.com/@Toglefritz/building-rich-notifications-on-ios-macos-f84025f396a4
- https://www.hackingwithswift.com/read/21/2/scheduling-notifications-unusernotificationcenter-and-unnotificationrequest
- https://www.hackingwithswift.com/read/21/3/acting-on-responses
- https://tanaschita.com/ios-notifications-custom-actions/
- https://cocoacasts.com/actionable-notifications-with-the-user-notifications-framework
- https://vikramios.medium.com/mastering-swift-local-notifications-a-developers-guide-f56b77ab64cc
- https://developer.apple.com/documentation/usernotificationsui/unnotificationcontentextension
- https://github.com/brunow/SwiftUILocalNotification
- https://github.com/jamf/Notifier

## Evaluation

The UserNotifications framework is well-suited for Picobot's needs. Standard notifications with actionable buttons (View Results, Open Dashboard) cover the primary use cases without the complexity of notification content extensions. The integration path is straightforward: SSE events trigger local notifications, and the delegate pattern handles user responses. The main risk is that macOS notification permissions are user-controlled — if the user denies or later disables notifications, the app must gracefully fall back to in-app indicators (e.g., badge count on the menu bar icon, popover-visible notifications).
