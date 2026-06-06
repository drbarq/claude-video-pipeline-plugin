import type { VideoTheme } from "./types";
// Self-contained presets under src/themes/presets/ (NOT the external /designs dir,
// which would escape tsconfig include:['src/**/*'] and break bundling). Each file
// exports a differently-named const, so we normalize them into one uniform
// registry here. The engineer preset is hand-authored (the pipeline default);
// the other four are remstyle-generated design tokens.
import { engineer_theme } from "./presets/engineer";
import { industrial_developer_theme } from "./presets/industrial_developer";
import { apple_vercel_theme } from "./presets/apple_vercel";
import { blade_runner_theme } from "./presets/blade_runner";
import { notion_ish_theme } from "./presets/notion_ish";

export type ThemeId =
  | "engineer"
  | "industrial_developer"
  | "apple_vercel"
  | "blade_runner"
  | "notion_ish";

export const themes: Record<ThemeId, VideoTheme> = {
  engineer: engineer_theme,
  industrial_developer: industrial_developer_theme,
  apple_vercel: apple_vercel_theme,
  blade_runner: blade_runner_theme,
  notion_ish: notion_ish_theme,
};

// Ordered list for building compositions / contact sheets. Engineer (the default)
// leads.
export const themeList: { id: ThemeId; label: string }[] = [
  { id: "engineer", label: engineer_theme.themeName },
  { id: "industrial_developer", label: industrial_developer_theme.themeName },
  { id: "apple_vercel", label: apple_vercel_theme.themeName },
  { id: "blade_runner", label: blade_runner_theme.themeName },
  { id: "notion_ish", label: notion_ish_theme.themeName },
];

export const DEFAULT_THEME_ID: ThemeId = "engineer";

export const getTheme = (id: ThemeId): VideoTheme => themes[id];
