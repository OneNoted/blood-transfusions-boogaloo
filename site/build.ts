import { copyFileSync, cpSync, mkdirSync, rmSync } from "node:fs";
import { join } from "node:path";
import { base, coming, page, shown } from "./page";
import { address, isShown, missing, picture, pictures, source, type Project } from "./projects";

const root = join(import.meta.dir, "..");
const out = join(root, "build/site");
const readme = join(root, "README.md");
const start = "<!-- projects -->";
const end = "<!-- /projects -->";
const checking = process.argv.includes("--check");

function row(project: Project): string {
  if (!isShown(project)) return `| | **[${project.name}](${source(project)})**, ${project.what}. ${project.do} The live page is on its way. |`;
  const image = `<img src="site/pictures/${picture(project)}.webp" width="160" alt="${project.alt}">`;
  return `| [${image}](${address(project)}) | **[${project.name}](${address(project)})**, ${project.what}. ${project.do}<br>[Open ${project.name}](${address(project)}) or [read the source](${source(project)}). |`;
}

function withTable(text: string): string {
  const [before, after] = [text.indexOf(start), text.indexOf(end)];
  if (before < 0 || after < before) throw new Error(`README.md needs ${start} and ${end}`);
  const table = ["| Open&nbsp;in&nbsp;your&nbsp;browser | What you can do |", "| --- | --- |", ...[...shown, ...coming].map(row)].join("\n");
  return `${text.slice(0, before)}${start}\n\n${table}\n\n${text.slice(after)}`;
}

async function dead(): Promise<string[]> {
  const addresses = shown.flatMap(project => [address(project), source(project)]);
  const replies = await Promise.all(addresses.map(async url => ({ url, status: (await fetch(url, { method: "HEAD" })).status })));
  return replies.filter(reply => reply.status !== 200).map(reply => `${reply.url} answers ${reply.status}`);
}

rmSync(out, { recursive: true, force: true });
mkdirSync(join(out, "pictures"), { recursive: true });
cpSync(join(import.meta.dir, "fonts"), join(out, "fonts"), { recursive: true });
for (const file of ["mark.svg", "touch.png", "card.jpg"]) copyFileSync(join(import.meta.dir, file), join(out, file));
for (const file of shown.flatMap(pictures)) copyFileSync(join(import.meta.dir, "pictures", file), join(out, "pictures", file));
const style = await Bun.file(join(import.meta.dir, "style.css")).text();
await Bun.write(join(out, "index.html"), page(style.replace(/\s+/g, " ")));
await Bun.write(join(out, "sitemap.xml"), `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>${base}</loc></url></urlset>\n`);

console.log(`${shown.length} programs on the page`);
for (const project of coming) console.log(`${project.repo} is left out, it needs ${missing(project).join(", ")}`);

const before = await Bun.file(readme).text();
const after = withTable(before);
if (!checking) {
  if (after !== before) await Bun.write(readme, after);
} else {
  const faults = [...(after === before ? [] : ["The table in README.md is old: run bun site/build.ts and commit it"]), ...(await dead())];
  for (const fault of faults) console.error(fault);
  if (faults.length) process.exit(1);
}
