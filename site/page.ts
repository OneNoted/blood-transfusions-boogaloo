import { address, groups, isShown, measured, picture, projects, source, widths, type Group, type Project, type Shown } from "./projects";

export const base = "https://onenoted.github.io/blood-transfusions-boogaloo/";
const hub = "https://github.com/OneNoted/blood-transfusions-boogaloo";
const title = "Blood language examples: programs to try in your browser";

export const shown = projects.filter(isShown);
export const coming = projects.filter(project => !isShown(project));

const description = `${shown.length} programs written in Blood, a new programming language: games, a photo editor, a spreadsheet, simulators. Open each one in your browser.`;

type Size = "big" | "half" | "small";
type Row = { mirrored: boolean; tiles: { project: Shown; size: Size }[] };

const sizes: Record<Size, string> = {
  big: "(max-width: 700px) calc(100vw - 32px), (max-width: 1180px) 94vw, (max-width: 1480px) 66vw, 960px",
  half: "(max-width: 700px) calc(100vw - 32px), (max-width: 1480px) 46vw, 686px",
  small: "(max-width: 700px) calc(100vw - 32px), (max-width: 1180px) 46vw, (max-width: 1480px) 28vw, 412px",
};

const count = new Intl.NumberFormat("en");
const kilobytes = (bytes: number) => count.format(Math.round(bytes / 1000));
const total = (field: "lines" | "tests" | "wasm") => shown.reduce((sum, project) => sum + project[field], 0);
const words = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"];
const spoken = (number: number) => words[number] ?? count.format(number);
const capital = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);
const safe = (text: string) =>
  text.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;");
const anchor = (group: Group) => group.short.toLowerCase().replaceAll(" ", "-");
const date = new Intl.DateTimeFormat("en-GB", { dateStyle: "long", timeZone: "UTC" }).format(new Date(measured));

function rows(tiles: Shown[]): Shown[][] {
  if (tiles.length === 0) return [];
  const width = tiles.length === 2 || tiles.length === 4 ? 2 : 3;
  return [tiles.slice(0, width), ...rows(tiles.slice(width))];
}

let trios = 0;
function layout(tiles: Shown[]): Row[] {
  return rows(tiles).map(row => {
    if (row.length === 2) return { mirrored: false, tiles: row.map(project => ({ project, size: "half" })) };
    return {
      mirrored: row.length === 3 && trios++ % 2 === 1,
      tiles: row.map((project, index) => ({ project, size: index ? "small" : "big" })),
    };
  });
}

function tile({ project, size }: Row["tiles"][number]): string {
  const name = picture(project);
  const place = shown.indexOf(project);
  const loading = place < 3 ? (place === 0 ? 'fetchpriority="high"' : "") : 'loading="lazy"';
  return `
        <article class="${size}">
          <picture>
            <source type="image/avif" srcset="${widths.map(width => `pictures/${name}-${width}.avif ${width}w`).join(", ")}" sizes="${sizes[size]}">
            <img src="pictures/${name}.webp" alt="${safe(project.alt)}" width="800" height="500" decoding="async" ${loading}>
          </picture>
          <h3><a href="${address(project)}">${safe(project.name)}</a>, ${safe(project.what)}</h3>
          <p>${safe(project.do)} <a class="source" href="${source(project)}">Source<span class="unseen"> code of ${safe(project.name)}</span></a></p>
        </article>`;
}

function section(group: Group): string {
  const tiles = group.projects.filter(isShown);
  if (tiles.length === 0) return "";
  return `
    <section id="${anchor(group)}">
      <h2>${safe(group.title)}</h2>${layout(tiles).map(row => `
      <div class="row${row.mirrored ? " mirrored" : ""}">${row.tiles.map(tile).join("")}
      </div>`).join("")}
    </section>`;
}

const link = (project: Project) => `<a href="${source(project)}">${safe(project.name)}</a>, ${safe(project.what)}`;

function rest(): string {
  if (coming.length === 0) return "";
  return `
    <section class="about">
      <h2>${capital(spoken(coming.length))} more on the way</h2>
      <div>
      <p>${coming.length === 1 ? "This one is" : "These are"} still being moved to the current Blood. The source is on GitHub.</p>
      <ul class="list">${coming.map(project => `
        <li>${link(project)}</li>`).join("")}
      </ul>
      </div>
    </section>`;
}

const sample = `pub fn read_file(path: str) -> Vec<u8> needs { std.sys.Fs } fails { Fault } {
    let bytes = read_beyond(path, MOST_INPUT)?
    if bytes.len() > MOST_INPUT { fail .TooLong { path: path.clone(), limit: MOST_INPUT } }
    bytes
}`;

function table(): string {
  const sorted = shown.toSorted((a, b) => a.name.localeCompare(b.name));
  return `
        <table>
          <thead>
            <tr><th scope="col">Program</th><th scope="col">Lines of Blood</th><th scope="col">Tests</th><th scope="col">WebAssembly</th></tr>
          </thead>
          <tbody>${sorted.map(project => `
            <tr><th scope="row"><a href="${source(project)}">${safe(project.name)}</a></th><td>${count.format(project.lines)}</td><td>${count.format(project.tests)}</td><td>${kilobytes(project.wasm)} KB</td></tr>`).join("")}
          </tbody>
          <tfoot>
            <tr><th scope="row">Together</th><td>${count.format(total("lines"))}</td><td>${count.format(total("tests"))}</td><td>${kilobytes(total("wasm"))} KB</td></tr>
          </tfoot>
        </table>`;
}

