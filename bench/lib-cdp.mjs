// FB09 측정 도구 공용(run-bench.mjs, ui-check.mjs). spike/l0/probe.mjs 의 Chrome·CDP 코드를 옮겨 왔다. 외부 패키지 0.
// 지키는 것: CDP 포트 9341 하나(9334 조사 브라우저·9222 금지), 띄운 Chrome 만 끈다, 맥에서는 heavy.sh 잠금 안에서 돌린다.
import { spawn, execFileSync } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';

export const PORT = 9341;
export const FORBIDDEN_PORTS = new Set([9334, 9222]);
export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

export function kstStamp(d = new Date()) {
  const k = new Date(d.getTime() + 9 * 3600e3).toISOString();
  return { file: k.slice(0, 16).replace(/[-:]/g, '').replace('T', '-'), text: `${k.slice(0, 19).replace('T', ' ')} KST` };
}
export function sha256File(p) { return crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex'); }

export function defaultChrome() {
  const c = process.platform === 'darwin'
    ? ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome']
    : ['/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/opt/google/chrome/chrome'];
  return c.find((p) => fs.existsSync(p)) || c[0];
}

export function portInUse(port) {
  return new Promise((resolve) => {
    const s = net.connect({ host: '127.0.0.1', port });
    s.once('connect', () => { s.destroy(); resolve(true); });
    s.once('error', () => resolve(false));
    s.setTimeout(1500, () => { s.destroy(); resolve(false); });
  });
}

export function machineInfo(chromeVersion) {
  const cpus = os.cpus();
  let osName = `${process.platform} ${os.release()} ${os.arch()}`;
  let hw = null;
  if (process.platform === 'darwin') {
    try { hw = execFileSync('sysctl', ['-n', 'hw.model'], { encoding: 'utf8' }).trim(); } catch { /* 없음 */ }
    try { osName = `macOS ${execFileSync('sw_vers', ['-productVersion'], { encoding: 'utf8' }).trim()} ${os.arch()}`; } catch { /* 없음 */ }
  } else if (process.platform === 'linux') {
    try {
      const pretty = (fs.readFileSync('/etc/os-release', 'utf8').match(/^PRETTY_NAME="?([^"\n]+)"?/m) || [])[1];
      if (pretty) osName = `${pretty}, kernel ${os.release()} ${os.arch()}`;
    } catch { /* 없음 */ }
  }
  return {
    cpu: `${cpus[0]?.model || 'unknown'} x${cpus.length}${hw ? ` (${hw})` : ''}`,
    ram_gb: +(os.totalmem() / 1e9).toFixed(1),
    os: osName,
    chrome: chromeVersion || 'unknown',
  };
}

// Local State 에 Prompt API 플래그(probe.mjs 와 같은 값). 기기 모델이 필요 없는 검사는 부르지 않는다
export function writePromptApiFlags(profile) {
  fs.mkdirSync(profile, { recursive: true });
  const p = path.join(profile, 'Local State');
  let st = {};
  if (fs.existsSync(p)) { try { st = JSON.parse(fs.readFileSync(p, 'utf8')); } catch { st = {}; } }
  st.browser = st.browser || {};
  const flags = ['prompt-api@1', 'prompt-api-multimodal-input@1'];
  const names = new Set(flags.map((f) => f.split('@')[0]));
  const keep = (st.browser.enabled_labs_experiments || []).filter((f) => !names.has(f.split('@')[0]));
  st.browser.enabled_labs_experiments = [...keep, ...flags];
  fs.writeFileSync(p, JSON.stringify(st));
  return st.browser.enabled_labs_experiments;
}

export class CDP {
  constructor(url) { this.url = url; this.seq = 0; this.pending = new Map(); this.listeners = new Set(); }
  open() {
    return new Promise((resolve, reject) => {
      const ws = new WebSocket(this.url);
      this.ws = ws;
      ws.onopen = () => resolve();
      ws.onerror = () => reject(new Error('CDP WebSocket 오류'));
      ws.onclose = () => { for (const { reject: rj } of this.pending.values()) rj(new Error('CDP 닫힘')); this.pending.clear(); };
      ws.onmessage = (ev) => {
        const msg = JSON.parse(typeof ev.data === 'string' ? ev.data : Buffer.from(ev.data).toString());
        if (msg.id && this.pending.has(msg.id)) {
          const { resolve: rs, reject: rj, timer } = this.pending.get(msg.id);
          clearTimeout(timer);
          this.pending.delete(msg.id);
          if (msg.error) rj(new Error(`${msg.error.message}${msg.error.data ? ` (${msg.error.data})` : ''}`)); else rs(msg.result);
        } else {
          for (const l of this.listeners) l(msg);
        }
      };
    });
  }
  send(method, params = {}, sessionId, timeoutMs = 60000) {
    const id = ++this.seq;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => { if (this.pending.delete(id)) reject(new Error(`CDP 시간 초과: ${method}`)); }, timeoutMs);
      this.pending.set(id, { resolve, reject, timer });
      this.ws.send(JSON.stringify({ id, method, params, ...(sessionId ? { sessionId } : {}) }));
    });
  }
  on(fn) { this.listeners.add(fn); return () => this.listeners.delete(fn); }
  waitFor(pred, timeoutMs) {
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => { this.listeners.delete(fn); reject(new Error('이벤트 시간 초과')); }, timeoutMs);
      const fn = (m) => { if (pred(m)) { clearTimeout(timer); this.listeners.delete(fn); resolve(m); } };
      this.listeners.add(fn);
    });
  }
  close() { try { this.ws.close(); } catch { /* 이미 닫힘 */ } }
}

