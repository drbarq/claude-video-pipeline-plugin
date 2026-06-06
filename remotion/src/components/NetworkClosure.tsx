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

// The hub-and-spokes closer.
//   Claude as the soft-glowing center node, satellite nodes connected by
//   thin lines, with small amber particles flowing outward from Claude
//   then back. Lives in the right half of the frame so the presenter's A-roll
//   stays visible on the left.
//
// Satellite labels come from props; the angles are auto-distributed.
export interface NetworkClosureProps {
  satellites?: string[];
}

export const NetworkClosure: React.FC<NetworkClosureProps> = ({
  satellites: satelliteLabels = ["Calendar", "Drive", "Inbox"],
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height, durationInFrames } = useVideoConfig();

  // Anchor in right half of frame.
  const cx = width * 0.7;
  const cy = height * 0.5;
  const orbit = 240;

  // Distribute satellites evenly around the hub, biased toward visible side.
  // Start at top (-π/2) and spread evenly. For 3 satellites this lands at
  // top, right, and lower-left — matching the original hand-tuned layout.
  const n = satelliteLabels.length;
  const baseAngles =
    n === 3
      ? [-Math.PI / 2, 0, (3 * Math.PI) / 4]
      : Array.from({ length: n }, (_, i) => -Math.PI / 2 + (i * 2 * Math.PI) / n);
  const satellites = satelliteLabels.map((label, i) => ({
    label,
    angle: baseAngles[i],
  }));

  // Fade-in over 1s
  const fadeIn = interpolate(frame, [0, fps * 1.0], [0, 1], {
    easing: easings.enter,
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const fadeOut = interpolate(
    frame,
    [durationInFrames - fps * 0.6, durationInFrames],
    [1, 0],
    {
      easing: easings.exit,
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    },
  );
  const opacity = Math.min(fadeIn, fadeOut);

  // Particles: 4 per second per line, traveling outward then back.
  // Each particle has its own phase along the line.
  const particlesPerLine = 5;
  const cyclesPerSecond = 0.7; // one round trip every ~1.4s

  return (
    <AbsoluteFill style={{ backgroundColor: "transparent", opacity }}>
      <svg
        width={width}
        height={height}
        style={{ position: "absolute", inset: 0 }}
      >
        {/* Connection lines + satellites + particles */}
        {satellites.map((sat, i) => {
          const sx = cx + Math.cos(sat.angle) * orbit;
          const sy = cy + Math.sin(sat.angle) * orbit;
          return (
            <g key={i}>
              {/* Line from center to satellite */}
              <line
                x1={cx}
                y1={cy}
                x2={sx}
                y2={sy}
                stroke={colors.border}
                strokeWidth={1.5}
                opacity={0.7}
              />

              {/* Particles flowing along the line */}
              {Array.from({ length: particlesPerLine }).map((_, p) => {
                // Time offset per particle so they're staggered along the line
                const phaseOffset = p / particlesPerLine;
                // Cycle progress 0..1..0 (out then back)
                const t = (frame / fps) * cyclesPerSecond + phaseOffset + i * 0.13;
                const tFrac = t - Math.floor(t);
                // Triangle wave: 0→1→0
                const tri = tFrac < 0.5 ? tFrac * 2 : (1 - tFrac) * 2;
                const px = cx + (sx - cx) * tri;
                const py = cy + (sy - cy) * tri;
                return (
                  <circle
                    key={p}
                    cx={px}
                    cy={py}
                    r={3.5}
                    fill={colors.accent}
                    opacity={0.85}
                  />
                );
              })}

              {/* Satellite node */}
              <circle
                cx={sx}
                cy={sy}
                r={9}
                fill={colors.surface}
                stroke={colors.fg}
                strokeWidth={2}
              />

              {/* Satellite label */}
              <text
                x={sx + (sat.angle === 0 ? 18 : Math.cos(sat.angle) * 22)}
                y={
                  sy +
                  (sat.angle === -Math.PI / 2
                    ? -16
                    : sat.angle === 0
                      ? 6
                      : Math.sin(sat.angle) * 22 + 6)
                }
                fill={colors.fg}
                fontFamily={interFamily}
                fontSize={20}
                fontWeight={500}
                textAnchor={
                  sat.angle === 0
                    ? "start"
                    : sat.angle === -Math.PI / 2
                      ? "middle"
                      : "end"
                }
              >
                {sat.label}
              </text>
            </g>
          );
        })}

        {/* Center node — Claude (with glow) */}
        <defs>
          <radialGradient id="claudeGlow">
            <stop offset="0%" stopColor={colors.accent} stopOpacity="0.45" />
            <stop offset="100%" stopColor={colors.accent} stopOpacity="0" />
          </radialGradient>
        </defs>
        <circle cx={cx} cy={cy} r={64} fill="url(#claudeGlow)" />
        <circle cx={cx} cy={cy} r={18} fill={colors.accent} />
        <circle
          cx={cx}
          cy={cy}
          r={18}
          fill="none"
          stroke={colors.fg}
          strokeWidth={2}
        />
        <text
          x={cx}
          y={cy + 50}
          fill={colors.fg}
          fontFamily={monoFamily}
          fontSize={18}
          fontWeight={500}
          textAnchor="middle"
        >
          Claude
        </text>
      </svg>
    </AbsoluteFill>
  );
};
