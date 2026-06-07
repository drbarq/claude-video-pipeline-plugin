import {
  AbsoluteFill,
  OffthreadVideo,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { easings } from "../theme";
import { useTheme, useFonts } from "../themes/context";
import { onBg } from "../themes/contrast";

// Source video frame rate (the staged source.mp4 is 23.976fps).
const SOURCE_FPS = 23.976;

// no tint token in VideoTheme; static grade tints for the firewall columns.
const COOL_TINT = "rgba(120, 180, 220, 0.22)";
const WARM_TINT = "rgba(220, 160, 80, 0.22)";

export interface TriColumnGradeProps {
  // Source video start time in seconds — the moment in the source where
  // the firewall window begins (so OffthreadVideo plays the same content
  // we're "replacing" with our graded version).
  sourceStartSeconds: number;
}

// Sledgehammer 3: The Firewall.
//   The presenter's A-roll split into three columns of the SAME camera feed at the
//   SAME timestamp, color-graded differently. Left = cool/PERSONAL, center
//   = clean, right = warm/WORK. Hairline dividers draw top→bottom on entry.
export const TriColumnGrade: React.FC<TriColumnGradeProps> = ({
  sourceStartSeconds,
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const theme = useTheme();
  const fonts = useFonts();

  // Entry: dividers draw top-to-bottom over 300ms.
  const enter = interpolate(frame, [0, fps * 0.3], [0, 1], {
    easing: easings.draw,
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  // Hold the grade for ~6s, then exit dividers retract over 500ms.
  const exit = interpolate(
    frame,
    [fps * 6.5, fps * 7.0],
    [0, 1],
    {
      easing: easings.exit,
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    },
  );

  // Column widths: 25% / 50% / 25%
  const leftW = width * 0.25;
  const rightW = width * 0.25;

  // Divider draw progress (each divider draws downward).
  const dividerH = height * enter * (1 - exit);

  // Source offset for OffthreadVideo
  const startFromFrames = Math.round(sourceStartSeconds * SOURCE_FPS);

  // Vertical text style for PERSONAL / WORK
  const verticalText = (label: string, color: string, side: "left" | "right") => (
    <div
      style={{
        position: "absolute",
        [side]: 24,
        top: 0,
        height: "100%",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        writingMode: "vertical-rl",
        transform: side === "left" ? "rotate(180deg)" : "none",
        color,
        fontFamily: fonts.sans,
        fontSize: 96,
        fontWeight: 800,
        letterSpacing: 18,
        textTransform: "uppercase",
        opacity: 0.92,
        pointerEvents: "none",
        zIndex: 5,
      }}
    >
      {label}
    </div>
  );

  // We crop each column from the SAME video by sizing it to `width` and
  // translating horizontally — leftCol shows source[0..leftW], centerCol
  // shows source[leftW..leftW+centerW], rightCol shows source[width-rightW..width].
  const column = (
    style: React.CSSProperties,
    cropLeft: number,
    cropWidth: number,
    filter: string,
    tintColor: string | null,
  ) => (
    <div
      style={{
        position: "absolute",
        top: 0,
        height,
        width: cropWidth,
        overflow: "hidden",
        ...style,
      }}
    >
      <div
        style={{
          position: "absolute",
          left: -cropLeft,
          width,
          height,
          filter,
        }}
      >
        <OffthreadVideo
          src={staticFile("source.mp4")}
          startFrom={startFromFrames}
          muted
          style={{ width, height, objectFit: "cover" }}
        />
      </div>
      {tintColor ? (
        <div
          style={{
            position: "absolute",
            inset: 0,
            backgroundColor: tintColor,
            mixBlendMode: "overlay",
          }}
        />
      ) : null}
    </div>
  );

  return (
    <AbsoluteFill style={{ backgroundColor: theme.palette.bg }}>
      {/* Left column — cool grade, PERSONAL */}
      {column(
        { left: 0 },
        0,
        leftW,
        "saturate(0.7) brightness(0.85) hue-rotate(-15deg) contrast(1.05)",
        COOL_TINT,
      )}

      {/* Center column — clean (no grade) */}
      {column(
        { left: leftW },
        leftW,
        width - leftW - rightW,
        "none",
        null,
      )}

      {/* Right column — warm grade, WORK */}
      {column(
        { right: 0 },
        width - rightW,
        rightW,
        "saturate(0.7) brightness(0.95) hue-rotate(15deg) contrast(1.05)",
        WARM_TINT,
      )}

      {/* Vertical text labels on outer edges */}
      <div
        style={{
          position: "absolute",
          left: 0,
          top: 0,
          width: leftW,
          height,
          pointerEvents: "none",
        }}
      >
        {/* Labels sit over video; onBg is the faithful "on the bg layer" pick. */}
        {verticalText("PERSONAL", onBg(theme), "left")}
      </div>
      <div
        style={{
          position: "absolute",
          right: 0,
          top: 0,
          width: rightW,
          height,
          pointerEvents: "none",
        }}
      >
        {verticalText("WORK", onBg(theme), "right")}
      </div>

      {/* 2px hairline dividers — draw top-to-bottom on entry */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: leftW,
          width: 2,
          height: dividerH,
          backgroundColor: theme.palette.accent,
        }}
      />
      <div
        style={{
          position: "absolute",
          top: 0,
          left: width - rightW - 2,
          width: 2,
          height: dividerH,
          backgroundColor: theme.palette.accent,
        }}
      />
    </AbsoluteFill>
  );
};
