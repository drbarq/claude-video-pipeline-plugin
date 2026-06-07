import { describe, it, expect } from "vitest";
import {
  contrastRatio,
  bestText,
  onSurface,
  onSurfaceMuted,
  onBg,
  onBgMuted,
  surfaceShadow,
} from "../contrast";
import type { VideoTheme } from "../types";
import { apple_vercel_theme } from "../presets/apple_vercel";
import { blade_runner_theme } from "../presets/blade_runner";
import { engineer_theme } from "../presets/engineer";

const AA = 4.5; // WCAG AA for normal text.

describe("contrastRatio: known WCAG luminance/contrast pairs", () => {
  it("black vs white is the maximal 21:1", () => {
    expect(contrastRatio("#000000", "#FFFFFF")).toBeCloseTo(21, 5);
  });

  it("is symmetric (order of args does not matter)", () => {
    expect(contrastRatio("#FFFFFF", "#000000")).toBeCloseTo(
      contrastRatio("#000000", "#FFFFFF"),
      10,
    );
  });

  it("identical colors are 1:1", () => {
    expect(contrastRatio("#3B82F6", "#3B82F6")).toBeCloseTo(1, 10);
    expect(contrastRatio("#000000", "#000000")).toBeCloseTo(1, 10);
  });

  it("ratio is always >= 1", () => {
    expect(contrastRatio("#161A20", "#0E1014")).toBeGreaterThanOrEqual(1);
  });

  it("supports 3-digit shorthand hex (same as expanded)", () => {
    // #fff -> #ffffff, #000 -> #000000.
    expect(contrastRatio("#fff", "#000")).toBeCloseTo(21, 5);
    expect(contrastRatio("#f00", "#ff0000")).toBeCloseTo(1, 10);
  });

  it("tolerates a missing leading '#' and whitespace", () => {
    expect(contrastRatio("000000", " FFFFFF ")).toBeCloseTo(21, 5);
  });

  it("pure-channel luminances follow the WCAG coefficients", () => {
    // Self-contrast of each primary against black is (L + 0.05) / 0.05, so the
    // ratio directly exposes each channel's coefficient: R 0.2126, G 0.7152,
    // B 0.0722 (each primary is the max linear value 1.0 in its own channel).
    const lumFromBlack = (hex: string) =>
      contrastRatio(hex, "#000000") * 0.05 - 0.05;
    expect(lumFromBlack("#FF0000")).toBeCloseTo(0.2126, 4);
    expect(lumFromBlack("#00FF00")).toBeCloseTo(0.7152, 4);
    expect(lumFromBlack("#0000FF")).toBeCloseTo(0.0722, 4);
    // Green is the brightest, blue the dimmest primary.
    expect(contrastRatio("#00FF00", "#000000")).toBeGreaterThan(
      contrastRatio("#FF0000", "#000000"),
    );
    expect(contrastRatio("#FF0000", "#000000")).toBeGreaterThan(
      contrastRatio("#0000FF", "#000000"),
    );
  });
});

describe("blue coefficient (0.0722) drives blue-on-white vs blue-on-black", () => {
  it("pure blue is much more legible on white than on black", () => {
    // Because blue's luminance is only 0.0722, pure blue stays dark: high
    // contrast on a light surface, poor contrast on a dark one. A bug that
    // inflated the blue coefficient (e.g. 0.4722) would flip this decision.
    const onWhite = contrastRatio("#0000FF", "#FFFFFF");
    const onBlack = contrastRatio("#0000FF", "#000000");
    expect(onWhite).toBeGreaterThan(onBlack);
    expect(onWhite).toBeGreaterThan(8); // ~8.59 with the correct coefficient.
    expect(onBlack).toBeLessThan(3); // ~2.44 with the correct coefficient.
  });

  it("bestText prefers blue over white on a white surface", () => {
    // Sanity check the coefficient through the resolver: blue beats white here
    // only because blue's low luminance keeps it dark on white.
    expect(bestText("#FFFFFF", ["#FFFFFF", "#0000FF"])).toBe("#0000FF");
  });

  it("bestText rejects blue on a black surface (fails AA -> white fallback)", () => {
    // Blue-on-black is only ~2.44:1, below AA, so the resolver discards it and
    // falls back to white. With an inflated blue coefficient blue would clear
    // AA on black and this fallback would never trigger.
    expect(bestText("#000000", ["#000000", "#0000FF"])).toBe("#FFFFFF");
  });
});

describe("bestText: picks the legible option on light and dark surfaces", () => {
  it("dark text wins on a LIGHT surface", () => {
    const picked = bestText("#FFFFFF", ["#FFFFFF", "#0F172A"]);
    expect(picked).toBe("#0F172A");
    expect(contrastRatio("#FFFFFF", picked)).toBeGreaterThanOrEqual(AA);
  });

  it("light text wins on a DARK surface", () => {
    const picked = bestText("#0E1014", ["#0E1014", "#F5F2EC"]);
    expect(picked).toBe("#F5F2EC");
    expect(contrastRatio("#0E1014", picked)).toBeGreaterThanOrEqual(AA);
  });

  it("never returns the surface color when a legible candidate exists", () => {
    expect(bestText("#FFFFFF", ["#FFFFFF", "#000000"])).not.toBe("#FFFFFF");
    expect(bestText("#000000", ["#000000", "#FFFFFF"])).not.toBe("#000000");
  });

  it("falls back to black/white when every candidate clashes (<4.5)", () => {
    // On a mid-gray surface, near-gray candidates all fail AA; the resolver
    // must fall back to whichever of pure black/white is more legible.
    const surface = "#888888";
    const picked = bestText(surface, ["#7A7A7A", "#999999", "#808080"]);
    expect(picked).toBe(
      contrastRatio(surface, "#000000") > contrastRatio(surface, "#FFFFFF")
        ? "#000000"
        : "#FFFFFF",
    );
    expect(contrastRatio(surface, picked)).toBeGreaterThan(
      contrastRatio(surface, "#7A7A7A"),
    );
  });
});

