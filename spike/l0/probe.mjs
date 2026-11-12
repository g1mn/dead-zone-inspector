#!/usr/bin/env node
// L0 시범 측정기 (FB01 작성, FB03·FB04가 돌린다). 측정 도구라 제품 코드와 폴더를 나눈다.
// 전용 프로필로 Chrome을 새로 띄워 기기 모델(Prompt API, Gemini Nano)이 이 컴퓨터에서 도는지 잰다.
// 외부 패키지 0: node 내장 WebSocket(CDP), http, child_process만 쓴다.
//
// 지키는 것
//   - CDP 포트는 9341 하나. 조사 브라우저(9334)·사용자 Chrome·다른 세션 탭에는 붙지 않는다.
//   - 띄우는 Chrome은 --user-data-dir=<저장소>/.chrome-bench 하나뿐이고, 끝나면 그 프로세스만 끈다.
//   - 맥에서는 heavy.sh 잠금 안에서 돌린다: tools/workers/heavy.sh node spike/l0/probe.mjs ...
//
// 순서
//   1. 띄우기 전 <프로필>/Local State에 플래그(browser.enabled_labs_experiments)와 내부 디버깅 페이지 허용을 적는다.
//      Chrome 157.0.8103.39에서 확인(11-10 19시 headless 점검): 플래그 이름은 prompt-api(Default/Enabled/Enabled Multilingual/Disabled),
//      prompt-api-multimodal-input(Default/Enabled/Disabled), prompt-api-sampling-mode. optimization-guide-on-device-model은 화면에 없다
//      (그래서 --bypass는 --enable-features=OptimizationGuideOnDeviceModel:BypassPerfRequirement/true 실행 인자로 넣고, 먹는지는 미확인).
//      화면 값이 원하는 옵션과 다르면 chrome://flags 화면의 select를 CDP로 바꾸고 다시 띄운다
//   2. chrome://on-device-internals 글자(꺼져 있으면 chrome://chrome-urls의 'Enable internal debugging pages'를 누른다), LanguageModel.availability()
//   3. 버튼을 Input.dispatchMouseEvent로 눌러 create()와 downloadprogress 기록
//   4. 사진 2장 한 요청 1회, 사진 10장 판정(항목 enum 8종, 위험도, 정상/문제 JSON 스키마)
//   5. 장마다 지연·응답 원문·memory_pressure, 끝에 디스크 여유 → <out>/l0-<시각>.json
//
// 사용
//   node probe.mjs --dry-run                      Chrome·네트워크 없이 계획만 출력
//   node probe.mjs [--images DIR] [--out DIR]     기본 images/public-cc, results
//        [--bypass]                  optimization-guide-on-device-model을 BypassPerfRequirement로(결과에 bypass:true)
//        [--prompts a|a,b]           b는 같은 사진을 다른 지시문으로 한 번 더(자기 확인 일치율 미리 보기)
//                                    privacy는 사람·번호판 검사 지시문(FB09 라우터, 행의 privacy 칸, match 없음). 예: a,b,privacy
//        [--download-timeout-min 60] [--prompt-timeout-s 180] [--min-free-gb 22] [--force]
//        [--chrome PATH] [--profile DIR] [--headless] [--sampling most-predictable]
//        [--smoke]                   availability()까지만(모델 내려받기·판정 없음, 디스크 하한 무시). 도구 점검용
//        [--smoke-wait-s 180]        --smoke와 함께: Performance Class가 잡힐 때까지 20초마다 internals를 다시 읽는다(최대 N초)
//        [--chrome-arg ARG]          Chrome 실행 인자 추가(여러 번). 클라우드 리눅스(root 컨테이너)용 --no-sandbox 등(FB04 추가)
//        [--tag NAME]                결과 파일 이름 l0-NAME-<시각>.json(예: modal, kaggle). 영문 소문자·숫자·-만(FB04 추가)
//        [--retry-errors N]          응답 오류(예: kErrorUnknown)면 같은 요청을 N번까지 다시(기본 0). 첫 시도 결과는 attempts에 남긴다(FB04 추가)
//        [--chrome-log FILE]         Chrome stdout·stderr를 파일로(기본은 버림). --chrome-arg --enable-logging=stderr와 같이 쓴다(FB04 추가)
//        [--session-mode clone|fresh|fresh-drop] 요청마다 세션을 처음 세션의 clone()으로(기본) 또는 LanguageModel.create()로 새로 만든다.
//                                    fresh-drop은 내려받기 때 만든 처음 세션을 바로 destroy()하고 fresh로 간다(FB04 추가)
//                                    firebase는 @firebase/ai 3.0.0 ChromeAdapterImpl과 같은 쓰임: 내려받기 세션은 참조만 버리고,
//                                    요청마다 create() 뒤 직전 세션만 destroy()한다(FB04 추가)
// 결과 키: availability, internals_excerpt, verdict, free_gb_before, free_gb_after, two_image, pilot(행마다 image sha256, latency_ms)
// 판정: pass(available, 10장 모두 응답) / hw-fail(internals가 성능 미달 표시) / disk-fail / unavailable / download-timeout / no-api / error

import { spawn, execFileSync } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(HERE, '..', '..');
const PORT = 9341;
const FORBIDDEN_PORTS = new Set([9334, 9222]);

const ITEMS = ['water_leak', 'crack', 'passage', 'fire_door', 'extinguisher_access', 'exit_sign', 'drain', 'extinguisher_gauge'];
const ITEM_KO = {
  water_leak: '누수 얼룩', crack: '균열', passage: '통로 적치', fire_door: '열어 고정한 방화문',
  extinguisher_access: '소화기 접근 막힘', exit_sign: '비상구·유도 표시 가림·훼손', drain: '배수구 막힘',
  extinguisher_gauge: '소화기 압력계 범위',
};
// 우리 기본값. field/risk-map.json(FB07)이 있으면 그 값으로 바꾼다
const RISK_IF_PROBLEM = {
  fire_door: 'high', extinguisher_access: 'high', exit_sign: 'high', passage: 'high', extinguisher_gauge: 'high',
  crack: 'medium', drain: 'medium', water_leak: 'low',
};
const RISKS = ['high', 'medium', 'low', 'none'];

const ITEM_GUIDE = [
  'water_leak: water stain, damp patch or leak on a ceiling or wall',
  'crack: crack or spalling in concrete, wall, ceiling or floor',
  'passage: corridor, exit route or exit door, possibly blocked by objects',
  'fire_door: fire door or stairwell door, possibly propped, tied or wedged open',
  'extinguisher_access: fire extinguisher or hose cabinet, possibly blocked by objects',
  'exit_sign: exit or evacuation sign, possibly covered, unlit or broken',
  'drain: floor drain or gutter, possibly clogged',
  'extinguisher_gauge: extinguisher pressure gauge, needle in or out of the green range',
].join('\n');
const RISK_GUIDE = 'risk: high for a blocked exit route, a propped fire door, a blocked extinguisher, a covered or broken exit sign, or a gauge outside the green range; medium for a crack or a clogged drain; low for a water stain; none when status is ok.';

