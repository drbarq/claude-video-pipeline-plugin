import {
  AbsoluteFill,
  Img,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { springs as springConf } from "../theme";

export interface FloatingImageProps {
  src: string;
  widthPct: number;
  anchor: "center" | "upper-left" | "upper-right" | "lower-left" | "lower-right";
  durationSeconds: number;
}

// Centered (or corner-anchored) floating image overlay. Springs in, lifts
// gently, springs out. Used for diagrams/cheat-sheet visuals that the presenter
// references while talking on-camera.
export const FloatingImage: React.FC<FloatingImageProps> = ({
  src,
  widthPct,
  anchor,
  durationSeconds,
}) => {
  const frame = useCurrentFrame();
  const { fps, width: vw, height: vh } = useVideoConfig();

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

  const imgW = Math.round(vw * widthPct);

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

  return (
    <AbsoluteFill style={{ pointerEvents: "none", backgroundColor: "transparent" }}>
      <div
        style={{
          position: "absolute",
          ...position,
          width: imgW,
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
        <Img
          src={staticFile(src)}
          style={{
            display: "block",
            width: "100%",
            height: "auto",
            borderRadius: 18,
          }}
        />
      </div>
    </AbsoluteFill>
  );
};