describe("onSurface / onBg: dark engineer preset", () => {
  it("onSurface is legible (light text on the dark surface plate)", () => {
    const t = engineer_theme;
    const c = onSurface(t);
    expect(c).toBe(t.palette.fg); // #F5F2EC
    expect(c).not.toBe(t.palette.surface);
    expect(contrastRatio(t.palette.surface, c)).toBeGreaterThanOrEqual(AA);
  });

  it("onBg is legible on the dark background", () => {
    const t = engineer_theme;
    const c = onBg(t);
    expect(c).toBe(t.palette.fg);
    expect(contrastRatio(t.palette.bg, c)).toBeGreaterThanOrEqual(AA);
  });

  it("onSurfaceMuted / onBgMuted stay legible", () => {
    const t = engineer_theme;
    expect(
      contrastRatio(t.palette.surface, onSurfaceMuted(t)),
    ).toBeGreaterThanOrEqual(AA);
    expect(contrastRatio(t.palette.bg, onBgMuted(t))).toBeGreaterThanOrEqual(AA);
  });
});

describe("onSurface / onBg: light apple_vercel preset", () => {
  it("onSurface is legible (dark text on the white card surface)", () => {
    const t = apple_vercel_theme;
    const c = onSurface(t);
    expect(c).toBe(t.palette.fg); // #0F172A
    expect(c).not.toBe(t.palette.surface);
    expect(contrastRatio(t.palette.surface, c)).toBeGreaterThanOrEqual(AA);
  });

  it("onBg is legible on the light gray background", () => {
    const t = apple_vercel_theme;
    const c = onBg(t);
    expect(c).not.toBe(t.palette.bg);
    expect(contrastRatio(t.palette.bg, c)).toBeGreaterThanOrEqual(AA);
  });

  it("onSurfaceMuted / onBgMuted stay legible", () => {
    const t = apple_vercel_theme;
    expect(
      contrastRatio(t.palette.surface, onSurfaceMuted(t)),
    ).toBeGreaterThanOrEqual(AA);
    expect(contrastRatio(t.palette.bg, onBgMuted(t))).toBeGreaterThanOrEqual(AA);
  });

  it("blade_runner (DARK-surface) yields legible surface + bg text", () => {
    const t = blade_runner_theme;
    expect(
      contrastRatio(t.palette.surface, onSurface(t)),
    ).toBeGreaterThanOrEqual(AA);
    expect(contrastRatio(t.palette.bg, onBg(t))).toBeGreaterThanOrEqual(AA);
  });

  it("light vs dark presets resolve to OPPOSITE on-surface polarity", () => {
    // Components must not hardcode polarity: the dark engineer surface gets a
    // light text color, the light apple surface gets a dark one.
    const lightOnDark = onSurface(engineer_theme);
    const darkOnLight = onSurface(apple_vercel_theme);
    expect(
      contrastRatio(lightOnDark, "#000000"),
    ).toBeGreaterThan(contrastRatio(lightOnDark, "#FFFFFF"));
    expect(
      contrastRatio(darkOnLight, "#FFFFFF"),
    ).toBeGreaterThan(contrastRatio(darkOnLight, "#000000"));
  });
});

describe("surfaceShadow honors neonGlow then elevation", () => {
  it("blade_runner returns its custom neonGlow (highest precedence)", () => {
    expect(blade_runner_theme.spatial.neonGlow).toBeTruthy();
    expect(surfaceShadow(blade_runner_theme)).toBe(
      blade_runner_theme.spatial.neonGlow,
    );
  });

  it("apple_vercel (shadow elevation, no glow) returns the drop shadow", () => {
    expect((apple_vercel_theme as VideoTheme).spatial.neonGlow).toBeUndefined();
    expect(apple_vercel_theme.spatial.elevation).toBe("shadow");
    expect(surfaceShadow(apple_vercel_theme)).toBe(
      "0 24px 50px rgba(0,0,0,0.35)",
    );
  });

  it("engineer (flat, no glow) returns none", () => {
    expect((engineer_theme as VideoTheme).spatial.neonGlow).toBeUndefined();
    expect(engineer_theme.spatial.elevation).toBe("flat");
    expect(surfaceShadow(engineer_theme)).toBe("none");
  });

  it("neonGlow wins even when elevation is flat", () => {
    const glow = "0 0 10px #f0f";
    const t = {
      ...engineer_theme,
      spatial: { ...engineer_theme.spatial, neonGlow: glow },
    };
    expect(surfaceShadow(t)).toBe(glow);
  });
});