function about(): string {
  const bySize = shown.toSorted((a, b) => a.wasm - b.wasm);
  const [least, most] = [bySize[0], bySize.at(-1)!];
  return `
    <section id="blood" class="about">
      <h2>What Blood is</h2>
      <div>
        <p><a href="https://blood-lang.org">Blood</a>, also called bloodlang, is a programming language by Anomaly. It compiles to native programs and to WebAssembly, and it manages memory without a garbage collector. A function says in its first line what it touches and how it can fail, and the compiler checks both. This one, from <a href="${hub.replace("blood-transfusions-boogaloo", "blood-strata")}/blob/v0.7.0/cli/files.blood">Strata</a>, reads files and can end in a <code>Fault</code>:</p>
        <pre tabindex="0"><code>${safe(sample)}</code></pre>
        <p>Blood is young. Its makers call it pre-alpha, and a new release can break working code.</p>
      </div>
    </section>
    <section class="about">
      <h2>What these programs show</h2>
      <div>
        <p>The same Blood code runs in both places: in the page, as WebAssembly, and as a command for Linux and macOS that you can download from each repository. The WebAssembly is small. ${safe(least.name)} sends ${kilobytes(least.wasm)} KB of it to your browser and ${safe(most.name)}, the largest, ${kilobytes(most.wasm)} KB.</p>
        <p>Not everything you see is Blood. The physics, the parsers, the typesetting and the search are. The buttons and the drawing around them are HTML, CSS and JavaScript.</p>${table()}
        <p class="note">Measured on ${date}. Lines are those in <code>.blood</code> files that are not empty, tests included. WebAssembly is the compressed module that the live page downloads.</p>
      </div>
    </section>`;
}

const research = `
    <section id="research" class="about">
      <h2>The research data</h2>
      <div>
        <p>These programs began before Blood was public, on Transfusion, an unofficial interpreter. Their history became data for two questions: how well can coding models read, write and debug Blood, and how close did Transfusion come to the real compiler?</p>
        <ul>
          <li><a href="${hub}#evaluate-a-model">107 coding exercises</a> to test a model on, with a grader</li>
          <li><a href="${hub}#development-traces">1,874 recorded development tasks</a>, each with its commands, edits and test runs</li>
          <li><a href="${hub}#compiler-compatibility">364 released versions</a>, compared between Transfusion and Blood</li>
        </ul>
        <p>All of it refers to the old versions of the programs, which have moved on since. No model is trained here.</p>
      </div>
    </section>`;

const structured = {
  "@context": "https://schema.org",
  "@type": "CollectionPage",
  name: "Programs written in Blood",
  description,
  url: base,
  inLanguage: "en",
  about: { "@type": "ComputerLanguage", name: "Blood", alternateName: "bloodlang", url: "https://blood-lang.org" },
  mainEntity: {
    "@type": "ItemList",
    numberOfItems: shown.length,
    itemListElement: shown.map((project, index) => ({
      "@type": "ListItem",
      position: index + 1,
      item: {
        "@type": "SoftwareApplication",
        name: project.name,
        description: project.do,
        url: address(project),
        image: `${base}pictures/${picture(project)}.webp`,
        applicationCategory: groups.find(group => group.projects.includes(project))!.category,
        operatingSystem: "Any browser, Linux, macOS",
        offers: { "@type": "Offer", price: 0, priceCurrency: "USD" },
      },
    })),
  },
};

export const page = (style: string) => `<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>${title}</title>
  <meta name="description" content="${safe(description)}">
  <link rel="canonical" href="${base}">
  <meta name="color-scheme" content="light dark">
  <meta name="theme-color" content="#d6d7d6" media="(prefers-color-scheme: light)">
  <meta name="theme-color" content="#26282a" media="(prefers-color-scheme: dark)">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="Blood transfusions boogaloo">
  <meta property="og:title" content="Programs written in Blood">
  <meta property="og:description" content="${safe(description)}">
  <meta property="og:url" content="${base}">
  <meta property="og:image" content="${base}card.jpg">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="The words Programs written in Blood above pictures of a flight game, a physics workshop and other programs">
  <meta name="twitter:card" content="summary_large_image">
  <link rel="icon" href="mark.svg" type="image/svg+xml">
  <link rel="apple-touch-icon" href="touch.png">
  <link rel="preload" href="fonts/shrikhand.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="preload" href="fonts/rethink.woff2" as="font" type="font/woff2" crossorigin>
  <style>${style}</style>
  <script type="application/ld+json">${JSON.stringify(structured).replaceAll("<", "\\u003c")}</script>
</head>
<body>
  <header>
    <p class="home"><img src="mark.svg" alt="" width="28" height="28">Blood transfusions boogaloo</p>
    <nav aria-label="Programs by what you can do">${groups.filter(group => group.projects.some(isShown)).map(group => `
      <a href="#${anchor(group)}">${safe(group.short)}</a>`).join("")}
      <a class="hub" href="${hub}">GitHub</a>
    </nav>
  </header>
  <main>
    <h1>Programs <span>written in Blood</span></h1>
    <p class="lead">Blood is a new programming language. Here are ${shown.length} examples of programs written in it. Each picture opens the real one in your browser, with nothing to install.</p>${groups.map(section).join("")}${rest()}${about()}${research}
  </main>
  <footer>
    <p>An unofficial collection by <a href="https://github.com/OneNoted">OneNoted</a>. Blood is made by <a href="https://github.com/anomalyco/blood">Anomaly</a>. To build one of the programs yourself, see <a href="${hub}#try-a-project">the steps on GitHub</a>.</p>
  </footer>
</body>
</html>
`;
