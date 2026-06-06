import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";

// fonts.ts calls loadFont() at import time for every family in the catalog, which
// reaches out to the @remotion/google-fonts loaders. In node those loaders are
// noisy / non-deterministic, so we mock each one to return a fixed { fontFamily }.
//
// We deliberately return a DISTINCT, prefixed family name from every loader
// (e.g. "loaded:Inter") so the tests can prove that themeFonts actually maps a
// human label -> the loaded CSS family, rather than just echoing the label back.
//
// vi.mock is hoisted above all imports, so each factory must be self-contained
// (no reference to a shared const).
vi.mock("@remotion/google-fonts/Inter", () => ({
  loadFont: () => ({ fontFamily: "loaded:Inter" }),
}));
vi.mock("@remotion/google-fonts/JetBrainsMono", () => ({
  loadFont: () => ({ fontFamily: "loaded:JetBrains Mono" }),
}));
vi.mock("@remotion/google-fonts/FiraCode", () => ({
  loadFont: () => ({ fontFamily: "loaded:Fira Code" }),
}));
vi.mock("@remotion/google-fonts/Lora", () => ({
  loadFont: () => ({ fontFamily: "loaded:Lora" }),
}));
vi.mock("@remotion/google-fonts/Orbitron", () => ({
  loadFont: () => ({ fontFamily: "loaded:Orbitron" }),
}));
vi.mock("@remotion/google-fonts/Geist", () => ({
  loadFont: () => ({ fontFamily: "loaded:Geist" }),
}));

import { themeFonts } from "../fonts";
import { themes, type ThemeId } from "../themes/registry";
import type { VideoTheme } from "../themes/types";

const allIds = Object.keys(themes) as ThemeId[];

// The family name each loader stub resolves to, keyed by the human label that
// appears in the preset token files. Mirrors FAMILY_MAP in fonts.ts but with the
// "loaded:" prefix our mocks inject.
const LOADED: Record<string, string> = {
  Inter: "loaded:Inter",
  "JetBrains Mono": "loaded:JetBrains Mono",
  "Fira Code": "loaded:Fira Code",
  Lora: "loaded:Lora",
  Orbitron: "loaded:Orbitron",
  Geist: "loaded:Geist",
};

describe("themeFonts maps preset labels to loaded families", () => {
  let errSpy: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    errSpy = vi.spyOn(console, "error").mockImplementation(() => {});
  });

  afterEach(() => {
    errSpy.mockRestore();
  });

  it.each(allIds)(
    "%s resolves sans/mono/serif to loaded families with no console.error",
    (id) => {
      const theme = themes[id];
      const fonts = themeFonts(theme);

      // sans / mono are required labels on every preset.
      expect(fonts.sans).toBe(LOADED[theme.typography.sans]);
      expect(fonts.mono).toBe(LOADED[theme.typography.mono]);

      // serif is optional: when present it maps; when absent it falls back to sans.
      if (theme.typography.serif) {
        expect(fonts.serif).toBe(LOADED[theme.typography.serif]);
      } else {
        expect(fonts.serif).toBe(fonts.sans);
      }

      // Every returned family is a real loaded family (the prefixed stub), proving
      // a mapping happened rather than a silent bare-label passthrough.
      expect(fonts.sans).toMatch(/^loaded:/);
      expect(fonts.mono).toMatch(/^loaded:/);
      expect(fonts.serif).toMatch(/^loaded:/);

      expect(errSpy).not.toHaveBeenCalled();
    }
  );

  it("engineer maps the Geist sans label (no silent fallback)", () => {
    const fonts = themeFonts(themes.engineer);
    expect(themes.engineer.typography.sans).toBe("Geist");
    expect(fonts.sans).toBe("loaded:Geist");
    expect(errSpy).not.toHaveBeenCalled();
  });

  it("notion_ish maps its Lora serif label distinctly from its sans", () => {
    const fonts = themeFonts(themes.notion_ish);
    expect(themes.notion_ish.typography.serif).toBe("Lora");
    expect(fonts.serif).toBe("loaded:Lora");
    expect(fonts.serif).not.toBe(fonts.sans);
    expect(errSpy).not.toHaveBeenCalled();
  });

  it("a theme without a serif label falls back to its mapped sans", () => {
    // engineer has no serif in its typography.
    expect(themes.engineer.typography.serif).toBeUndefined();
    const fonts = themeFonts(themes.engineer);
    expect(fonts.serif).toBe(fonts.sans);
    expect(errSpy).not.toHaveBeenCalled();
  });
});

describe("themeFonts is loud about unmapped labels", () => {
  let errSpy: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    errSpy = vi.spyOn(console, "error").mockImplementation(() => {});
  });

  afterEach(() => {
    errSpy.mockRestore();
  });

  const withSans = (sans: string): VideoTheme => ({
    ...themes.engineer,
    typography: { ...themes.engineer.typography, sans },
  });

  it("an UNMAPPED sans label triggers a loud console.error and falls back", () => {
    const fonts = themeFonts(withSans("TotallyMadeUpFont"));

    expect(errSpy).toHaveBeenCalledTimes(1);
    // Loud message names the offending label and points at where to fix it.
    const msg = String(errSpy.mock.calls[0][0]);
    expect(msg).toContain("TotallyMadeUpFont");
    expect(msg).toContain("src/fonts.ts");

    // Falls back to the loaded default sans (Inter) rather than the bare label.
    expect(fonts.sans).toBe("loaded:Inter");
    expect(fonts.sans).not.toBe("TotallyMadeUpFont");
  });

  it("an unmapped mono label also falls back loudly to the default mono", () => {
    const fonts = themeFonts({
      ...themes.engineer,
      typography: { ...themes.engineer.typography, mono: "NopeMono" },
    });

    expect(errSpy).toHaveBeenCalledTimes(1);
    expect(String(errSpy.mock.calls[0][0])).toContain("NopeMono");
    expect(fonts.mono).toBe("loaded:JetBrains Mono");
  });
});
