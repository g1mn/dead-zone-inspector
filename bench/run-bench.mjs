#!/usr/bin/env node
// FB09 측정 실행기. 앱 빌드(app/dist)의 #/bench 페이지(window.__bench)를 CDP 로 몰아 조건마다 dzi-bench/1 파일을 쓴다.
// 외부 패키지 0. CDP 9341, 전용 프로필(.chrome-bench), 맥에서는 heavy.sh 안에서:
//   <aidd-log>/tools/workers/heavy.sh node bench/run-bench.mjs --split test --limit 3 --conditions device,cloud,router --reps 1 --smoke
//
// 인자
//   --split calibration|test|walk   어느 반(필수). test 는 --smoke(스키마 확인용 짧은 회차) 또는 --fb11(본 측정) 이 있어야 연다(봉인)
//   --dataset public-cc|field       기본 public-cc. 사진·라벨·split 은 field/<묶음>/ 에서(field 면 field/photos/clean, field/labels.json, field/split.json)
//   --limit K  --ids a,b,c          사진 수 제한(id 순 정렬 뒤 앞에서 K장) 또는 지정
//   --conditions device,cloud,router  기본 셋 다. 파일의 condition 은 device_only·cloud_only·router
//   --reps N                        회차(기본 1)
//   --offline                       판정 동안 Network.emulateNetworkConditions offline + 라우터 online false(맥 네트워크는 안 끊음)
//   --interval-ms M                 클라우드 호출 최소 간격(앱 cloudMinIntervalMs, 기본 4000. 무료 등급 한도가 확인되면 그 값)
//   --no-cloud                      클라우드 스위치를 끈 채로(기본은 켬. 설정·App Check 가 없으면 앱이 알아서 꺼짐)
//   --device-record FILE            기기 응답을 기록에서(RecordedDeviceBackend, spec/fb09-plan.md 2.3 나 안). 클라우드는 실제 호출
//   --screencast DIR                1회차 동안 Page.startScreencast(jpeg 70, 2프레임마다 1장) 프레임을 DIR 에
//   --record FILE                   router 1회차 결과로 심사용 기록(dzi-replay/1)을 FILE 에, 사진은 FILE 옆 photos/ 에. test 반은 --fb11 일 때만
//   --app-dist DIR  --out DIR       기본 app/dist, bench/results
//   --images DIR --labels FILE --split-file FILE --manifest FILE   묶음 경로를 직접(시험용)
//   --headed  --chrome PATH  --profile DIR  --download-timeout-min 40  --retry-wait-s 60
//   --judge-timeout-s 1200  --hang-retries 1   사진 한 장 판정이 이 시간 안에 안 끝나면 Chrome 을 다시 띄워 다시 묻는다(FB11 11-12 멈춤 대응)
//   --quota-retries 3               단계 하나라도 할당량 오류(429)면 사진 전체를 --retry-wait-s 뒤 다시 묻는 횟수(무료 한도 측정은 0)
//   --stop-on-quota                 할당량 오류가 난 사진에서 멈춘다. 그 사진은 행에 넣지 않고(강한 모델 429 는 escalate 가 가벼운 답으로
//                                   덮어 행 error 가 null 이라 정확도에 섞인다), 끝낸 행만 '-partial' 파일로 쓰고 남은 id 를 요약에 적는다.
//                                   남은 사진은 다음 한도 날(자정 PT = KST 17:00)에 --ids 로 돌린다
//   --check FILE...                 파일 스키마만 검사(종료 0/2)
//   --selftest                      가짜 앱(bench/selftest/fake-app)으로 전체 순서 시험(Chrome 을 띄우니 heavy.sh 안에서)
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import {
  clickSelector, evaluate, kstStamp, launchChrome, machineInfo, navigate, openTarget, setOffline, sleep, startStatic, stopChrome,
  waitEval, writePromptApiFlags,
} from './lib-cdp.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(HERE, '..');
export const ITEMS = ['water_leak', 'crack', 'passage', 'fire_door', 'extinguisher_access', 'exit_sign', 'drain', 'extinguisher_gauge'];
export const REASONS = ['device_first', 'mismatch', 'high_risk', 'low_item_accuracy', 'privacy_text_only', 'no_device_model', 'offline_queued',
  'cloud_off', 'mode_cloud_only', 'mode_device_only', 'second_opinion_split', 'replay', 'error_fallback'];
const COND = { device: 'device_only', cloud: 'cloud_only', router: 'router', router_hint: 'router_hint' };
const ITEM_KO = { '누수 얼룩': 'water_leak', '균열': 'crack', '통로 적치': 'passage', '열어 고정한 방화문': 'fire_door',
  '소화기 접근 막힘': 'extinguisher_access', '비상구·유도 표시 가림·훼손': 'exit_sign', '배수구 막힘': 'drain', '소화기 압력계 범위': 'extinguisher_gauge' };

