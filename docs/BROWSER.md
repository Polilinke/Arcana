# Arcana Browser

Arcana Browser is a first-party Windows browser surface built on the installed Microsoft Edge WebView2 runtime. It is a native Tauri window containing an Arcana-owned toolbar webview and a separate website webview.

## First milestone
- Open a standalone browser window from the Browser workspace.
- Navigate to HTTP and HTTPS websites.
- Search from the address field using Bing.
- Back, forward, reload and home controls.
- Native URL validation rejects non-HTTP(S) schemes and URLs containing embedded credentials.
- Website navigation is checked again in the native webview navigation callback.

## Current limitations
This is a single-tab foundation, not a complete general-purpose browser yet. Multiple tabs, bookmarks, history, downloads management, private browsing, extension support, password management, AI page understanding and autonomous website actions are not implemented in this milestone. Browser navigation has not yet been physically validated on the target Windows machine.

The browser uses WebView2 rather than bundling Chromium. WebView2 availability and behaviour depend on the Windows WebView2 Runtime installed on the device. This first version does not claim to provide browser-profile isolation or private-session guarantees.

## Safety model
Only HTTP and HTTPS navigation is accepted by the native controller. The AI planner is not given arbitrary page-control tools in this milestone. Future website actions should be explicit, permission-scoped and confirmation-gated, especially before submitting forms, sending messages, making purchases or changing account settings.