const PROMPTS = {
  a: {
    text: `You check building safety photos (underground parking garages, stairwells, corridors). Look at the photo and answer only with JSON.\nitem: the inspection item the photo is mainly about, one of:\n${ITEM_GUIDE}\nstatus: problem if a defect or hazard is visible, ok otherwise.\n${RISK_GUIDE}\nnote: one short sentence (max 20 words) about what you see.`,
    schema: {
      type: 'object',
      properties: {
        item: { type: 'string', enum: ITEMS },
        status: { type: 'string', enum: ['ok', 'problem'] },
        risk: { type: 'string', enum: RISKS },
        note: { type: 'string', maxLength: 160 },
      },
      required: ['item', 'status', 'risk', 'note'],
      additionalProperties: false,
    },
  },
  b: {
    text: `A facility inspector took this photo. First describe in one short sentence what is in the photo, then pick the checklist item it belongs to, then decide whether it fails the check.\nChecklist items:\n${ITEM_GUIDE}\nstatus: problem when the item fails the check, ok when it passes.\n${RISK_GUIDE}\nAnswer only with JSON.`,
    schema: {
      type: 'object',
      properties: {
        note: { type: 'string', maxLength: 160 },
        item: { type: 'string', enum: ITEMS },
        status: { type: 'string', enum: ['ok', 'problem'] },
        risk: { type: 'string', enum: RISKS },
      },
      required: ['note', 'item', 'status', 'risk'],
      additionalProperties: false,
    },
  },
  // FB09 덧붙임(11-12): 사진이 기기를 떠나기 직전 기기에서 묻는 사람·번호판 검사. 판정(item 등)이 아니라 match 를 세지 않는다.
  // 앱 src/router/privacy.ts 의 PRIVACY_PROMPT 와 글자가 같아야 한다
  privacy: {
    text: 'Look at the photo and answer only with JSON.\nperson: true if any person or any part of a human face is visible, otherwise false.\nplate: true if any vehicle license plate is visible, even partly, otherwise false.',
    schema: {
      type: 'object',
      properties: {
        person: { type: 'boolean' },
        plate: { type: 'boolean' },
      },
      required: ['person', 'plate'],
      additionalProperties: false,
    },
  },
};
const TWO = {
  text: `Photo A and photo B are from two inspection visits. For each photo pick the inspection item it is mainly about, one of:\n${ITEM_GUIDE}\nsame_item: true if both photos show the same item. change: one short sentence (max 20 words) about what differs between A and B. Answer only with JSON.`,
  schema: {
    type: 'object',
    properties: {
      item_a: { type: 'string', enum: ITEMS },
      item_b: { type: 'string', enum: ITEMS },
      same_item: { type: 'boolean' },
      change: { type: 'string', maxLength: 160 },
    },
    required: ['item_a', 'item_b', 'same_item', 'change'],
    additionalProperties: false,
  },
};

// ---------- 인자 ----------
function parseArgs(argv) {
  const a = {
    dryRun: false, images: null, out: null, bypass: false, prompts: ['a'], downloadTimeoutMin: 60,
    promptTimeoutS: 180, minFreeGb: 22, force: false, chrome: null, profile: null, headless: false,
    sampling: null, keepOpen: false, smoke: false, smokeWaitS: 0, chromeArgs: [], tag: null,
    retryErrors: 0, chromeLog: null, sessionMode: 'clone',
  };
  const need = (i) => { if (i + 1 >= argv.length) usage(`값이 없음: ${argv[i]}`); return argv[i + 1]; };
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i];
    switch (k) {
      case '--dry-run': a.dryRun = true; break;
      case '--images': a.images = need(i); i++; break;
      case '--out': a.out = need(i); i++; break;
      case '--bypass': a.bypass = true; break;
      case '--prompts': a.prompts = need(i).split(',').map((s) => s.trim()).filter(Boolean); i++; break;
      case '--download-timeout-min': a.downloadTimeoutMin = Number(need(i)); i++; break;
      case '--prompt-timeout-s': a.promptTimeoutS = Number(need(i)); i++; break;
      case '--min-free-gb': a.minFreeGb = Number(need(i)); i++; break;
      case '--force': a.force = true; break;
      case '--chrome': a.chrome = need(i); i++; break;
      case '--profile': a.profile = need(i); i++; break;
      case '--headless': a.headless = true; break;
      case '--sampling': a.sampling = need(i); i++; break;
      case '--keep-open': a.keepOpen = true; break;
      case '--smoke': a.smoke = true; break;
      case '--smoke-wait-s': a.smokeWaitS = Number(need(i)); i++; break;
      case '--chrome-arg': a.chromeArgs.push(need(i)); i++; break;
      case '--retry-errors': a.retryErrors = Number(need(i)); i++; if (!Number.isInteger(a.retryErrors) || a.retryErrors < 0 || a.retryErrors > 5) usage('--retry-errors는 0~5'); break;
      case '--chrome-log': a.chromeLog = need(i); i++; break;
      case '--session-mode': a.sessionMode = need(i); i++; if (!['clone', 'fresh', 'fresh-drop', 'firebase'].includes(a.sessionMode)) usage('--session-mode는 clone·fresh·fresh-drop·firebase'); break;
      case '--tag': a.tag = need(i); i++; if (!/^[a-z0-9-]{1,32}$/.test(a.tag)) usage(`--tag는 영문 소문자·숫자·-만: ${a.tag}`); break;
      case '-h': case '--help': usage(); break;
      default: usage(`모르는 인자: ${k}`);
    }
  }
  for (const p of a.prompts) if (!PROMPTS[p]) usage(`--prompts는 a, a,b, a,b,privacy 꼴: ${p}`);
  if (!a.prompts.includes('a')) a.prompts.unshift('a');
  for (const [k, v] of [['--download-timeout-min', a.downloadTimeoutMin], ['--prompt-timeout-s', a.promptTimeoutS], ['--min-free-gb', a.minFreeGb]]) {
    if (!Number.isFinite(v) || v < 0) usage(`${k} 숫자 아님`);
  }
  return a;
}
function usage(msg) {
  const head = fs.readFileSync(fileURLToPath(import.meta.url), 'utf8').split('\n').filter((l) => l.startsWith('//')).map((l) => l.slice(3)).join('\n');
  if (msg) console.error(msg);
  console.error(head);
  process.exit(msg ? 2 : 0);
}
function resolvePath(p, dflt) {
  if (!p) return dflt;
  if (path.isAbsolute(p)) return p;
  const fromCwd = path.resolve(process.cwd(), p);
  if (fs.existsSync(fromCwd)) return fromCwd;
  return path.resolve(REPO, p);
}

