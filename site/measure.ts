import { existsSync } from "node:fs";
import { join } from "node:path";
import { address, projects, type Project } from "./projects";

const data = join(import.meta.dir, "projects.json");
const [clones, ...chosen] = process.argv.slice(2);
if (!clones || !existsSync(clones)) {
  console.error("usage: bun site/measure.ts FOLDER_WITH_CLONES [REPOSITORY...]");
  process.exit(2);
}

async function git(repo: string, ...words: string[]): Promise<string> {
  const child = Bun.spawn(["git", "-C", join(clones, repo), ...words], { stderr: "pipe" });
  const text = await new Response(child.stdout).text();
  if (await child.exited) throw new Error(`${repo}: ${await new Response(child.stderr).text()}`);
  return text;
}

async function blood(repo: string): Promise<{ lines: number; tests: number }> {
  const text = await git(repo, "grep", "-hI", "-e", "[^[:space:]]", "origin/main", "--", "*.blood");
  const lines = text.trimEnd().split("\n");
  return { lines: lines.length, tests: lines.filter(line => /^\s*test\s+r?#*"/.test(line)).length };
}

async function download(project: Project): Promise<number> {
  const file = `${address(project)}${project.module ?? `${project.name.toLowerCase()}.wasm`}`;
  const reply = await fetch(file, { headers: { "Accept-Encoding": "gzip" }, decompress: false });
  if (!reply.ok) throw new Error(`${file}: ${reply.status}`);
  return (await reply.arrayBuffer()).byteLength;
}

let text = await Bun.file(data).text();
for (const project of projects) {
  if (!project.live || (chosen.length && !chosen.includes(project.repo))) continue;
  const { lines, tests } = await blood(project.repo);
  const wasm = await download(project);
  const measured = `"lines": ${lines}, "tests": ${tests}, "wasm": ${wasm}`;
  const start = text.indexOf(`"repo": "${project.repo}"`);
  const end = text.indexOf('"repo": ', start + 1);
  const entry = text.slice(start, end < 0 ? undefined : end);
  const changed = /"lines": /.test(entry)
    ? entry.replace(/"lines": \d+, "tests": \d+, "wasm": \d+/, measured)
    : entry.replace(/"do": /, `${measured},\n          "do": `);
  text = text.replace(entry, () => changed);
  console.log(project.name, measured, (await git(project.repo, "rev-parse", "--short", "origin/main")).trim());
}
const today = new Date().toISOString().slice(0, 10);
await Bun.write(data, text.replace(/"measured": "[^"]*"/, `"measured": "${today}"`));
