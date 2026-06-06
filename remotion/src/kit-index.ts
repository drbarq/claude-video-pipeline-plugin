import { registerRoot } from "remotion";
import { KitRoot } from "./kit/KitRoot";

// Separate entry for the remstyle design layer, decoupled from the episode
// path's src/index.ts -> Root.tsx (which carries a pre-existing node:fs bundle
// issue). See KitRoot.tsx for rationale.
registerRoot(KitRoot);
