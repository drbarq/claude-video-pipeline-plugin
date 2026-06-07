import {
  AbsoluteFill,
  interpolate,
  interpolateColors,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { noise2D } from "@remotion/noise";
import { easings, springs as springConf } from "../theme";
import { useTheme, useFonts } from "../themes/context";
import { onBg, onBgMuted } from "../themes/contrast";

// PIP version: right-half side panel ~46% width. The presenter stays visible on the left.
// Inside the panel: a faint amber grid, depth-shaded padlock + key floats in.
export const Schematic: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, width: vw, height: vh } = useVideoConfig();
  const theme = useTheme();
  const fonts = useFonts();

  // Panel geometry — right half, with margins
  const panelW = Math.round(vw * 0.46);
  const panelH = Math.round(vh * 0.66);
  const panelX = vw - panelW - 72;
  const panelY = (vh - panelH) / 2 - 30;
  const panelCx = panelX + panelW / 2;
  const panelCy = panelY + panelH / 2 + 10;

  // Portrait fit: the lock+key graphic (padlock body + the key's float-in, which
  // reaches ~388px right of panel center) was tuned for the ~883px landscape panel
  // (1920*0.46). On the 497px portrait panel it overflows the overflow:hidden clip
  // and the hero "key inserts" moment gets cropped. Scale the whole content group
  // proportionally to panel width, clamped to 1 so landscape stays byte-identical.
  const LANDSCAPE_PANEL_W = Math.round(1920 * 0.46);
  const contentScale = Math.min(1, panelW / LANDSCAPE_PANEL_W);

  // Panel entrance — spring on scale + clip wipe
  const panelIn = spring({
    frame,
    fps,
    config: springConf.crisp,
    durationInFrames: fps * 0.5,
  });
  const panelOutSpring = spring({
    frame: frame - fps * 7.8,
    fps,
    config: { damping: 18, stiffness: 200, mass: 0.5 },
    durationInFrames: fps * 0.4,
  });
  const panelOut = Math.min(1, Math.max(0, panelOutSpring));

  // Padlock geometry (inside panel)
  const bodyW = 200;
  const bodyH = 224;
  const bodyX = panelCx - bodyW / 2;
  const bodyY = panelCy - 50;
  const shackleR = 70;
  const bodyR = 18;

  // Shackle build (top)
  const shackleSpring = spring({
    frame: frame - fps * 0.5,
    fps,
    config: { damping: 14, stiffness: 100, mass: 0.7 },
    durationInFrames: fps * 0.8,
  });
  const bodySpring = spring({
    frame: frame - fps * 0.9,
    fps,
    config: springConf.crisp,
    durationInFrames: fps * 0.7,
  });
  const keyholeSpring = spring({
    frame: frame - fps * 1.35,
    fps,
    config: springConf.snappy,
    durationInFrames: fps * 0.5,
  });

  // Lock pulse on resolution
  const pulse = interpolate(
    frame,
    [fps * 1.65, fps * 1.85, fps * 2.25],
    [0, 1, 0],
    {
      easing: easings.draw,
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    },
  );

  // Key float-in — from right edge of panel
  const keyHoverX = panelCx + 200;
  const keyOffscreenX = panelX + panelW + 280;
  const keySpring = spring({
    frame: frame - fps * 1.15,
    fps,
    config: { damping: 16, stiffness: 100, mass: 0.7 },
    durationInFrames: fps * 0.95,
  });
  const keyX = interpolate(keySpring, [0, 1], [keyOffscreenX, keyHoverX]);
  const keyOpacity = Math.min(1, keySpring * 1.3);

  // Motion blur trail velocity
  const prevKeySpring = spring({
    frame: frame - 1 - fps * 1.15,
    fps,
    config: { damping: 16, stiffness: 100, mass: 0.7 },
    durationInFrames: fps * 0.95,
  });
  const prevKeyX = interpolate(prevKeySpring, [0, 1], [keyOffscreenX, keyHoverX]);
  const keyVel = Math.abs(keyX - prevKeyX);

  // Idle micro-motion after key has settled
  const idleAlive = Math.max(0, Math.min(1, (frame - fps * 2.2) / (fps * 0.5)));
  const idleY = noise2D("schem-idle-y", frame * 0.02, 0) * 3 * idleAlive;
  const idleR = noise2D("schem-idle-r", frame * 0.02, 1) * 0.4 * idleAlive;

  // SVG paths
  const shackleLegLen = 70;
  const shackleD = `
    M ${panelCx - shackleR} ${bodyY + 10}
    L ${panelCx - shackleR} ${bodyY - shackleLegLen}
    A ${shackleR} ${shackleR} 0 0 1 ${panelCx + shackleR} ${bodyY - shackleLegLen}
    L ${panelCx + shackleR} ${bodyY + 10}
  `;
  const bodyD = `
    M ${bodyX + bodyR} ${bodyY}
    H ${bodyX + bodyW - bodyR}
    Q ${bodyX + bodyW} ${bodyY} ${bodyX + bodyW} ${bodyY + bodyR}
    V ${bodyY + bodyH - bodyR}
    Q ${bodyX + bodyW} ${bodyY + bodyH} ${bodyX + bodyW - bodyR} ${bodyY + bodyH}
    H ${bodyX + bodyR}
    Q ${bodyX} ${bodyY + bodyH} ${bodyX} ${bodyY + bodyH - bodyR}
    V ${bodyY + bodyR}
    Q ${bodyX} ${bodyY} ${bodyX + bodyR} ${bodyY}
    Z
  `;
  const keyholeCy = bodyY + bodyH / 2 - 2;
  const keyholeR = 14;
  const keyholeSlotH = 36;
  const fg = onBg(theme);
  const accentMix = interpolateColors(pulse, [0, 1], [fg, theme.palette.accent]);

  // Panel scale + clip
  const scale = 0.94 + 0.06 * panelIn * (1 - panelOut * 0.06);
  const wipeIn = (1 - panelIn) * 100;
  const wipeOut = panelOut * 100;
  const opacity = panelIn * (1 - panelOut);

  return (
    <AbsoluteFill style={{ backgroundColor: "transparent" }}>
      <div
        style={{
          position: "absolute",
          left: panelX,
          top: panelY,
          width: panelW,
          height: panelH,
          opacity,
          transform: `scale(${scale})`,
          transformOrigin: "right center",
          clipPath: `inset(${wipeOut}% 0 0 ${wipeIn}%)`,
          backgroundColor: theme.palette.bg,
          borderLeft: `2px solid ${theme.palette.accent}`,
          borderRadius: 10,
          overflow: "hidden",
          filter:
            "drop-shadow(0 24px 48px rgba(0,0,0,0.65)) drop-shadow(0 4px 8px rgba(0,0,0,0.6))",
        }}
      >
        <svg
          width={panelW}
          height={panelH}
          viewBox={`${panelX} ${panelY} ${panelW} ${panelH}`}
          style={{ position: "absolute", inset: 0 }}
        >
          <defs>
            <pattern
              id="schem-grid"
              x="0"
              y="0"
              width="60"
              height="60"
              patternUnits="userSpaceOnUse"
            >
              <path d="M 60 0 L 0 0 0 60" fill="none" stroke={theme.palette.accent} strokeWidth="1" />
            </pattern>
            <linearGradient id="bodyFace" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#3A3F47" />
              <stop offset="100%" stopColor="#1A1D22" />
            </linearGradient>
            <linearGradient id="shackleFace" x1="0%" y1="0%" x2="0%" y2="100%">
              <stop offset="0%" stopColor="#4A5058" />
              <stop offset="100%" stopColor="#23262C" />
            </linearGradient>
            <filter id="lockGlow" x="-50%" y="-50%" width="200%" height="200%">
              <feGaussianBlur stdDeviation="10" />
              <feMerge>
                <feMergeNode />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>
          </defs>

          {/* Grid — faint, fades at edges */}
          <rect
            x={panelX}
            y={panelY}
            width={panelW}
            height={panelH}
            fill="url(#schem-grid)"
            opacity={0.12}
          />

          <g
            style={{
              transform: `translateY(${idleY}px) rotate(${idleR}deg) scale(${contentScale})`,
              transformOrigin: `${panelCx}px ${panelCy}px`,
            }}
          >
            {/* Shackle depth + face */}
            <path
              d={shackleD}
              fill="none"
              stroke="#0B0D11"
              strokeWidth={14 * shackleSpring}
              strokeLinecap="round"
              pathLength={1}
              strokeDasharray={`${shackleSpring} 1`}
              transform="translate(4 4)"
            />
            <path
              d={shackleD}
              fill="none"
              stroke="url(#shackleFace)"
              strokeWidth={11 * shackleSpring}
              strokeLinecap="round"
              pathLength={1}
              strokeDasharray={`${shackleSpring} 1`}
            />
            <path
              d={shackleD}
              fill="none"
              stroke={fg}
              strokeWidth={1.2 * shackleSpring}
              strokeLinecap="round"
              opacity={0.45 * shackleSpring}
              pathLength={1}
              strokeDasharray={`${shackleSpring} 1`}
              transform="translate(-2 -2)"
            />

            {/* Body depth + face */}
            <path d={bodyD} fill="#0B0D11" transform="translate(6 6)" opacity={bodySpring} />
            <path d={bodyD} fill="url(#bodyFace)" opacity={bodySpring} />
            <path
              d={bodyD}
              fill="none"
              stroke={accentMix}
              strokeWidth={pulse > 0.1 ? 3 : 2}
              strokeLinejoin="round"
              pathLength={1}
              strokeDasharray={`${bodySpring} 1`}
              filter={pulse > 0.3 ? "url(#lockGlow)" : undefined}
            />
            <path
              d={`M ${bodyX + bodyR} ${bodyY + 1} H ${bodyX + bodyW - bodyR}`}
              stroke={fg}
              strokeWidth={1.2}
              opacity={0.4 * bodySpring}
              strokeLinecap="round"
            />

            {/* Keyhole */}
            <circle cx={panelCx} cy={keyholeCy} r={keyholeR} fill="#0B0D11" opacity={keyholeSpring} />
            <circle
              cx={panelCx}
              cy={keyholeCy}
              r={keyholeR}
              fill="none"
              stroke={accentMix}
              strokeWidth={2}
              pathLength={1}
              strokeDasharray={`${keyholeSpring} 1`}
              filter={pulse > 0.4 ? "url(#lockGlow)" : undefined}
            />
            <path
              d={`M ${panelCx} ${keyholeCy + keyholeR} L ${panelCx} ${keyholeCy + keyholeR + keyholeSlotH}`}
              fill="none"
              stroke={accentMix}
              strokeWidth={2}
              strokeLinecap="round"
              pathLength={1}
              strokeDasharray={`${keyholeSpring} 1`}
            />

            {/* Key with motion blur trail */}
            {keyOpacity > 0 &&
              [0, 1, 2].map((i) => {
                const trailOffset = (keyVel * (i + 1)) / 1.5;
                const trailOpacity = keyOpacity * 0.18 * (3 - i);
                if (trailOffset < 1) return null;
                return (
                  <g
                    key={`trail-${i}`}
                    transform={`translate(${keyX + trailOffset} ${panelCy + 10})`}
                    opacity={trailOpacity}
                    style={{ filter: `blur(${4 + i * 4}px)` }}
                  >
                    <KeyShape fg={fg} />
                  </g>
                );
              })}
            <g transform={`translate(${keyX} ${panelCy + 10})`} opacity={keyOpacity}>
              <KeyShape fg={fg} />
            </g>
          </g>

          {/* Eyebrow label inside panel */}
          <text
            x={panelX + 24}
            y={panelY + 30}
            fill={onBgMuted(theme)}
            fontFamily={fonts.sans}
            fontSize={13}
            fontWeight={500}
            letterSpacing="3"
          >
            CONCEPT · MENTAL MODEL
          </text>
        </svg>
      </div>
    </AbsoluteFill>
  );
};

// Key as a reusable SVG fragment — bow, shaft, two teeth.
const KeyShape: React.FC<{ fg: string }> = ({ fg }) => {
  const shaftLen = 120;
  const bowR = 32;
  return (
    <>
      <circle
        cx={shaftLen + bowR + 4}
        cy={0}
        r={bowR}
        fill="#1A1D22"
        stroke={fg}
        strokeWidth={2}
      />
      <circle
        cx={shaftLen + bowR + 4}
        cy={0}
        r={bowR - 11}
        fill="none"
        stroke={fg}
        strokeWidth={1.2}
        opacity={0.6}
      />
      <path d={`M 0 0 L ${shaftLen} 0`} stroke={fg} strokeWidth={2.5} strokeLinecap="round" />
      <path
        d={`M 18 0 L 18 12 M 48 0 L 48 12`}
        stroke={fg}
        strokeWidth={2.5}
        strokeLinecap="round"
      />
    </>
  );
};
