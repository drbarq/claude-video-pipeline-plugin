import { AbsoluteFill, Sequence } from "remotion";
import { TextureLayer } from "./components/TextureLayer";
import { ChapterCard } from "./components/ChapterCard";
import { KeyTermChip } from "./components/KeyTermChip";
import { PermissionLadder } from "./components/PermissionLadder";
import { TitleCollision } from "./components/TitleCollision";
import { Schematic } from "./components/Schematic";
import { NetworkClosure } from "./components/NetworkClosure";
import { PermissionDialogTakeover } from "./components/PermissionDialogTakeover";
import { PromptUnderline } from "./components/PromptUnderline";
import { FloatingImage } from "./components/FloatingImage";
import { FloatingVideo } from "./components/FloatingVideo";
import { NameCard } from "./components/NameCard";
import type { EpisodeConfig } from "./episode-config-schema";

const FPS_DEFAULT = 30;

interface EpisodeOverlaysProps {
  config: EpisodeConfig;
}

// Generic episode overlay master composition. Reads a config object
// (parsed from renders/{episode}/animations-{variant}.json) and walks it,
// rendering only the sections that are present.
export const EpisodeOverlays: React.FC<EpisodeOverlaysProps> = ({ config }) => {
  const fps = config.fps ?? FPS_DEFAULT;
  const sec = (s: number) => Math.round(s * fps);

  // Sledgehammer windows / chip-fire seconds — fall back to deriving from
  // sections if the author didn't specify explicit windows.
  const sledgehammerWindows =
    config.sledgehammer_windows ??
    deriveSledgehammerWindows(config);
  const chipFireSeconds =
    config.chip_fire_seconds ?? deriveChipFireSeconds(config);

  return (
    <AbsoluteFill style={{ backgroundColor: "transparent" }}>
      {/* Title chip */}
      {config.title ? (
        <Sequence
          from={sec(config.title.start)}
          durationInFrames={sec(config.title.duration)}
          layout="none"
        >
          <TitleCollision
            series={config.title.series}
            episode={config.title.episode}
            title={config.title.title}
          />
        </Sequence>
      ) : null}

      {/* Permission ladder */}
      {config.ladder ? (
        <Sequence
          from={sec(config.ladder.start)}
          durationInFrames={sec(config.ladder.duration)}
          layout="none"
        >
          <PermissionLadder
            rungs={config.ladder.rungs}
            caption={config.ladder.caption}
          />
        </Sequence>
      ) : null}

      {/* Schematic side panel */}
      {config.schematic ? (
        <Sequence
          from={sec(config.schematic.start)}
          durationInFrames={sec(config.schematic.duration)}
          layout="none"
        >
          <Schematic />
        </Sequence>
      ) : null}

      {/* Chapter cards */}
      {(config.chapters ?? []).map((ch, i) => (
        <Sequence
          key={`chapter-${i}`}
          from={sec(ch.start)}
          durationInFrames={sec(ch.duration)}
          layout="none"
        >
          <ChapterCard label={ch.label} />
        </Sequence>
      ))}

      {/* Key term chips */}
      {(config.key_terms ?? []).map((kt, i) => (
        <Sequence
          key={`keyterm-${i}`}
          from={sec(kt.start)}
          durationInFrames={sec(kt.duration)}
          layout="none"
        >
          <KeyTermChip
            term={kt.term}
            definition={kt.definition}
            anchor={kt.anchor}
            durationSeconds={kt.duration}
          />
        </Sequence>
      ))}

      {/* Prompt underline */}
      {config.prompt_underline ? (
        <Sequence
          from={sec(config.prompt_underline.start)}
          durationInFrames={sec(config.prompt_underline.duration)}
          layout="none"
        >
          <PromptUnderline
            x={config.prompt_underline.x}
            y={config.prompt_underline.y}
            width={config.prompt_underline.width}
          />
        </Sequence>
      ) : null}

      {/* Permission dialog */}
      {config.permission_dialog ? (
        <Sequence
          from={sec(config.permission_dialog.start)}
          durationInFrames={sec(config.permission_dialog.duration)}
          layout="none"
        >
          <PermissionDialogTakeover subject={config.permission_dialog.subject} />
        </Sequence>
      ) : null}

      {/* Network closure */}
      {config.network_closure ? (
        <Sequence
          from={sec(config.network_closure.start)}
          durationInFrames={sec(config.network_closure.duration)}
          layout="none"
        >
          <NetworkClosure satellites={config.network_closure.satellites} />
        </Sequence>
      ) : null}

      {/* Floating image (diagram / cheat-sheet visual) */}
      {config.floating_image ? (
        <Sequence
          from={sec(config.floating_image.start)}
          durationInFrames={sec(config.floating_image.duration)}
          layout="none"
        >
          <FloatingImage
            src={config.floating_image.src}
            widthPct={config.floating_image.width_pct}
            anchor={config.floating_image.anchor}
            durationSeconds={config.floating_image.duration}
          />
        </Sequence>
      ) : null}

      {/* Floating images — array form for episodes with multiple overlays */}
      {(config.floating_images ?? []).map((fi, i) => (
        <Sequence
          key={`floating-image-${i}`}
          from={sec(fi.start)}
          durationInFrames={sec(fi.duration)}
          layout="none"
        >
          <FloatingImage
            src={fi.src}
            widthPct={fi.width_pct}
            anchor={fi.anchor}
            durationSeconds={fi.duration}
          />
        </Sequence>
      ))}

      {/* Floating video — single B-roll takeover */}
      {config.floating_video ? (
        <Sequence
          from={sec(config.floating_video.start)}
          durationInFrames={sec(config.floating_video.duration)}
          layout="none"
        >
          <FloatingVideo
            src={config.floating_video.src}
            widthPct={config.floating_video.width_pct}
            anchor={config.floating_video.anchor}
            durationSeconds={config.floating_video.duration}
            muted={config.floating_video.muted}
            holdSeconds={config.floating_video.hold_seconds}
            sourceDurationSeconds={config.floating_video.source_duration_seconds}
          />
        </Sequence>
      ) : null}

      {/* Floating videos — array form */}
      {(config.floating_videos ?? []).map((fv, i) => (
        <Sequence
          key={`floating-video-${i}`}
          from={sec(fv.start)}
          durationInFrames={sec(fv.duration)}
          layout="none"
        >
          <FloatingVideo
            src={fv.src}
            widthPct={fv.width_pct}
            anchor={fv.anchor}
            durationSeconds={fv.duration}
            muted={fv.muted}
            holdSeconds={fv.hold_seconds}
            sourceDurationSeconds={fv.source_duration_seconds}
          />
        </Sequence>
      ))}

      {/* Name card — intro identity panel */}
      {config.name_card ? (
        <Sequence
          from={sec(config.name_card.start)}
          durationInFrames={sec(config.name_card.duration)}
          layout="none"
        >
          <NameCard
            name={config.name_card.name}
            title={config.name_card.title}
            website={config.name_card.website}
            tiktok={config.name_card.tiktok}
            github={config.name_card.github}
            linkedin={config.name_card.linkedin}
            durationSeconds={config.name_card.duration}
          />
        </Sequence>
      ) : null}

      {/* Texture layer always on top */}
      <TextureLayer
        sledgehammerWindows={sledgehammerWindows.map((w) => ({
          from: sec(w.from),
          to: sec(w.to),
        }))}
        chipFireFrames={chipFireSeconds.map((s) => sec(s))}
      />
    </AbsoluteFill>
  );
};

