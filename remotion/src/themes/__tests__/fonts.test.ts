import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";

// fonts.ts fires loadFont at import time, which hits the @remotion/google-fonts
// loaders. Mock every loader to return a deterministic { fontFamily } so the
// module imports cleanly in node and the FAMILY_MAP is built from stubs. The
// loaded family name is irrelevant here — we only guard that every label used
// across the 5 presets RESOLVES (no loud console.error).
//
// vi.mock is hoisted above all top-level code, so each factory must be
// self-contained (no reference to a shared helper const).
vi.mock("@remotion/google-fonts/Inter", () => ({
  loadFont: () => ({ fontFamily: "Inter" }),
}));
vi.mock("@remotion/google-fonts/JetBrainsMono", () => ({
  loadFont: () => ({ fontFamily: "JetBrains Mono" }),
}));
vi.mock("@remotion/google-fonts/FiraCode", () => ({
  loadFont: () => ({ fontFamily: "Fira Code" }),
}));
vi.mock("@remotion/google-fonts/Lora", () => ({
  loadFont: () => ({ fontFamily: "Lora" }),
}));
vi.mock("@remotion/google-fonts/Orbitron", () => ({
  loadFont: () => ({ fontFamily: "Orbitron" }),
}));
vi.mock("@remotion/google-fonts/Geist", () => ({
  loadFont: () => ({ fontFamily: "Geist" }),
}));

import { themeFonts } from "../../fonts";
import { themes, type ThemeId } from "../registry";

const allIds = Object.keys(themes) as ThemeId[];

describe("font resolution has no unmapped labels (Geist + unmapped gotcha)", () => {
  let errSpy: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    errSpy = vi.spyOn(console, "error").mockImplementation(() => {});
  });

  afterEach(() => {
    errSpy.mockRestore();
  });

  it.each(allIds)(
    "%s resolves sans/mono/serif with no console.error",
    (id) => {
      const fonts = themeFonts(themes[id]);
      expect(fonts.sans).toBeTruthy();
      expect(fonts.mono).toBeTruthy();
      expect(fonts.serif).toBeTruthy();
      expect(errSpy).not.toHaveBeenCalled();
    }
  );

  it("engineer resolves the Geist label (does not fall back)", () => {
    const fonts = themeFonts(themes.engineer);
    expect(fonts.sans).toBe("Geist");
    expect(errSpy).not.toHaveBeenCalled();
  });

  it("an UNMAPPED label triggers the loud console.error", () => {
    themeFonts({
      ...themes.engineer,
      typography: { ...themes.engineer.typography, sans: "TotallyMadeUpFont" },
    });
    expect(errSpy).toHaveBeenCalled();
  });
});
