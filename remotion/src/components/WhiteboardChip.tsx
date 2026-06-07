import { z } from "zod";
import {
  AbsoluteFill,
  CalculateMetadataFunction,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { loadFont as loadCaveat } from "@remotion/google-fonts/Caveat";
import { easings } from "../theme";
import { useTheme } from "../themes/context";
import { onSurface } from "../themes/contrast";

// Caveat (handwriting) has no equivalent in the VideoTheme typography or in
// fonts.ts / useFonts(); it's whiteboard-register identity, kept static — same
// rationale the spec gives for keeping texture.* grain static.
const { fontFamily: caveatFamily } = loadCaveat("normal", {
  weights: ["400", "500", "700"],
});

// Coords are on a 1080x1920 portrait design canvas; ffmpeg scales the
// transparent overlay to source dimensions at composite time.
export const whiteboardChipSchema = z.object({
  term: z.string(),
  note: z.string(),
  anchorX: z.number().default(160),
  anchorY: z.number().default(120),
  width: z.number().default(560),
  height: z.number().default(190),
  arrowTargetX: z.number().optional(),
  arrowTargetY: z.number().optional(),
  arrowFrom: z
    .enum(["bottom", "right", "left", "top"])
    .optional()
    .default("bottom"),
  durationSeconds: z.number().default(5),
});

export type WhiteboardChipProps = z.infer<typeof whiteboardChipSchema>;

export const calcWhiteboardChipMetadata: CalculateMetadataFunction<
  WhiteboardChipProps
> = ({ props }) => {
  const fps = 30;
  return {
    durationInFrames: Math.max(1, Math.round((props.durationSeconds ?? 5) * fps)),
    defaultCodec: "prores",
    defaultVideoImageFormat: "png",
    defaultPixelFormat: "yuva444p10le",
    defaultProResProfile: "4444",
  };
};

function handDrawnRect(x: number, y: number, w: number, h: number): string {
  const wob = 1.8;
  return [
    `M ${x} ${y}`,
    `Q ${x + w * 0.5 + wob} ${y - wob} ${x + w} ${y}`,
    `Q ${x + w + wob} ${y + h * 0.5 - wob} ${x + w} ${y + h}`,
    `Q ${x + w * 0.5 - wob} ${y + h + wob} ${x} ${y + h}`,
    `Q ${x - wob} ${y + h * 0.5 + wob} ${x} ${y}`,
  ].join(" ");
}

function highlightStroke(x: number, y: number, w: number): string {
  const sag = 4;
  return `M ${x} ${y} Q ${x + w / 2} ${y + sag} ${x + w} ${y - 1}`;
}

// Map a master 0..1 progress to a sub-phase's local 0..1, given the phase
// occupies [start, end] of the master timeline.
const slice = (p: number, start: number, end: number): number => {
  if (p <= start) return 0;
  if (p >= end) return 1;
  return (p - start) / (end - start);
};

export const WhiteboardChip: React.FC<WhiteboardChipProps> = ({
  term,
  note,
  anchorX,
  anchorY,
  width,
  height,
  arrowTargetX,
  arrowTargetY,
  arrowFrom = "bottom",
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const theme = useTheme();
  // Orphan tokens with no VideoTheme equivalent (paper/ink/markerAmber): map to
  // the theme so the board adopts the look. paper->surface, ink->onSurface
  // (legible on that surface), markerAmber->accent (parallels
  // registerStripAmber->accent). This themes the whiteboard rather than keeping
  // the static cream-paper register.
  const ink = onSurface(theme);

  // Phases occupy these fractions of an entire 1.7-second build-in.
  // Master progress 0..1 = first 1.7s of the chip.
  const buildDur = fps * 1.7;
  const exitDur = fps * 0.4;

  const enterMaster = interpolate(frame, [0, buildDur], [0, 1], {
    easing: easings.enter,
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const exitMaster = interpolate(
    frame,
    [durationInFrames - exitDur, durationInFrames],
    [0, 1],
    {
      easing: easings.exit,
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    },
  );
  const fadeOut = 1 - exitMaster;

  // Phase slices of the build progress
  const box = slice(enterMaster, 0.00, 0.32);       // 0.0 – 0.55s
  const fill = slice(enterMaster, 0.20, 0.44);      // 0.34 – 0.75s
  const termIn = slice(enterMaster, 0.32, 0.50);    // 0.55 – 0.85s
  const underline = slice(enterMaster, 0.47, 0.62); // 0.80 – 1.05s
  const noteIn = slice(enterMaster, 0.56, 0.74);    // 0.95 – 1.25s
  const arrowMain = slice(enterMaster, 0.68, 1.00); // 1.15 – 1.70s
  const arrowHead = slice(enterMaster, 0.92, 1.00); // 1.55 – 1.70s

  const rectPath = handDrawnRect(anchorX, anchorY, width, height);

  const termFontPx = 60;
  const charW = termFontPx * 0.42;
  const termW = Math.min(width - 60, term.length * charW + 10);
  const underlineX = anchorX + 28;
  const underlineY = anchorY + 36 + termFontPx + 6;
  const underlinePath = highlightStroke(underlineX, underlineY, termW);

  let arrowPath: string | null = null;
  let arrowheadPath: string | null = null;
  if (arrowTargetX !== undefined && arrowTargetY !== undefined) {
    const start = {
      bottom: { x: anchorX + width / 2, y: anchorY + height },
      right: { x: anchorX + width, y: anchorY + height / 2 },
      left: { x: anchorX, y: anchorY + height / 2 },
      top: { x: anchorX + width / 2, y: anchorY },
    }[arrowFrom];
    const dx = arrowTargetX - start.x;
    const dy = arrowTargetY - start.y;
    const perpX = -dy * 0.18;
    const perpY = dx * 0.18;
    const cx = start.x + dx / 2 + perpX;
    const cy = start.y + dy / 2 + perpY;
    arrowPath = `M ${start.x} ${start.y} Q ${cx} ${cy} ${arrowTargetX} ${arrowTargetY}`;
    const angle = Math.atan2(arrowTargetY - cy, arrowTargetX - cx);
    const len = 30;
    const a1x = arrowTargetX - len * Math.cos(angle - 0.5);
    const a1y = arrowTargetY - len * Math.sin(angle - 0.5);
    const a2x = arrowTargetX - len * Math.cos(angle + 0.5);
    const a2y = arrowTargetY - len * Math.sin(angle + 0.5);
    arrowheadPath = `M ${arrowTargetX} ${arrowTargetY} L ${a1x} ${a1y} M ${arrowTargetX} ${arrowTargetY} L ${a2x} ${a2y}`;
  }

  return (
    <AbsoluteFill
      style={{ backgroundColor: "transparent", opacity: fadeOut }}
    >
      <svg
        width="1080"
        height="1920"
        viewBox="0 0 1080 1920"
        style={{ position: "absolute", inset: 0 }}
      >
        <rect
          x={anchorX + 3}
          y={anchorY + 3}
          width={width - 6}
          height={height - 6}
          fill={theme.palette.surface}
          opacity={fill * 0.96}
          rx={4}
        />
        <path
          d={rectPath}
          fill="none"
          stroke={ink}
          strokeWidth={4}
          strokeLinejoin="round"
          strokeLinecap="round"
          pathLength={1}
          strokeDasharray={`${box} 1`}
        />
        <path
          d={underlinePath}
          fill="none"
          stroke={theme.palette.accent}
          strokeWidth={8}
          strokeLinecap="round"
          opacity={0.8}
          pathLength={1}
          strokeDasharray={`${underline} 1`}
        />
        {arrowPath && (
          <>
            <path
              d={arrowPath}
              fill="none"
              stroke={ink}
              strokeWidth={4.5}
              strokeLinecap="round"
              pathLength={1}
              strokeDasharray={`${arrowMain} 1`}
            />
            {arrowheadPath && (
              <path
                d={arrowheadPath}
                fill="none"
                stroke={ink}
                strokeWidth={4.5}
                strokeLinecap="round"
                strokeLinejoin="round"
                pathLength={1}
                strokeDasharray={`${arrowHead} 1`}
              />
            )}
          </>
        )}
      </svg>

      <div
        style={{
          position: "absolute",
          left: anchorX + 28,
          top: anchorY + 28,
          width: width - 56,
          fontFamily: `${caveatFamily}, cursive`,
          color: ink,
          pointerEvents: "none",
        }}
      >
        <div
          style={{
            fontSize: termFontPx,
            fontWeight: 700,
            lineHeight: 1.0,
            color: ink,
            opacity: termIn,
            transform: `translateY(${(1 - termIn) * 6}px)`,
            letterSpacing: 0.5,
          }}
        >
          {term}
        </div>
        <div
          style={{
            fontSize: 32,
            fontWeight: 500,
            lineHeight: 1.2,
            color: ink,
            marginTop: 18,
            opacity: noteIn,
            transform: `translateY(${(1 - noteIn) * 4}px)`,
          }}
        >
          {note}
        </div>
      </div>
    </AbsoluteFill>
  );
};