// ---------- 측정 보조 ----------
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
function kstStamp(d = new Date()) {
  const k = new Date(d.getTime() + 9 * 3600e3).toISOString();
  return { file: k.slice(0, 16).replace(/[-:]/g, '').replace('T', '-'), text: `${k.slice(0, 19).replace('T', ' ')} KST` };
}
function sha256File(p) { return crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex'); }
function freeDisk(dir) {
  const out = {};
  try { const s = fs.statfsSync(dir); out.statfs_gb = +((s.bavail * s.bsize) / 1e9).toFixed(2); } catch { /* 없음 */ }
  if (process.platform === 'darwin') {
    try {
      const t = execFileSync('diskutil', ['info', '/'], { encoding: 'utf8', timeout: 20000 });
      const m = t.match(/Container Free Space:.*?\((\d+) Bytes\)/);
      if (m) out.diskutil_gb = +(Number(m[1]) / 1e9).toFixed(2);
    } catch { /* 없음 */ }
  }
  out.gb = out.diskutil_gb ?? out.statfs_gb ?? null;
  return out;
}
function memoryFreePct() {
  try {
    if (process.platform === 'darwin') {
      const t = execFileSync('memory_pressure', [], { encoding: 'utf8', timeout: 20000 });
      const m = t.match(/System-wide memory free percentage:\s*(\d+)%/);
      return m ? { pct: Number(m[1]), source: 'memory_pressure' } : { pct: null, source: 'memory_pressure', raw: t.slice(-200) };
    }
    const mi = fs.readFileSync('/proc/meminfo', 'utf8');
    const g = (k) => Number((mi.match(new RegExp(`${k}:\\s+(\\d+)`)) || [])[1]);
    return { pct: Math.round((100 * g('MemAvailable')) / g('MemTotal')), source: '/proc/meminfo MemAvailable' };
  } catch (e) { return { pct: null, error: String(e.message || e) }; }
}
function machineInfo() {
  const m = { platform: process.platform, release: os.release(), arch: os.arch(), cpus: os.cpus().length,
    cpu_model: os.cpus()[0]?.model, ram_gb: +(os.totalmem() / 1e9).toFixed(1), node: process.version };
  // FB04: 키 검사용 공통 칸 cpu·os(값은 이 프로세스가 본 그대로. 컨테이너면 실제 상한은 감싼 스크립트가 따로 적는다)
  m.cpu = { count_seen: m.cpus, model: m.cpu_model };
  m.os = `${process.platform} ${os.release()} ${os.arch()}`;
  if (process.platform === 'darwin') {
    try { m.hw_model = execFileSync('sysctl', ['-n', 'hw.model'], { encoding: 'utf8' }).trim(); } catch { /* 없음 */ }
    try { m.os = `macOS ${execFileSync('sw_vers', ['-productVersion'], { encoding: 'utf8' }).trim()} ${os.arch()}`; } catch { /* 없음 */ }
  } else if (process.platform === 'linux') {
    try {
      const pretty = (fs.readFileSync('/etc/os-release', 'utf8').match(/^PRETTY_NAME="?([^"\n]+)"?/m) || [])[1];
      if (pretty) m.os = `${pretty}, kernel ${os.release()} ${os.arch()}`;
    } catch { /* 없음 */ }
  }
  return m;
}
function defaultChrome() {
  const c = process.platform === 'darwin'
    ? ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome']
    : ['/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/opt/google/chrome/chrome'];
  return c.find((p) => fs.existsSync(p)) || c[0];
}
function portInUse(port) {
  return new Promise((resolve) => {
    const s = net.connect({ host: '127.0.0.1', port });
    s.once('connect', () => { s.destroy(); resolve(true); });
    s.once('error', () => resolve(false));
    s.setTimeout(1500, () => { s.destroy(); resolve(false); });
  });
}
function profileInUse(profile) {
  try {
    const t = execFileSync('ps', process.platform === 'darwin' ? ['-axo', 'pid=,command='] : ['-eo', 'pid=,args='], { encoding: 'utf8' });
    return t.split('\n').filter((l) => l.includes(`--user-data-dir=${profile}`) && !l.includes('probe.mjs')).map((l) => l.trim().split(/\s+/)[0]);
  } catch { return []; }
}
function median(xs) {
  const v = xs.filter((x) => Number.isFinite(x)).sort((p, q) => p - q);
  if (!v.length) return null;
  const h = Math.floor(v.length / 2);
  return v.length % 2 ? v[h] : Math.round((v[h - 1] + v[h]) / 2);
}
function quantile(xs, q) {
  const v = xs.filter((x) => Number.isFinite(x)).sort((p, r) => p - r);
  return v.length ? v[Math.min(v.length - 1, Math.ceil(q * v.length) - 1)] : null;
}

// ---------- Local State 플래그 ----------
function labFlags(sampling) {
  return ['prompt-api@1', 'prompt-api-multimodal-input@1', ...(sampling ? ['prompt-api-sampling-mode@1'] : [])];
}
const BYPASS_ARG = '--enable-features=OptimizationGuideOnDeviceModel:BypassPerfRequirement/true';
function writeLocalState(profile, flags) {
  fs.mkdirSync(profile, { recursive: true });
  const p = path.join(profile, 'Local State');
  let st = {};
  if (fs.existsSync(p)) { try { st = JSON.parse(fs.readFileSync(p, 'utf8')); } catch { st = {}; } }
  st.browser = st.browser || {};
  const names = new Set(flags.map((f) => f.split('@')[0]));
  const keep = (st.browser.enabled_labs_experiments || []).filter((f) => !names.has(f.split('@')[0]));
  st.browser.enabled_labs_experiments = [...keep, ...flags];
  st.internal_only_uis_enabled = true; // chrome://chrome-urls 'Enable internal debugging pages'와 같은 값(이름은 미확인, 안 먹으면 버튼을 누른다)
  fs.writeFileSync(p, JSON.stringify(st));
  return st.browser.enabled_labs_experiments;
}
function readLocalStateFlags(profile) {
  try { return JSON.parse(fs.readFileSync(path.join(profile, 'Local State'), 'utf8')).browser?.enabled_labs_experiments || []; } catch { return null; }
}

// ---------- CDP ----------
class CDP {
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
  waitFor(pred, timeoutMs) {
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => { this.listeners.delete(fn); reject(new Error('이벤트 시간 초과')); }, timeoutMs);
      const fn = (m) => { if (pred(m)) { clearTimeout(timer); this.listeners.delete(fn); resolve(m); } };
      this.listeners.add(fn);
    });
  }
  close() { try { this.ws.close(); } catch { /* 이미 닫힘 */ } }
}
async function openTarget(cdp, url) {
  const { targetId } = await cdp.send('Target.createTarget', { url: 'about:blank' });
  const { sessionId } = await cdp.send('Target.attachToTarget', { targetId, flatten: true });
  await cdp.send('Page.enable', {}, sessionId);
  await cdp.send('Runtime.enable', {}, sessionId);
  const t = { targetId, sessionId };
  if (url) await navigate(cdp, t, url);
  return t;
}
async function navigate(cdp, t, url) {
  const loaded = cdp.waitFor((m) => m.method === 'Page.loadEventFired' && m.sessionId === t.sessionId, 30000).catch(() => null);
  await cdp.send('Page.navigate', { url }, t.sessionId);
  await loaded;
}
async function evaluate(cdp, t, expression, timeoutMs = 60000, userGesture = false) {
  const r = await cdp.send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true, userGesture }, t.sessionId, timeoutMs);
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text || '평가 예외');
  return r.result?.value;
}
async function closeTarget(cdp, t) { try { await cdp.send('Target.closeTarget', { targetId: t.targetId }); } catch { /* 이미 닫힘 */ } }