// Derive sledgehammer windows from emphasis sections (title chip parking,
// schematic panel, permission dialog). Used when author hasn't explicitly
// listed sledgehammer_windows.
function deriveSledgehammerWindows(config: EpisodeConfig) {
  const windows: { from: number; to: number }[] = [];
  if (config.title) {
    windows.push({
      from: config.title.start,
      to: config.title.start + Math.min(8, config.title.duration),
    });
  }
  if (config.schematic) {
    windows.push({
      from: config.schematic.start,
      to: config.schematic.start + config.schematic.duration,
    });
  }
  if (config.permission_dialog) {
    windows.push({
      from: config.permission_dialog.start,
      to: config.permission_dialog.start + config.permission_dialog.duration,
    });
  }
  if (config.floating_image) {
    windows.push({
      from: config.floating_image.start,
      to: config.floating_image.start + config.floating_image.duration,
    });
  }
  (config.floating_images ?? []).forEach((fi) => {
    windows.push({ from: fi.start, to: fi.start + fi.duration });
  });
  if (config.floating_video) {
    windows.push({
      from: config.floating_video.start,
      to: config.floating_video.start + config.floating_video.duration,
    });
  }
  (config.floating_videos ?? []).forEach((fv) => {
    windows.push({ from: fv.start, to: fv.start + fv.duration });
  });
  return windows;
}

function deriveChipFireSeconds(config: EpisodeConfig): number[] {
  const seconds: number[] = [];
  if (config.title) seconds.push(config.title.start);
  if (config.ladder) seconds.push(config.ladder.start);
  (config.key_terms ?? []).forEach((kt) => seconds.push(kt.start));
  return seconds;
}
