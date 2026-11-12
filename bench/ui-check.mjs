#!/usr/bin/env node
// FB09 화면 검사(CDP 9341, 빈 임시 프로필). 앱 빌드(app/dist)를 127.0.0.1 에 띄워 두 가지를 본다.
//   --offline-judge  서비스 워커가 잡은 뒤 Network.emulateNetworkConditions offline 으로 다시 열어 #/judge 결과 줄 수 = 기록 결과 수
//   --locales        10개 언어를 언어 고르기로 바꿔 가며 화면마다 키 이름이 그대로 보이는 곳·안 채운 {자리표시}·html lang 을 센다
// 맥에서는 heavy.sh 안에서: <aidd-log>/tools/workers/heavy.sh node bench/ui-check.mjs --offline-judge --locales
// 인자: --app-dist DIR(기본 app/dist) --locales-dir DIR(기본 app/src/locales) --replay PATH(기본 replay/sample-format.json, 기록이 있으면 그 파일)
//       --rows SELECTOR(기본 [data-testid="result-row"]) --routes '#/,#/inspect,...' --query '?x' --headed --selftest
// 결과: 마지막 줄 JSON 한 줄. 문제가 있으면 종료 1.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { evaluate, launchChrome, navigate, openTarget, reload, setOffline, sleep, startStatic, stopChrome, waitEval } from './lib-cdp.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(HERE, '..');
export const LOCALES = ['en', 'ko', 'ja', 'zh-CN', 'zh-TW', 'es', 'fr', 'de', 'pt-BR', 'vi'];
const ROUTES = ['#/', '#/inspect', '#/checklist', '#/log', '#/report', '#/settings', '#/judge'];

function parseArgs(argv) {
  const a = { appDist: path.join(REPO, 'app', 'dist'), localesDir: path.join(REPO, 'app', 'src', 'locales'), replay: null,
    rows: '[data-testid="result-row"]', routes: ROUTES, query: '', headed: false, offlineJudge: false, locales: false, selftest: false };
  const need = (i) => argv[i + 1];
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i];
    if (k === '--app-dist') { a.appDist = path.resolve(need(i)); i++; }
    else if (k === '--locales-dir') { a.localesDir = path.resolve(need(i)); i++; }
    else if (k === '--replay') { a.replay = need(i); i++; }
    else if (k === '--rows') { a.rows = need(i); i++; }
    else if (k === '--routes') { a.routes = need(i).split(','); i++; }
    else if (k === '--query') { a.query = need(i); i++; }
    else if (k === '--headed') a.headed = true;
    else if (k === '--offline-judge') a.offlineJudge = true;
    else if (k === '--locales') a.locales = true;
    else if (k === '--selftest') a.selftest = true;
    else { console.error(`모르는 인자 ${k}`); process.exit(2); }
  }
  return a;
}

// 기록 파일 고르기: run-*.json 이 있으면 가장 새 것, 없으면 sample-format.json
function pickReplay(dist) {
  const d = path.join(dist, 'replay');
  if (!fs.existsSync(d)) return null;
  const runs = fs.readdirSync(d).filter((f) => /^run-.*\.json$/.test(f)).sort();
  if (runs.length) return `replay/${runs[runs.length - 1]}`;
  return fs.existsSync(path.join(d, 'sample-format.json')) ? 'replay/sample-format.json' : null;
}

const SET_LANG = (code) => `(() => {
  const want = ${JSON.stringify(LOCALES)};
  const sel = [...document.querySelectorAll('select')].find((s) => want.every((c) => [...s.options].some((o) => o.value === c)));
  if (!sel) return { ok: false, why: 'no language select' };
  sel.value = ${JSON.stringify(code)};
  sel.dispatchEvent(new Event('input', { bubbles: true }));
  sel.dispatchEvent(new Event('change', { bubbles: true }));
  return { ok: true };
})()`;

