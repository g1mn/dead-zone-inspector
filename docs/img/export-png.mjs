// README 첫 그림(docs/img/hybrid-flow.png)을 archify explainer HTML 에서 뽑는다. 의존성 0(node 22+ 내장 WebSocket, 로컬 Chrome).
//   node docs/img/export-png.mjs <explainer.html> <out.png> [--width 1500] [--theme dark] [--chrome <path>]
// 방법: 새 임시 프로필의 headless Chrome 에서 HTML 을 창 너비 1500px 로 열고, 페이지 자체의 긴 그림 내보내기
// (archify reader.js window.ArchifyExplainer.pageImage('png'), 2배 밀도, 도구 막대 제외)를 그대로 불러 PNG 를 쓴다.
// 11-14 판(6c62988d, 3000x2898, 어두운 테마)과 같은 방식이다. 손으로 픽셀을 고치지 않는다.
import { spawn } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync, writeFileSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";

const args = process.argv.slice(2);
const pos = args.filter((a, i) => !a.startsWith("--") && !(i > 0 && args[i - 1].startsWith("--")));
const opt = {};
for (let i = 0; i < args.length; i++) if (args[i].startsWith("--")) opt[args[i].slice(2)] = args[++i];
const [src, out] = pos;
if (!src || !out) { console.error("usage: export-png.mjs <explainer.html> <out.png> [--width 1500] [--theme dark]"); process.exit(2); }
const width = Number(opt.width || 1500), theme = opt.theme || "dark";
const chrome = opt.chrome || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const profile = mkdtempSync(join(tmpdir(), "fb-hero-chrome-"));
const proc = spawn(chrome, ["--headless=new", "--no-first-run", "--no-default-browser-check", "--disable-extensions",
  "--hide-scrollbars", "--force-device-scale-factor=1", `--user-data-dir=${profile}`, "--remote-debugging-port=0", "about:blank"],
  { stdio: "ignore" });
let code = 1;
try {
  let port;
  for (let i = 0; i < 100 && !port; i++) {
    const f = join(profile, "DevToolsActivePort");
    if (existsSync(f)) port = readFileSync(f, "utf8").split("\n")[0].trim();
    if (!port) await sleep(100);
  }
  if (!port) throw new Error("Chrome did not start");
  const page = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find((t) => t.type === "page");
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  let seq = 0; const pend = new Map();
  ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id && pend.has(d.id)) { pend.get(d.id)(d); pend.delete(d.id); } };
  await new Promise((r, j) => { ws.onopen = r; ws.onerror = () => j(new Error("ws")); });
  const send = (method, params = {}) => new Promise((r) => { const id = ++seq; pend.set(id, r); ws.send(JSON.stringify({ id, method, params })); });
  const evaluate = async (expression) => {
    const r = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
    if (r.result?.exceptionDetails) throw new Error(JSON.stringify(r.result.exceptionDetails).slice(0, 400));
    return r.result.result.value;
  };
  await send("Page.enable");
  await send("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 1, mobile: false });
  await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: theme }] });
  await send("Page.navigate", { url: pathToFileURL(resolve(src)).href });
  for (let i = 0; i < 100; i++) { if (await evaluate("document.readyState === 'complete' && !!window.ArchifyExplainer")) break; await sleep(100); }
  await evaluate("document.fonts.ready.then(() => true)");
  await sleep(1500); // 보드 배치·그림 맞춤이 끝날 때까지
  const info = await evaluate(`(async () => {
    const blob = await window.ArchifyExplainer.pageImage('png');
    const buf = new Uint8Array(await blob.arrayBuffer());
    let s = ''; for (let i = 0; i < buf.length; i += 0x8000) s += String.fromCharCode.apply(null, buf.subarray(i, i + 0x8000));
    return { b64: btoa(s), theme: document.documentElement.dataset.theme, width: document.documentElement.clientWidth };
  })()`);
  if (info.theme !== theme) throw new Error(`theme ${info.theme}, wanted ${theme}`);
  writeFileSync(out, Buffer.from(info.b64, "base64"));
  const png = readFileSync(out);
  console.log(JSON.stringify({ out, bytes: png.length, png_width: png.readUInt32BE(16), png_height: png.readUInt32BE(20), css_width: info.width, theme: info.theme }));
  ws.close();
  code = 0;
} catch (e) {
  console.error(String(e?.stack || e));
} finally {
  proc.kill("SIGTERM");
  await sleep(500);
  rmSync(profile, { recursive: true, force: true });
}
process.exit(code);
