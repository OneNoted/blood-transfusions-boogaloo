# The page of the collection

`projects.json` holds everything that <https://onenoted.github.io/blood-transfusions-boogaloo/> and the list in the main [README](../README.md) say about a project. The order in the file is the order on the page. The first project of a group gets the largest picture when the group has three, five or more.

## Add a project

1. Wait until its own page is live, and fetch its `main` into your clone.
2. In `projects.json`, set `"live": true` and write `"alt"`, a sentence that describes the picture. If the WebAssembly file is not called like the project, name it in `"module"`.
3. Take the picture, measure and build:

```sh
bun site/picture.ts blood-etch
bun site/measure.ts projects
bun site/build.ts
```

4. Look at `build/site/index.html` and at the picture. If something is cut off, choose a part of the page with `"view"` and take it again: `x`, `y` and `w` in pixels, always 16:10, in a window of `width` by `height` (1280 by 800 if left out), after `wait` seconds (5 if left out).
5. Commit `site/` and `README.md`.

`picture.ts` needs Chromium, ImageMagick and `avifenc`. It takes a PNG as a second argument instead of the live page. `measure.ts` counts in the clones in the given folder, leaves out raw strings that span lines, such as a web page that a program carries, and downloads each module from its live page. It measures all live projects, so that the numbers are of the same day. `card.ts` draws the preview picture for links and the touch icon again.

## What the build checks

A project that is not live is listed without a picture, with a link to its source. A project that is marked as live but lacks a picture, a text or a number fails the build, which says what it needs.

`bun site/build.ts --check` also opens every link on the page and compares the list in the README. The [workflow](../.github/workflows/pages.yml) runs it on every push, so a page with a dead link is not published.
