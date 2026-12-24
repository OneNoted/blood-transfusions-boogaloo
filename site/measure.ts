import { existsSync } from "node:fs";
import { join } from "node:path";
import { address, projects, source, type Project } from "./projects";

const data = join(import.meta.dir, "projects.json");
const [clones, ...others] = process.argv.slice(2);
if (!clones || !existsSync(clones) || others.length) {
  console.error("usage: bun site/measure.ts FOLDER_WITH_CLONES\nIt measures every live project, so that all numbers are of the same day.");
  process.exit(2);
}

async function git(...words: string[]): Promise<string> {
  const child = Bun.spawn(["git", ...words], { stderr: "pipe" });
  const text = await new Response(child.stdout).text();
  if (await child.exited) throw new Error(`git ${words.join(" ")}: ${await new Response(child.stderr).text()}`);
  return text.trimEnd();
}

async function newest(project: Project): Promise<string> {
  const clone = join(clones, project.repo);
  const here = await git("-C", clone, "rev-parse", "origin/main");
  const [there] = (await git("ls-remote", source(project), "refs/heads/main")).split("\t");
  if (here !== there) throw new Error(`${clone} is behind GitHub: run git fetch there`);
  return here;
}

const literal = /\br(#*)"[\s\S]*?"\1|"(?:\\.|[^"\\\n])*"/g;
const withoutStoredText = (code: string) => code.replace(literal, text => (text.includes("\n") ? 'r""' : text));

async function blood(project: Project, commit: string): Promise<{ lines: number; tests: number }> {
  const text = await git("-C", join(clones, project.repo), "grep", "-ha", "-e", "", commit, "--", "*.blood");
  const lines = withoutStoredText(text).split("\n").filter(line => line.trim());
  return { lines: lines.length, tests: lines.filter(line => /^\s*test\s+r?#*"/.test(line)).length };
}

async function download(project: Project): Promise<number> {
  const file = `${address(project)}${project.module ?? `${project.name.toLowerCase()}.wasm`}`;
  const reply = await fetch(file, { headers: { "Accept-Encoding": "gzip" }, decompress: false });
  if (!reply.ok) throw new Error(`${file} answers ${reply.status}`);
  return (await reply.arrayBuffer()).byteLength;
}

let text = await Bun.file(data).text();
for (const project of projects) {
  if (!project.live) {
    console.log(`${project.name} is not live`);
    continue;
  }
  const commit = await newest(project);
  const { lines, tests } = await blood(project, commit);
  const measured = `"lines": ${lines}, "tests": ${tests}, "wasm": ${await download(project)}`;
  const start = text.indexOf(`"repo": "${project.repo}"`);
  const end = text.indexOf('"repo": ', start + 1);
  const entry = text.slice(start, end < 0 ? undefined : end);
  const changed = /"lines": /.test(entry)
    ? entry.replace(/"lines": \d+, "tests": \d+, "wasm": \d+/, measured)
    : entry.replace(/"do": /, `${measured},\n          "do": `);
  text = text.replace(entry, () => changed);
  console.log(project.name, measured, commit.slice(0, 7));
}
const today = new Date().toISOString().slice(0, 10);
await Bun.write(data, text.replace(/"measured": "[^"]*"/, `"measured": "${today}"`));