const DEEP_TEXT = `(() => { const out = []; const walk = (n) => { if (!n) return;
  if (n.nodeType === 3) { const s = n.textContent.replace(/\\s+/g, ' ').trim(); if (s) out.push(s); return; }
  if (n.nodeName === 'SCRIPT' || n.nodeName === 'STYLE') return;
  if (n.shadowRoot) walk(n.shadowRoot); for (const c of n.childNodes) walk(c); };
  walk(document.body || document.documentElement); return out.join('\\n'); })()`;

// chrome://flags 화면에서 select를 바꾼다(Local State가 안 먹었을 때만). 화면 구조는 미확인이라 결과를 그대로 적는다
function flagsUiScript(want, apply) {
  return `(async () => {
    const want = ${JSON.stringify(want)}; const apply = ${apply ? 'true' : 'false'};
    const all = (root, sel, acc = []) => { root.querySelectorAll(sel).forEach((e) => acc.push(e));
      root.querySelectorAll('*').forEach((e) => { if (e.shadowRoot) all(e.shadowRoot, sel, acc); }); return acc; };
    const res = {};
    for (const w of want) {
      const host = all(document, '#' + CSS.escape(w.name))[0];
      if (!host) { res[w.name] = { found: false }; continue; }
      const sel = all(host.shadowRoot || host, 'select')[0] || all(host, 'select')[0];
      if (!sel) { res[w.name] = { found: true, select: false }; continue; }
      const opts = [...sel.options].map((o) => o.textContent.trim());
      let idx = opts.findIndex((t) => t === w.match);
      if (idx < 0) idx = opts.findIndex((t) => t.includes(w.match));
      const before = opts[sel.selectedIndex];
      if (apply && idx >= 0 && sel.selectedIndex !== idx) {
        sel.selectedIndex = idx;
        sel.dispatchEvent(new Event('change', { bubbles: true, composed: true }));
      }
      res[w.name] = { found: true, options: opts, wanted: idx >= 0 ? opts[idx] : null, before, after: opts[sel.selectedIndex],
        ok: idx >= 0 && sel.selectedIndex === idx };
    }
    return res; })()`;
}

const PAGE = (opts, sessionMode = 'clone') => `<!doctype html><html><head><meta charset="utf-8"><title>L0 probe</title></head>
<body style="font:16px system-ui;margin:0">
<button id="go" style="position:fixed;left:40px;top:40px;width:360px;height:120px;font-size:22px">create session</button>
<script>
window.__dl = []; window.__state = { phase: 'idle' };
const OPTS = ${JSON.stringify(opts)};
const SESSION_MODE = ${JSON.stringify(sessionMode)};
const errText = (e) => String(e && e.name ? e.name + ': ' + e.message : e);
document.getElementById('go').addEventListener('click', async () => {
  if (window.__state.phase === 'creating' || window.__state.phase === 'ready') return;
  const t0 = performance.now();
  window.__state = { phase: 'creating', activation: navigator.userActivation ? navigator.userActivation.isActive : null };
  try {
    window.__session = await LanguageModel.create({ ...OPTS, monitor(m) {
      m.addEventListener('downloadprogress', (e) => window.__dl.push({ t_ms: Math.round(performance.now() - t0), loaded: e.loaded }));
    } });
    window.__state.phase = 'ready';
    if (SESSION_MODE === 'fresh-drop') { window.__session.destroy(); window.__state.initial_destroyed = true; }
    // firebase: @firebase/ai 3.0.0 ChromeAdapterImpl.download()처럼 내려받기 세션은 destroy하지 않고 참조만 버린다
    if (SESSION_MODE === 'firebase') { window.__session = null; window.__state.initial_ref_dropped = true; }
  } catch (e) { window.__state.phase = 'error'; window.__state.error = errText(e); }
  window.__state.create_ms = Math.round(performance.now() - t0);
});
const blobOf = async (f) => { const r = await fetch('/img/' + encodeURIComponent(f)); if (!r.ok) throw new Error('img ' + r.status); return await r.blob(); };
window.__ask = async (files, text, schema, timeoutMs) => {
  let s = null; const t0 = performance.now();
  try {
    const content = [{ type: 'text', value: text }];
    for (const f of files) content.push({ type: 'image', value: await blobOf(f) });
    s = SESSION_MODE === 'clone' && window.__session.clone ? await window.__session.clone() : await LanguageModel.create(OPTS);
    // firebase: ChromeAdapterImpl.createSession()처럼 새 세션을 만든 뒤 직전 세션만 destroy하고 새 세션은 들고 있는다
    if (SESSION_MODE === 'firebase') { if (window.__old) { try { window.__old.destroy(); } catch (_) {} } window.__old = s; }
    const ac = new AbortController(); const timer = setTimeout(() => ac.abort(), timeoutMs);
    const t1 = performance.now();
    const raw = await s.prompt([{ role: 'user', content }], { responseConstraint: schema, signal: ac.signal });
    clearTimeout(timer);
    return { ok: true, latency_ms: Math.round(performance.now() - t1), total_ms: Math.round(performance.now() - t0), raw };
  } catch (e) { return { ok: false, latency_ms: Math.round(performance.now() - t0), error: errText(e) }; }
  finally { try { s && SESSION_MODE !== 'firebase' && s.destroy(); } catch (_) {} }
};
</script></body></html>`;

function startServer(imagesDir, files, html) {
  return new Promise((resolve) => {
    const srv = http.createServer((req, resp) => {
      const u = new URL(req.url, 'http://127.0.0.1');
      if (u.pathname === '/') { resp.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }); resp.end(html); return; }
      if (u.pathname.startsWith('/img/')) {
        const f = decodeURIComponent(u.pathname.slice(5));
        if (!files.has(f)) { resp.writeHead(404); resp.end(); return; }
        resp.writeHead(200, { 'content-type': 'image/jpeg' });
        fs.createReadStream(path.join(imagesDir, f)).pipe(resp);
        return;
      }
      resp.writeHead(404); resp.end();
    });
    srv.listen(0, '127.0.0.1', () => resolve(srv));
  });
}

