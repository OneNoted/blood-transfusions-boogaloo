import { copyFileSync, cpSync, mkdirSync, rmSync } from "node:fs";
import { join } from "node:path";
import { base, coming, page, shown } from "./page";
import { address, missing, picture, pictures, safe, source, type Project } from "./projects";

const root = join(import.meta.dir, "..");
const out = join(root, "build/site");
const readme = join(root, "README.md");
const start = "\n## Projects\n";
const end = "\n## Try a project\n";
const checking = process.argv.includes("--check");

const cell = (text: string) => safe(text).replaceAll("|", "\\|");

function row(project: Project): string {
  const image = `<img src="site/pictures/${picture(project)}.webp" width="260" alt="${cell(project.alt!)}">`;
  const about = `**[${cell(project.name)}](${address(project)})**, ${cell(project.what)}`;
  return `| [${image}](${address(project)}) | ${about}<br>${cell(project.do)} [Source](${source(project)}) |`;
}

function list(): string {
  const table = ["| Click&nbsp;to&nbsp;open | |", "| --- | --- |", ...shown.map(row)].join("\n");
  if (coming.length === 0) return table;
  const rest = coming.map(project => `- **[${project.name}](${source(project)})**, ${project.what}. ${project.do}`);
  return `${table}\n\nStill being moved to the current Blood, so there is no page to open yet:\n\n${rest.join("\n")}`;
}

function withList(text: string): string {
  const [before, after] = [text.indexOf(start), text.indexOf(end)];
  if (before < 0 || after < before) throw new Error(`README.md needs the headings ${start.trim()} and ${end.trim()}`);
  return `${text.slice(0, before)}${start}\n${list()}\n${text.slice(after)}`;
}

async function status(url: string, tries = 4): Promise<string> {
  const answer = await fetch(url, { method: "HEAD" }).then(reply => String(reply.status), error => String(error));
  if (/^[2-4]\d\d$/.test(answer) && answer !== "429" || tries === 1) return answer;
  await Bun.sleep(5000);
  return status(url, tries - 1);
}

async function dead(html: string): Promise<string[]> {
  const links = [...html.matchAll(/<a [^>]*href="(https:[^"#]+)/g)].map(match => match[1].replaceAll("&amp;", "&"));
  const waiting = [...new Set(links)];
  const faults: string[] = [];
  const worker = async () => {
    for (let url = waiting.shift(); url; url = waiting.shift()) {
      const answer = await status(url);
      if (answer !== "200") faults.push(`${url} answers ${answer}`);
    }
  };
  await Promise.all(Array.from({ length: 6 }, worker));
  return faults;
}

rmSync(out, { recursive: true, force: true });
mkdirSync(join(out, "pictures"), { recursive: true });
cpSync(join(import.meta.dir, "fonts"), join(out, "fonts"), { recursive: true });
for (const file of ["mark.svg", "touch.png", "card.jpg"]) copyFileSync(join(import.meta.dir, file), join(out, file));
for (const file of shown.flatMap(pictures)) copyFileSync(join(import.meta.dir, "pictures", file), join(out, "pictures", file));
const style = await Bun.file(join(import.meta.dir, "style.css")).text();
const html = page(style.replace(/\s+/g, " "));
await Bun.write(join(out, "index.html"), html);
await Bun.write(join(out, "sitemap.xml"), `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>${base}</loc></url></urlset>\n`);

console.log(`${shown.length} programs on the page`);
for (const project of coming.filter(project => !project.live)) console.log(`${project.repo} is left out, it is not live`);
const broken = coming.filter(project => project.live).map(project => `${project.repo} is live but left out, it needs ${missing(project).join(", ")}`);

const before = await Bun.file(readme).text();
const after = withList(before);
if (!checking && !broken.length && after !== before) await Bun.write(readme, after);
const faults = [
  ...broken,
  ...(checking && after !== before ? ["The list in README.md is old: run bun site/build.ts and commit it"] : []),
  ...(checking ? await dead(html) : []),
];
for (const fault of faults) console.error(fault);
if (faults.length) process.exitCode = 1;
