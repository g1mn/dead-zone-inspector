// FB14 화면 녹화. 실제 앱(기기 전용 측정 빌드 dist-device-bench: Firebase AI Logic ONLY_ON_DEVICE, 클라우드 자리표시)을
// Chrome 에서 돌리고, CDP 로 네트워크를 끈 채(Network.emulateNetworkConditions) 사진을 넣으며 Page.startScreencast 로 프레임을 남긴다.
// 기기 모델(Gemini Nano)이 준비되지 않으면 녹화하지 않고 종료 3(기록 재생 화면으로 바꿀지는 부르는 쪽이 정한다).
//   node capture.mjs --site <dist 폴더> --photos <사진 폴더> --out <출력 폴더> --lib <lib-cdp.mjs> [--download-min 25] [--judge-timeout-s 240]
// 출력: frames/*.jpg, frames.json(ts = 화면 교체 시각, 초), marks.json(장면 표시), session.json(앱 결과 원본), status.json, shots/*.png
// 사진은 --photos 폴더 안의 것만 /video-photos/ 로 내준다. 비밀값 없음(빌드 안 클라우드 설정은 자리표시 값).
import fs from 'node:fs';
import path from 'node:path';

const argv = process.argv.slice(2);
const opt = { 'download-min': '25', 'judge-timeout-s': '240' };
for (let i = 0; i < argv.length; i += 2) opt[argv[i].replace(/^--/, '')] = argv[i + 1];
for (const k of ['site', 'photos', 'out', 'lib']) if (!opt[k]) { console.error(`--${k} 필요`); process.exit(2); }
const lib = await import(path.resolve(opt.lib));
const { launchChrome, stopChrome, openTarget, navigate, evaluate, waitEval, setOffline, clickSelector, startStatic, writePromptApiFlags, sleep, machineInfo } = lib;

const OUT = path.resolve(opt.out);
fs.mkdirSync(path.join(OUT, 'frames'), { recursive: true });
fs.mkdirSync(path.join(OUT, 'shots'), { recursive: true });
const PH = path.resolve(opt.photos);
const photo = (id) => path.join(PH, `${id}.jpg`);
// 장면별 사진(공개 CC). 보정 반·시험 반 모두 FB11 에서 이미 열었다. 앱 demo.json 은 건드리지 않는다
const SHOTS = { hook: ['q-exit-6'], device: ['q2-crack-5'], three: ['q2-leak-2', 'drain-5', 'q-passage-1'] };
for (const ids of Object.values(SHOTS)) for (const id of ids) if (!fs.existsSync(photo(id))) { console.error(`사진 없음 ${id}`); process.exit(2); }

const t0 = Date.now();
const log = [];
const say = (s) => { const l = `${new Date().toISOString()} ${s}`; log.push(l); console.error(l); };
const marks = [];
const mark = (name, extra = {}) => { marks.push({ name, ts: Date.now() / 1000, ...extra }); say(`mark ${name}`); };
const status = { schema: 'dzi-fb14-capture/1', started: new Date().toISOString() };
const writeAll = () => {
  fs.writeFileSync(path.join(OUT, 'marks.json'), JSON.stringify(marks, null, 1));
  fs.writeFileSync(path.join(OUT, 'status.json'), JSON.stringify({ ...status, log }, null, 1));
};

