import React from "react";
import { Composition, Folder } from "remotion";
import { z } from "zod";
import {
  EpisodeTitle,
  episodeTitleSchema,
  calcEpisodeTitleMetadata,
} from "./components/EpisodeTitle";
import {
  KeyTermChip,
  keyTermChipSchema,
  calcKeyTermChipMetadata,
} from "./components/KeyTermChip";
import {
  WhiteboardChip,
  whiteboardChipSchema,
  calcWhiteboardChipMetadata,
} from "./components/WhiteboardChip";
import { TitleCollision, titleCollisionSchema } from "./components/TitleCollision";
import { ChapterCard, chapterCardSchema } from "./components/ChapterCard";
import { EpisodeOverlays } from "./EpisodeOverlays";
import { episodeConfigSchema, type EpisodeConfig } from "./episode-config-schema";
import { KitPreview } from "./kit/KitPreview";
import { themeList, DEFAULT_THEME_ID } from "./themes/registry";
import { videoThemeSchema, themeIdEnum } from "./themes/schema";

const FPS = 30;

// Literal fallback resolution. The real resolution flows in per-render via
// props.resolution (visualize_episode.py reads render.resolution from
// pipeline.config.json and inlines it into --props) and is applied through each
// composition's calculateMetadata below. Kept as a literal — NOT read from
// pipeline.config.json via node:fs — because a `node:` import cannot resolve in
// Remotion's browser bundle (UnhandledSchemeError) and breaks the whole entry.
const FALLBACK_RES = { width: 1080, height: 1920 } as const;

// Per-render resolution carried on input props for the standalone compositions.
type ResolutionProps = { resolution?: { width: number; height: number } };

const resolveRes = (props: unknown): { width: number; height: number } => {
  const r = (props as ResolutionProps)?.resolution;
  return {
    width: r?.width ?? FALLBACK_RES.width,
    height: r?.height ?? FALLBACK_RES.height,
  };
};

// EXACT PROP CONTRACT — theme-aware + per-render resolution. Remotion expects
// Record<string, unknown>; themeId/theme select the look (resolved inside
// EpisodeOverlays), resolution drives the canvas via calculateMetadata.
const episodeOverlaysPropsSchema = z.object({
  config: episodeConfigSchema,
  themeId: themeIdEnum.optional(),
  theme: videoThemeSchema.optional(),
  resolution: z
    .object({ width: z.number(), height: z.number() })
    .optional(),
});

// Stub config used for Studio preview when the calling render doesn't pass one.
const STUB_CONFIG: EpisodeConfig = {
  episode: "preview",
  variant: "main",
  duration_seconds: 30,
  fps: FPS,
  texture: false,
  title: {
    start: 0,
    duration: 14,
    series: "THE SERIES",
    episode: "E01",
    title: "Sample Episode",
  },
};

export const Root = () => {
  return (
    <>
      {/* Generic data-driven master composition. Props.config is the parsed
          renders/{episode}/animations-{variant}.json — visualize_episode.py
          inlines it via --props at render time. */}
      <Composition
        id="EpisodeOverlays"
        component={EpisodeOverlays as unknown as React.FC<Record<string, unknown>>}
        durationInFrames={Math.round(60 * FPS)}
        fps={FPS}
        schema={episodeOverlaysPropsSchema}
        calculateMetadata={({ props }) => {
          const cfg = props.config;
          const f = cfg?.fps ?? FPS;
          const duration = cfg?.duration_seconds ?? 60;
          const { width, height } = resolveRes(props);
          return {
            width,
            height,
            durationInFrames: Math.max(1, Math.round(duration * f)),
            fps: f,
            defaultCodec: "prores" as const,
            defaultVideoImageFormat: "png" as const,
            defaultPixelFormat: "yuva444p10le" as const,
            defaultProResProfile: "4444" as const,
          };
        }}
        defaultProps={{ config: STUB_CONFIG, themeId: DEFAULT_THEME_ID }}
      />

      {/* Standalone component compositions — kept for Studio preview and stills. */}
      <Composition
        id="TitleCollision"
        component={TitleCollision}
        durationInFrames={Math.round(14 * FPS)}
        fps={FPS}
        schema={titleCollisionSchema}
        calculateMetadata={({ props }) => resolveRes(props)}
        defaultProps={{
          series: "THE SERIES",
          episode: "E01",
          title: "Sample Episode",
        }}
      />
      <Composition
        id="ChapterCard"
        component={ChapterCard}
        durationInFrames={Math.round(3.5 * FPS)}
        fps={FPS}
        schema={chapterCardSchema}
        calculateMetadata={({ props }) => resolveRes(props)}
        defaultProps={{ label: "THE IDEA" }}
      />
      <Composition
        id="KeyTermChip"
        component={KeyTermChip}
        durationInFrames={Math.round(4 * FPS)}
        fps={FPS}
        schema={keyTermChipSchema}
        calculateMetadata={async (ctx) => ({
          ...(await calcKeyTermChipMetadata(ctx)),
          ...resolveRes(ctx.props),
        })}
        defaultProps={{
          term: "example",
          definition: "a one-line definition of the term goes here.",
          anchor: "upper-right" as const,
          durationSeconds: 4,
        }}
      />

      {/* Kept for future episodes */}
      <Composition
        id="EpisodeTitle"
        component={EpisodeTitle}
        durationInFrames={Math.round(4.5 * FPS)}
        fps={FPS}
        schema={episodeTitleSchema}
        calculateMetadata={async (ctx) => ({
          ...(await calcEpisodeTitleMetadata(ctx)),
          ...resolveRes(ctx.props),
        })}
        defaultProps={{
          series: "THE SERIES",
          episode: "E01",
          title: "Sample Episode",
          durationSeconds: 3.5,
        }}
      />
      <Composition
        id="WhiteboardChip"
        component={WhiteboardChip}
        durationInFrames={Math.round(5 * FPS)}
        fps={FPS}
        schema={whiteboardChipSchema}
        calculateMetadata={async (ctx) => ({
          ...(await calcWhiteboardChipMetadata(ctx)),
          ...resolveRes(ctx.props),
        })}
        defaultProps={{
          term: "example",
          note: "A short whiteboard note goes here.",
          anchorX: 700,
          anchorY: 460,
          width: 560,
          height: 190,
          arrowFrom: "left" as const,
          durationSeconds: 5,
        }}
      />

      {/* ── Design layer (kit) — folded in from the former kit-index entry ──
          SURFACE 1 — canonical parameterized composition. Drive it with
          --props '{"themeId":"blade_runner"}' or inline '{"theme":{...}}';
          videoThemeSchema validates inline theme JSON at the boundary. Authored
          PORTRAIT (1080x1920); theme reaches the kit via input props ->
          ThemeProvider, never a static theme import. */}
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
