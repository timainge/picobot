# Enquiry 5: Build, Distribution, and Auto-Update Story

**Question**: What is the build/distribution story — Xcode project structure, code signing, notarization, Homebrew cask distribution, auto-update (Sparkle)?

## Findings

```json
{
  "confidence": "high",
  "relevance": "high",
  "freshness": "2025-current",
  "consensus": "strong but complex — well-documented processes with known pitfalls"
}
```

### Xcode Project Structure

**Template**: Create a new macOS App project in Xcode with SwiftUI interface and Swift language. Modify the default app to use MenuBarExtra instead of WindowGroup.

**Key files**:
- `PicobotMenuBar/PicobotMenuBarApp.swift` — App entry point with MenuBarExtra scene
- `PicobotMenuBar/ContentView.swift` — Popover content
- `PicobotMenuBar/Info.plist` — Set `LSUIElement = YES` for agent app mode (no Dock icon)
- `PicobotMenuBar/PicobotMenuBar.entitlements` — Sandbox and network entitlements
- `PicobotMenuBar.xcodeproj` — Xcode project file

**Dependencies via Swift Package Manager (SPM)**:
- Add packages in Xcode via File > Add Package Dependencies
- Sparkle, SSE client library, etc. all support SPM
- No CocoaPods or Carthage needed for modern Swift packages

**Minimum deployment target**: macOS 13.0 (Ventura) for MenuBarExtra

### Code Signing

**Developer ID Certificate**: Required for distribution outside the Mac App Store. Generated in Apple Developer Account (requires $99/year Apple Developer Program membership).

Two types of certificates:
- `Developer ID Application` — for signing the app
- `Developer ID Installer` — for signing .pkg installers (optional)

**Hardened Runtime**: Required for notarization. Enable in Xcode under Signing & Capabilities. Hardened runtime restricts certain capabilities unless explicitly entitled:
- Library Validation (must use Apple Development cert for dev builds, or disable for Debug)
- JIT compilation restrictions
- Debugging restrictions

**Entitlements for Picobot menubar app**:
```xml
<key>com.apple.security.app-sandbox</key>
<false/>  <!-- Not sandboxed for outside-App-Store distribution -->
<key>com.apple.security.network.client</key>
<true/>   <!-- Outgoing network connections to FastAPI server -->
```

Note: For non-App-Store distribution, sandboxing is optional. Disabling it avoids filesystem and IPC restrictions while still allowing notarization (only hardened runtime is required for notarization).

### Notarization

**Tool**: `xcrun notarytool` (replaces deprecated `altool`). Available in Xcode 13+. Required for all macOS apps distributed outside the App Store since macOS 10.15 Catalina.

**Process**:

1. **Store credentials in Keychain** (one-time setup):
```bash
xcrun notarytool store-credentials "PICOBOT_NOTARY" \
    --apple-id "developer@example.com" \
    --team-id "TEAMID123" \
    --password "app-specific-password"
```

2. **Archive the app** (after code signing):
```bash
# Create a ZIP for submission
ditto -c -k --keepParent PicobotMenuBar.app PicobotMenuBar.zip
```

3. **Submit for notarization**:
```bash
xcrun notarytool submit PicobotMenuBar.zip \
    --keychain-profile "PICOBOT_NOTARY" \
    --wait
```
The `--wait` flag blocks until Apple processes the submission (typically 2-15 minutes).

4. **Staple the ticket**:
```bash
xcrun stapler staple PicobotMenuBar.app
```

5. **Verify**:
```bash
spctl --assess --type exec PicobotMenuBar.app
xcrun stapler validate PicobotMenuBar.app
```

**Supported submission formats**: ZIP, PKG, DMG.

### Sparkle Auto-Update Framework

**Overview**: Sparkle is the de facto standard for macOS app auto-updates outside the App Store. Open source, MIT licensed. Supports SwiftUI via programmatic setup.

**SPM Integration**:
```
Package URL: https://github.com/sparkle-project/Sparkle
```

**SwiftUI Integration Pattern**:

1. Create an updater view model:
```swift
class CheckForUpdatesViewModel: ObservableObject {
    @Published var canCheckForUpdates = false
    let updater: SPUUpdater

    init() {
        let controller = SPUStandardUpdaterController(
            startingUpdater: true,
            updaterDelegate: nil,
            userDriverDelegate: nil
        )
        self.updater = controller.updater
        updater.publisher(for: \.canCheckForUpdates)
            .assign(to: &$canCheckForUpdates)
    }

    func checkForUpdates() {
        updater.checkForUpdates()
    }
}
```

2. Add a "Check for Updates" button in settings:
```swift
Button("Check for Updates") {
    updaterViewModel.checkForUpdates()
}
.disabled(!updaterViewModel.canCheckForUpdates)
```

**Appcast (update feed)**: XML file hosted on a web server (GitHub Releases works). Contains version info, download URL, release notes, EdDSA signature.

**Signing updates**: Sparkle uses EdDSA (ed25519) signatures for update integrity. Generate keys with Sparkle's `generate_keys` tool (one-time, saved in login Keychain).

**Key configuration in Info.plist**:
- `SUFeedURL` — URL to the appcast XML
- `SUPublicEDKey` — Public EdDSA key for signature verification

**Sparkle supports**:
- Background automatic updates
- Beta/stable update channels
- Critical update flags
- Delta updates (binary diff)
- GitHub Releases as download/appcast host

### Known Sparkle Pitfalls

