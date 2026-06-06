import { z } from "zod";
import {
  AbsoluteFill,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { loadFont as loadInter } from "@remotion/google-fonts/Inter";
import { colors, easings, fonts, springs as springConf } from "../theme";

const { fontFamily: interFamily } = loadInter("normal", {
  weights: ["500", "600", "800"],
});

export const chapterCardSchema = z.object({
  label: z.string(),
});

export type ChapterCardProps = z.infer<typeof chapterCardSchema>;

// Lower-third PIP chip. Floats over the presenter; does not cover the frame.
//   Entrance: clip-path wipe from left + spring scale.
//   Body: dark surface chip with accent rule, large display label.
//   Exit: clip-path wipe to right + spring scale-down.
export const ChapterCard: React.FC<ChapterCardProps> = ({ label }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames, width: vw } = useVideoConfig();

  const enter = spring({
    frame,
    fps,
    config: springConf.snappy,
    durationInFrames: fps * 0.45,
  });
  const exitSpring = spring({
    frame: frame - (durationInFrames - fps * 0.4),
    fps,
    config: { damping: 18, stiffness: 200, mass: 0.5 },
    durationInFrames: fps * 0.35,
  });
  const exit = Math.min(1, Math.max(0, exitSpring));

  // Character stagger for the label
  const chars = label.split("");

  // Rule expansion under label
  const rule = spring({
    frame: frame - fps * 0.25,
    fps,
    config: springConf.crisp,
    durationInFrames: fps * 0.6,
  });

  // Entrance + exit wipes
  const enterWipe = (1 - enter) * 100;
  const exitWipe = exit * 100;
  const clip = `inset(0 ${exitWipe}% 0 ${enterWipe}%)`;

  const scale = 0.92 + 0.08 * enter * (1 - exit * 0.06);
  const opacity = enter * (1 - exit);

  // Chip geometry — anchored lower-left. Width grows with content up to ~half
  // the frame. Height auto-sizes for multi-line labels.
  const chipMaxW = Math.min(960, vw * 0.55);
  const chipLeft = 84;
  const chipBottom = 148;

  // Auto-shrink font + letterSpacing for long labels so they don't run off
  const isLong = label.length > 18;
  const labelFontSize = isLong ? 28 : 44;
  const labelLetterSpacing = isLong ? 2 : 4;
  const labelLineHeight = isLong ? 1.15 : 1.0;

  return (
    <AbsoluteFill style={{ backgroundColor: "transparent" }}>
      <div
        style={{
          position: "absolute",
          left: chipLeft,
          bottom: chipBottom,
          maxWidth: chipMaxW,
          width: "max-content",
          opacity,
          transform: `scale(${scale})`,
          transformOrigin: "left center",
          clipPath: clip,
          backgroundColor: colors.surface,
          borderLeft: `3px solid ${colors.accent}`,
          borderRadius: 8,
          padding: "20px 32px",
          boxSizing: "border-box",
          fontFamily: `${interFamily}, ${fonts.sans}`,
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          filter:
            "drop-shadow(0 18px 32px rgba(0,0,0,0.55)) drop-shadow(0 3px 6px rgba(0,0,0,0.6))",
        }}
      >
        {/* Small "chapter" eyebrow */}
        <div
          style={{
            fontSize: 14,
            color: colors.accent,
            letterSpacing: 4,
            fontWeight: 500,
            textTransform: "uppercase",
            marginBottom: 8,
          }}
        >
          Chapter
        </div>
        {/* Label with character stagger — wraps if too long */}
        <div
          style={{
            fontSize: labelFontSize,
            fontWeight: 800,
            letterSpacing: labelLetterSpacing,
            color: colors.fg,
            textTransform: "uppercase",
            lineHeight: labelLineHeight,
          }}
        >
          {chars.map((c, i) => {
            const charSpring = spring({
              frame: frame - i * 2 - 5,
              fps,
              config: springConf.snappy,
              durationInFrames: fps * 0.35,
            });
            return (
              <span
                key={i}
                style={{
                  display: "inline-block",
                  opacity: charSpring,
                  transform: `translateY(${(1 - charSpring) * 12}px)`,
                }}
              >
                {c === " " ? " " : c}
              </span>
            );
          })}
        </div>
        {/* Expanding rule under the label */}
        <div
          style={{
            marginTop: 10,
            width: 72 * rule,
            height: 2,
            backgroundColor: colors.accent,
          }}
        />
      </div>
    </AbsoluteFill>
  );
};