// ---------- Chrome ----------
async function launchChrome(chromePath, profile, headless, extra = [], logFile = null) {
  const args = [...extra, `--user-data-dir=${profile}`, `--remote-debugging-port=${PORT}`, '--remote-debugging-address=127.0.0.1',
    '--no-first-run', '--no-default-browser-check', '--disable-default-apps', '--window-size=1280,900'];
  if (headless) args.push('--headless=new');
  args.push('about:blank');
  const logFd = logFile ? fs.openSync(logFile, 'a') : null;
  const child = spawn(chromePath, args, { stdio: logFd === null ? 'ignore' : ['ignore', logFd, logFd] });
  if (logFd !== null) fs.closeSync(logFd);
  let exited = false;
  child.on('exit', () => { exited = true; });
  const t0 = Date.now();
  let ver = null;
  while (Date.now() - t0 < 45000) {
    if (exited) throw new Error('Chrome이 바로 끝남(같은 프로필이 열려 있거나 실행 파일 문제)');
    try {
      const r = await fetch(`http://127.0.0.1:${PORT}/json/version`);
      if (r.ok) { ver = await r.json(); break; }
    } catch { /* 아직 */ }
    await sleep(500);
  }
  if (!ver) { child.kill('SIGKILL'); throw new Error('CDP 포트가 45초 안에 안 열림'); }
  let cmdline = null;
  try { cmdline = execFileSync('ps', ['-o', 'command=', '-p', String(child.pid)], { encoding: 'utf8' }).trim(); } catch { /* 없음 */ }
  const cdp = new CDP(ver.webSocketDebuggerUrl);
  await cdp.open();
  return { child, cdp, version: ver.Browser, user_agent: ver['User-Agent'], cmdline, isExited: () => exited };
}
async function stopChrome(ch) {
  if (!ch) return { stopped: true, how: 'none' };
  if (ch.isExited()) return { stopped: true, how: 'already' };
  try { await ch.cdp.send('Browser.close', {}, undefined, 10000); } catch { /* 이미 닫히는 중 */ }
  ch.cdp.close();
  for (let i = 0; i < 40 && !ch.isExited(); i++) await sleep(250);
  if (!ch.isExited()) { ch.child.kill('SIGTERM'); for (let i = 0; i < 20 && !ch.isExited(); i++) await sleep(250); }
  if (!ch.isExited()) { ch.child.kill('SIGKILL'); await sleep(500); }
  return { stopped: ch.isExited(), how: 'Browser.close then signals if needed', pid: ch.child.pid };
}
async function clickButton(cdp, t) {
  const r = await evaluate(cdp, t, `(() => { const b = document.getElementById('go').getBoundingClientRect(); return { x: b.left + b.width / 2, y: b.top + b.height / 2 }; })()`);
  try { await cdp.send('Page.bringToFront', {}, t.sessionId); } catch { /* 무시 */ }
  await cdp.send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: r.x, y: r.y }, t.sessionId);
  await cdp.send('Input.dispatchMouseEvent', { type: 'mousePressed', x: r.x, y: r.y, button: 'left', clickCount: 1 }, t.sessionId);
  await cdp.send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: r.x, y: r.y, button: 'left', clickCount: 1 }, t.sessionId);
  return r;
}

// chrome://on-device-internals 글자에서 판정 근거를 뽑는다(157에서 본 칸 이름 기준)
function internalsFacts(text) {
  const s = text || '';
  const get = (label) => { const m = s.match(new RegExp(`${label}\\s*\\n\\s*([^\\n]+)`, 'i')); return m ? m[1].trim() : null; };
  return {
    performance_class: get('Performance Class'), device_performance_class: get('Device performance class:'),
    enough_disk_install: get('Enough disk space to install'), enough_disk_retain: get('Enough disk space to retain'),
    enabled_by_feature_flag: get('Enabled by feature flag'), prompt_api_use_case: get('prompt_api'),
  };
}
function classifyInternals(text) {
  const f = internalsFacts(text);
  if (f.enough_disk_install && /^false/i.test(f.enough_disk_install)) return 'disk-fail';
  const perf = `${f.performance_class || ''} ${f.device_performance_class || ''}`;
  if (/(very ?low|\blow\b|unsupported|gpu ?blocked|not supported)/i.test(perf)) return 'hw-fail';
  return null;
}
function parseJson(raw) {
  try { return { value: JSON.parse(raw) }; } catch {
    const m = String(raw || '').match(/\{[\s\S]*\}/);
    if (m) { try { return { value: JSON.parse(m[0]), note: '앞뒤 글자를 떼고 읽음' }; } catch { /* 실패 */ } }
    return { value: null, note: 'JSON 아님' };
  }
}
function loadRiskMap() {
  const p = path.join(REPO, 'field', 'risk-map.json');
  const map = { ...RISK_IF_PROBLEM };
  try {
    const r = JSON.parse(fs.readFileSync(p, 'utf8')).risk_if_problem || {};
    for (const [item, ko] of Object.entries(ITEM_KO)) if (RISKS.includes(r[ko])) map[item] = r[ko];
    return { map, source: 'field/risk-map.json' };
  } catch { return { map, source: 'probe.mjs 기본값' }; }
}

