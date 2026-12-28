# Arcana Browser

Arcana Browser is a first-party Windows browser surface built on Microsoft Edge WebView2. It uses Tauri's desktop multi-webview API rather than bundling a second browser engine.

## Included browser features
- Independent live tabs, each with its own WebView2 instance and navigation state.
- Restore the last non-private tab session when the browser window is reopened or Arcana restarts.
- Pin tabs, duplicate tabs and search open tabs by title or URL. Pinned tabs are sorted before unpinned tabs.
- Bookmarks and browsing history stored locally in Arcana's app-data directory.
- Download manager backed by Tauri's native WebView download events. Files are saved to the user's Downloads directory; the manager tracks status and destination.
- Private tabs using WebView2's incognito mode. Private tab visits are not added to Arcana's local browsing history.
- Clear browsing history, clear the persistent WebView2 profile (cookies/site storage/cache), and clear the download manager list without deleting downloaded files.
- Camera, microphone, geolocation, notification and other web permission requests are denied by default in this initial privacy model.

## Privacy notes
Private tabs are isolated using the WebView's incognito mode. WebView2 runtime support is required; the runtime must support incognito mode. Private browsing does not make network activity invisible to websites, networks, or service providers.

Session restoration deliberately excludes private tabs. Closing or restarting Arcana therefore does not persist private-tab URLs in the saved session. Pinned state is stored for normal tabs.

Clearing site data closes the browser's active page webviews, removes the dedicated persistent profile directory, recreates it, and restores the open tabs. Bookmarks are retained. Clearing the download list removes only Arcana's records, not the files already saved to Downloads.

## Limitations
This browser does not yet provide AI page understanding or autonomous website actions. It does not yet include a full permission exception manager, extension support, password management, or cross-device sync. Session restoration and WebView2 profile behaviour still require physical Windows validation. The Windows app must be tested on the target device for WebView2 profile clearing and native download behaviour.
