import { mkdtempSync, rmSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";

export type Shot = {
  width: number;
  height: number;
  scale: number;
  wait: number;
  clip?: { x: number; y: number; width: number; height: number };
  run?: string;
};

type Reply = { id?: number; method?: string; result?: any; error?: { message: string } };

export class Browser {
  private next = 1;
  private waiting = new Map<number, { resolve: (value: any) => void; reject: (reason: Error) => void }>();
  private loaded = () => {};

  private constructor(
    private process: Bun.Subprocess,
    private socket: WebSocket,
    private folder: string,
  ) {
    socket.onmessage = event => {
      const reply: Reply = JSON.parse(String(event.data));
      if (reply.method === "Page.loadEventFired") this.loaded();
      if (reply.id === undefined) return;
      const call = this.waiting.get(reply.id);
      this.waiting.delete(reply.id);
      if (reply.error) call?.reject(new Error(reply.error.message));
      else call?.resolve(reply.result);
    };
  }

  static async open(): Promise<Browser> {
    const program = process.env.CHROMIUM ?? (["chromium", "google-chrome", "chrome"].find(name => Bun.which(name)) || "chromium");
    const folder = mkdtempSync(join(process.env.XDG_RUNTIME_DIR ?? homedir(), "hub."));
    const child = Bun.spawn(
      [
        program, "--headless=new", "--remote-debugging-port=0", `--user-data-dir=${folder}/profile`, "--disable-extensions",
        "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--disable-renderer-backgrounding",
        "--disable-background-timer-throttling", "--no-first-run", "--mute-audio", "about:blank",
      ],
      { stderr: "pipe", stdout: "ignore", env: { ...process.env, TMPDIR: folder } },
    );
    let log = "";
    for await (const part of child.stderr) {
      log += new TextDecoder().decode(part);
      if (/DevTools listening on ws:\S+\s/.test(log)) break;
    }
    const port = log.match(/ws:\/\/127\.0\.0\.1:(\d+)/)?.[1];
    if (!port) throw new Error(`${program} did not start: ${log}`);
    const tabs = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
    const socket = new WebSocket(tabs.find((tab: any) => tab.type === "page").webSocketDebuggerUrl);
    await new Promise((resolve, reject) => {
      socket.onopen = resolve;
      socket.onerror = reject;
    });
    return new Browser(child, socket, folder);
  }

  call(method: string, params: object = {}): Promise<any> {
    const id = this.next++;
    return new Promise((resolve, reject) => {
      this.waiting.set(id, { resolve, reject });
      this.socket.send(JSON.stringify({ id, method, params }));
    });
  }

  async evaluate(expression: string): Promise<any> {
    const reply = await this.call("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
    if (reply.exceptionDetails) throw new Error(reply.exceptionDetails.exception?.description ?? "the script failed");
    return reply.result.value;
  }

  async visit(address: string, shot: Shot) {
    await this.call("Page.enable");
    await this.call("Emulation.setScrollbarsHidden", { hidden: true });
    await this.call("Emulation.setDeviceMetricsOverride", {
      width: shot.width, height: shot.height, deviceScaleFactor: shot.scale, mobile: false,
    });
    await this.call("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: "light" }] });
    const loaded = new Promise<void>(resolve => (this.loaded = resolve));
    const reply = await this.call("Page.navigate", { url: address });
    if (reply.errorText) throw new Error(`${address}: ${reply.errorText}`);
    await loaded;
    await Bun.sleep(shot.wait * 1000);
  }

  async picture(shot: Shot): Promise<Uint8Array> {
    if (shot.run) await this.evaluate(shot.run);
    const clip = shot.clip && { ...shot.clip, scale: 1 };
    const reply = await this.call("Page.captureScreenshot", { format: "png", captureBeyondViewport: false, clip });
    return Buffer.from(reply.data, "base64");
  }

  async close() {
    this.socket.send(JSON.stringify({ id: 0, method: "Browser.close" }));
    await this.process.exited;
    rmSync(this.folder, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
  }
}