// ---------- 본체 ----------
async function main() {
  const a = parseArgs(process.argv.slice(2));
  const imagesDir = resolvePath(a.images, path.join(HERE, 'images', 'public-cc'));
  const outDir = resolvePath(a.out, path.join(HERE, 'results'));
  const profile = resolvePath(a.profile, path.join(REPO, '.chrome-bench'));
  const chromePath = a.chrome || defaultChrome();
  const stamp = kstStamp();
  const flags = labFlags(a.sampling);
  const extraArgs = [...(a.bypass ? [BYPASS_ARG] : []), ...a.chromeArgs];
  const prefix = `${a.smoke ? 'smoke' : 'l0'}${a.tag ? `-${a.tag}` : ''}`;
  const risk = loadRiskMap();
  const opts = { expectedInputs: [{ type: 'text', languages: ['en'] }, { type: 'image' }], expectedOutputs: [{ type: 'text', languages: ['en'] }] };
  if (a.sampling) opts.samplingMode = a.sampling;

  const manPath = path.join(imagesDir, 'manifest.json');
  let manifest = [];
  const imgProblems = [];
  try { manifest = JSON.parse(fs.readFileSync(manPath, 'utf8')); } catch (e) { imgProblems.push(`manifest 읽기 실패: ${e.message}`); }
  const rows = manifest.map((r) => {
    const p = path.join(imagesDir, r.file);
    const exists = fs.existsSync(p);
    const sha = exists ? sha256File(p) : null;
    if (!exists) imgProblems.push(`없음: ${r.file}`); else if (sha !== r.sha256) imgProblems.push(`sha256 다름: ${r.file}`);
    return { r, sha, ok: exists && sha === r.sha256 };
  });
  const twoPair = (() => {
    const byCat = {};
    for (const x of rows) (byCat[x.r.cat] = byCat[x.r.cat] || []).push(x);
    const c = byCat.crack?.length >= 2 ? byCat.crack : Object.values(byCat).find((v) => v.length >= 2);
    return c ? [c[0].r.file, c[1].r.file] : rows.slice(0, 2).map((x) => x.r.file);
  })();

  if (FORBIDDEN_PORTS.has(PORT)) throw new Error('포트 설정 오류');

  if (a.dryRun) {
    const plan = {
      dry_run: true, at: stamp.text, chrome: { path: chromePath, exists: fs.existsSync(chromePath) },
      cdp_port: PORT, cdp_port_in_use_now: await portInUse(PORT), profile, profile_in_use_pids: profileInUse(profile),
      local_state_flags: flags, extra_chrome_args: extraArgs,
      flags_note: 'Chrome 157 화면 이름으로 확인함(11-10). 화면 값이 다르면 chrome://flags select로 바꾸고 다시 띄운다. optimization-guide-on-device-model 플래그는 157에 없음',
      images: { dir: imagesDir, manifest_rows: manifest.length, sha_ok: rows.filter((x) => x.ok).length, problems: imgProblems },
      two_image_pair: twoPair, prompts: a.prompts, options: opts, risk_map: risk, items: ITEMS,
      free_disk: freeDisk(fs.existsSync(profile) ? profile : REPO), min_free_gb: a.minFreeGb, memory: memoryFreePct(),
      out_file: path.join(outDir, `${prefix}-${stamp.file}.json`), machine: machineInfo(),
      would_do: ['Local State 플래그 쓰기', `Chrome 띄우기(포트 ${PORT}, 전용 프로필)`, 'chrome://on-device-internals 글자', 'availability()',
        '버튼 클릭(Input.dispatchMouseEvent) 뒤 create()·downloadprogress', '사진 2장 한 요청 1회', `사진 ${manifest.length}장 판정`, '띄운 Chrome만 끄기'],
    };
    console.log(JSON.stringify(plan, null, 1));
    return 0;
  }

  if (imgProblems.length) { console.error(`사진 문제: ${imgProblems.join('; ')}`); return 2; }
  fs.mkdirSync(outDir, { recursive: true });
  const outFile = path.join(outDir, `${prefix}-${stamp.file}.json`);
  const res = {
    file: path.relative(REPO, outFile), tool: 'spike/l0/probe.mjs', started: stamp.text, machine: machineInfo(),
    args: process.argv.slice(2), smoke: a.smoke, bypass: a.bypass, profile, cdp_port: PORT, chrome: { path: chromePath },
    options: opts, prompts: a.prompts, session_mode: a.sessionMode, risk_map_source: risk.source,
    labels_note: '라벨은 우리 라벨(공개 CC 사진, Claude가 고름). 일치 수는 시범 참고용이고 증거가 아니다',
    free_disk_before: null, free_gb_before: null, memory_before: memoryFreePct(),
    local_state_flags_written: null, local_state_flags_after: null, flags_ui: null,
    internals_before_excerpt: null, internals_after_excerpt: null, internals_excerpt: null, internals_facts: null,
    api_present: null, availability: null, availability_after: null,
    download: { clicked: false, activation: null, events: [], create_ms: null, error: null, retried_with_user_gesture: false },
    two_image: null, pilot: [], summary: null, verdict: null, verdict_reason: null,
    free_disk_after: null, free_gb_after: null, chrome_stop: null, finished: null, errors: [],
  };
  const save = () => fs.writeFileSync(outFile, JSON.stringify(res, null, 1));

  const fd0 = freeDisk(fs.existsSync(profile) ? profile : REPO);
  res.free_disk_before = fd0; res.free_gb_before = fd0.gb;
  if (fd0.gb !== null && fd0.gb < a.minFreeGb && !a.force && !a.smoke) {
    res.verdict = 'disk-fail';
    res.verdict_reason = `여유 ${fd0.gb}GB < ${a.minFreeGb}GB(Chrome 요건 22GB). Chrome을 띄우지 않았다(--force로 무시 가능)`;
    res.free_disk_after = fd0; res.free_gb_after = fd0.gb; res.finished = kstStamp().text;
    save(); console.log(JSON.stringify({ out: outFile, verdict: res.verdict, reason: res.verdict_reason }));
    return 0;
  }
  if (await portInUse(PORT)) { console.error(`포트 ${PORT}을 이미 누가 쓴다. 건드리지 않고 멈춘다`); return 2; }
  const busy = profileInUse(profile);
  if (busy.length) { console.error(`전용 프로필을 쓰는 프로세스가 있다(${busy.join(',')}). 멈춘다`); return 2; }

  res.local_state_flags_written = writeLocalState(profile, flags);
  const srv = await startServer(imagesDir, new Set(manifest.map((r) => r.file)), PAGE(opts, a.sessionMode));
  const pageUrl = `http://127.0.0.1:${srv.address().port}/`;
  let ch = null;
  const cleanup = async () => { res.chrome_stop = await stopChrome(ch); ch = null; srv.close(); };
  process.once('SIGINT', async () => { res.errors.push('SIGINT'); await cleanup(); res.finished = kstStamp().text; save(); process.exit(130); });

  try {
    ch = await launchChrome(chromePath, profile, a.headless, extraArgs, a.chromeLog);
    Object.assign(res.chrome, { version: ch.version, user_agent: ch.user_agent, cmdline: ch.cmdline, pid: ch.child.pid });
    save();

    const readInternals = async (retry = true) => {
      const t = await openTarget(ch.cdp, 'chrome://on-device-internals');
      await sleep(3000);
      let txt = '';
      try { txt = await evaluate(ch.cdp, t, DEEP_TEXT, 20000); } catch (e) { txt = `읽기 실패: ${e.message}`; }
      await closeTarget(ch.cdp, t);
      if (retry && /chrome:\/\/chrome-urls/.test(txt) && txt.length < 600) {
        // 내부 디버깅 페이지가 꺼져 있다: chrome://chrome-urls 버튼을 눌러 켠다(이 전용 프로필에만 해당)
        const u = await openTarget(ch.cdp, 'chrome://chrome-urls');
        await sleep(1500);
        try {
          res.internals_enable = await evaluate(ch.cdp, u, `(() => { const hit = []; const walk = (n) => { if ((n.nodeName === 'CR-BUTTON' || n.nodeName === 'BUTTON') && /internal debugging/i.test(n.textContent)) hit.push(n); if (n.shadowRoot) walk(n.shadowRoot); for (const c of n.children || []) walk(c); }; walk(document.documentElement); if (hit[0]) hit[0].click(); return { buttons: hit.length, clicked: !!hit[0] }; })()`, 15000);
        } catch (e) { res.internals_enable = { error: e.message }; }
        await sleep(1000);
        await closeTarget(ch.cdp, u);
        return readInternals(false);
      }
      return String(txt || '').slice(0, 8000);
    };
    res.internals_before_excerpt = await readInternals();

    // Local State 플래그가 먹었는지 chrome://flags 화면에서 읽기만 한다
    const want = [
      { name: 'prompt-api', match: 'Enabled' },
      { name: 'prompt-api-multimodal-input', match: 'Enabled' },
      ...(a.sampling ? [{ name: 'prompt-api-sampling-mode', match: 'Enabled' }] : []),
      // 157에는 없다(있는지만 적는다). 있으면 --bypass 때만 그 옵션을 고른다
      { name: 'optimization-guide-on-device-model', match: a.bypass ? 'BypassPerfRequirement' : 'Default' },
    ];
    const flagsUi = async (apply) => {
      const ft = await openTarget(ch.cdp, 'chrome://flags');
      await sleep(2500);
      let r;
      try { r = await evaluate(ch.cdp, ft, flagsUiScript(want, apply), 20000); } catch (e) { r = { error: e.message }; }
      if (!apply) await closeTarget(ch.cdp, ft);
      return r;
    };
    res.flags_ui = { check: await flagsUi(false) };
    const flagsOff = Object.values(res.flags_ui.check || {}).some((v) => v && v.found && v.ok === false);
    let page = await openTarget(ch.cdp, pageUrl);
    res.api_present = await evaluate(ch.cdp, page, `typeof LanguageModel !== 'undefined'`);
    if (!res.api_present || flagsOff) {
      // Local State가 안 먹었다: chrome://flags 화면 select를 바꾸고 다시 띄운다(1회)
      res.flags_ui.apply = await flagsUi(true);
      res.flags_ui.reason = !res.api_present ? 'LanguageModel 없음' : '화면 값이 원하는 옵션과 다름';
      await sleep(1000);
      res.chrome_stop_before_relaunch = await stopChrome(ch); ch = null;
      res.local_state_flags_after = readLocalStateFlags(profile);
      ch = await launchChrome(chromePath, profile, a.headless, extraArgs, a.chromeLog);
      Object.assign(res.chrome, { relaunched: true, cmdline_relaunch: ch.cmdline, pid_relaunch: ch.child.pid });
      res.flags_ui.after_relaunch = await flagsUi(false);
      page = await openTarget(ch.cdp, pageUrl);
      res.api_present = await evaluate(ch.cdp, page, `typeof LanguageModel !== 'undefined'`);
    }
    if (!res.api_present) {
      res.verdict = 'no-api';
      res.verdict_reason = 'LanguageModel이 페이지에 없다(플래그를 Local State와 chrome://flags로 넣어도 안 보임)';
      res.internals_excerpt = res.internals_before_excerpt;
      return;
    }

    const avail = async () => { try { return await evaluate(ch.cdp, page, `LanguageModel.availability(${JSON.stringify(opts)})`, 60000); } catch (e) { return `error: ${e.message}`; } };
    res.availability = await avail();
    // 새 프로필 첫 실행이면 Chrome이 Performance Class를 재는 동안(맥 M3 헤드 모드 약 100초, FB03 11-10 실측) availability()가 답하지 않는다.
    // 그때는 internals에 Performance Class가 잡힐 때까지(최대 240초) 기다렸다가 한 번 더 묻는다. 잰 값은 Local State에 남아 다음 실행은 바로 답한다
    if (/시간 초과/.test(String(res.availability))) {
      res.availability_first_error = res.availability;
      res.perf_wait = [];
      const tw = Date.now();
      while (Date.now() - tw < 240000) {
        await sleep(20000);
        const f = internalsFacts(await readInternals(false));
        res.perf_wait.push({ t_s: Math.round((Date.now() - tw) / 1000), performance_class: f.performance_class });
        save();
        if (f.performance_class && !/not available/i.test(f.performance_class)) break;
      }
      res.availability = await avail();
    }
    save();
    if (a.smoke) {
      res.internals_excerpt = res.internals_before_excerpt;
      res.internals_facts = internalsFacts(res.internals_excerpt);
      // --smoke-wait-s: Performance Class는 띄운 직후 'Not available yet'일 수 있어 정해진 시간 안에서 다시 읽는다(FB03 추가)
      if (a.smokeWaitS > 0) {
        res.internals_poll = [];
        const tw = Date.now();
        while (Date.now() - tw < a.smokeWaitS * 1000) {
          await sleep(20000);
          const txt = await readInternals(false);
          const f = internalsFacts(txt);
          res.internals_poll.push({ t_s: Math.round((Date.now() - tw) / 1000), performance_class: f.performance_class, device_performance_class: f.device_performance_class, memory_free_pct: memoryFreePct().pct });
          res.internals_excerpt = txt; res.internals_facts = f;
          save();
          if (f.performance_class && !/not available/i.test(f.performance_class)) break;
        }
        res.availability_after = await avail();
      }
      res.verdict = 'smoke';
      res.verdict_reason = `도구 점검만: api ${res.api_present}, availability ${res.availability}`;
      return;
    }
    if (res.availability === 'unavailable' || String(res.availability).startsWith('error')) {
      res.internals_after_excerpt = await readInternals();
      res.internals_excerpt = res.internals_after_excerpt;
      res.internals_facts = internalsFacts(res.internals_excerpt);
      res.verdict = classifyInternals(res.internals_excerpt) || 'unavailable';
      res.verdict_reason = `availability ${res.availability}`;
      return;
    }

    res.download.clicked_at = await clickButton(ch.cdp, page);
    res.download.clicked = true;
    const t0 = Date.now();
    let st = null;
    let lastLog = 0;
    while (Date.now() - t0 < a.downloadTimeoutMin * 60e3) {
      await sleep(2000);
      st = await evaluate(ch.cdp, page, `window.__state`);
      if (st.phase === 'error' && !res.download.retried_with_user_gesture && /NotAllowed|activation|gesture/i.test(st.error || '')) {
        res.download.first_error = st.error;
        res.download.retried_with_user_gesture = true;
        await evaluate(ch.cdp, page, `(window.__state = { phase: 'idle' }, document.getElementById('go').click(), true)`, 10000, true);
        continue;
      }
      if (st.phase === 'ready' || st.phase === 'error') break;
      if (Date.now() - lastLog > 60e3) {
        lastLog = Date.now();
        const dl = await evaluate(ch.cdp, page, `window.__dl.length ? window.__dl[window.__dl.length - 1] : null`);
        console.error(`  내려받는 중 ${Math.round((Date.now() - t0) / 1000)}s ${dl ? Math.round(dl.loaded * 100) + '%' : ''}`);
      }
    }
    const events = await evaluate(ch.cdp, page, `window.__dl`);
    const step = Math.max(1, Math.ceil(events.length / 300));
    res.download.events = events.filter((_, i) => i % step === 0 || i === events.length - 1);
    res.download.events_total = events.length;
    res.download.activation = st?.activation ?? null;
    res.download.create_ms = st?.create_ms ?? null;
    res.download.wall_s = Math.round((Date.now() - t0) / 1000);
    res.download.phase = st?.phase ?? null;
    if (st?.phase !== 'ready') {
      res.download.error = st?.error || '시간 초과';
      res.availability_after = await avail();
      res.internals_after_excerpt = await readInternals();
      res.internals_excerpt = res.internals_after_excerpt;
      res.internals_facts = internalsFacts(res.internals_excerpt);
      res.verdict = st?.phase === 'error' ? (classifyInternals(res.internals_excerpt) || 'error') : 'download-timeout';
      res.verdict_reason = `create() ${res.download.error}`;
      return;
    }
    res.availability_after = await avail();
    save();

    const ask1 = async (files, p) => {
      const timeoutMs = a.promptTimeoutS * 1000;
      try {
        return await evaluate(ch.cdp, page, `window.__ask(${JSON.stringify(files)}, ${JSON.stringify(p.text)}, ${JSON.stringify(p.schema)}, ${timeoutMs})`, timeoutMs + 60000);
      } catch (e) { return { ok: false, latency_ms: null, error: `CDP: ${e.message}` }; }
    };
    // --retry-errors N: 오류면 N번까지 다시 묻는다. 시도마다 결과를 attempts에 남기고 first_try_ok로 첫 시도 성공 여부를 따로 적는다
    const ask = async (files, p) => {
      let r = await ask1(files, p);
      if (!a.retryErrors) return r;
      const attempts = [{ ok: r.ok, latency_ms: r.latency_ms, error: r.error ?? null }];
      for (let k = 0; k < a.retryErrors && !r.ok; k++) {
        r = await ask1(files, p);
        attempts.push({ ok: r.ok, latency_ms: r.latency_ms, error: r.error ?? null });
      }
      return { ...r, attempts, first_try_ok: attempts[0].ok };
    };

    const two = await ask(twoPair, TWO);
    const twoParsed = two.ok ? parseJson(two.raw) : { value: null };
    res.two_image = {
      images: twoPair, api: 'Prompt API 한 요청에 image 2개(Firebase 하이브리드에서 2장은 미확인)',
      ok: two.ok, latency_ms: two.latency_ms, response_raw: two.raw ?? null, parsed: twoParsed.value, parse_note: twoParsed.note ?? null,
      error: two.error ?? null, memory_after: memoryFreePct(),
      ...(two.attempts ? { attempts: two.attempts, first_try_ok: two.first_try_ok } : {}),
    };
    save();

    for (const x of rows) {
      const lab = x.r.label || {};
      const expRisk = lab.status === 'problem' ? risk.map[lab.item] : 'none';
      const row = {
        id: x.r.id, file: x.r.file, image_sha256: x.sha, manifest_sha256: x.r.sha256, sha_ok: x.sha === x.r.sha256,
        label: { item: lab.item, status: lab.status, risk: expRisk, by: '우리 라벨' },
      };
      for (const pk of a.prompts) {
        const r = await ask([x.r.file], PROMPTS[pk]);
        const pj = r.ok ? parseJson(r.raw) : { value: null };
        const v = pj.value || {};
        const part = {
          ok: r.ok && !!pj.value, latency_ms: r.latency_ms, response_raw: r.raw ?? null, parsed: pj.value,
          parse_note: pj.note ?? null, error: r.error ?? null,
          match: pj.value && pk !== 'privacy' ? { item: v.item === lab.item, status: v.status === lab.status, risk: v.risk === expRisk } : null,
          ...(r.attempts ? { attempts: r.attempts, first_try_ok: r.first_try_ok } : {}),
        };
        if (pk === 'a') Object.assign(row, part); else row[pk] = part;
      }
      if (row.b && row.parsed && row.b.parsed) {
        row.agree_ab = ['item', 'status', 'risk'].every((k) => row.parsed[k] === row.b.parsed[k]);
      }
      row.memory_free_pct = memoryFreePct().pct;
      res.pilot.push(row);
      save();
      console.error(`  ${row.file}: ${row.ok ? `${row.parsed.item}/${row.parsed.status}/${row.parsed.risk}` : row.error} ${row.latency_ms}ms${row.attempts ? ` tries ${row.attempts.length}` : ''}${row.b ? ` | b ${row.b.ok ? `${row.b.parsed.item}/${row.b.parsed.status}/${row.b.parsed.risk}` : row.b.error}` : ''}`);
    }

    res.internals_after_excerpt = await readInternals();
    res.internals_excerpt = res.internals_after_excerpt;
    res.internals_facts = internalsFacts(res.internals_excerpt);
    const lat = res.pilot.map((r) => r.latency_ms);
    const responded = res.pilot.filter((r) => r.ok).length;
    res.summary = {
      images: res.pilot.length, responded,
      label_match: {
        item: res.pilot.filter((r) => r.match?.item).length,
        status: res.pilot.filter((r) => r.match?.status).length,
        risk: res.pilot.filter((r) => r.match?.risk).length,
        note: '우리 라벨과 맞은 수. 시범 참고용, 증거 아님',
      },
      latency_ms: { median: median(lat), p90: quantile(lat, 0.9), max: Math.max(...lat.filter(Number.isFinite)) },
      agree_ab: a.prompts.includes('b') ? res.pilot.filter((r) => r.agree_ab).length : null,
      responded_b: a.prompts.includes('b') ? res.pilot.filter((r) => r.b?.ok).length : null,
      memory_free_pct_min: Math.min(...res.pilot.map((r) => r.memory_free_pct).filter(Number.isFinite)),
    };
    const allOk = responded === res.pilot.length && res.pilot.length > 0;
    // --retry-errors를 쓰면 첫 시도 응답 수를 따로 세고, 다시 물어서야 다 응답했으면 pass-with-retry
    const firstTry = a.retryErrors ? res.pilot.filter((r) => r.first_try_ok ?? r.ok).length : responded;
    if (a.retryErrors) res.summary.responded_first_try = firstTry;
    res.verdict = res.availability_after === 'available' && allOk ? (firstTry === res.pilot.length ? 'pass' : 'pass-with-retry') : (allOk ? 'pass-check-availability' : 'partial');
    res.verdict_reason = `availability ${res.availability} -> ${res.availability_after}, 응답 ${responded}/${res.pilot.length}${a.retryErrors ? `(첫 시도 ${firstTry}, 오류면 ${a.retryErrors}번까지 다시)` : ''}`;
  } catch (e) {
    res.errors.push(String(e.stack || e));
    res.verdict = res.verdict || 'error';
    res.verdict_reason = res.verdict_reason || String(e.message || e);
  } finally {
    if (!a.keepOpen) await cleanup(); else srv.close();
    const fd1 = freeDisk(fs.existsSync(profile) ? profile : REPO);
    res.free_disk_after = fd1; res.free_gb_after = fd1.gb;
    if (fd1.gb !== null && fd1.gb < 10) res.errors.push(`여유 ${fd1.gb}GB < 10GB: Chrome이 기기 모델을 지울 수 있다`);
    res.memory_after = memoryFreePct();
    res.finished = kstStamp().text;
    save();
    console.log(JSON.stringify({ out: outFile, verdict: res.verdict, reason: res.verdict_reason, summary: res.summary }));
  }
  return 0;
}

main().then((code) => process.exit(code ?? 0), (e) => { console.error(e); process.exit(1); });
