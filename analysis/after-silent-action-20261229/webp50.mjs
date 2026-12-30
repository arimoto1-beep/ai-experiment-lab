// #50 figures: PNG -> WebP with headless Edge (Chromium's canvas encoder, toDataURL("image/webp", quality); 1 = lossless).
// Called by figures50.py: node webp50.mjs <edge.exe> <profile dir> <in.png> <out.webp> [quality]
// Edge is closed with the DevTools command Browser.close (killing the launcher does not end its child processes on Windows).
// Node 22 or later (built-in fetch and WebSocket). Talks to Edge over the DevTools protocol on 127.0.0.1 only. No network beyond that.
import { spawn } from "node:child_process";
import { readFileSync, writeFileSync, existsSync } from "node:fs";
import { join } from "node:path";

const [edge, profile, input, output, quality = "1"] = process.argv.slice(2);
spawn(edge, ["--headless", "--disable-gpu", "--no-first-run", "--remote-debugging-port=0", "--remote-allow-origins=*",
  `--user-data-dir=${profile}`, "about:blank"], { stdio: "ignore" });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let closeUrl;
try {
  const portFile = join(profile, "DevToolsActivePort");
  for (let i = 0; i < 100 && !existsSync(portFile); i++) await sleep(100);
  const [port, browserPath] = readFileSync(portFile, "utf8").split("\n").map((x) => x.trim());
  closeUrl = `ws://127.0.0.1:${port}${browserPath}`;
  let page;
  for (let i = 0; i < 50 && !page; i++) {
    page = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find((t) => t.type === "page");
    if (!page) await sleep(100);
  }
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((r, e) => { ws.onopen = r; ws.onerror = e; });
  const png = readFileSync(input).toString("base64");
  const expression = `new Promise((ok, no) => { const i = new Image(); i.onload = () => { const c = document.createElement("canvas");
    c.width = i.naturalWidth; c.height = i.naturalHeight; c.getContext("2d").drawImage(i, 0, 0); ok(c.toDataURL("image/webp", ${Number(quality)})); };
    i.onerror = () => no("image"); i.src = "data:image/png;base64,${png}"; })`;
  const reply = await new Promise((r) => {
    ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id === 1) r(d); };
    ws.send(JSON.stringify({ id: 1, method: "Runtime.evaluate", params: { expression, awaitPromise: true, returnByValue: true } }));
  });
  const url = reply.result?.result?.value;
  if (!url || !url.startsWith("data:image/webp;base64,")) throw new Error("no WebP: " + JSON.stringify(reply).slice(0, 300));
  writeFileSync(output, Buffer.from(url.split(",")[1], "base64"));
  ws.close();
} finally {
  if (closeUrl) {
    const b = new WebSocket(closeUrl);
    await new Promise((r) => { b.onopen = () => { b.send(JSON.stringify({ id: 1, method: "Browser.close" })); setTimeout(r, 200); }; b.onerror = r; });
  }
  for (let i = 0; i < 50 && existsSync(join(profile, "lockfile")); i++) await sleep(100);
  await sleep(500);
}
