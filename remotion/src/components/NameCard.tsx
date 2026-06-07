import {
  AbsoluteFill,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { springs as springConf } from "../theme";
import { useFonts, useTheme } from "../themes/context";
import { onSurface, onSurfaceMuted } from "../themes/contrast";

export interface NameCardProps {
  name: string;
  title: string;
  website?: string;
  tiktok?: string;
  github?: string;
  linkedin?: string;
  durationSeconds: number;
}

// Lower-left identity card. Used during the intro chapter to surface the
// presenter's name, role, and socials. Matches the engineer-documentary
// register: dark surface, Geist + JetBrains Mono, amber accent rule,
// per-line stagger entry, clip-path wipe.
export const NameCard: React.FC<NameCardProps> = ({
  name,
  title,
  website,
  tiktok,
  github,
  linkedin,
  durationSeconds,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const theme = useTheme();
  const fonts = useFonts();

  const textPrimary = onSurface(theme);
  const textMuted = onSurfaceMuted(theme);

  const enter = spring({
    frame,
    fps,
    config: springConf.crisp,
    durationInFrames: fps * 0.7,
  });

  const exitStart = durationSeconds * fps - fps * 0.5;
  const exitSpring = spring({
    frame: frame - exitStart,
    fps,
    config: { damping: 18, stiffness: 200, mass: 0.5 },
    durationInFrames: fps * 0.4,
  });
  const exit = Math.min(1, Math.max(0, exitSpring));

  const opacity = enter * (1 - exit);
  const lift = interpolate(enter, [0, 1], [14, 0]);

  const enterWipe = (1 - enter) * 100;
  const exitWipe = exit * 100;
  const clip = `inset(0 ${exitWipe}% 0 ${enterWipe}%)`;

  const ruleScale = spring({
    frame: frame - Math.round(fps * 0.18),
    fps,
    config: springConf.crisp,
    durationInFrames: fps * 0.5,
  });

  const linePairs: { label: string; value: string }[] = [];
  if (website) linePairs.push({ label: "WEB", value: website });
  if (tiktok) linePairs.push({ label: "TIKTOK", value: tiktok });
  if (github) linePairs.push({ label: "GITHUB", value: github });
  if (linkedin) linePairs.push({ label: "LINKEDIN", value: linkedin });

  return (
    <AbsoluteFill style={{ pointerEvents: "none", backgroundColor: "transparent" }}>
      <div
        style={{
          position: "absolute",
          left: 96,
          bottom: 140,
          opacity,
          transform: `translateY(${lift}px)`,
          clipPath: clip,
          WebkitClipPath: clip,
          filter:
            "drop-shadow(0 18px 32px rgba(0,0,0,0.5)) drop-shadow(0 6px 12px rgba(0,0,0,0.35))",
        }}
      >
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            gap: 10,
            padding: "22px 30px 24px 30px",
            backgroundColor: theme.palette.surface,
            border: `1px solid ${theme.palette.border}`,
            borderRadius: 14,
            minWidth: 460,
            backdropFilter: "blur(6px)",
          }}
        >
          {/* Eyebrow rule (amber, scales in) */}
          <div
            style={{
              height: 2,
              width: 64,
              backgroundColor: theme.palette.accent,
              transform: `scaleX(${ruleScale}) translateZ(0)`,
              transformOrigin: "left center",
              marginBottom: 4,
            }}
          />

          <div
            style={{
              fontFamily: fonts.sans,
              fontWeight: 700,
              fontSize: 44,
              lineHeight: 1.05,
              color: textPrimary,
              letterSpacing: -0.6,
            }}
          >
            {name}
          </div>

          <div
            style={{
              fontFamily: fonts.mono,
              fontWeight: 500,
              fontSize: 18,
              color: textMuted,
              letterSpacing: 0.4,
              marginBottom: 8,
            }}
          >
            {title}
          </div>

          <div
            style={{
              display: "grid",
              gridTemplateColumns: "auto 1fr",
              columnGap: 18,
              rowGap: 6,
              fontFamily: fonts.mono,
              fontSize: 16,
            }}
          >
            {linePairs.map((p) => (
              <FragRow
                key={p.label}
                label={p.label}
                value={p.value}
                labelColor={textMuted}
                valueColor={textPrimary}
              />
            ))}
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

const FragRow: React.FC<{
  label: string;
  value: string;
  labelColor: string;
  valueColor: string;
}> = ({ label, value, labelColor, valueColor }) => (
  <>
    <span
      style={{
        // orphan token: colors.fgDim -> theme.palette.fgMuted, resolved as
        // onSurfaceMuted by the parent (label sits on the surface plate).
        color: labelColor,
        letterSpacing: 1.2,
        textAlign: "right",
        alignSelf: "center",
      }}
    >
      {label}
    </span>
    <span style={{ color: valueColor, alignSelf: "center" }}>{value}</span>
  </>
);