const extra = {};
for (const f of fs.readdirSync(PH)) if (f.endsWith('.jpg')) extra[`/video-photos/${f}`] = path.join(PH, f);
const server = await startStatic(path.resolve(opt.site), extra);
const profile = path.join('/tmp', `fb14-profile-${process.pid}`);
writePromptApiFlags(profile);
let ch = null;
let rc = 0;
const frames = [];
try {
  // r2(11-12): Emulation.setDeviceMetricsOverride 배율은 screencast 프레임에 안 먹어 1280x720 으로 나왔다(r1). 그래서 Chrome 배율 플래그로 1920x1080 을 만든다
  const scaleMode = process.env.CAPTURE_SCALE || 'flag';
  status.scale_mode = scaleMode;
  ch = await launchChrome({ profile, headless: true, windowSize: scaleMode === 'flag' ? '1280,807' : '1280,720', extra: scaleMode === 'flag' ? ['--force-device-scale-factor=1.5'] : [] });
  status.chrome = ch.version;
  status.machine = machineInfo(ch.version);
  say(`Chrome ${ch.version}, 서버 ${server.url}`);
  const { cdp } = ch;
  const t = await openTarget(cdp, `${server.url}/#/bench`);
  const sid = t.sessionId;
  if (!(await waitEval(cdp, t, 'window.__bench && window.__bench.ready === true', 30000))) throw new Error('#/bench 준비 안 됨');
  let st = await evaluate(cdp, t, 'window.__bench.status()');
  say(`상태 처음: device ${st.device}, backend ${st.backend}`);
  if (st.device === 'downloadable' || st.device === 'downloading') {
    await clickSelector(cdp, t, '#bench-init');
    const d0 = Date.now();
    while (Date.now() - d0 < Number(opt['download-min']) * 60000) {
      await sleep(10000);
      st = await evaluate(cdp, t, 'window.__bench.status()');
      if (st.device === 'available') break;
    }
    status.download_s = Math.round((Date.now() - d0) / 1000);
  }
  status.device = st.device;
  status.models = st.models || null;
  say(`기기 모델: ${st.device}${status.download_s !== undefined ? ` (${status.download_s}초)` : ''}`);
  if (st.device !== 'available') { rc = 3; throw new Error(`기기 모델 없음(${st.device}): 녹화 안 함`); }

  // 화면: CSS 1280x720, 배율 1.5 -> 프레임 1920x1080
  if (scaleMode !== 'flag') await cdp.send('Emulation.setDeviceMetricsOverride', { width: 1280, height: 720, deviceScaleFactor: 1.5, mobile: false }, sid);
  status.dpr = await evaluate(cdp, t, 'window.devicePixelRatio + " " + innerWidth + "x" + innerHeight');
  await navigate(cdp, t, `${server.url}/#/inspect`);
  await waitEval(cdp, t, "!!document.querySelector('#pick')", 20000);
  status.sw_ready = await evaluate(cdp, t, "navigator.serviceWorker ? Promise.race([navigator.serviceWorker.ready.then(() => true), new Promise((r) => setTimeout(() => r(false), 15000))]) : false", 20000);
  // 네트워크 끔(CDP 흉내). 서비스 워커가 미리 받아 둔 앱을 다시 연다
  await setOffline(cdp, t, true);
  await cdp.send('Page.reload', {}, sid);
  await sleep(1500);
  const offline = await waitEval(cdp, t, "document.querySelector('#net') && document.querySelector('#net').textContent === 'Offline' && !!document.querySelector('#pick')", 20000);
  status.offline_chip = !!offline;
  status.online_flag = await evaluate(cdp, t, 'navigator.onLine');
  say(`오프라인 칩 ${status.offline_chip}, navigator.onLine ${status.online_flag}, 워커 ${status.sw_ready}`);
  if (!status.offline_chip) throw new Error('오프라인 다시 열기 실패');
  await sleep(800);

  // 녹화 시작
  cdp.on((m) => {
    if (m.method !== 'Page.screencastFrame' || m.sessionId !== sid) return;
    const name = `f${String(frames.length + 1).padStart(5, '0')}.jpg`;
    fs.writeFileSync(path.join(OUT, 'frames', name), Buffer.from(m.params.data, 'base64'));
    frames.push({ file: name, ts: m.params.metadata?.timestamp ?? Date.now() / 1000, w: m.params.metadata?.deviceWidth, h: m.params.metadata?.deviceHeight });
    cdp.send('Page.screencastFrameAck', { sessionId: m.params.sessionId }, sid).catch(() => {});
  });
  await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 88, maxWidth: 1920, maxHeight: 1080, everyNthFrame: 1 }, sid);
  await sleep(1500);
  mark('cast.start');

  const doneCount = () => evaluate(cdp, t, "JSON.parse(localStorage.getItem('dzi.session.v1') || '[]').filter((e) => e.result || e.error).length");
  const shot = async (name) => {
    const r = await cdp.send('Page.captureScreenshot', { format: 'png' }, sid, 30000);
    fs.writeFileSync(path.join(OUT, 'shots', `${name}.png`), Buffer.from(r.data, 'base64'));
  };
  const upload = async (ids) => {
    const doc = await cdp.send('DOM.getDocument', { depth: 0 }, sid);
    const q = await cdp.send('DOM.querySelector', { nodeId: doc.root.nodeId, selector: '#pick' }, sid);
    if (!q.nodeId) throw new Error('#pick 없음');
    await cdp.send('DOM.setFileInputFiles', { files: ids.map(photo), nodeId: q.nodeId }, sid);
  };
  const waitDone = async (n, label) => {
    const w0 = Date.now();
    while (Date.now() - w0 < Number(opt['judge-timeout-s']) * 1000) {
      if ((await doneCount()) >= n) return Math.round(Date.now() - w0);
      await sleep(200);
    }
    throw new Error(`판정 시간 초과: ${label}`);
  };
  let done = 0;
  // 1) 첫 장면: 비상구 표시(고위험)
  mark('hook.add', { ids: SHOTS.hook });
  await upload(SHOTS.hook);
  done += 1;
  mark('hook.result', { wait_ms: await waitDone(done, 'hook') });
  await sleep(1200);
  await shot('hook');
  await sleep(8000);
  mark('hook.end');
  // 2) 기기에서 끝나는 균열: 결과 뒤 단계 목록을 연다
  mark('device.add', { ids: SHOTS.device });
  await upload(SHOTS.device);
  done += 1;
  mark('device.result', { wait_ms: await waitDone(done, 'device') });
  await sleep(3500);
  await clickSelector(cdp, t, '.results > li:first-child details > summary').catch((e) => say(`단계 열기 실패 ${e.message}`));
  mark('device.steps');
  await sleep(1200);
  await shot('device');
  await sleep(6000);
  mark('device.end');
  await evaluate(cdp, t, 'window.scrollTo({ top: 0 })');
  // 3) 오프라인에서 세 장 연속
  mark('three.add', { ids: SHOTS.three });
  await upload(SHOTS.three);
  for (let i = 0; i < SHOTS.three.length; i++) {
    done += 1;
    mark(`three.result.${i + 1}`, { wait_ms: await waitDone(done, `three ${i + 1}`) });
  }
  await sleep(1200);
  await shot('three');
  await sleep(3800);
  mark('three.end');
  // 4) 라우팅 기록
  await evaluate(cdp, t, "location.hash = '#/log'");
  await waitEval(cdp, t, "!!document.querySelector('section.log')", 10000);
  mark('log.start');
  await sleep(3500);
  await shot('log');
  for (let i = 0; i < 40; i++) { await evaluate(cdp, t, 'window.scrollBy(0, 12)'); await sleep(140); }
  await sleep(4000);
  mark('log.end');
  // 5) 보고서와 언어 10개
  await evaluate(cdp, t, "location.hash = '#/report'; window.scrollTo({ top: 0 })");
  await waitEval(cdp, t, "!!document.querySelector('section.report')", 10000);
  mark('report.start');
  await sleep(3500);
  await shot('report');
  const locales = await evaluate(cdp, t, "[...document.querySelectorAll('#lang option')].map((o) => o.value)");
  status.locales = locales;
  for (const l of [...locales.filter((x) => x !== 'en'), 'en']) {
    await evaluate(cdp, t, `(() => { const s = document.querySelector('#lang'); s.value = ${JSON.stringify(l)}; s.dispatchEvent(new Event('change', { bubbles: true })); })()`);
    mark(`lang.${l}`);
    await sleep(l === 'en' ? 2000 : 850);
  }
  mark('report.end');
  await sleep(600);
  await cdp.send('Page.stopScreencast', {}, sid).catch(() => {});
  await sleep(400);
  status.session = 'session.json';
  fs.writeFileSync(path.join(OUT, 'session.json'), await evaluate(cdp, t, "localStorage.getItem('dzi.session.v1') || '[]'"));
  status.online_flag_end = await evaluate(cdp, t, 'navigator.onLine');
} catch (e) {
  if (!rc) rc = 1;
  say(`실패: ${e.message}`);
} finally {
  if (ch) say(`Chrome 종료 ${JSON.stringify(await stopChrome(ch))}`);
  server.srv.close();
  fs.writeFileSync(path.join(OUT, 'frames.json'), JSON.stringify({ count: frames.length, frames }, null, 1));
  status.frames = frames.length;
  status.wall_s = Math.round((Date.now() - t0) / 1000);
  status.rc = rc;
  writeAll();
}
process.exit(rc);
