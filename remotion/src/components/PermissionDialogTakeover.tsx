import {
  AbsoluteFill,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { loadFont as loadInter } from "@remotion/google-fonts/Inter";
import { loadFont as loadJetBrainsMono } from "@remotion/google-fonts/JetBrainsMono";
import { colors, easings, fonts, springs as springConf } from "../theme";

const { fontFamily: interFamily } = loadInter("normal", {
  weights: ["400", "500", "600"],
});
const { fontFamily: monoFamily } = loadJetBrainsMono("normal", {
  weights: ["500"],
});

export interface PermissionDialogTakeoverProps {
  subject?: string;
}

// PIP card showing three permission options. Floats lower-right.
// Each row enters with a staggered spring + clip-path wipe.
export const PermissionDialogTakeover: React.FC<PermissionDialogTakeoverProps> = ({
  subject = "Google Drive",
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames, width: vw, height: vh } = useVideoConfig();

  const cardIn = spring({
    frame,
    fps,
    config: springConf.snappy,
    durationInFrames: fps * 0.45,
  });
  const cardOutSpring = spring({
    frame: frame - (durationInFrames - fps * 0.35),
    fps,
    config: { damping: 18, stiffness: 200, mass: 0.5 },
    durationInFrames: fps * 0.3,
  });
  const cardOut = Math.min(1, Math.max(0, cardOutSpring));
  const opacity = cardIn * (1 - cardOut);
  const scale = 0.92 + 0.08 * cardIn * (1 - cardOut * 0.06);

  const rows: Array<{ label: string; desc: string; key: string; color: string }> = [
    {
      label: "Always allow",
      desc: "Claude won't ask again for this app.",
      key: "A",
      color: colors.accent,
    },
    {
      label: "Once",
      desc: "One-time grant. Resets on next request.",
      key: "O",
      color: colors.fg,
    },
    {
      label: "Deny",
      desc: "Refuse this request and keep refusing.",
      key: "D",
      color: colors.warn,
    },
  ];

  // Card geometry — lower-right corner
  const cardW = 720;
  const cardRight = 84;
  const cardBottom = 148;

  return (
    <AbsoluteFill style={{ backgroundColor: "transparent" }}>
      <div
        style={{
          position: "absolute",
          right: cardRight,
          bottom: cardBottom,
          width: cardW,
          opacity,
          transform: `scale(${scale})`,
          transformOrigin: "right bottom",
          backgroundColor: colors.surface,
          borderLeft: `2px solid ${colors.accent}`,
          borderRadius: 10,
          padding: "22px 28px",
          fontFamily: `${interFamily}, ${fonts.sans}`,
          filter:
            "drop-shadow(0 24px 48px rgba(0,0,0,0.65)) drop-shadow(0 4px 8px rgba(0,0,0,0.6))",
        }}
      >
        {/* Eyebrow + question header */}
        <div
          style={{
            fontSize: 13,
            color: colors.fgMuted,
            letterSpacing: 3,
            textTransform: "uppercase",
            marginBottom: 6,
          }}
        >
          Allow this tool to run?
        </div>
        <div
          style={{
            fontSize: 24,
            fontWeight: 600,
            color: colors.fg,
            marginBottom: 18,
            lineHeight: 1.2,
          }}
        >
          Claude wants to access <span style={{ color: colors.accent }}>{subject}</span>
        </div>

        {/* Option rows with stagger */}
        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          {rows.map((r, i) => {
            const rowSpring = spring({
              frame: frame - i * 5 - 4,
              fps,
              config: springConf.snappy,
              durationInFrames: fps * 0.35,
            });
            const wipe = (1 - rowSpring) * 100;
            return (
              <div
                key={i}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 18,
                  padding: "12px 16px",
                  backgroundColor: colors.bg,
                  borderLeft: `2px solid ${r.color}`,
                  borderRadius: 6,
                  opacity: rowSpring,
                  clipPath: `inset(0 ${wipe}% 0 0)`,
                  transform: `translateX(${(1 - rowSpring) * -8}px)`,
                }}
              >
                <div style={{ flex: 1 }}>
                  <div
                    style={{
                      fontSize: 18,
                      fontWeight: 600,
                      color: colors.fg,
                      marginBottom: 3,
                    }}
                  >
                    {r.label}
                  </div>
                  <div
                    style={{
                      fontSize: 13,
                      color: colors.fgMuted,
                      fontWeight: 400,
                    }}
                  >
                    {r.desc}
                  </div>
                </div>
                <div
                  style={{
                    fontFamily: `${monoFamily}, ${fonts.mono}`,
                    fontSize: 17,
                    fontWeight: 500,
                    color: r.color,
                    border: `1.5px solid ${r.color}`,
                    borderRadius: 5,
                    width: 34,
                    height: 34,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                  }}
                >
                  {r.key}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </AbsoluteFill>
  );
};