Peter Steinberger documented a painful journey with Sparkle in 2025:

1. **XPC service entitlements**: For sandboxed apps, two mach-lookup exceptions are required in the entitlements file (`-spks` for InstallerLauncher, `-spki` for Installer). Missing either causes "Failed to gain authorization" errors.

2. **`codesign --deep` corruption**: Do not use `--deep` flag. Sign components hierarchically: XPC services first, then framework, then app bundle.

3. **CFBundleVersion matters**: Sparkle uses `CFBundleVersion` (build number), not `CFBundleShortVersionString` (display version), to determine update availability. Static build numbers prevent users from seeing updates.

4. **40+ failed releases**: One developer reported 40 failed release attempts before getting Sparkle + notarization + sandboxing working together.

**Mitigation**: For Picobot, skip sandboxing (distribute outside App Store without sandbox). This eliminates the XPC entitlement and sandbox-related Sparkle issues. Use hardened runtime only (required for notarization).

### Homebrew Cask Distribution

**Creating a tap**:
```bash
brew tap-new picobot/homebrew-picobot
```

Repository must be named `homebrew-picobot` on GitHub for the `brew tap picobot/picobot` shorthand to work.

**Cask formula** (placed in `Casks/` directory):
```ruby
cask "picobot-menubar" do
  version "0.1.0"
  sha256 "abc123..."

  url "https://github.com/picobot/picobot-menubar/releases/download/v#{version}/PicobotMenuBar-#{version}.dmg"
  name "Picobot Menu Bar"
  desc "macOS menu bar companion for Picobot AI agent framework"
  homepage "https://github.com/picobot/picobot"

  app "PicobotMenuBar.app"

  zap trash: [
    "~/Library/Preferences/com.picobot.menubar.plist",
    "~/Library/Caches/com.picobot.menubar",
  ]
end
```

**Installation**: `brew install --cask picobot/picobot/picobot-menubar`

**Update workflow**: Push new release to GitHub, update cask formula with new version and sha256, push to tap repository. Users update with `brew upgrade --cask picobot-menubar`.

**Homebrew cask vs. Sparkle**: These are complementary, not competing. Homebrew handles initial installation. Sparkle handles in-app updates. Some tools (like Updatest) support checking both sources.

### Launch at Login

Modern approach uses `SMAppService` (macOS 13+):

```swift
import ServiceManagement

// Register
try SMAppService.mainApp.register()

// Unregister
try SMAppService.mainApp.unregister()

// Check status
let status = SMAppService.mainApp.status
```

Important: Read status from `SMAppService` rather than storing locally, as users can change login items in System Settings.

### Recommended Distribution Pipeline

1. **Development**: Xcode project with SPM dependencies
2. **CI/CD**: GitHub Actions for building, signing, notarizing
3. **Distribution artifacts**: DMG containing the .app bundle
4. **Initial install**: Homebrew cask (`brew install --cask picobot-menubar`)
5. **Updates**: Sparkle auto-updater checking GitHub Releases appcast
6. **Login persistence**: SMAppService for launch-at-login

### Automation with GitHub Actions

A CI/CD pipeline can be set up with GitHub Actions:
- macOS runner for building/signing
- Secrets for Apple Developer credentials
- Steps: build -> sign -> notarize -> create DMG -> upload to GitHub Release -> update Homebrew cask

## Sources

- https://steipete.me/posts/2025/code-signing-and-notarization-sparkle-and-tears
- https://sparkle-project.org/documentation/
- https://sparkle-project.org/documentation/programmatic-setup/
- https://github.com/sparkle-project/Sparkle
- https://medium.com/@matteospada.m/how-to-integrate-the-sparkle-framework-into-a-swiftui-app-for-macos-98ca029f83f7
- https://medium.com/@borto_ale/integrating-sparkle-updater-in-swiftui-for-macos-82ae4e0b4ac6
- https://developer.apple.com/documentation/security/customizing-the-notarization-workflow
- https://scriptingosx.com/2021/07/notarize-a-command-line-tool-with-notarytool/
- https://medium.com/@yo7chen/effortless-mac-code-signing-and-notarization-a-comprehensive-guide-using-terminal-b8285df9bf9c
- https://tonygo.tech/blog/2023/notarization-for-macos-app-with-notarytool
- https://developer.apple.com/developer-id/
- https://docs.brew.sh/How-to-Create-and-Maintain-a-Tap
- https://docs.brew.sh/Cask-Cookbook
- https://docs.brew.sh/Acceptable-Casks
- https://nilcoalescing.com/blog/LaunchAtLoginSetting/
- https://jogendra.dev/implementing-launch-at-login-feature-in-macos-apps
- https://github.com/sindresorhus/LaunchAtLogin
- https://www.avanderlee.com/xcode/sparkle-distribution-apps-in-and-out-of-the-mac-app-store/

## Evaluation

The build/distribution pipeline is well-understood but has significant complexity. The biggest risk is the code signing + notarization + Sparkle integration chain, which has documented failure modes. Key mitigation: skip App Sandbox (use hardened runtime only) to avoid the most painful Sparkle/sandbox interaction bugs. GitHub Releases as the hosting platform for both DMG downloads and Sparkle appcasts eliminates external infrastructure. Homebrew cask provides a familiar installation path for developer users. The $99/year Apple Developer Program cost is the ongoing financial commitment. Total estimated setup time for the distribution pipeline: 2-4 days for someone new to macOS app distribution.
