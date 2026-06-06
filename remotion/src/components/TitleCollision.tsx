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

export const titleCollisionSchema = z.object({
  series: z.string(),
  episode: z.string(),
  title: z.string(),
});

export type TitleCollisionProps = z.infer<typeof titleCollisionSchema>;

// PIP version: docked title chip from the start (no big-plate phase).
// Enters with per-character stagger + clip-path wipe. Persists.
// The presenter is never obscured.
export const TitleCollision: React.FC<TitleCollisionProps> = ({
  series,
  episode,
  title,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames, width: vw } = useVideoConfig();

  // Chip entrance
  const enter = spring({
    frame,
    fps,
    config: springConf.crisp,
    durationInFrames: fps * 0.55,
  });
  // Exit at the end
  const exitSpring = spring({
    frame: frame - (durationInFrames - fps * 0.5),
    fps,
    config: { damping: 18, stiffness: 200, mass: 0.5 },
    durationInFrames: fps * 0.4,
  });
  const exit = Math.min(1, Math.max(0, exitSpring));

  // Final fade just in case
  const fadeOut = interpolate(frame, [fps * 13.0, fps * 13.6], [1, 0], {
    easing: easings.exit,
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const opacity = enter * (1 - exit) * fadeOut;
  const scale = 0.92 + 0.08 * enter * (1 - exit * 0.06);

  const enterWipe = (1 - enter) * 100;
  const exitWipe = exit * 100;
  const clip = `inset(0 ${exitWipe}% 0 ${enterWipe}%)`;

  // Geometry — upper-right corner chip, big-ish but not screen-filling
  const chipW = 540;
  const chipH = 88;
  const chipRight = 84;
  const chipTop = 80;

  const titleChars = `${episode} · ${title.toUpperCase()}`.split("");

  return (
    <AbsoluteFill
      style={{
        pointerEvents: "none",
        backgroundColor: "transparent",
      }}
    >
      <div
        style={{
          position: "absolute",
          right: chipRight,
          top: chipTop,
          width: chipW,
          height: chipH,
          opacity,
          transform: `scale(${scale})`,
          transformOrigin: "right top",
          clipPath: clip,
          backgroundColor: colors.surface,
          borderLeft: `2px solid ${colors.accent}`,
          borderRadius: 8,
          padding: "16px 28px",
          boxSizing: "border-box",
          fontFamily: `${interFamily}, ${fonts.sans}`,
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          filter:
            "drop-shadow(0 18px 36px rgba(0,0,0,0.55)) drop-shadow(0 3px 6px rgba(0,0,0,0.6))",
        }}
      >
        {/* Eyebrow row */}
        <div
          style={{
            fontSize: 12,
            color: colors.accent,
            letterSpacing: 4,
            fontWeight: 500,
            textTransform: "uppercase",
            marginBottom: 6,
          }}
        >
          {series}
        </div>
        {/* Title with stagger */}
        <div
          style={{
            fontSize: 28,
            fontWeight: 800,
            letterSpacing: 2,
            color: colors.fg,
            lineHeight: 1.0,
            whiteSpace: "nowrap",
          }}
        >
          {titleChars.map((c, i) => {
            const cs = spring({
              frame: frame - i * 1.5 - 4,
              fps,
              config: springConf.snappy,
              durationInFrames: fps * 0.35,
            });
            return (
              <span
                key={i}
                style={{
                  display: "inline-block",
                  opacity: cs,
                  transform: `translateY(${(1 - cs) * 10}px)`,
                }}
              >
                {c === " " ? " " : c}
              </span>
            );
          })}
        </div>
      </div>
    </AbsoluteFill>
  );
};