// ---------- dzi-bench/1 검사(spec/agy-pwa-bench.md 1절과 같은 규칙. 공식 검사는 bench/aggregate.py --check) ----------
const TOP = ['schema', 'sample', 'run_id', 'started', 'condition', 'dataset', 'machine', 'models', 'rows'];
const ROW = ['photo_id', 'walk', 'truth', 'pred', 'ran_on', 'cloud_calls', 'image_bytes_out', 'text_bytes_out', 'latency_ms', 'offline_complete', 'reasons', 'error'];
const isInt = (v) => Number.isInteger(v) && v >= 0;
export function validateBench(o) {
  const e = [];
  if (!o || typeof o !== 'object') return ['최상위가 객체 아님'];
  const keys = Object.keys(o);
  for (const k of TOP) if (!keys.includes(k)) e.push(`빠진 키 ${k}`);
  for (const k of keys) if (!TOP.includes(k)) e.push(`모르는 키 ${k}`);
  if (o.schema !== 'dzi-bench/1') e.push(`schema ${o.schema}`);
  if (typeof o.sample !== 'boolean') e.push('sample');
  if (typeof o.run_id !== 'string' || !o.run_id) e.push('run_id');
  if (typeof o.started !== 'string' || !o.started) e.push('started');
  if (!['device_only', 'cloud_only', 'router', 'router_hint'].includes(o.condition)) e.push(`condition ${o.condition}`);
  if (!['field', 'public-cc'].includes(o.dataset)) e.push(`dataset ${o.dataset}`);
  const m = o.machine || {};
  if (typeof m.cpu !== 'string' || typeof m.ram_gb !== 'number' || typeof m.os !== 'string' || typeof m.chrome !== 'string') e.push('machine');
  for (const k of Object.keys(m)) if (!['cpu', 'ram_gb', 'os', 'chrome'].includes(k)) e.push(`machine 모르는 키 ${k}`);
  const md = o.models || {};
  for (const k of ['device', 'cloud_light', 'cloud_strong']) if (typeof md[k] !== 'string') e.push(`models.${k}`);
  if (!Array.isArray(o.rows)) { e.push('rows'); return e; }
  const seen = new Set();
  o.rows.forEach((r, i) => {
    const at = `rows[${i}]`;
    const rk = Object.keys(r || {});
    for (const k of ROW) if (!rk.includes(k)) e.push(`${at} 빠진 키 ${k}`);
    for (const k of rk) if (!ROW.includes(k)) e.push(`${at} 모르는 키 ${k}`);
    if (typeof r.photo_id !== 'string' || !r.photo_id) e.push(`${at}.photo_id`);
    if (seen.has(r.photo_id)) e.push(`${at} photo_id 중복 ${r.photo_id}`);
    seen.add(r.photo_id);
    if (typeof r.walk !== 'boolean') e.push(`${at}.walk`);
    const t = r.truth || {};
    if (!ITEMS.includes(t.item) || !['ok', 'problem'].includes(t.status) || !['high', 'medium', 'low', 'none'].includes(t.risk)) e.push(`${at}.truth`);
    if (t.status === 'ok' && t.risk !== 'none') e.push(`${at}.truth ok 인데 risk ${t.risk}`);
    const p = r.pred || {};
    const allNull = p.item === null && p.status === null && p.risk === null;
    const valid = ITEMS.includes(p.item) && ['ok', 'problem'].includes(p.status) && ['high', 'medium', 'low', 'none'].includes(p.risk);
    if (!allNull && !valid) e.push(`${at}.pred`);
    if (!['device', 'cloud', 'mixed', 'none'].includes(r.ran_on)) e.push(`${at}.ran_on ${r.ran_on}`);
    for (const k of ['cloud_calls', 'image_bytes_out', 'text_bytes_out']) if (!isInt(r[k])) e.push(`${at}.${k}`);
    if (!(r.latency_ms === null || (typeof r.latency_ms === 'number' && r.latency_ms >= 0))) e.push(`${at}.latency_ms`);
    if (typeof r.offline_complete !== 'boolean') e.push(`${at}.offline_complete`);
    if (!Array.isArray(r.reasons) || r.reasons.some((x) => !REASONS.includes(x))) e.push(`${at}.reasons`);
    if (!(r.error === null || typeof r.error === 'string')) e.push(`${at}.error`);
  });
  return e;
}

// ---------- 행 만들기(정답은 라벨에서, 예측은 RoutedResult.final) ----------
export function rowOf(photoId, walk, truth, out) {
  const r = out.result;
  const ran = new Set(r.steps.filter((s) => s.ranOn === 'device' || s.ranOn === 'cloud' || s.ranOn === 'replay').map((s) => (s.ranOn === 'replay' ? 'device' : s.ranOn)));
  const ranOn = !r.final ? 'none' : ran.size === 2 ? 'mixed' : ran.has('cloud') ? 'cloud' : ran.has('device') ? 'device' : 'none';
  const reasons = [];
  for (const s of r.steps) for (const x of [s.reason, ...(s.reasons || [])]) if (!reasons.includes(x)) reasons.push(x);
  const firstErr = r.steps.find((s) => s.error)?.error ?? null;
  // FB11(11-12): 기록 기기(backend 'replay')는 기기 단계가 즉시 돌아와 벽시계에 기기 시간이 빠지고, 벽시계에는 측정 간격(--interval-ms) 대기가 들어간다.
  // 그래서 기록 재생일 때 latency_ms 는 단계 지연 합(기록된 기기 지연 + 실제 클라우드 호출 시간, spec/fb09-plan.md 2.3)이다. 그 밖에는 벽시계 그대로.
  const stepSum = r.steps.reduce((t, s) => t + (typeof s.latencyMs === 'number' ? s.latencyMs : 0), 0);
  return {
    photo_id: photoId, walk, truth,
    pred: r.final ? { item: r.final.item, status: r.final.status, risk: r.final.risk } : { item: null, status: null, risk: null },
    ran_on: ranOn, cloud_calls: r.cloudCalls, image_bytes_out: r.bytesOutImage, text_bytes_out: r.bytesOutText,
    latency_ms: out.backend === 'replay' ? stepSum : out.wallMs, offline_complete: r.offlineComplete, reasons,
    error: !r.final || r.pending !== 'none' ? firstErr : null,
  };
}

