# Arcana Companion

The Companion is a separate animated character powered by the bundled Kugutu character pack and the local Arcana service.

## Character and animation

- 32 expression states: neutral, happy, sad, angry, surprised, curious, confused, concerned, proud, excited, playful, focused, sleepy, empathetic, relieved, amused, determined, skeptical, grateful, calm, bored, embarrassed, nervous, confident, delighted, frustrated, thoughtful, suspicious, triumphant, worried, shy and uncertain.
- 4 bundled character presets: Friendly Guide, Genki Mascot, Cool Type and Sleepy Soft.
- The redesigned interface is face-first: expression selection and intensity are exposed, while the old manual gesture-button tray is removed.
- Pointer-driven gaze tracking uses Kugutu's look-at behaviour.
- Kugutu's authored idle behaviours are retained; a restrained breathing animation and speech/thinking motion add feedback around the character.
- The visual customiser exposes the robotic frame colour, eye/mouth glow colour, expression intensity and character scale.
- Appearance, preset, colours, intensity, and floating-window geometry are persisted locally in the WebView profile.

## Voice and activity synchronisation

- Windows System.Speech.Synthesis emits native VisemeReached events. Arcana maps Windows viseme identifiers to the supported Kugutu mouth shapes.
- The local Python service publishes voice phase, viseme, expression, listening and thinking changes through the /companion/events Server-Sent Events endpoint.
- The UI keeps one event connection open instead of polling the service every few dozen milliseconds. A slower polling fallback is used only if EventSource is unavailable.
- The main workspace publishes chat-thinking and microphone-listening state so the floating character can reflect activity even when the main Companion workspace is not visible.
- If the floating character finishes mounting during speech, it receives the current viseme state instead of waiting for the next voice event.
- Reduced-motion preferences disable the added CSS motion.

## Floating desktop window

- The companion opens in its own frameless, transparent, always-on-top Tauri window.
- The title strip can be dragged; the window is resizable and has a close control.
- Its last physical size and position are saved and restored on subsequent launches, with size bounds applied to invalid or stale values.

## Privacy and limitations

- Character preferences and window geometry are stored in local WebView storage.
- Companion state events are served by Arcana's local service on the loopback interface; the companion does not upload microphone audio or use camera tracking.
- Microphone loudness visualisation is only active while the main app is listening and uses the existing microphone permission.
- Automatic response expressions are heuristic text matching, not a trained emotion-recognition model. They may occasionally choose an imperfect mood.
- Speech output uses voices installed in Windows. Arcana does not bundle a British or Russian voice; the requested profile is available only if Windows exposes a matching installed voice.
- The robotic mouth now uses live viseme shapes plus short speech motion. Viseme timing, voice coverage, window placement across multiple monitors, and animation performance still require physical Windows testing.
