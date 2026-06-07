import {
  AbsoluteFill,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { colors, easings, texture } from "../theme";
import { useTheme } from "../themes/context";

export interface TextureLayerProps {
  // Each window is in frames — strip is suppressed during these spans.
  sledgehammerWindows: Array<{ from: number; to: number }>;
  // Frame numbers at which a chip fires — strip pulses for 200ms.
  chipFireFrames: number[];
}

export const TextureLayer: React.FC<TextureLayerProps> = ({
  sledgehammerWindows,
  chipFireFrames,
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const theme = useTheme();

  // Sledgehammer suppression: strip is fully invisible during a window,
  // with a 200ms ease-in before the window and ease-out after.
  const fade = fps * 0.2;
  let sledgehammerMul = 1;
  for (const w of sledgehammerWindows) {
    if (frame >= w.from - fade && frame <= w.to + fade) {
      const inn = interpolate(frame, [w.from - fade, w.from], [1, 0], {
        easing: easings.exit,
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
      const out = interpolate(frame, [w.to, w.to + fade], [0, 1], {
        easing: easings.enter,
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
      sledgehammerMul = Math.min(sledgehammerMul, Math.min(inn, out));
    }
  }

  // Chip-fire pulse: opacity boost +40% over 80ms in / 200ms hold / 120ms out.
  let pulse = 0;
  for (const f of chipFireFrames) {
    if (frame >= f - fps * 0.08 && frame <= f + fps * 0.5) {
      const p = interpolate(
        frame,
        [f - fps * 0.08, f, f + fps * 0.28, f + fps * 0.5],
        [0, 0.4, 0.4, 0],
        {
          easing: easings.enter,
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        },
      );
      pulse = Math.max(pulse, p);
    }
  }

  const baseOpacity = 0.6;
  const stripOpacity = Math.max(0, (baseOpacity + pulse) * sledgehammerMul);

  // Register strip y position
  const stripY = Math.round(height * texture.registerStripY);
  const stripH = texture.registerStripThickness;

  // Grain seed cycles every 8 frames so noise feels "alive" without being chaotic.
  const grainSeed = (frame % 16) + 1;

  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      {/* Vignette */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background: `radial-gradient(ellipse at center, transparent 55%, ${colors.vignetteShadow} 100%)`,
          opacity: sledgehammerMul,
        }}
      />

      {/* Film grain */}
      <svg
        width="100%"
        height="100%"
        style={{
          position: "absolute",
          inset: 0,
          mixBlendMode: "overlay",
          opacity: texture.noiseOpacity,
        }}
      >
        <filter id="grain">
          <feTurbulence
            type="fractalNoise"
            baseFrequency="0.9"
            numOctaves="2"
            seed={grainSeed}
          />
          <feColorMatrix type="saturate" values="0" />
        </filter>
        <rect width="100%" height="100%" filter="url(#grain)" />
      </svg>

      {/* Register strip */}
      <div
        style={{
          position: "absolute",
          top: stripY,
          left: 0,
          width: width,
          height: stripH,
          backgroundColor: theme.palette.accent,
          opacity: stripOpacity,
        }}
      />
    </AbsoluteFill>
  );
};