export function truthOf(label, riskMap) {
  const item = label.item_code || ITEM_KO[label.item];
  const status = label.status === '문제' || label.status === 'problem' ? 'problem' : 'ok';
  const risk = status === 'problem' ? (riskMap[item] || label.risk) : 'none';
  return { item, status, risk };
}

function riskMapOf() {
  const base = { fire_door: 'high', extinguisher_access: 'high', exit_sign: 'high', passage: 'high', extinguisher_gauge: 'high', crack: 'medium', drain: 'medium', water_leak: 'low' };
  try {
    const r = JSON.parse(fs.readFileSync(path.join(REPO, 'field', 'risk-map.json'), 'utf8')).risk_if_problem || {};
    for (const [ko, code] of Object.entries(ITEM_KO)) if (['high', 'medium', 'low'].includes(r[ko])) base[code] = r[ko];
  } catch { /* 기본값 */ }
  return base;
}

function parseArgs(argv) {
  const a = { split: null, dataset: 'public-cc', limit: null, ids: null, conditions: ['device', 'cloud', 'router'], reps: 1, offline: false,
    intervalMs: 4000, cloud: true, deviceRecord: null, screencast: null, record: null, appDist: path.join(REPO, 'app', 'dist'),
    out: path.join(REPO, 'bench', 'results'), images: null, labels: null, splitFile: null, manifest: null, headed: false, chrome: null,
    profile: path.join(REPO, '.chrome-bench'), downloadTimeoutMin: 40, retryWaitS: 60, judgeTimeoutS: 1200, hangRetries: 1, quotaRetries: 3, stopOnQuota: false, smoke: false, fb11: false, check: null, selftest: false };
  const need = (i) => { if (i + 1 >= argv.length) usage(`${argv[i]} 값 없음`); return argv[i + 1]; };
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i];
    switch (k) {
      case '--split': a.split = need(i); i++; break;
      case '--dataset': a.dataset = need(i); i++; break;
      case '--limit': a.limit = Number(need(i)); i++; break;
      case '--ids': a.ids = need(i).split(',').filter(Boolean); i++; break;
      case '--conditions': a.conditions = need(i).split(',').filter(Boolean); i++; break;
      case '--reps': a.reps = Number(need(i)); i++; break;
      case '--offline': a.offline = true; break;
      case '--interval-ms': a.intervalMs = Number(need(i)); i++; break;
      case '--no-cloud': a.cloud = false; break;
      case '--device-record': a.deviceRecord = path.resolve(need(i)); i++; break;
      case '--screencast': a.screencast = path.resolve(need(i)); i++; break;
      case '--record': a.record = path.resolve(need(i)); i++; break;
      case '--app-dist': a.appDist = path.resolve(need(i)); i++; break;
      case '--out': a.out = path.resolve(need(i)); i++; break;
      case '--images': a.images = path.resolve(need(i)); i++; break;
      case '--labels': a.labels = path.resolve(need(i)); i++; break;
      case '--split-file': a.splitFile = path.resolve(need(i)); i++; break;
      case '--manifest': a.manifest = path.resolve(need(i)); i++; break;
      case '--headed': a.headed = true; break;
      case '--chrome': a.chrome = need(i); i++; break;
      case '--profile': a.profile = path.resolve(need(i)); i++; break;
      case '--download-timeout-min': a.downloadTimeoutMin = Number(need(i)); i++; break;
      case '--retry-wait-s': a.retryWaitS = Number(need(i)); i++; break;
      case '--judge-timeout-s': a.judgeTimeoutS = Number(need(i)); i++; break;
      case '--hang-retries': a.hangRetries = Number(need(i)); i++; break;
      case '--quota-retries': a.quotaRetries = Number(need(i)); i++; break;
      case '--stop-on-quota': a.stopOnQuota = true; break;
      case '--smoke': a.smoke = true; break;
      case '--fb11': a.fb11 = true; break;
      case '--check': a.check = argv.slice(i + 1); i = argv.length; break;
      case '--selftest': a.selftest = true; break;
      case '-h': case '--help': usage(); break;
      default: usage(`모르는 인자 ${k}`);
    }
  }
  return a;
}
function usage(msg) {
  const head = fs.readFileSync(fileURLToPath(import.meta.url), 'utf8').split('\n').filter((l) => l.startsWith('//')).map((l) => l.slice(3)).join('\n');
  if (msg) console.error(msg);
  console.error(head);
  process.exit(msg ? 2 : 0);
}

