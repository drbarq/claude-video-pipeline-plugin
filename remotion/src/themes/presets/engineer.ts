// Hand-authored (NOT remstyle-generated) — no reference .png provenance; if
// regenerated via remstyle this file is overwritten.
//
// The pipeline's default theme, derived from the legacy engineer-documentary
// register in remotion/src/theme.ts. Sole consumer of the Geist font.
import type { VideoTheme } from "../types";

export const engineer_theme = {
  version: 1,
  themeName: "Engineer Documentary V1.0",
  palette: {
    bg: "#0E1014",
    surface: "#161A20",
    border: "#22262C",
    fg: "#F5F2EC",
    fgMuted: "#9CA0A8",
    accent: "#D4A24C",
  },
  typography: {
    sans: "Geist",
    mono: "JetBrains Mono",
    scale: {
      hero: 64,
      headline: 32,
      subhead: 24,
      body: 20,
      code: 18,
    },
  },
  spatial: {
    radius: 8,
    borderWidth: 1,
    padding: 16,
    elevation: "flat" as const,
  },
} satisfies VideoTheme;
