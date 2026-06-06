import { Config } from "@remotion/cli/config";

// Codec/pixel format is set per-render via CLI flags:
//   --codec=h264 --pixel-format=yuv420p          (opaque overlays / title card)
//   --codec=vp9  --pixel-format=yuva420p         (transparent overlays for ffmpeg compositing)
Config.setVideoImageFormat("png");
Config.setConcurrency(4);
