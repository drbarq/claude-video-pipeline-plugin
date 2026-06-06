import { describe, it, expect } from "vitest";
import {
  themes,
  themeList,
  DEFAULT_THEME_ID,
  getTheme,
  type ThemeId,
} from "../registry";
import type { VideoTheme } from "../types";

// Every preset in the registry, including the default. Object.keys(themes)
// IS the full set the pipeline can render, so iterating it guarantees no
// preset (default included) escapes the contract checks below.
const allIds = Object.keys(themes) as ThemeId[];

// The required (non-optional) keys of each VideoTheme sub-record, mirroring
// types.ts. serif / subhead / neonGlow are intentionally omitted — they are
// optional in the contract and not every look defines them.
const REQUIRED_PALETTE_KEYS = [
  "bg",
  "surface",
  "border",
  "fg",
  "fgMuted",
  "accent",
] as const;

const REQUIRED_SCALE_KEYS = ["hero", "headline", "body", "code"] as const;

const VALID_ELEVATIONS = ["flat", "shadow"] as const;

// The exact slugging Root.tsx applies when minting Remotion composition ids
// (`Kit-${id.replace(/_/g, "-")}`). Remotion composition ids must match
// /^[A-Za-z0-9-]+$/, so an underscore left unslugged would produce a valid
// JS identifier but an INVALID Remotion id. We replicate the transform here
// so the test fails the moment a preset id would break that boundary.
const slug = (id: string) => id.replace(/_/g, "-");

describe("registry has presets", () => {
  it("exposes at least one preset (default included)", () => {
    expect(allIds.length).toBeGreaterThan(0);
  });

  it("includes the default theme id", () => {
    expect(allIds).toContain(DEFAULT_THEME_ID);
  });
});

describe("every preset conforms to the VideoTheme contract", () => {
  it.each(allIds)("%s has all required palette keys (non-empty strings)", (id) => {
    const theme: VideoTheme = themes[id];
    for (const key of REQUIRED_PALETTE_KEYS) {
      expect(theme.palette).toHaveProperty(key);
      const value = theme.palette[key];
      expect(typeof value).toBe("string");
      expect(value.length).toBeGreaterThan(0);
    }
  });

  it.each(allIds)("%s has a complete typography.scale (numbers)", (id) => {
    const theme: VideoTheme = themes[id];
    expect(theme.typography).toHaveProperty("scale");
    for (const key of REQUIRED_SCALE_KEYS) {
      expect(theme.typography.scale).toHaveProperty(key);
      const value = theme.typography.scale[key];
      expect(typeof value).toBe("number");
      expect(Number.isFinite(value)).toBe(true);
      expect(value).toBeGreaterThan(0);
    }
  });

  it.each(allIds)("%s has required typography fonts", (id) => {
    const theme: VideoTheme = themes[id];
    expect(typeof theme.typography.sans).toBe("string");
    expect(theme.typography.sans.length).toBeGreaterThan(0);
    expect(typeof theme.typography.mono).toBe("string");
    expect(theme.typography.mono.length).toBeGreaterThan(0);
  });

  it.each(allIds)("%s spatial.elevation is flat or shadow", (id) => {
    const theme: VideoTheme = themes[id];
    expect(VALID_ELEVATIONS).toContain(theme.spatial.elevation);
  });

  it.each(allIds)("%s has required spatial numbers", (id) => {
    const theme: VideoTheme = themes[id];
    for (const key of ["radius", "borderWidth", "padding"] as const) {
      const value = theme.spatial[key];
      expect(typeof value).toBe("number");
      expect(Number.isFinite(value)).toBe(true);
    }
  });

  it.each(allIds)("%s has a version number and non-empty themeName", (id) => {
    const theme: VideoTheme = themes[id];
    expect(typeof theme.version).toBe("number");
    expect(typeof theme.themeName).toBe("string");
    expect(theme.themeName.length).toBeGreaterThan(0);
  });
});

describe("theme ids are unique and registry-consistent", () => {
  it("registry keys are unique", () => {
    expect(new Set(allIds).size).toBe(allIds.length);
  });

  it("themeList ids are unique", () => {
    const listIds = themeList.map((t) => t.id);
    expect(new Set(listIds).size).toBe(listIds.length);
  });

  it("themeList covers exactly the registry ids", () => {
    const listIds = themeList.map((t) => t.id);
    expect(new Set(listIds)).toEqual(new Set(allIds));
  });

  it.each(themeList)("themeList entry $id resolves to a registered theme", ({ id }) => {
    expect(themes[id]).toBeDefined();
    expect(getTheme(id)).toBe(themes[id]);
  });

  it.each(themeList)("themeList entry $id label matches its themeName", ({ id, label }) => {
    expect(label).toBe(themes[id].themeName);
  });
});

describe("theme ids are slug-safe for Remotion composition ids", () => {
  it.each(allIds)("%s id contains only slug-safe characters", (id) => {
    // Raw ids should already be lowercase + underscore; the underscore is the
    // only char that needs slugging. Reject anything that could survive into
    // an id and break Remotion (spaces, dots, slashes, uppercase-with-symbols).
    expect(id).toMatch(/^[a-z0-9_]+$/);
  });

  it.each(allIds)("%s slug is a valid Remotion composition id", (id) => {
    const s = slug(id);
    // Remotion composition ids must match this charset.
    expect(s).toMatch(/^[A-Za-z0-9-]+$/);
    // Slugging must fully eliminate underscores — none may leak through.
    expect(s).not.toContain("_");
  });

  it("slugged ids stay unique (no collisions after underscore -> hyphen)", () => {
    const slugs = allIds.map(slug);
    expect(new Set(slugs).size).toBe(slugs.length);
  });

  it.each(allIds)("%s prefixed Kit composition id is Remotion-safe", (id) => {
    // Mirrors Root.tsx: `Kit-${id.replace(/_/g, "-")}`.
    const compositionId = `Kit-${slug(id)}`;
    expect(compositionId).toMatch(/^[A-Za-z0-9-]+$/);
  });
});

describe("default theme", () => {
  it("is resolvable through getTheme", () => {
    const theme = getTheme(DEFAULT_THEME_ID);
    expect(theme).toBeDefined();
    expect(theme).toBe(themes[DEFAULT_THEME_ID]);
  });

  it("conforms to the contract like any other preset", () => {
    const theme: VideoTheme = getTheme(DEFAULT_THEME_ID);
    for (const key of REQUIRED_PALETTE_KEYS) {
      expect(theme.palette).toHaveProperty(key);
    }
    for (const key of REQUIRED_SCALE_KEYS) {
      expect(theme.typography.scale).toHaveProperty(key);
    }
    expect(VALID_ELEVATIONS).toContain(theme.spatial.elevation);
  });
});
