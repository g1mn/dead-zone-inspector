// PWA 설치 가능·서비스 워커·서버 끈 뒤 다시 열기 검사(FB10). node 22 내장 WebSocket 으로 CDP, 의존성 0.
//   node cdp-check.mjs --ws <browser ws url> --url http://localhost:<p>/ --out res.json [--server-pid <http.server pid>] [--name app]
// 순서: 새 탭 -> 열기 -> 워커 ready(최대 15초) -> Page.getInstallabilityErrors -> Page.getAppManifest
//       -> (server-pid 가 있으면) http.server 를 끄고 새로 고침 -> 화면 글자 수·오류 페이지 여부 -> Browser.close
import { writeFileSync } from "node:fs";

const argv = process.argv.slice(2);
const opt = {};
for (let i = 0; i < argv.length; i += 2) opt[argv[i].replace(/^--/, "")] = argv[i + 1];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const ws = new WebSocket(opt.ws);
let seq = 0;
const pending = new Map();
const listeners = [];
const pageErrors = [];
ws.onmessage = (m) => {
  const d = JSON.parse(typeof m.data === "string" ? m.data : m.data.toString());
  if (d.id && pending.has(d.id)) {
    const { resolve, reject } = pending.get(d.id);
    pending.delete(d.id);
    d.error ? reject(new Error(JSON.stringify(d.error))) : resolve(d.result);
    return;
  }
  if (d.method === "Runtime.exceptionThrown") pageErrors.push({ kind: "exception", text: d.params.exceptionDetails?.exception?.description || d.params.exceptionDetails?.text });
  if (d.method === "Runtime.consoleAPICalled" && d.params.type === "error") pageErrors.push({ kind: "console.error", text: (d.params.args || []).map((a) => a.value ?? a.description).join(" ") });
  if (d.method === "Log.entryAdded" && d.params.entry.level === "error") pageErrors.push({ kind: "log", text: d.params.entry.text, url: d.params.entry.url });
  for (const l of listeners.slice()) l(d);
};
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = () => rej(new Error("ws open failed")); });

function send(method, params = {}, sessionId) {
  const id = ++seq;
  const msg = { id, method, params };
  if (sessionId) msg.sessionId = sessionId;
  ws.send(JSON.stringify(msg));
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    setTimeout(() => { if (pending.has(id)) { pending.delete(id); reject(new Error(`timeout ${method}`)); } }, 30000);
  });
}
function waitEvent(method, sessionId, ms) {
  return new Promise((resolve, reject) => {
    const l = (d) => { if (d.method === method && d.sessionId === sessionId) { listeners.splice(listeners.indexOf(l), 1); resolve(d.params); } };
    listeners.push(l);
    setTimeout(() => { const i = listeners.indexOf(l); if (i >= 0) { listeners.splice(i, 1); reject(new Error(`timeout ${method}`)); } }, ms);
  });
}

const out = { name: opt.name || "target", url: opt.url, started: new Date().toISOString() };
try {
  const ver = await send("Browser.getVersion");
  out.browser = { product: ver.product, userAgent: ver.userAgent };
  const { targetId } = await send("Target.createTarget", { url: "about:blank" });
  const { sessionId } = await send("Target.attachToTarget", { targetId, flatten: true });
  const s = (m, p) => send(m, p, sessionId);
  await s("Page.enable");
  await s("Runtime.enable");
  await s("Log.enable");
  const loaded = waitEvent("Page.loadEventFired", sessionId, 20000);
  const nav = await s("Page.navigate", { url: opt.url });
  if (nav.errorText) throw new Error(`navigate: ${nav.errorText}`);
  await loaded;
  await sleep(1000);
  const sw = await s("Runtime.evaluate", {
    expression: `(async () => {
      if (!('serviceWorker' in navigator)) return { supported: false };
      const ready = await Promise.race([
        navigator.serviceWorker.ready.then(r => ({ scope: r.scope, state: r.active && r.active.state, script: r.active && r.active.scriptURL })),
        new Promise(res => setTimeout(() => res(null), 15000))]);
      const regs = await navigator.serviceWorker.getRegistrations();
      return { supported: true, isSecureContext, ready, registrations: regs.length, controlled: !!navigator.serviceWorker.controller };
    })()`,
    awaitPromise: true, returnByValue: true,
  });
  out.service_worker = sw.result.value;
  out.service_worker.registered = !!(out.service_worker.ready && out.service_worker.registrations > 0);
  const inst = await s("Page.getInstallabilityErrors");
  out.installabilityErrors = inst.installabilityErrors || [];
  out.installability_error_count = out.installabilityErrors.length;
  const man = await s("Page.getAppManifest");
  let parsed = null;
  try { parsed = man.data ? JSON.parse(man.data) : null; } catch { parsed = "unparsable"; }
  out.manifest = {
    url: man.url || null, errors: man.errors || [],
    summary: parsed && typeof parsed === "object" ? {
      name: parsed.name, short_name: parsed.short_name, start_url: parsed.start_url, scope: parsed.scope, display: parsed.display,
      icons: (parsed.icons || []).map((i) => `${i.sizes} ${i.purpose || "any"}`),
    } : parsed,
  };
  if (opt["server-pid"]) {
    try { process.kill(Number(opt["server-pid"])); } catch (e) { out.server_kill_error = String(e); }
    await sleep(800);
    const reloaded = waitEvent("Page.loadEventFired", sessionId, 15000).catch(() => null);
    await s("Page.reload", { ignoreCache: false });
    await reloaded;
    await sleep(800);
    const r = await s("Runtime.evaluate", {
      expression: `({ href: location.href, title: document.title, textLen: ((document.body && document.body.innerText) || '').length })`,
      returnByValue: true,
    });
    const v = r.result.value;
    out.offline_reload = { ...v, ok: !String(v.href).startsWith("chrome-error://") && v.textLen > 0 };
  }
  out.page_errors = pageErrors.slice(0, 20);
  out.ok = true;
} catch (e) {
  out.ok = false;
  out.error = String(e && e.message || e);
  out.page_errors = pageErrors.slice(0, 20);
}
try { await send("Browser.close"); } catch {}
out.finished = new Date().toISOString();
writeFileSync(opt.out, JSON.stringify(out, null, 1));
console.log(`[cdp] ${out.name} ok=${out.ok} installabilityErrors=${out.installability_error_count} sw=${out.service_worker && out.service_worker.registered} offline=${out.offline_reload && out.offline_reload.ok}${out.error ? " error=" + out.error : ""}`);
process.exit(0);
