import {
  AbsoluteFill,
  OffthreadVideo,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { springs as springConf } from "../theme";

export interface FloatingVideoProps {
  src: string;
  widthPct: number;
  anchor: "center" | "upper-left" | "upper-right" | "lower-left" | "lower-right";
  durationSeconds: number;
  muted?: boolean;
  // Hold-then-play-then-hold pacing
  holdSeconds?: number;
  sourceDurationSeconds?: number;
}

// Floating video overlay with hold/play/hold pacing. Same enter/exit motion
// register as FloatingImage. The inner OffthreadVideo is frozen on the first
// frame for `holdSeconds`, plays through at normal speed, then freezes on the
// last frame for another `holdSeconds` before the outer exit animation runs.
export const FloatingVideo: React.FC<FloatingVideoProps> = ({
  src,
  widthPct,
  anchor,
  durationSeconds,
  muted = true,
  holdSeconds = 0.5,
  sourceDurationSeconds,
}) => {
  const frame = useCurrentFrame();
  const { fps, width: vw } = useVideoConfig();

  const enter = spring({
    frame,
    fps,
    config: springConf.crisp,
    durationInFrames: fps * 0.6,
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
  const scale = 0.94 + 0.06 * enter * (1 - exit * 0.5);
  const lift = interpolate(frame, [0, fps * durationSeconds], [12, -6]);

  const enterWipe = (1 - enter) * 100;
  const exitWipe = exit * 100;
  const clip = `inset(0 ${exitWipe}% 0 ${enterWipe}%)`;

  const videoW = Math.round(vw * widthPct);

  const position = (() => {
    switch (anchor) {
      case "upper-left":
        return { left: 96, top: 120, transform: "" };
      case "upper-right":
        return { right: 96, top: 120, transform: "" };
      case "lower-left":
        return { left: 96, bottom: 140, transform: "" };
      case "lower-right":
        return { right: 96, bottom: 140, transform: "" };
      case "center":
      default:
        return { left: "50%", top: "50%", transform: "translate(-50%, -50%)" };
    }
  })();

  const holdFrames = Math.round(holdSeconds * fps);
  const totalFrames = Math.round(durationSeconds * fps);
  // Default to the rest of the chip lifetime if source duration unspecified.
  const sourceFrames = sourceDurationSeconds
    ? Math.round(sourceDurationSeconds * fps)
    : Math.max(1, totalFrames - 2 * holdFrames);
  // Last visible source frame (clamped so we don't seek past the end).
  const lastFrame = Math.max(0, sourceFrames - 1);

  return (
    <AbsoluteFill style={{ pointerEvents: "none", backgroundColor: "transparent" }}>
      <div
        style={{
          position: "absolute",
          ...position,
          width: videoW,
          opacity,
          transform: `${position.transform} translateY(${lift}px) scale(${scale})`,
          transformOrigin: "center center",
          clipPath: clip,
          WebkitClipPath: clip,
          filter:
            "drop-shadow(0 18px 32px rgba(0,0,0,0.45)) drop-shadow(0 6px 12px rgba(0,0,0,0.3))",
          borderRadius: 18,
          overflow: "hidden",
        }}
      >
        {/* Hold on first frame */}
        <Sequence durationInFrames={holdFrames} layout="none">
          <OffthreadVideo
            src={staticFile(src)}
            muted={muted}
            playbackRate={0.0001}
            style={videoStyle}
          />
        </Sequence>

        {/* Play through */}
        <Sequence from={holdFrames} durationInFrames={sourceFrames} layout="none">
          <OffthreadVideo
            src={staticFile(src)}
            muted={muted}
            style={videoStyle}
          />
        </Sequence>

        {/* Hold on last frame */}
        <Sequence
          from={holdFrames + sourceFrames}
          durationInFrames={Math.max(0, totalFrames - holdFrames - sourceFrames)}
          layout="none"
        >
          <OffthreadVideo
            src={staticFile(src)}
            muted={muted}
            playbackRate={0.0001}
            startFrom={lastFrame}
            style={videoStyle}
          />
        </Sequence>
      </div>
    </AbsoluteFill>
  );
};

const videoStyle: React.CSSProperties = {
  display: "block",
  width: "100%",
  height: "auto",
  borderRadius: 18,
};