export async function launchChrome({ chromePath = defaultChrome(), profile, headless = true, extra = [], port = PORT, logFile = null, windowSize = '1280,900' }) {
  if (FORBIDDEN_PORTS.has(port)) throw new Error(`포트 ${port} 는 쓰지 않는다`);
  if (await portInUse(port)) throw new Error(`포트 ${port} 가 이미 열려 있다(다른 측정이 도는 중). 띄우지 않음`);
  const args = [...extra, `--user-data-dir=${profile}`, `--remote-debugging-port=${port}`, '--remote-debugging-address=127.0.0.1',
    '--no-first-run', '--no-default-browser-check', '--disable-default-apps', `--window-size=${windowSize}`];
  if (headless) args.push('--headless=new');
  // 리눅스 컨테이너(root) 용 인자: BENCH_CHROME_ARGS='--no-sandbox --disable-dev-shm-usage' (bench/modal_bench.py 가 넣는다)
  args.unshift(...(process.env.BENCH_CHROME_ARGS || '').split(/\s+/).filter(Boolean));
  args.push('about:blank');
  const logFd = logFile ? fs.openSync(logFile, 'a') : null;
  const child = spawn(chromePath, args, { stdio: logFd === null ? 'ignore' : ['ignore', logFd, logFd] });
  if (logFd !== null) fs.closeSync(logFd);
  let exited = false;
  child.on('exit', () => { exited = true; });
  const t0 = Date.now();
  let ver = null;
  while (Date.now() - t0 < 45000) {
    if (exited) throw new Error('Chrome 이 바로 끝남(같은 프로필이 열려 있거나 실행 파일 문제)');
    try {
      const r = await fetch(`http://127.0.0.1:${port}/json/version`);
      if (r.ok) { ver = await r.json(); break; }
    } catch { /* 아직 */ }
    await sleep(500);
  }
  if (!ver) { child.kill('SIGKILL'); throw new Error('CDP 포트가 45초 안에 안 열림'); }
  const cdp = new CDP(ver.webSocketDebuggerUrl);
  await cdp.open();
  return { child, cdp, version: ver.Browser, userAgent: ver['User-Agent'], isExited: () => exited };
}

export async function stopChrome(ch) {
  if (!ch) return { stopped: true, how: 'none' };
  if (ch.isExited()) return { stopped: true, how: 'already' };
  try { await ch.cdp.send('Browser.close', {}, undefined, 10000); } catch { /* 닫히는 중 */ }
  ch.cdp.close();
  for (let i = 0; i < 40 && !ch.isExited(); i++) await sleep(250);
  if (!ch.isExited()) { ch.child.kill('SIGTERM'); for (let i = 0; i < 20 && !ch.isExited(); i++) await sleep(250); }
  if (!ch.isExited()) { ch.child.kill('SIGKILL'); await sleep(500); }
  return { stopped: ch.isExited(), pid: ch.child.pid };
}

