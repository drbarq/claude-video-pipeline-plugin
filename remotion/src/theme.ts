// Visual system tokens — see remotion/visual-system.md for the locked spec.
// Engineer-documentary register. Type scale bumped per brief.

import { Easing } from "remotion";

// Motion easing presets. Bezier curves match CSS cubic-bezier(x1,y1,x2,y2).
export const easings = {
  enter: Easing.bezier(0.16, 1, 0.3, 1),
  exit: Easing.in(Easing.cubic),
  draw: Easing.bezier(0.45, 0, 0.55, 1),
} as const;

// Spring presets — tuned per use case. Don't use defaults; they're diagnostic, not aesthetic.
export const springs = {
  // Snappy with slight overshoot — chips, badges, anything that should feel reactive
  snappy: { damping: 12, stiffness: 180, mass: 0.6 },
  // Bouncy — emphasis moments only
  bouncy: { damping: 8, stiffness: 140, mass: 0.7 },
  // Crisp UI entry — title plates, sledgehammer reveals
  crisp: { damping: 14, stiffness: 200, mass: 0.5 },
  // Subtle — anything that should feel composed not lively
  subtle: { damping: 18, stiffness: 90, mass: 0.8 },
  // Heavy — for plate compresses, big translations
  heavy: { damping: 22, stiffness: 120, mass: 1.0 },
} as const;

export const colors = {
  // Engineer register (dark)
  bg: "#0E1014",
  surface: "#161A20",
  border: "#22262C",
  fg: "#F5F2EC",
  fgMuted: "#9CA0A8",
  fgDim: "#5B5F66",
  accent: "#D4A24C",
  warn: "#C75450",

  // Texture-layer tokens (director's cut)
  registerStripAmber: "#D4A24C",
  vignetteShadow: "rgba(0, 0, 0, 0.55)",

  // Color grade pairs for TriColumnGrade
  coolTint: "rgba(120, 180, 220, 0.22)",
  warmTint: "rgba(220, 160, 80, 0.22)",

  // Whiteboard register (kept for future episodes — not used in the default register)
  paper: "#F4EFE3",
  ink: "#2B2925",
  inkMuted: "#7A736A",
  markerAmber: "#C8881F",
} as const;

export const fonts = {
  sans: "Geist, Inter, -apple-system, sans-serif",
  mono: "'JetBrains Mono', 'SF Mono', Menlo, monospace",
  hand: "Caveat, 'Comic Sans MS', cursive",
  serif: "'New York', 'Times New Roman', serif",
} as const;

// Bumped per brief: display +12%, mono in chips +20%.
export const sizes = {
  hero: 64,
  display: 54,    // 48 → 54  (+12%)
  headline: 32,
  body: 20,
  caption: 16,
  mono: 18,
  monoChip: 22,   // chips use larger mono
} as const;

export const motion = {
  quick: 200,
  standard: 400,
  hero: 600,
  holdMin: 1200,
  drawShort: 400,
  drawLong: 1200,
  inkSettle: 300,
} as const;

export const texture = {
  noiseOpacity: 0.025,
  vignetteAmount: 0.08,
  registerStripY: 0.96,       // fraction of frame height
  registerStripThickness: 2,  // pixels at 1080p design canvas
} as const;

export const ms = (msVal: number, fps = 30) => Math.round((msVal / 1000) * fps);
