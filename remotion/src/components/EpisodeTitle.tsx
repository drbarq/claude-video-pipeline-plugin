import { z } from "zod";
import {
  AbsoluteFill,
  CalculateMetadataFunction,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { loadFont as loadInter } from "@remotion/google-fonts/Inter";
import { colors, easings, fonts, sizes } from "../theme";

const { fontFamily: interFamily } = loadInter("normal", {
  weights: ["400", "500", "600"],
});

export const episodeTitleSchema = z.object({
  series: z.string(),
  episode: z.string(),
  title: z.string(),
  durationSeconds: z.number().optional().default(3.5),
});

export type EpisodeTitleProps = z.infer<typeof episodeTitleSchema>;

export const calcEpisodeTitleMetadata: CalculateMetadataFunction<
  EpisodeTitleProps
> = ({ props }) => {
  const fps = 30;
  return {
    durationInFrames: Math.max(1, Math.round((props.durationSeconds ?? 3.5) * fps)),
    defaultCodec: "h264",
    defaultVideoImageFormat: "jpeg",
    defaultPixelFormat: "yuv420p",
  };
};

export const EpisodeTitle: React.FC<EpisodeTitleProps> = ({
  series,
  episode,
  title,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  const enterDur = fps * 0.6;
  const exitStart = durationInFrames - fps * 0.6;

  const fadeIn = interpolate(frame, [0, enterDur], [0, 1], {
    easing: easings.enter,
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const fadeOut = interpolate(frame, [exitStart, durationInFrames], [1, 0], {
    easing: easings.exit,
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const opacity = Math.min(fadeIn, fadeOut);

  const titleRise = interpolate(frame, [fps * 0.2, fps * 0.85], [12, 0], {
    easing: easings.enter,
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const ruleIn = interpolate(frame, [fps * 0.45, fps * 0.95], [0, 1], {
    easing: easings.enter,
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <AbsoluteFill
      style={{
        backgroundColor: colors.bg,
        opacity,
        fontFamily: `${interFamily}, ${fonts.sans}`,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        flexDirection: "column",
      }}
    >
      <div
        style={{
          color: colors.fgMuted,
          fontSize: sizes.caption,
          letterSpacing: 4,
          fontWeight: 500,
          textTransform: "uppercase",
          marginBottom: 18,
        }}
      >
        {series} · {episode}
      </div>
      <div
        style={{
          color: colors.fg,
          fontSize: sizes.hero,
          fontWeight: 600,
          letterSpacing: -1,
          transform: `translateY(${titleRise}px)`,
        }}
      >
        {title}
      </div>
      <div
        style={{
          width: 56 * ruleIn,
          height: 2,
          backgroundColor: colors.accent,
          marginTop: 28,
          transformOrigin: "left",
        }}
      />
    </AbsoluteFill>
  );
};
