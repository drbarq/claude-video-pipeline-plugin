import { Composition, Folder } from "remotion";
import { z } from "zod";
import { KitPreview } from "./KitPreview";
import { themeList, DEFAULT_THEME_ID } from "../themes/registry";
import { videoThemeSchema, themeIdEnum } from "../themes/schema";

/**
 * Standalone root for the remstyle design layer (PR #1).
 *
 * Deliberately SEPARATE from src/Root.tsx (the episode path). Root.tsx reads
 * pipeline.config.json via node:fs at module top level, which cannot resolve in
 * a browser bundle (UnhandledSchemeError) — a pre-existing issue tracked for
 * PR #2 (move resolution into calculateMetadata). Registering the kit here keeps
 * its module graph free of node:fs so it bundles cleanly with no webpack
 * overrides, and leaves the episode path's Root.tsx/remotion.config.ts untouched.
 *
 * Entry: src/kit-index.ts. Run with:
 *   npx remotion studio src/kit-index.ts
 *   npx remotion still  src/kit-index.ts KitPreview out.png --props '{"themeId":"blade_runner"}'
 *
 * Kit comps are authored PORTRAIT (1080x1920). Theme reaches the kit via input
 * props -> ThemeProvider (never a static theme import in the render components).
 */
export const KitRoot: React.FC = () => {
  return (
    <>
      {/* SURFACE 1 — canonical parameterized composition. Drive it with
          --props '{"themeId":"blade_runner"}' or inline '{"theme":{...}}';
          videoThemeSchema validates inline theme JSON at the boundary. */}
      <Composition
        id="KitPreview"
        component={KitPreview}
        durationInFrames={540}
        fps={30}
        width={1080}
        height={1920}
        schema={z.object({
          themeId: themeIdEnum.optional(),
          theme: videoThemeSchema.optional(),
        })}
        defaultProps={{ themeId: DEFAULT_THEME_ID }}
      />

      {/* SURFACE 2 — Studio contact sheet: same component, one fixed themeId per
          entry, so every theme is scrubbable side-by-side. Ids are slugged
          (underscores -> dashes) per the Remotion id charset rule. */}
      <Folder name="kit-themes">
        {themeList.map(({ id }) => (
          <Composition
            key={id}
            id={`Kit-${id.replace(/_/g, "-")}`}
            component={KitPreview}
            durationInFrames={540}
            fps={30}
            width={1080}
            height={1920}
            defaultProps={{ themeId: id }}
          />
        ))}
      </Folder>
    </>
  );
};
