import { mkdirSync, mkdtempSync, rmSync } from "node:fs";
import { join } from "node:path";
import { Browser } from "./browser";
import { address, picture, projects, widths, type View } from "./projects";

const folder = join(import.meta.dir, "pictures");

async function run(...words: string[]) {
  const child = Bun.spawn(words, { stdout: "ignore", stderr: "pipe" });
  if (await child.exited) throw new Error(`${words[0]}: ${await new Response(child.stderr).text()}`);
}

async function photograph(page: string, view: View): Promise<Uint8Array> {
  const { status } = await fetch(page);
  if (status !== 200) throw new Error(`${page} answers ${status}, so there is nothing to photograph yet`);
  const browser = await Browser.open();
  try {
    const shot = {
      width: view.width ?? 1280,
      height: view.height ?? 800,
      scale: widths.at(-1)! / view.w,
      wait: view.wait ?? 5,
      run: view.run,
      clip: { x: view.x, y: view.y, width: view.w, height: (view.w * 5) / 8 },
    };
    await browser.visit(page, shot);
    return await browser.picture(shot);
  } finally {
    await browser.close();
  }
}

async function store(name: string, bytes: Uint8Array) {
  const scratch = mkdtempSync(join(folder, "."));
  try {
    const original = join(scratch, "original.png");
    await Bun.write(original, bytes);
    for (const width of widths) {
      const small = join(scratch, `${width}.png`);
      const crop = ["-gravity", "north", "-extent", `${width}x${(width * 5) / 8}`];
      await run("magick", original, "-resize", `${width}x`, ...crop, "+repage", "-strip", small);
      await run("avifenc", "-q", width > 1000 ? "52" : "62", "-s", "3", "-y", "444", small, join(folder, `${name}-${width}.avif`));
    }
    await run("magick", join(scratch, "800.png"), "-define", "webp:use-sharp-yuv=true", "-quality", "82", join(folder, `${name}.webp`));
  } finally {
    rmSync(scratch, { recursive: true, force: true });
  }
}

const [repo, file] = process.argv.slice(2);
const project = projects.find(project => project.repo === repo);
if (!project) {
  console.error(`usage: bun site/picture.ts REPOSITORY [PNG]\n${repo ? `${repo} is not in site/projects.json` : ""}`);
  process.exit(2);
}
mkdirSync(folder, { recursive: true });
await store(picture(project), file
  ? await Bun.file(file).bytes()
  : await photograph(address(project), project.view ?? { x: 0, y: 0, w: 1280 }));
console.log(`site/pictures/${picture(project)}-{${widths}}.avif and ${picture(project)}.webp`);
