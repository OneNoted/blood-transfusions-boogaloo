# The page of the collection

`projects.json` holds everything that <https://onenoted.github.io/blood-transfusions-boogaloo/> and the table in the main [README](../README.md) say about a project. The order in the file is the order on the page. The first project of a group gets the largest picture when the group has three, five or more.

## Add a project

1. In `projects.json`, set `"live": true` and write `"alt"`, a sentence that describes the picture. `"view"` picks the part of the live page to show: `x`, `y` and `w` in pixels, always 16:10, in a window of `width` by `height` (1280 by 800 if left out). Without a view the picture shows the whole window. If the WebAssembly file is not called like the project, name it in `"module"`.
2. Take the picture, count the code and build:

```sh
bun site/picture.ts blood-etch
bun site/measure.ts projects blood-etch
bun site/build.ts
```

3. Look at `build/site/index.html` and commit `site/` and `README.md`.

`picture.ts` needs Chromium, ImageMagick and `avifenc`. It also takes a PNG as a second argument. `measure.ts` reads `origin/main` of the clone in the given folder and downloads the module from the live page. `card.ts` draws the preview picture for links and the touch icon again.

A project that lacks something is left out of the page, and the build says what it needs. `bun site/build.ts --check` also fails if a linked page does not answer or the table in the README is old. The [workflow](../.github/workflows/pages.yml) runs it on every push.