function datasetPaths(a) {
  const base = a.dataset === 'field' ? path.join(REPO, 'field') : path.join(REPO, 'field', 'public-cc');
  return {
    images: a.images || (a.dataset === 'field' ? path.join(base, 'photos', 'clean') : path.join(base, 'images')),
    labels: a.labels || path.join(base, 'labels.json'),
    split: a.splitFile || path.join(base, 'split.json'),
    manifest: a.manifest || path.join(base, 'manifest.json'),
  };
}

function findImage(dir, id) {
  for (const ext of ['.jpg', '.jpeg', '.png']) { const p = path.join(dir, id + ext); if (fs.existsSync(p)) return p; }
  return null;
}

export async function runBench(a) {
  if (!a.split || !['calibration', 'test', 'walk'].includes(a.split)) throw new Error('--split calibration|test|walk 필요');
  if (a.split === 'test' && !a.smoke && !a.fb11) throw new Error('시험 반은 봉인: --smoke(스키마 확인용) 또는 --fb11(본 측정) 일 때만 연다');
  if (a.record && a.split === 'test' && !a.fb11) throw new Error('시험 반 심사용 기록은 FB11 뒤에만(--fb11)');
  for (const c of a.conditions) if (!COND[c]) throw new Error(`조건은 device,cloud,router: ${c}`);
  if (!fs.existsSync(path.join(a.appDist, 'index.html'))) throw new Error(`앱 빌드 없음: ${a.appDist}/index.html`);
  const dp = datasetPaths(a);
  const split = JSON.parse(fs.readFileSync(dp.split, 'utf8'));
  const labels = JSON.parse(fs.readFileSync(dp.labels, 'utf8'));
  const labelById = new Map((labels.rows || labels).map((r) => [r.id, r]));
  let manifest = [];
  try { const m = JSON.parse(fs.readFileSync(dp.manifest, 'utf8')); manifest = m.rows || m; } catch { /* 없음 */ }
  const manById = new Map(manifest.map((r) => [r.id, r]));
  const walkSet = new Set(split.walk || []);
  let ids = a.ids || [...(split[a.split] || [])].sort();
  if (a.ids) for (const id of ids) if (!(split[a.split] || []).includes(id)) throw new Error(`${id} 는 ${a.split} 반이 아니다`);
  if (a.limit) ids = ids.slice(0, a.limit);
  if (!ids.length) throw new Error('사진 0장');
  const riskMap = riskMapOf();
  const extra = {};
  const truth = {};
  for (const id of ids) {
    const f = findImage(dp.images, id);
    if (!f) throw new Error(`사진 없음: ${id} (${dp.images})`);
    extra[`/bench-data/${id}.jpg`] = f;
    const lab = labelById.get(id);
    if (!lab) throw new Error(`라벨 없음: ${id}`);
    truth[id] = truthOf(lab, riskMap);
  }
  if (a.deviceRecord) extra['/bench-data/device-record.json'] = a.deviceRecord;

  const stamp = kstStamp();
  fs.mkdirSync(a.out, { recursive: true });
  const server = await startStatic(a.appDist, extra);
  let ch = null;
  const log = [];
  const say = (s) => { log.push(`${kstStamp().text} ${s}`); console.error(s); };
  const written = [];
  const frames = { dir: a.screencast, count: 0, list: [] };
  // FB11(11-12): Modal 기기 조건 1회차에서 judge 한 번이 답 없이 멈췄다(q-exit-5, 20분 시간 초과로 실행 전체 실패).
  // 그래서 judge 를 --judge-timeout-s 로 끊고, 끊기면 Chrome 을 다시 띄워(같은 프로필, 기기 모델은 남아 있음) 같은 사진을
  // --hang-retries 번까지 다시 묻는다. 그래도 멈추면 그 행은 판정 없음(error judge_timeout). 멈춤은 detail 의 hang_events 에 모두 남긴다.
  const needDevice = a.conditions.some((c) => c !== 'cloud');
  const hangEvents = [];
  const isQuota = (e) => typeof e === 'string' && /429|RESOURCE_EXHAUSTED|quota/i.test(e);
  let quotaStop = null;
  const stepErrors = {};
  let t = null;
  let cfg = null;
  let st = null;
  let castOff = null;
  let casting = false;
  const startCast = async () => {
    fs.mkdirSync(a.screencast, { recursive: true });
    const cdp = ch.cdp;
    const sid = t.sessionId;
    castOff = cdp.on((m) => {
      if (m.method !== 'Page.screencastFrame' || m.sessionId !== sid) return;
      frames.count += 1;
      const name = `frame-${String(frames.count).padStart(5, '0')}.jpg`;
      fs.writeFileSync(path.join(a.screencast, name), Buffer.from(m.params.data, 'base64'));
      frames.list.push({ file: name, ts: m.params.metadata?.timestamp ?? null });
      cdp.send('Page.screencastFrameAck', { sessionId: m.params.sessionId }, sid).catch(() => {});
    });
    await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 70, everyNthFrame: 2 }, sid);
    try { await cdp.send('Page.bringToFront', {}, sid); } catch { /* 무시 */ }
    casting = true;
  };
  const stopCast = async () => {
    if (!casting) return;
    await sleep(800);
    try { await ch.cdp.send('Page.stopScreencast', {}, t.sessionId); } catch { /* 이미 */ }
    await sleep(200);
    if (castOff) castOff();
    castOff = null;
    casting = false;
  };
  // Chrome 을 띄우고 #/bench 를 열어 설정·기기 모델 준비·사진 적재까지(처음, 그리고 멈춤 뒤 다시 띄울 때 같은 순서)
  const boot = async (why) => {
    ch = await launchChrome({ chromePath: a.chrome || undefined, profile: a.profile, headless: !a.headed });
    say(`Chrome ${ch.version}, 서버 ${server.url}${why ? ` (${why})` : ''}`);
    t = await openTarget(ch.cdp, `${server.url}/#/bench`);
    const ready = await waitEval(ch.cdp, t, 'window.__bench && window.__bench.ready === true', 30000);
    if (!ready) throw new Error('window.__bench 가 30초 안에 안 생김(#/bench 화면 확인)');
    cfg = await evaluate(ch.cdp, t, `window.__bench.configure(${JSON.stringify({ cloudEnabled: a.cloud, cloudMinIntervalMs: a.intervalMs, deviceRecordUrl: a.deviceRecord ? '/bench-data/device-record.json' : null })})`);
    st = await evaluate(ch.cdp, t, 'window.__bench.status()');
    say(`상태: device ${st.device}, cloudEnabled ${st.cloudEnabled}, backend ${st.backend}, router ${st.router}, record ${cfg.deviceRecord}`);
    if (needDevice && (st.device === 'downloadable' || st.device === 'downloading')) {
      say('기기 모델 준비: #bench-init 클릭');
      await clickSelector(ch.cdp, t, '#bench-init');
      const t0 = Date.now();
      while (Date.now() - t0 < a.downloadTimeoutMin * 60000) {
        await sleep(10000);
        st = await evaluate(ch.cdp, t, 'window.__bench.status()');
        if (st.device === 'available') break;
      }
      say(`기기 모델: ${st.device} (${Math.round((Date.now() - t0) / 1000)}초)`);
    }
    for (const id of ids) await evaluate(ch.cdp, t, `window.__bench.load(${JSON.stringify(id)}, ${JSON.stringify(`/bench-data/${id}.jpg`)})`, 60000);
    say(`사진 ${ids.length}장 준비`);
  };
  const hungOut = (id, c) => ({
    result: {
      photoId: id, final: null, finalFrom: 'none', pending: 'none', cloudCalls: 0, bytesOutImage: 0, bytesOutText: 0, offlineComplete: false,
      steps: [{ ts: new Date().toISOString(), photoId: id, target: c === 'cloud' ? 'cloud_light' : 'device', prompt: 'a', reason: 'error_fallback',
        ranOn: 'none', model: '', latencyMs: null, bytesOutImage: 0, bytesOutText: 0, verdict: null, error: 'judge_timeout' }],
    },
    wallMs: null, opts: null, backend: null, router: null,
  });
  try {
    if (!a.deviceRecord) writePromptApiFlags(a.profile);
    await boot(null);
    const machine = machineInfo(ch.version);
    const models = { device: st.models?.device || 'unknown', cloud_light: st.models?.cloudLight || 'unknown', cloud_strong: st.models?.cloudStrong || 'unknown' };

    if (a.screencast) await startCast();

    const recordResults = [];
    for (let rep = 1; rep <= a.reps; rep++) {
      for (const c of a.conditions) {
        const started = new Date().toISOString();
        const rows = [];
        const detail = [];
        for (const id of ids) {
          let out = null;
          let retries = 0;
          let hangs = 0;
          for (;;) {
            let got = null;
            if (a.offline) await setOffline(ch.cdp, t, true);
            try {
              got = await evaluate(ch.cdp, t, `window.__bench.judge(${JSON.stringify(id)}, ${JSON.stringify({ condition: c, online: !a.offline })})`, a.judgeTimeoutS * 1000);
            } catch (e) {
              if (!/CDP 시간 초과/.test(String(e && e.message))) throw e;
            } finally {
              if (a.offline) await setOffline(ch.cdp, t, false).catch(() => {});
            }
            if (got === null) {
              hangs += 1;
              hangEvents.push({ condition: COND[c], rep, photo_id: id, at: kstStamp().text, timeout_s: a.judgeTimeoutS, attempt: hangs });
              say(`${c} r${rep} ${id}: ${a.judgeTimeoutS}초 안에 답 없음(이 사진 ${hangs}번째, 전체 ${hangEvents.length}번째). Chrome 다시 띄움`);
              const wasCasting = casting;
              if (castOff) castOff();
              castOff = null;
              casting = false;
              await stopChrome(ch);
              ch = null;
              await boot(`멈춤 ${hangEvents.length}번째 뒤`);
              if (wasCasting) await startCast();
              if (hangs > a.hangRetries) { out = hungOut(id, c); break; }
              continue;
            }
            out = got;
            const quota = out.result.steps.some((s) => isQuota(s.error));
            if (quota && a.stopOnQuota) {
              const qs = out.result.steps.filter((s) => isQuota(s.error));
              quotaStop = { condition: COND[c], rep, photo_id: id, at: kstStamp().text, steps: qs.map((s) => ({ target: s.target, model: s.model, error: String(s.error).slice(0, 160) })),
                cloud_calls_spent_on_this_photo: out.result.steps.filter((s) => s.ranOn === 'cloud').length };
              say(`${c} r${rep} ${id}: 할당량 오류(${qs.map((s) => s.target).join(',')}), --stop-on-quota 라 여기서 멈춤. 이 사진은 행에 넣지 않음`);
              break;
            }
            if (!quota || retries >= a.quotaRetries) break;
            retries += 1;
            say(`${c} ${id}: 할당량 오류, ${a.retryWaitS}초 뒤 다시(${retries}/${a.quotaRetries})`);
            await sleep(a.retryWaitS * 1000);
          }
          if (quotaStop) break;
          for (const s of out.result.steps) if (s.error) { const k = `${COND[c]} ${s.target} ${isQuota(s.error) ? '429' : 'other'}`; stepErrors[k] = (stepErrors[k] || 0) + 1; }
          const row = rowOf(id, walkSet.has(id), truth[id], out);
          rows.push(row);
          detail.push({ photo_id: id, retries, hangs, wall_ms: out.wallMs, opts: out.opts, backend: out.backend, router: out.router, result: out.result });
          if (c === 'router' && rep === 1) recordResults.push(out.result);
          say(`${c} r${rep} ${id}: ${row.pred.item ?? '-'}/${row.pred.status ?? '-'} ${row.ran_on} ${row.latency_ms}ms`);
        }
        const doc = {
          schema: 'dzi-bench/1', sample: false, run_id: `${stamp.file}-${a.split}${a.smoke ? '-smoke' : ''}`, started, condition: COND[c],
          dataset: a.dataset, machine, models, rows,
        };
        const errs = rows.length ? validateBench(doc) : [];
        if (errs.length) throw new Error(`쓰기 전 검사 실패: ${errs.slice(0, 5).join('; ')}`);
        if (!rows.length) { say(`${c} r${rep}: 행 0(할당량 멈춤), 파일 안 씀`); break; }
        const name = `${COND[c]}-${a.split}-r${rep}-${stamp.file}${a.smoke ? '-smoke' : ''}${a.offline ? '-offline' : ''}${quotaStop ? '-partial' : ''}.json`;
        const file = path.join(a.out, name);
        fs.writeFileSync(file, JSON.stringify(doc, null, 1));
        fs.writeFileSync(file.replace(/\.json$/, '.detail.json'), JSON.stringify({
          of: name, chrome: ch.version, user_agent: ch.userAgent, page_status: st, device_record: cfg.deviceRecord,
          offline_emulated: a.offline, interval_ms: a.intervalMs, smoke: a.smoke, judge_timeout_s: a.judgeTimeoutS,
          hang_events: hangEvents.filter((h) => h.condition === COND[c] && h.rep === rep), quota_stop: quotaStop, rows: detail,
        }, null, 1));
        written.push(file);
        if (quotaStop) break;
      }
      if (rep === 1) await stopCast();
      if (quotaStop) break;
    }
    await stopCast();
    if (a.screencast) fs.writeFileSync(path.join(a.screencast, 'frames.json'), JSON.stringify({ count: frames.count, frames: frames.list }, null, 1));

    if (a.record && recordResults.length) {
      const dir = path.dirname(a.record);
      const pdir = path.join(dir, 'photos');
      fs.mkdirSync(pdir, { recursive: true });
      const judgedIds = new Set(recordResults.map((r) => r.photoId));
      const photos = ids.filter((id) => judgedIds.has(id)).map((id) => {
        fs.copyFileSync(extra[`/bench-data/${id}.jpg`], path.join(pdir, `${id}.jpg`));
        const m = manById.get(id) || {};
        return { id, file: `photos/${id}.jpg`, license: m.license_raw || m.license || null, author: m.author || null, source_url: m.source_url || null };
      });
      const replay = {
        schema: 'dzi-replay/1', sample: false, title: `Recorded run (${a.dataset} ${a.split})`, recorded_at: stamp.text,
        machine: `${machine.cpu}, ${machine.os}, ${machine.chrome}${cfg.deviceRecord ? `; device steps from ${cfg.deviceRecord}` : ''}`,
        router: st.router, models: { device: models.device, cloudLight: models.cloud_light, cloudStrong: models.cloud_strong }, photos, results: recordResults,
      };
      fs.writeFileSync(a.record, JSON.stringify(replay, null, 1));
      say(`심사용 기록 ${a.record} (${recordResults.length}줄)`);
    }
  } finally {
    await stopChrome(ch);
    server.srv.close();
  }
  let aggregate = { ran: false, why: 'bench/aggregate.py 없음(FB08 bench 갈래 전). 내장 검사만 통과' };
  const agg = path.join(REPO, 'bench', 'aggregate.py');
  if (fs.existsSync(agg) && written.length) {
    try { execFileSync('python3', ['-I', agg, '--check', ...written], { stdio: 'pipe' }); aggregate = { ran: true, rc: 0 }; }
    catch (e) { aggregate = { ran: true, rc: e.status ?? 1, stderr: String(e.stderr || '').slice(-500) }; }
  }
  const remaining = quotaStop ? ids.slice(ids.indexOf(quotaStop.photo_id)) : [];
  const summary = { written, frames: a.screencast ? frames.count : null, hang_events: hangEvents, step_errors: stepErrors, quota_stop: quotaStop,
    remaining_ids: remaining, aggregate_check: aggregate, log_tail: log.slice(-5) };
  console.log(JSON.stringify(summary, null, 1));
  return summary;
}

