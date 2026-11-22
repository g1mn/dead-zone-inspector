// 영상 v2 s06 화면: 심사용 재생(#/judge)에서 시험 반 router 기록(11-16, 클라우드 단계 실호출)의 두 줄을 펼쳐 녹화한다.
// 모델 호출 0(기록 재생). 구글 주소는 막는다(App Check·reCAPTCHA 도 안 부름).
//   node capture-judge.mjs --site <배포형 빌드 폴더(dist-raise1116)> --out <출력 폴더> --lib <bench/lib-cdp.mjs> [--rows q-door-1,q-exit-6] [--top 110] [--zoom 1.3]
// 출력: frames/*.jpg, frames.json(ts 초), marks.json(cast.start, row.<id>.open, end), status.json
// 줄 고르기(11-17): q-door-1 은 기기가 '문제'라 했고 가벼운 모델이 OK, 강한 모델이 OK 로 정한 줄(오경보가 클라우드 확인에서 걸러짐),
//   q-exit-6 은 v1 첫 장면의 비상구 사진이 클라우드에서 '문제'로 확인된 줄. 결과가 좋은 줄만 고른 것이 아님은 README 한계 절(강한 모델 13건 중 9건 실패)에 있다.
import fs from 'node:fs';
import path from 'node:path';

const argv = process.argv.slice(2);
const opt = { rows: 'q-door-1,q-exit-6', top: '110', zoom: '1.3' };
// --top: 첫 줄 윗변을 화면 위에서 몇 CSS px 에 둘지(영상 숫자 줄이 위 약 100px 를 덮는다)
const TOP = Number(opt.top);
// --zoom: 화면 CSS zoom(1.3 이면 글자가 1.3배). 영상에서 단계 줄이 작아 읽기 어려워(11-17 v2 첫 렌더) 키운다
const ZOOM = Number(opt.zoom);
for (let i = 0; i < argv.length; i += 2) opt[argv[i].replace(/^--/, '')] = argv[i + 1];
for (const k of ['site', 'out', 'lib']) if (!opt[k]) { console.error(`--${k} 필요`); process.exit(2); }
const { launchChrome, stopChrome, openTarget, navigate, evaluate, waitEval, startStatic, sleep } = await import(path.resolve(opt.lib));

