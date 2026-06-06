import { z } from "zod";
import {
  AbsoluteFill,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { loadFont as loadInter } from "@remotion/google-fonts/Inter";
import { loadFont as loadJetBrainsMono } from "@remotion/google-fonts/JetBrainsMono";
import { colors, easings, fonts } from "../theme";

const { fontFamily: interFamily } = loadInter("normal", {
  weights: ["400", "500"],
});
const { fontFamily: monoFamily } = loadJetBrainsMono("normal", {
  weights: ["500"],
});

export const episodeRefArrowSchema = z.object({
  episode: z.string(),
  label: z.string(),
  anchor: z
    .enum(["lower-right", "lower-left", "upper-right", "upper-left"])
    .optional()
    .default("lower-right"),
});

export type EpisodeRefArrowProps = z.infer<typeof episodeRefArrowSchema>;

export const EpisodeRefArrow: React.FC<EpisodeRefArrowProps> = ({
  episode,
  label,
  anchor = "lower-right",
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  const fadeIn = interpolate(frame, [0, fps * 0.3], [0, 1], {
    easing: easings.enter,
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const fadeOut = interpolate(
    frame,
    [durationInFrames - fps * 0.3, durationInFrames],
    [1, 0],
    {
      easing: easings.exit,
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    },
  );
  const opacity = Math.min(fadeIn, fadeOut);

  // Arrow draws over 300ms after chip lands
  const arrow = interpolate(frame, [fps * 0.15, fps * 0.45], [0, 1], {
    easing: easings.draw,
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const isTop = anchor.startsWith("upper");
  const isRight = anchor.endsWith("right");

  return (
    <AbsoluteFill style={{ backgroundColor: "transparent" }}>
      <div
        style={{
          position: "absolute",
          top: isTop ? 72 : undefined,
          bottom: isTop ? undefined : 72,
          right: isRight ? 72 : undefined,
          left: isRight ? undefined : 72,
          opacity,
          backgroundColor: colors.surface,
          borderLeft: `2px solid ${colors.accent}`,
          borderRadius: 6,
          padding: "14px 20px",
          fontFamily: `${interFamily}, ${fonts.sans}`,
          display: "flex",
          alignItems: "center",
          gap: 14,
          boxShadow: "0 14px 32px rgba(0, 0, 0, 0.4)",
        }}
      >
        <div
          style={{
            fontFamily: `${monoFamily}, ${fonts.mono}`,
            fontSize: 18,
            color: colors.accent,
            fontWeight: 500,
          }}
        >
          {episode}
        </div>
        <div
          style={{
            width: 1,
            height: 18,
            backgroundColor: colors.border,
          }}
        />
        <div
          style={{
            fontSize: 16,
            color: colors.fg,
            fontWeight: 400,
          }}
        >
          {label}
        </div>
        {/* Drawn arrow: a small diagonal line + arrowhead */}
        <svg
          width="32"
          height="14"
          viewBox="0 0 32 14"
          style={{ marginLeft: 4 }}
        >
          <path
            d="M 2 10 L 28 2"
            stroke={colors.accent}
            strokeWidth="2"
            strokeLinecap="round"
            pathLength={1}
            strokeDasharray={`${arrow} 1`}
          />
          <path
            d="M 28 2 L 22 2 M 28 2 L 28 8"
            stroke={colors.accent}
            strokeWidth="2"
            strokeLinecap="round"
            opacity={Math.max(0, (arrow - 0.7) / 0.3)}
          />
        </svg>
      </div>
    </AbsoluteFill>
  );
};