export async function uiCheck(a) {
  if (!fs.existsSync(path.join(a.appDist, 'index.html'))) throw new Error(`앱 빌드 없음: ${a.appDist}`);
  const replay = a.replay || pickReplay(a.appDist);
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'fb09-ui-'));
  const server = await startStatic(a.appDist);
  const out = { app: a.appDist, replay, problems: [] };
  let ch = null;
  try {
    ch = await launchChrome({ profile, headless: !a.headed });
    out.chrome = ch.version;
    const base = `${server.url}/${a.query}`;
    const t = await openTarget(ch.cdp, base);
    if (a.offlineJudge) {
      if (!replay) throw new Error('기록 파일 없음(dist/replay)');
      const expected = await evaluate(ch.cdp, t, `fetch(${JSON.stringify('/' + replay)}).then((r) => r.json()).then((j) => j.results.length)`);
      const sw = await waitEval(ch.cdp, t, `navigator.serviceWorker ? navigator.serviceWorker.ready.then(() => true) : false`, 20000);
      await reload(ch.cdp, t);
      const ctl = await waitEval(ch.cdp, t, '!!(navigator.serviceWorker && navigator.serviceWorker.controller)', 10000);
      await navigate(ch.cdp, t, `${base}#/judge`);
      await waitEval(ch.cdp, t, `document.querySelectorAll(${JSON.stringify(a.rows)}).length > 0`, 15000);
      await setOffline(ch.cdp, t, true);
      await reload(ch.cdp, t);
      const got = await waitEval(ch.cdp, t, `(() => { const n = document.querySelectorAll(${JSON.stringify(a.rows)}).length; return n >= ${Number(expected) || 1} ? n : 0; })()`, 20000);
      const online = await evaluate(ch.cdp, t, 'navigator.onLine');
      await setOffline(ch.cdp, t, false);
      out.offline_judge = { expected, rows: got || 0, sw_ready: !!sw, sw_controls: !!ctl, navigator_online_during: online };
      if (!sw || !ctl) out.problems.push('서비스 워커가 페이지를 잡지 못함');
      if ((got || 0) !== expected) out.problems.push(`오프라인 심사용 줄 ${got || 0} != 기록 ${expected}`);
    }
    if (a.locales) {
      const files = LOCALES.map((l) => path.join(a.localesDir, `${l}.json`));
      const missing = files.filter((f) => !fs.existsSync(f));
      if (missing.length) out.problems.push(`언어 파일 없음 ${missing.map((f) => path.basename(f)).join(',')}`);
      const keys = Object.keys(JSON.parse(fs.readFileSync(path.join(a.localesDir, 'en.json'), 'utf8')));
      const per = {};
      await navigate(ch.cdp, t, `${base}#/`);
      for (const code of LOCALES) {
        const r = await evaluate(ch.cdp, t, SET_LANG(code));
        if (!r.ok) { out.problems.push(`${code}: ${r.why}`); break; }
        await sleep(300);
        const seen = { routes: 0, raw_keys: [], placeholders: [], lang: null, empty_routes: [] };
        for (const route of a.routes) {
          await evaluate(ch.cdp, t, `(location.hash = ${JSON.stringify(route)}, true)`);
          await sleep(500);
          const info = await evaluate(ch.cdp, t, `(() => ({ text: document.body.innerText, lang: document.documentElement.lang }))()`);
          seen.routes += 1;
          seen.lang = info.lang;
          if (!info.text.trim()) seen.empty_routes.push(route);
          for (const k of keys) {
            const re = new RegExp(`(^|[^\\w.])${k.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}($|[^\\w.])`);
            if (re.test(info.text) && !seen.raw_keys.includes(k)) seen.raw_keys.push(`${route} ${k}`);
          }
          for (const m of info.text.match(/\{[a-zA-Z_]+\}/g) || []) if (!seen.placeholders.includes(m)) seen.placeholders.push(`${route} ${m}`);
        }
        if (seen.lang !== code) out.problems.push(`${code}: html lang ${seen.lang}`);
        if (seen.raw_keys.length) out.problems.push(`${code}: 키 이름이 보임 ${seen.raw_keys.slice(0, 5).join(', ')}`);
        if (seen.placeholders.length) out.problems.push(`${code}: 안 채운 자리표시 ${seen.placeholders.slice(0, 5).join(', ')}`);
        if (seen.empty_routes.length) out.problems.push(`${code}: 빈 화면 ${seen.empty_routes.join(',')}`);
        per[code] = { routes: seen.routes, raw_keys: seen.raw_keys.length, placeholders: seen.placeholders.length };
      }
      out.locales = per;
      await evaluate(ch.cdp, t, SET_LANG('en'));
    }
  } finally {
    await stopChrome(ch);
    server.srv.close();
    fs.rmSync(profile, { recursive: true, force: true });
  }
  out.ok = out.problems.length === 0;
  return out;
}

async function selftest() {
  const fake = path.join(HERE, 'selftest', 'fake-app');
  const common = { appDist: fake, localesDir: path.join(fake, 'locales'), replay: 'replay/sample.json', rows: '[data-testid="result-row"]',
    routes: ['#/', '#/judge'], query: '', headed: false };
  const fails = [];
  const good = await uiCheck({ ...common, offlineJudge: true, locales: true });
  if (!good.ok) fails.push(`정상 가짜 앱이 실패: ${good.problems.join('; ')}`);
  if (good.offline_judge?.rows !== 3) fails.push(`오프라인 줄 ${good.offline_judge?.rows}`);
  if (good.offline_judge?.navigator_online_during !== false) fails.push('오프라인 흉내가 navigator.onLine 에 안 먹음');
  const bad = await uiCheck({ ...common, query: '?bug=1', offlineJudge: false, locales: true });
  if (bad.ok || !bad.problems.some((p) => p.startsWith('vi: 키 이름이 보임'))) fails.push(`키 이름 노출을 못 잡음: ${JSON.stringify(bad.problems)}`);
  // 서비스 워커가 없으면 오프라인 재열기에서 줄이 0이어야 한다(검사기가 옛 화면을 세지 않는지)
  const nosw = await uiCheck({ ...common, query: '?nosw', offlineJudge: true, locales: false });
  if (nosw.ok || nosw.offline_judge?.rows !== 0) fails.push(`서비스 워커 없는 앱을 통과시킴: ${JSON.stringify(nosw.offline_judge)}`);
  if (fails.length) { console.error(`selftest 실패:\n- ${fails.join('\n- ')}`); return 1; }
  console.error(`selftest 통과(오프라인 심사용 3줄, 10개 언어 x 2화면, 키 이름 노출 잡음) ${JSON.stringify(good.offline_judge)}`);
  return 0;
}

async function main() {
  const a = parseArgs(process.argv.slice(2));
  if (a.selftest) process.exit(await selftest());
  if (!a.offlineJudge && !a.locales) { a.offlineJudge = true; a.locales = true; }
  const out = await uiCheck(a);
  console.log(JSON.stringify(out));
  process.exit(out.ok ? 0 : 1);
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main().catch((e) => { console.error(`실패: ${e.message}`); process.exit(1); });
}
