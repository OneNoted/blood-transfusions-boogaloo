import { existsSync } from "node:fs";
import { join } from "node:path";
import data from "./projects.json";

export type View = { x: number; y: number; w: number; width?: number; height?: number; wait?: number; run?: string };

export type Project = {
  repo: string;
  name: string;
  what: string;
  do: string;
  live: boolean;
  alt?: string;
  view?: View;
  module?: string;
  lines?: number;
  tests?: number;
  wasm?: number;
};

export type Shown = Project & { alt: string; lines: number; tests: number; wasm: number };

export type Group = { title: string; short: string; category: string; projects: Project[] };

export const widths = [800, 1600];
export const measured = data.measured;
export const groups: Group[] = data.groups;
export const projects = groups.flatMap(group => group.projects);

export const address = (project: Project) => `https://onenoted.github.io/${project.repo}/`;
export const source = (project: Project) => `https://github.com/OneNoted/${project.repo}`;
export const safe = (text: string) =>
  text.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;");
export const picture = (project: Project) => project.name.toLowerCase();
export const pictures = (project: Project) => [
  ...widths.map(width => `${picture(project)}-${width}.avif`),
  `${picture(project)}.webp`,
];

export function missing(project: Project): string[] {
  return [
    ...(project.live ? [] : ["a live page"]),
    ...pictures(project).filter(file => !existsSync(join(import.meta.dir, "pictures", file))).map(file => `site/pictures/${file}`),
    ...(["alt", "lines", "tests", "wasm"] as const).filter(field => !project[field]).map(field => `"${field}"`),
  ];
}

export const isShown = (project: Project): project is Shown => missing(project).length === 0;
