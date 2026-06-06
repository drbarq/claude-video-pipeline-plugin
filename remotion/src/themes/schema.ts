// Runtime / JSON validation contract for a VideoTheme.
//
// A TypeScript interface validates nothing at the --props boundary, so this zod
// schema is the runtime mirror of types.ts (the single SOURCE OF TRUTH). It
// validates inline theme JSON that flows in via Remotion input props and powers
// the episode-theme skill's validator. The compile-time drift guards at the
// bottom keep this schema and the typed VideoTheme from silently diverging.
import { z } from "zod";
import type { VideoTheme } from "./types";
import type { ThemeId } from "./registry";

const hex = z.string();

export const videoThemeSchema = z.object({
  version: z.number(),
  themeName: z.string(),
  palette: z.object({
    bg: hex,
    surface: hex,
    border: hex,
    fg: hex,
    fgMuted: hex,
    accent: hex,
  }),
  typography: z.object({
    sans: z.string(),
    mono: z.string(),
    serif: z.string().optional(),
    scale: z.object({
      hero: z.number(),
      headline: z.number(),
      subhead: z.number().optional(),
      body: z.number(),
      code: z.number(),
    }),
  }),
  spatial: z.object({
    radius: z.number(),
    borderWidth: z.number(), // NOT .int() — blade_runner uses 1.5
    padding: z.number(),
    elevation: z.enum(["flat", "shadow"]),
    neonGlow: z.string().optional(),
  }),
});

export type VideoThemeInput = z.infer<typeof videoThemeSchema>;

// The 5 theme ids. Inlined literals (rather than referencing the registry's
// readonly array) so this enum has no runtime dependency on registry — keeping
// schema.ts pure-importable in node tests. The compile-time guard below asserts
// it stays in lockstep with the registry's ThemeId union.
export const themeIdEnum = z.enum([
  "engineer",
  "industrial_developer",
  "apple_vercel",
  "blade_runner",
  "notion_ish",
]);

export type ThemeIdInput = z.infer<typeof themeIdEnum>;

// --- Compile-time drift guards (no runtime cost) ---
// Bidirectional function assignment proves VideoThemeInput and VideoTheme are
// mutually assignable. The function form is robust to optional-property
// representation differences (serif?: string vs string | undefined) with
// exactOptionalPropertyTypes off, where a strict equality helper would
// false-fail.
const _themeForward = (t: VideoThemeInput): VideoTheme => t;
const _themeBackward = (t: VideoTheme): VideoThemeInput => t;
const _idForward = (id: ThemeIdInput): ThemeId => id;
const _idBackward = (id: ThemeId): ThemeIdInput => id;
// Reference them so noUnusedLocals (if ever enabled) and linters stay quiet.
void _themeForward;
void _themeBackward;
void _idForward;
void _idBackward;
