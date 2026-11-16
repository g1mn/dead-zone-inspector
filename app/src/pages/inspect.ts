// #/inspect 점검: 사진 고르기·찍기, 차례대로 판정, 대기 건은 online 이벤트 때 다시.
// 11-16: 기기 모델도 클라우드도 없어 멈춘 줄에는 '이 사진만 클라우드로' 버튼, 무료 한도에 걸린 줄에는 심사용 모드 안내,
// 그리고 번들 공개 CC 사진 한 장으로 바로 해 보는 '예시 사진'(그 사진에만 클라우드 허용).
import { cachedStatus, judgePhoto, refreshStatus } from '../app';
import { t } from '../i18n';
import { FormatError, preparePhoto } from '../photos/prepare';
import { cloudConfigured, cloudLimitHit, stuckWithoutDevice, waitingOnCloudSwitch } from '../router/outcome';
import { metaOf, photos, saveSession, saveSettings, session, settings, type SessionEntry } from '../state';
import { h } from '../ui/dom';
import { resultRow } from '../ui/result-row';

let busy = false;
const working = new Set<string>();

async function runEntry(e: SessionEntry, rerender: () => void, o: { cloudOnce?: boolean } = {}): Promise<void> {
  const photo = photos.get(e.key);
  if (!photo) return;
  working.add(e.key);
  rerender();
  try {
    e.result = await judgePhoto(photo, e.result, o);
    e.error = null;
  } catch (err) {
    e.error = err instanceof Error ? err.message : String(err);
  }
  working.delete(e.key);
  saveSession();
  rerender();
}

async function addFiles(files: FileList, rerender: () => void): Promise<void> {
  const fresh: SessionEntry[] = [];
  for (const f of Array.from(files)) {
    try {
      const p = await preparePhoto(f, f.name);
      const key = `${p.id}-${p.sha256Sent.slice(0, 8)}-${Date.now().toString(36)}`;
      photos.set(key, p);
      const e: SessionEntry = { key, photo: metaOf(p), result: null, error: null, at: new Date().toISOString() };
      session.push(e);
      fresh.push(e);
    } catch (err) {
      session.push({ key: `bad-${Date.now()}`, photo: { id: f.name, name: f.name, width: 0, height: 0, bytes: 0, sha256Sent: '' }, result: null, error: err instanceof FormatError ? 'error.format' : String(err), at: new Date().toISOString() });
    }
  }
  saveSession();
  rerender();
  if (busy) return;
  busy = true;
  try { for (const e of fresh) await runEntry(e, rerender); } finally { busy = false; }
}

interface DemoPhoto { id: string; url: string; caption?: string }

/** 번들 공개 CC 사진 한 장(/demo/demo.json 첫 사진, 서비스 워커가 미리 받아 둔다)을 지금 라우터에 넣는다. 그 사진에만 클라우드를 허용한다 */
export async function runSample(rerender: () => void): Promise<void> {
  let e: SessionEntry | null = null;
  try {
    const plan = (await (await fetch('/demo/demo.json')).json()) as { photos?: DemoPhoto[] };
    const d = plan.photos?.[0];
    if (!d) throw new Error('no sample photo');
    const blob = await (await fetch(d.url)).blob();
    const p = await preparePhoto(blob, `${d.id}.jpg`);
    p.id = d.id;
    const key = `sample-${d.id}-${Date.now().toString(36)}`;
    photos.set(key, p);
    e = { key, photo: { ...metaOf(p), name: d.caption ? `${d.id} · ${d.caption}` : d.id }, result: null, error: null, at: new Date().toISOString() };
    session.push(e);
  } catch (err) {
    session.push({ key: `bad-${Date.now()}`, photo: { id: 'sample', name: 'sample', width: 0, height: 0, bytes: 0, sha256Sent: '' }, result: null, error: String(err), at: new Date().toISOString() });
  }
  saveSession();
  rerender();
  if (!e || busy) return;
  busy = true;
  try { await runEntry(e, rerender, { cloudOnce: true }); } finally { busy = false; }
}

export async function retryPending(rerender: () => void): Promise<void> {
  if (busy) return;
  busy = true;
  try {
    for (const e of session) if (e.result && e.result.pending !== 'none' && photos.has(e.key)) await runEntry(e, rerender);
  } finally { busy = false; }
}

export function inspectPage(rerender: () => void): HTMLElement {
  const pick = h('input', { type: 'file', accept: 'image/jpeg,image/png', multiple: true, id: 'pick', class: 'visually-hidden' });
  const take = h('input', { type: 'file', accept: 'image/jpeg,image/png', capture: 'environment', id: 'take', class: 'visually-hidden' });
  for (const inp of [pick, take]) inp.addEventListener('change', () => { if (inp.files?.length) void addFiles(inp.files, rerender); inp.value = ''; });
  const cloud = h('input', { type: 'checkbox', id: 'cloud-switch', checked: settings.cloudOn });
  cloud.addEventListener('change', async () => { saveSettings({ cloudOn: cloud.checked }); await refreshStatus(); rerender(); });
  const canCloud = cloudConfigured(cachedStatus()) && navigator.onLine;
  const list = h('ol', { class: 'results', 'aria-live': 'polite' }, ...[...session].reverse().map((e) => {
    const p = photos.get(e.key);
    const actions: Node[] = [];
    let hint: string | null = null;
    const busyRow = working.has(e.key);
    if (p && !busyRow && canCloud && waitingOnCloudSwitch(e.result)) {
      actions.push(h('button', { type: 'button', class: 'primary', onclick: () => void runEntry(e, rerender, { cloudOnce: true }) }, t('inspect.sendOnce')));
      if (stuckWithoutDevice(e.result)) hint = t('inspect.cloudOffHint');
    }
    if (cloudLimitHit(e.result)) {
      hint = t('error.cloudLimit');
      actions.push(h('a', { class: 'button', href: '#/judge' }, t('inspect.openJudge')));
    }
    if (p) actions.push(h('button', { type: 'button', onclick: () => void runEntry(e, rerender) }, t('inspect.rerun')));
    actions.push(h('button', { type: 'button', onclick: () => { session.splice(session.indexOf(e), 1); photos.delete(e.key); saveSession(); rerender(); } }, t('inspect.remove')));
    return resultRow(e.result, { thumb: p?.thumbUrl ?? null, name: e.photo.name, error: e.error, working: busyRow, actions, hint });
  }));
  return h('section', { class: 'inspect' },
    h('h1', null, t('nav.inspect')),
    h('div', { class: 'cloud-box' },
      h('label', { class: 'switch' }, cloud, ' ', t('settings.cloud')),
      h('p', { class: 'notice' }, t('notice.cloudData')),
      h('p', { class: 'muted' }, t('privacy.notMeasured'))),
    h('div', { class: 'pick-row' },
      h('label', { class: 'button primary', for: 'take' }, t('inspect.take')), take,
      h('label', { class: 'button', for: 'pick' }, t('inspect.pick')), pick,
      h('button', { type: 'button', id: 'try-sample', onclick: () => void runSample(rerender) }, t('home.sample')),
      h('button', { type: 'button', onclick: () => void retryPending(rerender) }, t('inspect.retryPending'))),
    session.length ? list : h('p', { class: 'muted' }, t('inspect.empty')));
}
