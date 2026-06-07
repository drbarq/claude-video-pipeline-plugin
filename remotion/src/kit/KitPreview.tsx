import React from "react";
import { AbsoluteFill, Sequence, staticFile } from "remotion";
import { ThemeProvider } from "../themes/context";
import {
  getTheme,
  DEFAULT_THEME_ID,
  type ThemeId,
} from "../themes/registry";
import type { VideoTheme } from "../themes/types";
import type { VideoThemeInput } from "../themes/schema";
import { Backdrop } from "./Backdrop";
import { TitleCard } from "./TitleCard";
import { MediaFrame } from "./MediaFrame";
import { KeyTermChip } from "./KeyTermChip";
import { TextOverlay } from "./TextOverlay";
import { LowerThird } from "./LowerThird";
import { StepBadge } from "./StepBadge";
import { previewData } from "./preview-data";

interface KitPreviewProps {
  // Inline theme JSON (the per-episode "theme is data" path). Validated at the
  // --props boundary by videoThemeSchema in Root.
  theme?: VideoThemeInput;
  // Preset id lookup.
  themeId?: ThemeId;
}

// Single parameterized preview composition — the render-path proof. One render
// exercises the whole kit under whatever theme the props select. A {} or partial
// props object degrades to the engineer default, never crashes.
//
// resolveTheme precedence:
//   (1) props.theme  — inline JSON VideoTheme (validated upstream)
//   (2) props.themeId — preset lookup
//   (3) engineer default
const resolveTheme = (props: KitPreviewProps): VideoTheme => {
  if (props.theme) return props.theme as VideoTheme;
  return getTheme(props.themeId ?? DEFAULT_THEME_ID);
};

export const KitPreview: React.FC<KitPreviewProps> = (props) => {
  const theme = resolveTheme(props);

  return (
    <ThemeProvider theme={theme}>
      <AbsoluteFill>
        {/* Footage stand-in base layer so transparent overlays read in Studio. */}
        <Backdrop />

        {/* Each Sequence resets the local frame to 0 so the enter springs fire
            per stage. */}
        <Sequence from={0} durationInFrames={110}>
          <TitleCard
            eyebrow={previewData.title.eyebrow}
            title={previewData.title.title}
          />
        </Sequence>

        <Sequence from={110} durationInFrames={120}>
          <MediaFrame
            src={staticFile(previewData.media.landscape)}
            aspectRatio="landscape"
          />
        </Sequence>

        <Sequence from={230} durationInFrames={130}>
          <KeyTermChip
            term={previewData.keyTerm.term}
            definition={previewData.keyTerm.definition}
          />
        </Sequence>

        <Sequence from={360} durationInFrames={90}>
          <TextOverlay
            text={previewData.text.text}
            attribution={previewData.text.attribution}
          />
        </Sequence>

        <Sequence from={450} durationInFrames={90}>
          <LowerThird
            title={previewData.lowerThird.title}
            handle={previewData.lowerThird.handle}
          />
          <StepBadge step={previewData.step.step} label={previewData.step.label} />
        </Sequence>
      </AbsoluteFill>
    </ThemeProvider>
  );
};
