import { z } from "zod";

// ─────────────────────────────────────────────────────────────────────────
// Animation config schema — drives EpisodeOverlays per-episode.
// Lives at renders/{episode}/animations-{variant}.json
//
// Every section is optional. If an episode doesn't need a schematic, omit it.
// Times are in seconds on the refined-{variant}.mp4 timeline.
// ─────────────────────────────────────────────────────────────────────────

export const anchorEnum = z.enum([
  "upper-right",
  "upper-left",
  "lower-right",
  "lower-left",
]);

export const titleConfigSchema = z.object({
  start: z.number().default(0),
  duration: z.number().default(14),
  series: z.string(),
  episode: z.string(),
  title: z.string(),
});

export const chapterConfigSchema = z.object({
  start: z.number(),
  duration: z.number().default(3.5),
  label: z.string(),
});

export const ladderRungSchema = z.object({
  label: z.string(),
  sub: z.string().default(""),
  active: z.boolean().optional(),
});

export const ladderConfigSchema = z.object({
  start: z.number(),
  duration: z.number().default(8.0),
  rungs: z.array(ladderRungSchema),
  caption: z.string().default("PERMISSION LADDER"),
});

export const keyTermConfigSchema = z.object({
  start: z.number(),
  duration: z.number().default(4.5),
  term: z.string(),
  definition: z.string(),
  anchor: anchorEnum.default("upper-right"),
});

export const schematicConfigSchema = z.object({
  start: z.number(),
  duration: z.number().default(8.7),
  // For now only "padlock" is implemented. Add "file-tree", "server-rack", etc.
  // as future episodes need them.
  kind: z.enum(["padlock"]).default("padlock"),
  eyebrow: z.string().default("MENTAL MODEL"),
});

export const permissionDialogConfigSchema = z.object({
  start: z.number(),
  duration: z.number().default(5.0),
  subject: z.string().default("this app"),
});

export const promptUnderlineConfigSchema = z.object({
  start: z.number(),
  duration: z.number().default(4.5),
  x: z.number(),
  y: z.number(),
  width: z.number(),
});

export const networkClosureConfigSchema = z.object({
  start: z.number(),
  duration: z.number().default(11.5),
  satellites: z.array(z.string()).default(["Calendar", "Drive", "Inbox"]),
});

export const floatingImageAnchorEnum = z.enum([
  "center",
  "upper-left",
  "upper-right",
  "lower-left",
  "lower-right",
]);

export const floatingImageConfigSchema = z.object({
  start: z.number(),
  duration: z.number().default(10),
  src: z.string(),
  width_pct: z.number().default(0.6),
  anchor: floatingImageAnchorEnum.default("center"),
});

export const nameCardConfigSchema = z.object({
  start: z.number(),
  duration: z.number().default(10),
  name: z.string(),
  title: z.string(),
  website: z.string().optional(),
  tiktok: z.string().optional(),
  github: z.string().optional(),
  linkedin: z.string().optional(),
});

export const floatingVideoConfigSchema = z.object({
  start: z.number(),
  duration: z.number().default(3),
  src: z.string(),
  width_pct: z.number().default(0.6),
  anchor: floatingImageAnchorEnum.default("center"),
  muted: z.boolean().default(true),
  // Hold-then-play-then-hold pacing. The chip enters frozen on frame 0 of the
  // source for `hold_seconds`, plays through the source at normal speed for
  // `source_duration_seconds`, then freezes on the last frame for another
  // `hold_seconds` before exiting. visualize_episode.py auto-fills
  // source_duration_seconds via ffprobe if omitted.
  hold_seconds: z.number().default(0.5),
  source_duration_seconds: z.number().optional(),
});

export const windowSchema = z.object({
  from: z.number(),
  to: z.number(),
});

export const episodeConfigSchema = z.object({
  // Top-level metadata
  episode: z.string(),
  variant: z.string(),
  duration_seconds: z.number(),
  fps: z.number().default(30),

  // Sections — all optional
  title: titleConfigSchema.optional(),
  chapters: z.array(chapterConfigSchema).optional(),
  ladder: ladderConfigSchema.optional(),
  key_terms: z.array(keyTermConfigSchema).optional(),
  schematic: schematicConfigSchema.optional(),
  permission_dialog: permissionDialogConfigSchema.optional(),
  prompt_underline: promptUnderlineConfigSchema.optional(),
  network_closure: networkClosureConfigSchema.optional(),
  floating_image: floatingImageConfigSchema.optional(),
  floating_images: z.array(floatingImageConfigSchema).optional(),
  floating_video: floatingVideoConfigSchema.optional(),
  floating_videos: z.array(floatingVideoConfigSchema).optional(),
  name_card: nameCardConfigSchema.optional(),

  // Engineer-documentary film texture (vignette + grain + accent register strip).
  // Opt-in — default OFF for a clean, flat look. Set true for the legacy aesthetic.
  texture: z.boolean().default(false),

  // Texture coordination (only used when `texture` is true)
  sledgehammer_windows: z.array(windowSchema).optional(),
  chip_fire_seconds: z.array(z.number()).optional(),
});

export type EpisodeConfig = z.infer<typeof episodeConfigSchema>;
export type TitleConfig = z.infer<typeof titleConfigSchema>;
export type ChapterConfig = z.infer<typeof chapterConfigSchema>;
export type LadderConfig = z.infer<typeof ladderConfigSchema>;
export type KeyTermConfig = z.infer<typeof keyTermConfigSchema>;
export type SchematicConfig = z.infer<typeof schematicConfigSchema>;
export type PermissionDialogConfig = z.infer<typeof permissionDialogConfigSchema>;
export type PromptUnderlineConfig = z.infer<typeof promptUnderlineConfigSchema>;
export type NetworkClosureConfig = z.infer<typeof networkClosureConfigSchema>;
export type FloatingImageConfig = z.infer<typeof floatingImageConfigSchema>;
export type FloatingVideoConfig = z.infer<typeof floatingVideoConfigSchema>;
export type NameCardConfig = z.infer<typeof nameCardConfigSchema>;