// ---------- 자기 시험(가짜 앱) ----------
async function selftest() {
  const fake = path.join(HERE, 'selftest', 'fake-app');
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'fb09-bench-'));
  const img = path.join(tmp, 'images');
  fs.mkdirSync(img);
  const ids = ['s-crack', 's-door', 's-garage', 's-test-x', 's-hang', 's-quota'];
  for (const [i, id] of ids.entries()) fs.writeFileSync(path.join(img, `${id}.jpg`), Buffer.alloc(1000 + i * 100, i));
  fs.writeFileSync(path.join(tmp, 'labels.json'), JSON.stringify({ rows: [
    { id: 's-crack', item: '균열', item_code: 'crack', status: '문제', risk: 'medium' },
    { id: 's-hang', item: '균열', item_code: 'crack', status: '문제', risk: 'medium' },
    { id: 's-door', item: '열어 고정한 방화문', item_code: 'fire_door', status: '정상', risk: 'none' },
    { id: 's-garage', item: '통로 적치', item_code: 'passage', status: '문제', risk: 'high' },
    { id: 's-test-x', item: '배수구 막힘', item_code: 'drain', status: '정상', risk: 'none' },
    { id: 's-quota', item: '통로 적치', item_code: 'passage', status: '문제', risk: 'high' },
  ] }));
  fs.writeFileSync(path.join(tmp, 'split.json'), JSON.stringify({ calibration: ['s-crack', 's-door', 's-garage', 's-hang', 's-quota'], test: ['s-test-x'], walk: [] }));
  fs.writeFileSync(path.join(tmp, 'manifest.json'), JSON.stringify({ rows: [{ id: 's-crack', license_raw: 'CC0', author: 'x', source_url: 'https://example.org' }] }));
  const base = { split: 'calibration', dataset: 'public-cc', limit: null, ids: ['s-crack', 's-door', 's-garage'], conditions: ['device', 'cloud', 'router'], reps: 1, offline: false,
    intervalMs: 0, cloud: true, deviceRecord: null, screencast: path.join(tmp, 'frames'), record: path.join(tmp, 'replay', 'run.json'),
    appDist: fake, out: path.join(tmp, 'out'), images: img, labels: path.join(tmp, 'labels.json'), splitFile: path.join(tmp, 'split.json'),
    manifest: path.join(tmp, 'manifest.json'), headed: false, chrome: null, profile: path.join(tmp, 'profile'), downloadTimeoutMin: 1, retryWaitS: 1,
    judgeTimeoutS: 60, hangRetries: 1, smoke: true, fb11: false };
  const fails = [];
  const s1 = await runBench(base);
  if (s1.written.length !== 3) fails.push(`파일 3개가 아님: ${s1.written.length}`);
  for (const f of s1.written) { const e = validateBench(JSON.parse(fs.readFileSync(f, 'utf8'))); if (e.length) fails.push(`${f}: ${e[0]}`); }
  const router = JSON.parse(fs.readFileSync(s1.written.find((f) => f.includes('/router-')), 'utf8'));
  const g = router.rows.find((r) => r.photo_id === 's-garage');
  if (!(g && g.ran_on === 'mixed' && g.cloud_calls === 1 && g.reasons.includes('high_risk'))) fails.push(`router s-garage 행이 기대와 다름 ${JSON.stringify(g)}`);
  const d = JSON.parse(fs.readFileSync(s1.written.find((f) => f.includes('/device_only-')), 'utf8'));
  if (d.rows.some((r) => r.image_bytes_out !== 0)) fails.push('device_only 에서 나간 바이트가 0 아님');
  const c = JSON.parse(fs.readFileSync(s1.written.find((f) => f.includes('/cloud_only-')), 'utf8'));
  if (c.rows.find((r) => r.photo_id === 's-crack').image_bytes_out !== 1000) fails.push('cloud_only 나간 바이트가 사진 길이와 다름');
  if (!(s1.frames > 0)) fails.push(`화면 프레임 0 (${s1.frames})`);
  const rep = JSON.parse(fs.readFileSync(base.record, 'utf8'));
  if (rep.results.length !== 3 || !fs.existsSync(path.join(tmp, 'replay', 'photos', 's-crack.jpg')) || rep.photos[0].license !== 'CC0') fails.push('심사용 기록이 기대와 다름');
  // 오프라인: router 는 승급 건이 대기로 남고 offline_complete false
  const s2 = await runBench({ ...base, conditions: ['router'], offline: true, screencast: null, record: null });
  const off = JSON.parse(fs.readFileSync(s2.written[0], 'utf8'));
  const og = off.rows.find((r) => r.photo_id === 's-garage');
  if (!(og.offline_complete === false && og.cloud_calls === 0 && og.reasons.includes('offline_queued'))) fails.push(`오프라인 s-garage 행 ${JSON.stringify(og)}`);
  const oc = off.rows.find((r) => r.photo_id === 's-crack');
  if (!(oc.offline_complete === true && oc.ran_on === 'device')) fails.push(`오프라인 s-crack 행 ${JSON.stringify(oc)}`);
  // 멈춤(FB11 11-12): 가짜 앱은 s-hang 에서 답하지 않는다. 2번 멈추면(다시 묻기 1번) 판정 없음 행, Chrome 을 다시 띄운 뒤 다음 사진은 정상
  const s3 = await runBench({ ...base, ids: ['s-hang', 's-crack'], conditions: ['device'], screencast: null, record: null, judgeTimeoutS: 3, hangRetries: 1 });
  const hd = JSON.parse(fs.readFileSync(s3.written[0], 'utf8'));
  const hr = hd.rows.find((r) => r.photo_id === 's-hang');
  const hc = hd.rows.find((r) => r.photo_id === 's-crack');
  if (!(s3.hang_events.length === 2 && hr.error === 'judge_timeout' && hr.pred.item === null && hr.latency_ms === null && hr.ran_on === 'none'
    && hc.ran_on === 'device' && hc.pred.item === 'crack')) fails.push(`멈춤 처리 ${JSON.stringify({ hangs: s3.hang_events.length, hr, hc })}`);
  // 할당량 멈춤(11-16): 강한 모델 429 를 가벼운 답이 덮은 사진에서 멈추고, 그 사진은 행에 안 넣고, 끝낸 행만 -partial 파일로
  const s4 = await runBench({ ...base, ids: ['s-crack', 's-quota', 's-door'], conditions: ['router'], screencast: null, record: null, quotaRetries: 0, stopOnQuota: true });
  const qd = s4.written.length === 1 ? JSON.parse(fs.readFileSync(s4.written[0], 'utf8')) : null;
  if (!(qd && /-partial\.json$/.test(s4.written[0]) && qd.rows.length === 1 && qd.rows[0].photo_id === 's-crack' && s4.quota_stop && s4.quota_stop.photo_id === 's-quota'
    && s4.quota_stop.steps[0].target === 'cloud_strong' && s4.remaining_ids.join(',') === 's-quota,s-door')) fails.push(`할당량 멈춤 ${JSON.stringify({ w: s4.written, q: s4.quota_stop, r: s4.remaining_ids })}`);
  // 기록 재생 지연: 단계 지연 합(기록된 기기 + 실제 클라우드), 벽시계 아님
  const rl = rowOf('x', false, { item: 'crack', status: 'problem', risk: 'medium' }, { wallMs: 1600, backend: 'replay', result: { final: { item: 'crack', status: 'problem', risk: 'medium' }, pending: 'none', cloudCalls: 1, bytesOutImage: 9, bytesOutText: 0, offlineComplete: false,
    steps: [{ ranOn: 'device', reason: 'device_first', latencyMs: 9000, error: null }, { ranOn: 'cloud', reason: 'high_risk', latencyMs: 1500, error: null }] } });
  if (rl.latency_ms !== 10500) fails.push(`기록 재생 지연 ${rl.latency_ms}`);
  // 봉인: test 반은 --smoke/--fb11 없이 거부
  try { await runBench({ ...base, split: 'test', smoke: false }); fails.push('시험 반 봉인을 못 막음'); } catch (e) { if (!/봉인/.test(e.message)) fails.push(`봉인 오류 문구 ${e.message}`); }
  // 검사기 음성 시험
  const bad = JSON.parse(fs.readFileSync(s1.written[0], 'utf8'));
  bad.rows[0].truth.risk = 'high'; bad.rows[0].truth.status = 'ok'; bad.extra = 1; bad.rows[1].photo_id = bad.rows[0].photo_id;
  const be = validateBench(bad);
  if (be.length < 3) fails.push(`검사기가 망가진 파일을 못 잡음: ${be.join('; ')}`);
  fs.rmSync(tmp, { recursive: true, force: true });
  if (fails.length) { console.error(`selftest 실패 ${fails.length}개:\n- ${fails.join('\n- ')}`); return 1; }
  console.error('selftest 통과(3조건 파일·스키마, 라우터 행, 나간 바이트, 화면 프레임, 심사용 기록, 오프라인 대기, 멈춤 뒤 다시 띄우기, 할당량 멈춤, 기록 재생 지연, 시험 반 봉인, 검사기 음성)');
  return 0;
}

async function main() {
  const a = parseArgs(process.argv.slice(2));
  if (a.selftest) process.exit(await selftest());
  if (a.check) {
    let bad = 0;
    for (const f of a.check) {
      const e = validateBench(JSON.parse(fs.readFileSync(f, 'utf8')));
      if (e.length) { bad += 1; console.error(`${f}: ${e.slice(0, 10).join('; ')}`); } else console.error(`${f}: 통과`);
    }
    process.exit(bad ? 2 : 0);
  }
  await runBench(a);
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main().catch((e) => { console.error(`실패: ${e.message}`); process.exit(1); });
}
