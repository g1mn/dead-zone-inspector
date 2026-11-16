// L4 ④(11-16): 배포 빌드(app/dist, FB-A5 승인 해시에 묶임)를 고치지 않고 localhost 로 읽기만 해서
// reCAPTCHA Enterprise App Check 클라우드 경로를 사진 1장(클라우드 1건)으로 미리 부른다. 비밀값·요청 본문·헤더·쿼리는 기록하지 않는다.
// 사용(맥, heavy.sh 안에서): node bench/appcheck-probe.mjs <app-dist> <photo.jpg> <out.json> [--headed]
// 11-16 결과(bench/results/fb11-appcheck-probe/): headless 는 reCAPTCHA Enterprise 토큰 교환이 403(점수로 막힘), headed 는 200 과 generateContent 200.
// 그래서 배포 뒤 공개 주소 확인도 headed 로 한다. 웹 앱 ID 는 결과 파일에서 가린다.
import fs from 'node:fs';
import path from 'node:path';
import { evaluate, launchChrome, navigate, openTarget, reload, sleep, startStatic, stopChrome, waitEval, kstStamp } from './lib-cdp.mjs';

const [dist, photo, out] = process.argv.slice(2);
const headed = process.argv.includes('--headed');
const profile = path.join(path.dirname(out), `.probe-profile-${Date.now()}`);
const server = await startStatic(dist);
const base = `http://localhost:${server.port}`;
const net = [];
const result = { at: kstStamp().text, app_dist: dist, url_host: 'localhost (port omitted)', headed, photo: path.basename(photo) };
let ch = null;
try {
  ch = await launchChrome({ profile, headless: !headed, port: 9343 });
  result.chrome = ch.version;
  const off = ch.cdp.on((m) => {
    if (m.method !== 'Network.responseReceived') return;
    const u = new URL(m.params.response.url);
    if (!/googleapis\.com$|google\.com$|gstatic\.com$/.test(u.hostname)) return;
    const pathOnly = u.pathname.replace(/projects\/[^/]+/, 'projects/<id>').replace(/apps\/.*$/, 'apps/<id>');
    net.push({ host: u.hostname, path: pathOnly.slice(0, 120), status: m.params.response.status, type: m.params.type });
  });
  const t = await openTarget(ch.cdp, `${base}/#/inspect`);
  await evaluate(ch.cdp, t, `localStorage.setItem('dzi.settings.v1', JSON.stringify({ cloudOn: true, lang: 'en' })); true`);
  await reload(ch.cdp, t);
  await sleep(4000);
  result.page = await evaluate(ch.cdp, t, `({ chips: [...document.querySelectorAll('.banners .banner p, .banners .chip')].map((e) => e.textContent).slice(0, 4), device: document.getElementById('device-chip')?.textContent, cloud: document.getElementById('cloud-switch')?.checked })`);
  const doc = await ch.cdp.send('DOM.getDocument', {}, t.sessionId);
  const q = await ch.cdp.send('DOM.querySelector', { nodeId: doc.root.nodeId, selector: '#pick' }, t.sessionId);
  await ch.cdp.send('DOM.setFileInputFiles', { files: [path.resolve(photo)], nodeId: q.nodeId }, t.sessionId);
  const t0 = Date.now();
  const done = await waitEval(ch.cdp, t, `(() => { const s = JSON.parse(localStorage.getItem('dzi.session.v1') || '[]'); const e = s[s.length - 1]; return e && (e.result || e.error) ? true : null; })()`, 120000, 1000);
  result.wait_ms = Date.now() - t0;
  result.done = !!done;
  result.session = await evaluate(ch.cdp, t, `(() => { const s = JSON.parse(localStorage.getItem('dzi.session.v1') || '[]'); const e = s[s.length - 1]; if (!e) return null;
    const r = e.result; return { error: e.error, final: r && r.final ? { item: r.final.item, status: r.final.status } : null, finalFrom: r && r.finalFrom, pending: r && r.pending, cloudCalls: r && r.cloudCalls, bytesOutImage: r && r.bytesOutImage,
    steps: r ? r.steps.map((s) => ({ target: s.target, reason: s.reason, ranOn: s.ranOn, model: s.model, latencyMs: s.latencyMs, error: s.error ? String(s.error).slice(0, 200) : null })) : [] }; })()`);
  off();
} catch (e) {
  result.fatal = String(e && e.message || e).slice(0, 300);
} finally {
  await stopChrome(ch);
  server.srv.close();
  fs.rmSync(profile, { recursive: true, force: true });
}
result.network = net;
const redact = (x) => x.replace(/:[0-9]{6,}:web:[0-9a-f]+/g, ':<app-id>');
fs.writeFileSync(out, redact(JSON.stringify(result, null, 1)));
console.log(redact(JSON.stringify({ done: result.done, session: result.session, fatal: result.fatal, net: net.map((n) => `${n.status} ${n.host}${n.path}`) }, null, 1)));
