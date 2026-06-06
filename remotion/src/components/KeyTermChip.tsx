import { z } from "zod";
import {
  AbsoluteFill,
  CalculateMetadataFunction,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { loadFont as loadInter } from "@remotion/google-fonts/Inter";
import { loadFont as loadJetBrainsMono } from "@remotion/google-fonts/JetBrainsMono";
import { colors, fonts, sizes, springs as springConf } from "../theme";

const { fontFamily: interFamily } = loadInter("normal", {
  weights: ["400", "500"],
});
const { fontFamily: monoFamily } = loadJetBrainsMono("normal", {
  weights: ["500", "600"],
});

export const keyTermChipSchema = z.object({
  term: z.string(),
  definition: z.string(),
  anchor: z
    .enum(["upper-right", "upper-left", "lower-right", "lower-left"])
    .optional()
    .default("upper-right"),
  durationSeconds: z.number().optional().default(4),
});

export type KeyTermChipProps = z.infer<typeof keyTermChipSchema>;

export const calcKeyTermChipMetadata: CalculateMetadataFunction<
  KeyTermChipProps
> = ({ props }) => {
  const fps = 30;
  return {
    durationInFrames: Math.max(1, Math.round((props.durationSeconds ?? 4) * fps)),
    defaultCodec: "prores",
    defaultVideoImageFormat: "png",
    defaultPixelFormat: "yuva444p10le",
    defaultProResProfile: "4444",
  };
};

export const KeyTermChip: React.FC<KeyTermChipProps> = ({
  term,
  definition,
  anchor = "upper-right",
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  // Entrance: spring drives scale + clip-path wipe
  const enter = spring({
    frame,
    fps,
    config: springConf.snappy,
    durationInFrames: fps * 0.5,
  });
  // Exit: separate spring (not just opacity)
  const exitSpring = spring({
    frame: frame - (durationInFrames - fps * 0.4),
    fps,
    config: { damping: 18, stiffness: 200, mass: 0.5 },
    durationInFrames: fps * 0.35,
  });
  const exit = Math.min(1, Math.max(0, exitSpring));

  const scale = interpolate(enter, [0, 1], [0.88, 1.0]) * interpolate(exit, [0, 1], [1, 0.92]);
  const opacity = Math.min(enter * 1.2, 1) * (1 - exit);

  // Clip-path wipe from left during entry, mirrored on exit
  const wipe = (1 - enter) * 100;
  const exitWipe = exit * 100;
  const clipPath = `inset(0 ${exitWipe}% 0 ${wipe}%)`;

  // Term character-by-character reveal (typewriter, NOT opacity per char)
  // Reveal one character every ~1.5 frames after the wipe is mostly done.
  const charsToShow = Math.max(
    0,
    Math.floor((frame - fps * 0.25) / 1.5),
  );
  const visibleTerm = term.slice(0, Math.min(term.length, charsToShow));
  // Definition fades in as a block after term is fully revealed.
  const termRevealedAt = term.length * 1.5 + fps * 0.25;
  const defIn = spring({
    frame: frame - termRevealedAt,
    fps,
    config: springConf.subtle,
    durationInFrames: fps * 0.4,
  });

  // Blinking caret while term is typing
  const caretVisible =
    charsToShow < term.length && Math.floor(frame / 8) % 2 === 0;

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
          transform: `scale(${scale})`,
          transformOrigin: isRight ? "right top" : "left top",
          opacity,
          clipPath,
          backgroundColor: colors.surface,
          borderLeft: `2px solid ${colors.accent}`,
          borderRadius: 8,
          padding: "22px 28px",
          minWidth: 360,
          maxWidth: 720,
          width: "max-content",
          fontFamily: `${interFamily}, ${fonts.sans}`,
          // Drop shadow that casts on video below
          filter: "drop-shadow(0 16px 30px rgba(0, 0, 0, 0.55)) drop-shadow(0 2px 4px rgba(0, 0, 0, 0.6))",
        }}
      >
        <div
          style={{
            fontFamily: `${monoFamily}, ${fonts.mono}`,
            fontSize: sizes.monoChip,
            fontWeight: 600,
            color: colors.fg,
            marginBottom: 10,
            letterSpacing: 0,
            whiteSpace: "nowrap",
          }}
        >
          {visibleTerm}
          {caretVisible ? (
            <span
              style={{
                display: "inline-block",
                width: 9,
                height: sizes.monoChip,
                marginLeft: 2,
                backgroundColor: colors.accent,
                verticalAlign: "text-top",
              }}
            />
          ) : null}
        </div>
        <div
          style={{
            fontSize: 18,
            lineHeight: 1.4,
            fontWeight: 400,
            color: colors.fgMuted,
            opacity: defIn,
            transform: `translateY(${(1 - defIn) * 6}px)`,
          }}
        >
          {definition}
        </div>
      </div>
    </AbsoluteFill>
  );
};
