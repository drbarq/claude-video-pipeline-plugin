import { describe, it, expect } from "vitest";
import { videoThemeSchema } from "../schema";
import {
  themes,
  themeList,
  DEFAULT_THEME_ID,
  getTheme,
  type ThemeId,
} from "../registry";

const allIds = Object.keys(themes) as ThemeId[];

describe("videoThemeSchema parses every preset", () => {
  it.each(allIds)("%s parses cleanly", (id) => {
    expect(() => videoThemeSchema.parse(themes[id])).not.toThrow();
  });
});

describe("ThemeId slugs are Remotion-id-safe", () => {
  it.each(allIds)("%s slug matches the id charset", (id) => {
    const slug = id.replace(/_/g, "-");
    expect(slug).toMatch(/^[A-Za-z0-9-]+$/);
  });
});

describe("default theme", () => {
  it("is engineer", () => {
    expect(DEFAULT_THEME_ID).toBe("engineer");
  });

  it("uses the Geist sans font", () => {
    expect(getTheme(DEFAULT_THEME_ID).typography.sans).toBe("Geist");
  });

  it("leads the themeList", () => {
    expect(themeList[0].id).toBe("engineer");
  });
});
