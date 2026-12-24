import { join } from "node:path";
import { Browser } from "./browser";

const browser = await Browser.open();
try {
  const card = { width: 1200, height: 630, scale: 1, wait: 1 };
  await browser.visit(`file://${join(import.meta.dir, "card.html")}`, card);
  const png = await browser.picture(card);
  const magick = Bun.spawn(["magick", "-", "-strip", "-quality", "88", join(import.meta.dir, "card.jpg")], { stdin: png });
  if (await magick.exited) throw new Error("magick could not write card.jpg");
  const touch = { width: 180, height: 180, scale: 1, wait: 0.5 };
  const mark = await Bun.file(join(import.meta.dir, "mark.svg")).text();
  await browser.visit(`data:text/html,${encodeURIComponent(`<body style="margin:0;padding:18px;background:#d6d7d6">${mark}`)}`, touch);
  await Bun.write(join(import.meta.dir, "touch.png"), await browser.picture(touch));
} finally {
  await browser.close();
}