export async function openTarget(cdp, url) {
  const { targetId } = await cdp.send('Target.createTarget', { url: 'about:blank' });
  const { sessionId } = await cdp.send('Target.attachToTarget', { targetId, flatten: true });
  await cdp.send('Page.enable', {}, sessionId);
  await cdp.send('Runtime.enable', {}, sessionId);
  await cdp.send('Network.enable', {}, sessionId);
  const t = { targetId, sessionId };
  if (url) await navigate(cdp, t, url);
  return t;
}
export async function navigate(cdp, t, url) {
  const loaded = cdp.waitFor((m) => m.method === 'Page.loadEventFired' && m.sessionId === t.sessionId, 30000).catch(() => null);
  await cdp.send('Page.navigate', { url }, t.sessionId);
  await loaded;
}
export async function reload(cdp, t) {
  const loaded = cdp.waitFor((m) => m.method === 'Page.loadEventFired' && m.sessionId === t.sessionId, 30000).catch(() => null);
  await cdp.send('Page.reload', { ignoreCache: false }, t.sessionId);
  await loaded;
}
export async function evaluate(cdp, t, expression, timeoutMs = 60000, userGesture = false) {
  const r = await cdp.send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true, userGesture }, t.sessionId, timeoutMs);
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text || '평가 예외');
  return r.result?.value;
}
export async function waitEval(cdp, t, expression, timeoutMs = 30000, everyMs = 250) {
  const t0 = Date.now();
  let last = null;
  while (Date.now() - t0 < timeoutMs) {
    try { last = await evaluate(cdp, t, expression, 10000); if (last) return last; } catch { /* 페이지가 아직 */ }
    await sleep(everyMs);
  }
  return last;
}
export async function setOffline(cdp, t, offline) {
  await cdp.send('Network.emulateNetworkConditions', { offline, latency: 0, downloadThroughput: -1, uploadThroughput: -1 }, t.sessionId);
}
export async function clickSelector(cdp, t, selector) {
  const r = await evaluate(cdp, t, `(() => { const e = document.querySelector(${JSON.stringify(selector)}); if (!e) return null; e.scrollIntoView({ block: 'center' }); const b = e.getBoundingClientRect(); return { x: b.left + b.width / 2, y: b.top + b.height / 2 }; })()`);
  if (!r) throw new Error(`클릭할 요소 없음: ${selector}`);
  await cdp.send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: r.x, y: r.y }, t.sessionId);
  await cdp.send('Input.dispatchMouseEvent', { type: 'mousePressed', x: r.x, y: r.y, button: 'left', clickCount: 1 }, t.sessionId);
  await cdp.send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: r.x, y: r.y, button: 'left', clickCount: 1 }, t.sessionId);
  return r;
}

const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8', '.webmanifest': 'application/manifest+json',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.svg': 'image/svg+xml', '.ico': 'image/x-icon', '.txt': 'text/plain; charset=utf-8' };

/**
 * 정적 서버(127.0.0.1, 빈 포트). root 는 SPA(없는 경로는 index.html). extra 는 { '/bench-data/x.jpg': '/abs/path' } 꼴로 정해 둔 파일만.
 * 정해 두지 않은 사진은 404 라서 페이지가 다른 사진(시험 반 등)을 가져갈 수 없다.
 */
export function startStatic(root, extra = {}) {
  const rootAbs = path.resolve(root);
  return new Promise((resolve) => {
    const srv = http.createServer((req, resp) => {
      const u = new URL(req.url, 'http://127.0.0.1');
      const pth = decodeURIComponent(u.pathname);
      let file = extra[pth] || null;
      if (!file) {
        const cand = path.resolve(rootAbs, `.${pth}`);
        if (!cand.startsWith(rootAbs)) { resp.writeHead(403); resp.end(); return; }
        if (fs.existsSync(cand) && fs.statSync(cand).isFile()) file = cand;
        else if (pth.startsWith('/bench-data/')) { resp.writeHead(404); resp.end(); return; }
        else if (!path.extname(pth)) file = path.join(rootAbs, 'index.html');
      }
      if (!file || !fs.existsSync(file)) { resp.writeHead(404); resp.end(); return; }
      const type = TYPES[path.extname(file).toLowerCase()] || 'application/octet-stream';
      const headers = { 'content-type': type };
      if (/\/sw\.js$|index\.html$/.test(file)) headers['cache-control'] = 'no-cache';
      resp.writeHead(200, headers);
      fs.createReadStream(file).pipe(resp);
    });
    srv.listen(0, '127.0.0.1', () => resolve({ srv, port: srv.address().port, url: `http://127.0.0.1:${srv.address().port}` }));
  });
}
