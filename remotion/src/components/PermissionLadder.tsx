import {
  AbsoluteFill,
  interpolate,
  interpolateColors,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { loadFont as loadInter } from "@remotion/google-fonts/Inter";
import { loadFont as loadJetBrainsMono } from "@remotion/google-fonts/JetBrainsMono";
import { colors, fonts, springs as springConf } from "../theme";

const { fontFamily: interFamily } = loadInter("normal", {
  weights: ["400", "500", "600", "800"],
});
const { fontFamily: monoFamily } = loadJetBrainsMono("normal", {
  weights: ["500", "600"],
});

export interface PermissionLadderProps {
  rungs?: Array<{ label: string; sub?: string; active?: boolean }>;
  caption?: string;
}

// Hero permission ladder. Right-half PIP panel (the presenter stays visible on the left).
// Three rungs build bottom-up with staggered springs and depth shading; the
// active rung lights up amber with a glow filter, an amber badge, and a small
// scale bump.
export const PermissionLadder: React.FC<PermissionLadderProps> = ({
  rungs: rungsProp,
  caption = "PERMISSION LADDER",
}) => {
  const rungs = rungsProp ?? [
    { label: "Level 1", sub: "Default. Sandboxed." },
    { label: "Level 2", sub: "This episode.", active: true },
    { label: "Level 3", sub: "Tools that act." },
  ];

  const frame = useCurrentFrame();
  const { fps, durationInFrames, width: vw, height: vh } = useVideoConfig();

  // Side-panel geometry — mirror the Schematic so the register stays consistent.
  const panelW = Math.round(vw * 0.46);
  const panelH = Math.round(vh * 0.74);
  const panelX = vw - panelW - 72;
  const panelY = (vh - panelH) / 2 - 30;

  // Inside the panel: rails on the LEFT, labels filling the right side.
  const padTop = 96;
  const padBottom = 88;
  const railLeftX = panelX + 110;
  const railRightX = panelX + 230; // narrow rail spacing — looks ladder-y
  const railTopY = panelY + padTop;
  const railBottomY = panelY + panelH - padBottom;

  // Per-section timing
  const containerIn = spring({
    frame,
    fps,
    config: springConf.crisp,
    durationInFrames: fps * 0.5,
  });
  const containerOutSpring = spring({
    frame: frame - (durationInFrames - fps * 0.5),
    fps,
    config: { damping: 18, stiffness: 200, mass: 0.5 },
    durationInFrames: fps * 0.4,
  });
  const containerOut = Math.min(1, Math.max(0, containerOutSpring));
  const panelOpacity = containerIn * (1 - containerOut);
  const panelScale = 0.94 + 0.06 * containerIn * (1 - containerOut * 0.06);

  // Rail entrance — draws bottom-to-top first
  const railDraw = spring({
    frame: frame - fps * 0.2,
    fps,
    config: { damping: 22, stiffness: 80, mass: 0.7 },
    durationInFrames: fps * 0.9,
  });
  const railProgress = Math.min(1, Math.max(0, railDraw));

  // Per-rung springs — staggered bottom-up
  const rungSprings = rungs.map((_, i) =>
    spring({
      frame: frame - fps * (0.6 + i * 0.2),
      fps,
      config: springConf.snappy,
      durationInFrames: fps * 0.45,
    }),
  );

  // Active rung activation
  const activateAt = fps * (0.6 + (rungs.length - 1) * 0.2 + 0.55);
  const activate = spring({
    frame: frame - activateAt,
    fps,
    config: springConf.snappy,
    durationInFrames: fps * 0.4,
  });
  const activeMix = Math.min(1, Math.max(0, activate));

  // Rung y-positions (bottom is index 0)
  const rungSpacing = (railBottomY - railTopY) / (rungs.length + 0.4);
  const rungY = (i: number) => railBottomY - rungSpacing * (i + 0.7);

  return (
    <AbsoluteFill style={{ backgroundColor: "transparent" }}>
      {/* Panel container */}
      <div
        style={{
          position: "absolute",
          left: panelX,
          top: panelY,
          width: panelW,
          height: panelH,
          opacity: panelOpacity,
          transform: `scale(${panelScale})`,
          transformOrigin: "right center",
          backgroundColor: colors.bg,
          borderLeft: `2px solid ${colors.accent}`,
          borderRadius: 10,
          overflow: "hidden",
          filter:
            "drop-shadow(0 24px 48px rgba(0,0,0,0.65)) drop-shadow(0 4px 8px rgba(0,0,0,0.6))",
        }}
      >
        {/* Eyebrow label at top of panel */}
        <div
          style={{
            position: "absolute",
            left: 32,
            top: 30,
            fontFamily: `${interFamily}, ${fonts.sans}`,
            fontSize: 13,
            color: colors.fgMuted,
            fontWeight: 500,
            letterSpacing: 3,
            textTransform: "uppercase",
          }}
        >
          Mental Model
        </div>

        {/* Caption at bottom of panel */}
        <div
          style={{
            position: "absolute",
            left: 0,
            right: 0,
            bottom: 28,
            textAlign: "center",
            fontFamily: `${interFamily}, ${fonts.sans}`,
            fontSize: 13,
            color: colors.fgMuted,
            fontWeight: 500,
            letterSpacing: 4,
          }}
        >
          {caption}
        </div>
      </div>

      {/* The ladder itself — drawn in an SVG that overlays the panel.
          Drawing outside the panel <div> so the glow filter doesn't get clipped
          by overflow:hidden. We use the same clipping rect via inline transform. */}
      <svg
        width={vw}
        height={vh}
        style={{
          position: "absolute",
          inset: 0,
          opacity: panelOpacity,
        }}
      >
        <defs>
          <filter id="ladderGlow" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="8" />
            <feMerge>
              <feMergeNode />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
          <linearGradient id="railFace" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#4A5058" />
            <stop offset="100%" stopColor="#262A30" />
          </linearGradient>
        </defs>

        <g
          style={{
            transformOrigin: `${(railLeftX + railRightX) / 2}px ${(railTopY + railBottomY) / 2}px`,
            transform: `scale(${panelScale})`,
          }}
        >
          {/* Rails — front + back depth duplicate */}
          {[railLeftX, railRightX].map((rx, idx) => {
            const dashLen = (railBottomY - railTopY) * railProgress;
            return (
              <g key={idx}>
                {/* Back rail */}
                <line
                  x1={rx + 5}
                  y1={railTopY + 5}
                  x2={rx + 5}
                  y2={railTopY + 5 + dashLen}
                  stroke="#0B0D11"
                  strokeWidth={9}
                  strokeLinecap="round"
                />
                {/* Front rail with gradient face */}
                <line
                  x1={rx}
                  y1={railTopY}
                  x2={rx}
                  y2={railTopY + dashLen}
                  stroke="url(#railFace)"
                  strokeWidth={7}
                  strokeLinecap="round"
                />
                {/* Rim light */}
                <line
                  x1={rx - 2}
                  y1={railTopY - 2}
                  x2={rx - 2}
                  y2={railTopY - 2 + dashLen}
                  stroke={colors.fg}
                  strokeWidth={1.2}
                  strokeLinecap="round"
                  opacity={0.4}
                />
              </g>
            );
          })}

          {/* Rungs */}
          {rungs.map((rung, i) => {
            const s = rungSprings[i];
            if (s <= 0) return null;
            const y = rungY(i);
            const w = (railRightX - railLeftX) * s;
            const isActive = !!rung.active;
            const strokeColor = isActive
              ? interpolateColors(activeMix, [0, 1], [colors.fg, colors.accent])
              : colors.fg;
            const opacity = isActive ? 1 : 0.4 + 0.05 * s;
            const scaleBump = isActive ? 1 + 0.08 * activate : 1;

            return (
              <g
                key={i}
                style={{
                  transformOrigin: `${(railLeftX + railRightX) / 2}px ${y}px`,
                  transform: `scale(${scaleBump})`,
                }}
                opacity={opacity}
              >
                {/* Rung depth duplicate */}
                <line
                  x1={railLeftX + 5}
                  y1={y + 5}
                  x2={railLeftX + 5 + w}
                  y2={y + 5}
                  stroke="#0B0D11"
                  strokeWidth={10}
                  strokeLinecap="round"
                />
                {/* Rung body */}
                <line
                  x1={railLeftX}
                  y1={y}
                  x2={railLeftX + w}
                  y2={y}
                  stroke={strokeColor}
                  strokeWidth={8}
                  strokeLinecap="round"
                  filter={isActive && activeMix > 0.2 ? "url(#ladderGlow)" : undefined}
                />
                {/* Rung highlight (rim) */}
                <line
                  x1={railLeftX}
                  y1={y - 2}
                  x2={railLeftX + w}
                  y2={y - 2}
                  stroke={colors.fg}
                  strokeWidth={1.2}
                  strokeLinecap="round"
                  opacity={0.35}
                />
                {/* Numbered badge to the left of the left rail */}
                <circle
                  cx={railLeftX - 50}
                  cy={y}
                  r={26}
                  fill={isActive ? colors.accent : colors.surface}
                  stroke={isActive ? colors.accent : colors.border}
                  strokeWidth={1.5}
                  opacity={s}
                  filter={isActive && activeMix > 0.4 ? "url(#ladderGlow)" : undefined}
                />
                <text
                  x={railLeftX - 50}
                  y={y + 9}
                  fill={isActive ? colors.bg : colors.fgMuted}
                  fontFamily={monoFamily}
                  fontSize={22}
                  fontWeight={600}
                  textAnchor="middle"
                  opacity={s}
                >
                  {i + 1}
                </text>

                {/* Label and sub — to the RIGHT of the right rail with breathing room.
                    They live inside the panel so the panel's overflow:hidden clips
                    them if they overflow. Fits because panelW = 46% of frame
                    (~880px) and we have ~620px of horizontal room after the rails. */}
                <text
                  x={railRightX + 40}
                  y={y - 6}
                  fill={isActive ? colors.fg : colors.fgMuted}
                  fontFamily={interFamily}
                  fontSize={36}
                  fontWeight={600}
                  opacity={s}
                >
                  {rung.label}
                </text>
                {rung.sub ? (
                  <text
                    x={railRightX + 40}
                    y={y + 28}
                    fill={colors.fgDim}
                    fontFamily={interFamily}
                    fontSize={18}
                    fontWeight={400}
                    opacity={s * 0.9}
                  >
                    {rung.sub}
                  </text>
                ) : null}

                {/* Active rung — small "ACTIVE" pill to the right of the label */}
                {isActive && activeMix > 0.5 ? (
                  <g opacity={activeMix}>
                    <rect
                      x={railRightX + 40}
                      y={y + 44}
                      width={72}
                      height={22}
                      rx={3}
                      fill="none"
                      stroke={colors.accent}
                      strokeWidth={1.5}
                    />
                    <text
                      x={railRightX + 76}
                      y={y + 60}
                      fill={colors.accent}
                      fontFamily={monoFamily}
                      fontSize={13}
                      fontWeight={600}
                      letterSpacing={2}
                      textAnchor="middle"
                    >
                      ACTIVE
                    </text>
                  </g>
                ) : null}
              </g>
            );
          })}
        </g>
      </svg>
    </AbsoluteFill>
  );
};
