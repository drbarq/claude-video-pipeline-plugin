import {
  AbsoluteFill,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { easings } from "../theme";
import { useTheme } from "../themes/context";

export interface PromptUnderlineProps {
  // Underline coords on the 1920x1080 design canvas, anchored to the on-screen
  // prompt position in the source recording.
  x: number;
  y: number;
  width: number;
}

// Thin amber underline that draws beneath the prompt text in the presenter's screen-rec.
// 300ms draw, holds, fades. Anchored to source coords.
export const PromptUnderline: React.FC<PromptUnderlineProps> = ({
  x,
  y,
  width: lineW,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const theme = useTheme();

  const draw = interpolate(frame, [0, fps * 0.3], [0, 1], {
    easing: easings.draw,
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const fadeOut = interpolate(
    frame,
    [durationInFrames - fps * 0.4, durationInFrames],
    [1, 0],
    {
      easing: easings.exit,
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    },
  );
  const opacity = fadeOut;

  return (
    <AbsoluteFill style={{ backgroundColor: "transparent", opacity }}>
      <svg
        width="1920"
        height="1080"
        viewBox="0 0 1920 1080"
        style={{ position: "absolute", inset: 0 }}
      >
        <line
          x1={x}
          y1={y}
          x2={x + lineW}
          y2={y}
          stroke={theme.palette.accent}
          strokeWidth={3}
          strokeLinecap="round"
          pathLength={1}
          strokeDasharray={`${draw} 1`}
        />
      </svg>
    </AbsoluteFill>
  );
};