const OUT = path.resolve(opt.out);
fs.mkdirSync(path.join(OUT, 'frames'), { recursive: true });
const ROWS = opt.rows.split(',');
const log = [];
const say = (s) => { const l = `${new Date().toISOString()} ${s}`; log.push(l); console.error(l); };
const marks = [];
const mark = (name, extra = {}) => { marks.push({ name, ts: Date.now() / 1000, ...extra }); say(`mark ${name}`); };
const status = { schema: 'dzi-v2-judge-capture/1', started: new Date().toISOString(), site: path.resolve(opt.site), rows: ROWS };
const frames = [];
const server = await startStatic(path.resolve(opt.site));
const profile = path.join('/tmp', `v2-judge-profile-${process.pid}`);
let ch = null;
let rc = 0;
try {
  ch = await launchChrome({ profile, headless: true, windowSize: '1280,807', extra: ['--force-device-scale-factor=1.5', '--lang=en-US', '--accept-lang=en-US'] });
  status.chrome = ch.version;
  const { cdp } = ch;
  const t = await openTarget(cdp, null);
  const sid = t.sessionId;
  await cdp.send('Network.setBlockedURLs', { urls: ['*googleapis.com*', '*recaptcha*', '*gstatic.com*', '*google.com*'] }, sid);
  // 맥 시스템 언어가 한국어라 앱이 한국어로 뜬다. 영상은 영어 화면(v1 과 같음)
  await cdp.send('Emulation.setLocaleOverride', { locale: 'en-US' }, sid).catch(() => {});
  await navigate(cdp, t, `${server.url}/#/judge`);
  const n = await waitEval(cdp, t, "document.querySelectorAll('[data-testid=\"result-row\"]').length", 30000);
  status.rows_on_page = n;
  status.lang = await evaluate(cdp, t, 'document.documentElement.lang + " " + navigator.language');
  if (!String(status.lang).startsWith('en')) throw new Error(`화면 언어가 영어가 아님: ${status.lang}`);
  // 썸네일이 늦게 뜨면 줄 위치가 밀린다. 다 뜬 뒤에 위치를 잰다
  status.images = await waitEval(cdp, t, '[...document.images].length > 0 && [...document.images].every((i) => i.complete) ? document.images.length : 0', 30000);
  await sleep(500);
  if (ZOOM !== 1) { await evaluate(cdp, t, `(() => { document.documentElement.style.zoom = '${ZOOM}'; return true; })()`); await sleep(600); }
  status.zoom = ZOOM;
  // 마지막 줄 근처(q-exit-6)도 첫 줄과 같은 높이로 올릴 수 있게 페이지 아래에 빈 자리를 둔다(11-17: 아래 고지와 단계 줄이 겹쳤다)
  await evaluate(cdp, t, `(() => { document.body.style.paddingBottom = '${Math.round(720 / ZOOM)}px'; return true; })()`);
  status.dpr =await evaluate(cdp, t, 'window.devicePixelRatio + " " + innerWidth + "x" + innerHeight');
  for (const id of ROWS) {
    const ok = await evaluate(cdp, t, `!!document.querySelector('[data-photo="${id}"] details')`);
    if (!ok) throw new Error(`줄 없음 또는 단계 없음: ${id}`);
  }
  const scrollTo = (id, smooth) => evaluate(cdp, t, `(() => { const e = document.querySelector('[data-photo="${id}"]'); const y = e.getBoundingClientRect().top + scrollY - ${TOP}; scrollTo({ top: y, behavior: '${smooth ? 'smooth' : 'instant'}' }); return Math.round(y); })()`);
  const topOf = (id) => evaluate(cdp, t, `Math.round(document.querySelector('[data-photo="${id}"]').getBoundingClientRect().top)`);
  // 11-22: 화면에 조금이라도 보이는 줄(사진 출처를 끝 카드에 빠짐없이 적으려고)
  const visible = () => evaluate(cdp, t, `[...document.querySelectorAll('[data-photo]')].filter((e) => { const b = e.getBoundingClientRect(); return b.bottom > 0 && b.top < innerHeight; }).map((e) => e.dataset.photo)`);
  cdp.on((m) => {
    if (m.method !== 'Page.screencastFrame' || m.sessionId !== sid) return;
    const name = `f${String(frames.length + 1).padStart(5, '0')}.jpg`;
    fs.writeFileSync(path.join(OUT, 'frames', name), Buffer.from(m.params.data, 'base64'));
    frames.push({ file: name, ts: m.params.metadata?.timestamp ?? Date.now() / 1000, w: m.params.metadata?.deviceWidth, h: m.params.metadata?.deviceHeight });
    cdp.send('Page.screencastFrameAck', { sessionId: m.params.sessionId }, sid).catch(() => {});
  });
  await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 90, maxWidth: 1920, maxHeight: 1080, everyNthFrame: 1 }, sid);
  await sleep(2500);
  // 11-17 시험: headless 는 screencast 전에는 화면을 안 그려, 녹화가 시작되면 위쪽 알림이 사라지며 66px 밀렸다.
  // 그래서 녹화를 먼저 켜고(이 구간은 cast.start 앞이라 영상에 안 쓴다) 위치가 두 번 연속 맞을 때까지 맞춘다
  // 11-22 v2d: 위 알림이 늦게 사라져 첫 줄이 116px 올라간 채로 녹화가 시작됐다. 맞춘 뒤 잠깐 두고 한 번 더 맞춘다(두 번째도 두 번 연속 맞아야 함)
  const settle = async () => {
    let stable = 0;
    for (let k = 0; k < 20 && stable < 2; k++) {
      status.scroll_first = await scrollTo(ROWS[0], false);
      await sleep(1200);
      status.top_first = await topOf(ROWS[0]);
      stable = Math.abs(status.top_first - TOP) <= 20 ? stable + 1 : 0;
    }
    if (!(Math.abs(status.top_first - TOP) <= 20)) throw new Error(`첫 줄 위치가 맞지 않음: top ${status.top_first}`);
  };
  await settle();
  await sleep(2500);
  await settle();
  await sleep(1200);
  status.top_at_cast_start = await topOf(ROWS[0]);
  if (!(Math.abs(status.top_at_cast_start - TOP) <= 20)) throw new Error(`녹화 시작 때 첫 줄 위치가 맞지 않음: top ${status.top_at_cast_start}`);
  const seen = new Set(await visible());
  mark('cast.start', { visible: [...seen] });
  await sleep(1300);
  for (let i = 0; i < ROWS.length; i++) {
    const id = ROWS[i];
    if (i) {
      await scrollTo(id, true);
      // 부드럽게 내리는 동안 지나간 줄도 영상에 잠깐 보인다. 끝 카드 사진 출처에 넣으려고 0.1초마다 모은다
      for (let k = 0; k < 11; k++) { for (const v of await visible()) seen.add(v); await sleep(100); }
    }
    status[`top_before_open_${id}`] = await topOf(id);
    status[`scrolly_before_open_${id}`] = await evaluate(cdp, t, 'Math.round(scrollY) + " " + document.documentElement.scrollHeight');
    await evaluate(cdp, t, `(() => { document.querySelector('[data-photo="${id}"] details').open = true; return true; })()`);
    await sleep(400);
    const rects = await evaluate(cdp, t, `[...document.querySelectorAll('[data-photo="${id}"] .steps > li')].map((e) => { const b = e.getBoundingClientRect(); return [b.left / innerWidth, b.top / innerHeight, b.width / innerWidth, b.height / innerHeight].map((v) => Math.round(v * 1000) / 1000); })`);
    const hc = await evaluate(cdp, t, `(() => { const e = document.querySelector('[data-photo="${id}"] .badge.human-check'); if (!e) return null; const b = e.getBoundingClientRect(); return [b.left / innerWidth, b.top / innerHeight, b.width / innerWidth, b.height / innerHeight].map((v) => Math.round(v * 1000) / 1000); })()`);
    const rowRect = await evaluate(cdp, t, `(() => { const b = document.querySelector('[data-photo="${id}"] .row-main').getBoundingClientRect(); return [b.left / innerWidth, b.top / innerHeight, b.width / innerWidth, b.height / innerHeight].map((v) => Math.round(v * 1000) / 1000); })()`);
    mark(`row.${id}.open`, { steps: rects.length, top: await topOf(id), step_rects: rects, human_check_rect: hc, row_main_rect: rowRect, visible: await visible() });
    // 화면이 바뀌지 않으면 screencast 프레임이 안 온다. 펼친 뒤 잠깐 다시 그리게 한다
    await sleep(i === ROWS.length - 1 ? 4800 : 5200);
  }
  for (const v of await visible()) seen.add(v);
  mark('end', { visible: await visible(), seen: [...seen] });
  await cdp.send('Page.stopScreencast', {}, sid).catch(() => {});
  await sleep(300);
} catch (e) {
  rc = rc || 1;
  status.error = String(e && e.message ? e.message : e);
  say(`실패: ${status.error}`);
} finally {
  status.stop = await stopChrome(ch);
  server.srv.close();
  fs.rmSync(profile, { recursive: true, force: true });
  status.frames = frames.length;
  status.ended = new Date().toISOString();
  fs.writeFileSync(path.join(OUT, 'frames.json'), JSON.stringify({ frames }, null, 1));
  fs.writeFileSync(path.join(OUT, 'marks.json'), JSON.stringify(marks, null, 1));
  fs.writeFileSync(path.join(OUT, 'status.json'), JSON.stringify({ ...status, log }, null, 1));
  say(`프레임 ${frames.length}, rc ${rc}`);
  process.exit(rc);
}
