import { Composition } from "remotion";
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
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const FPS = 30;

// Resolution comes from pipeline.config.json (render.resolution) at the project
// root so overlay compositions match the source video's aspect ratio without
// editing this file. Falls back to 1920x1080 if the config is absent/unreadable.
// NOTE: switching aspect ratio (e.g. to 1080x1920 vertical) also means re-checking
// each overlay component's anchor positions — see PORTING.md.
function loadResolution(): { width: number; height: number } {
  for (const rel of ["../pipeline.config.json", "../../pipeline.config.json"]) {
    try {
      const cfg = JSON.parse(readFileSync(resolve(process.cwd(), rel), "utf8"));
      const r = cfg?.render?.resolution;
      if (r?.width && r?.height) return { width: r.width, height: r.height };
    } catch {
      // try next candidate
    }
  }
  return { width: 1920, height: 1080 };
}

const { width: WIDTH, height: HEIGHT } = loadResolution();

// Composition prop wrapper — Remotion expects Record<string, unknown>.
const episodeOverlaysPropsSchema = z.object({
  config: episodeConfigSchema,
});

// Stub config used for Studio preview when the calling render doesn't pass one.
const STUB_CONFIG: EpisodeConfig = {
  episode: "preview",
  variant: "main",
  duration_seconds: 30,
  fps: FPS,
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
        width={WIDTH}
        height={HEIGHT}
        schema={episodeOverlaysPropsSchema}
        calculateMetadata={({ props }) => {
          const cfg = props.config;
          const f = cfg?.fps ?? FPS;
          const duration = cfg?.duration_seconds ?? 60;
          return {
            durationInFrames: Math.max(1, Math.round(duration * f)),
            fps: f,
            defaultCodec: "prores" as const,
            defaultVideoImageFormat: "png" as const,
            defaultPixelFormat: "yuva444p10le" as const,
            defaultProResProfile: "4444" as const,
          };
        }}
        defaultProps={{ config: STUB_CONFIG }}
      />

      {/* Standalone component compositions — kept for Studio preview and stills. */}
      <Composition
        id="TitleCollision"
        component={TitleCollision}
        durationInFrames={Math.round(14 * FPS)}
        fps={FPS}
        width={WIDTH}
        height={HEIGHT}
        schema={titleCollisionSchema}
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
        width={WIDTH}
        height={HEIGHT}
        schema={chapterCardSchema}
        defaultProps={{ label: "THE IDEA" }}
      />
      <Composition
        id="KeyTermChip"
        component={KeyTermChip}
        durationInFrames={Math.round(4 * FPS)}
        fps={FPS}
        width={WIDTH}
        height={HEIGHT}
        schema={keyTermChipSchema}
        calculateMetadata={calcKeyTermChipMetadata}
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
        width={WIDTH}
        height={HEIGHT}
        schema={episodeTitleSchema}
        calculateMetadata={calcEpisodeTitleMetadata}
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
        width={WIDTH}
        height={HEIGHT}
        schema={whiteboardChipSchema}
        calculateMetadata={calcWhiteboardChipMetadata}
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
    </>
  );
};
