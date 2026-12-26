// Theme presets and the colour tokens every screen is built from.
// A preset sets every token. The user can override any single token; overrides are saved
// in settings, and "reset" removes them.

export type ThemePreset = "jarvis" | "minimal" | "retro";
export type TokenKey = "bg" | "surface" | "surface2" | "line" | "text" | "textMuted"
  | "accent" | "accent2" | "hud" | "hudBg" | "ok" | "warn" | "danger" | "bubbleUser" | "bubbleArcana";

export const TOKENS: { key: TokenKey; label: string; hint: string }[] = [
  { key: "bg", label: "Screen background", hint: "The main area behind everything" },
  { key: "surface", label: "Sidebar and panels", hint: "Sidebar, dock and settings panels" },
  { key: "surface2", label: "Cards and inputs", hint: "Message bubbles, cards and the composer" },
  { key: "line", label: "Borders", hint: "Outlines and dividers" },
  { key: "text", label: "Main text", hint: "Headings and message text" },
  { key: "textMuted", label: "Secondary text", hint: "Labels, timestamps and hints" },
  { key: "accent", label: "Accent", hint: "Buttons, active tabs and highlights" },
  { key: "accent2", label: "Secondary highlight", hint: "Second highlight colour" },
  { key: "hud", label: "HUD lines", hint: "Rings, ticks and the reactor core" },
  { key: "hudBg", label: "HUD background tint", hint: "Colour behind the HUD" },
  { key: "ok", label: "Success", hint: "Passed checks" },
  { key: "warn", label: "Warning", hint: "Things that need attention" },
  { key: "danger", label: "Error", hint: "Failures" },
  { key: "bubbleUser", label: "Your message bubbles", hint: "Background of messages you send" },
  { key: "bubbleArcana", label: "Arcana message bubbles", hint: "Background of Arcana's replies" },
];

type PresetDef = {
  name: string;
  description: string;
  font: string;
  hudDefault: boolean;
  colors: Record<TokenKey, string>;
};

export const PRESETS: Record<ThemePreset, PresetDef> = {
  jarvis: {
    name: "JARVIS",
    description: "Navy and cyan, with the animated HUD behind everything.",
    font: '"Segoe UI", system-ui, -apple-system, sans-serif',
    hudDefault: true,
    colors: {
      bg: "#050b16", surface: "#081426", surface2: "#0b1c33", line: "#4fd2ff",
      text: "#e6fbff", textMuted: "#7fb6d6", accent: "#4fd2ff", accent2: "#7ee8ff",
      hud: "#4fd2ff", hudBg: "#06142a", ok: "#70d6a7", warn: "#f5a97a", danger: "#f28d9c",
      bubbleUser: "#0d3554", bubbleArcana: "#0b1c33",
    },
  },
  minimal: {
    name: "Minimal",
    description: "Calm neutral greys with a single light accent. No HUD by default.",
    font: '"Segoe UI", system-ui, -apple-system, sans-serif',
    hudDefault: false,
    colors: {
      bg: "#111113", surface: "#17171a", surface2: "#1d1d21", line: "#ffffff",
      text: "#f2f2f2", textMuted: "#8a8a93", accent: "#e5e7eb", accent2: "#9ca3af",
      hud: "#e5e7eb", hudBg: "#111113", ok: "#86efac", warn: "#fcd34d", danger: "#fca5a5",
      bubbleUser: "#2a2a30", bubbleArcana: "#1d1d21",
    },
  },
  retro: {
    name: "Retro terminal",
    description: "Black screen, amber monospace text and scanlines.",
    font: 'Consolas, "Courier New", monospace',
    hudDefault: false,
    colors: {
      bg: "#070603", surface: "#0c0a05", surface2: "#120f06", line: "#ffb000",
      text: "#ffb000", textMuted: "#b87a00", accent: "#ffb000", accent2: "#ff6a00",
      hud: "#ffb000", hudBg: "#070603", ok: "#9be564", warn: "#ffb000", danger: "#ff5a3c",
      bubbleUser: "#2a1f00", bubbleArcana: "#120f06",
    },
  },
};

export const PRESET_NAMES = Object.keys(PRESETS) as ThemePreset[];

const CSS_NAMES: Record<TokenKey, string> = {
  bg: "--bg", surface: "--surface", surface2: "--surface-2", line: "--line",
  text: "--text", textMuted: "--text-muted", accent: "--accent", accent2: "--accent-2",
  hud: "--hud", hudBg: "--hud-bg", ok: "--ok", warn: "--warn", danger: "--danger",
  bubbleUser: "--bubble-user", bubbleArcana: "--bubble-arcana",
};

export const HEX_PATTERN = /^#([0-9a-fA-F]{6}|[0-9a-fA-F]{8})$/;

// The colour each token ends up with: the override if set, otherwise the preset's value.
export function effectiveColors(preset: ThemePreset, overrides: Partial<Record<TokenKey, string>>): Record<TokenKey, string> {
  const base = PRESETS[preset] ?? PRESETS.jarvis;
  const result = { ...base.colors };
  for (const { key } of TOKENS) {
    const value = overrides[key];
    if (value && HEX_PATTERN.test(value)) result[key] = value;
  }
  return result;
}

// CSS custom properties for the root element. Used as inline style on the app shell.
export function themeVariables(preset: ThemePreset, overrides: Partial<Record<TokenKey, string>>): Record<string, string> {
  const colors = effectiveColors(preset, overrides);
  const variables: Record<string, string> = {};
  for (const { key } of TOKENS) variables[CSS_NAMES[key]] = colors[key];
  variables["--font-ui"] = (PRESETS[preset] ?? PRESETS.jarvis).font;
  variables["--accent-soft"] = `color-mix(in srgb, ${colors.accent} 17%, transparent)`;
  variables["--accent-border"] = `color-mix(in srgb, ${colors.accent} 42%, transparent)`;
  return variables;
}

// Converts #rrggbb to "r,g,b" for use inside rgba().
export function hexToRgbTriplet(hex: string): string {
  const clean = hex.replace("#", "").slice(0, 6);
  const value = parseInt(clean, 16);
  return [(value >> 16) & 255, (value >> 8) & 255, value & 255].join(",");
}
