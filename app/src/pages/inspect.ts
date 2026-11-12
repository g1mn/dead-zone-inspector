// #/inspect 점검: 사진 고르기·찍기, 차례대로 판정, 대기 건은 online 이벤트 때 다시.
import { judgePhoto, refreshStatus } from '../app';
import { t } from '../i18n';
import { FormatError, preparePhoto } from '../photos/prepare';
import { metaOf, photos, saveSession, saveSettings, session, settings, type SessionEntry } from '../state';
import { h } from '../ui/dom';
import { resultRow } from '../ui/result-row';

let busy = false;
const working = new Set<string>();

async function runEntry(e: SessionEntry, rerender: () => void): Promise<void> {
  const photo = photos.get(e.key);
  if (!photo) return;
  working.add(e.key);
  rerender();
  try {
    e.result = await judgePhoto(photo, e.result);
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
  const list = h('ol', { class: 'results', 'aria-live': 'polite' }, ...[...session].reverse().map((e) => {
    const p = photos.get(e.key);
    const actions: Node[] = [];
    if (p) actions.push(h('button', { type: 'button', onclick: () => void runEntry(e, rerender) }, t('inspect.rerun')));
    actions.push(h('button', { type: 'button', onclick: () => { session.splice(session.indexOf(e), 1); photos.delete(e.key); saveSession(); rerender(); } }, t('inspect.remove')));
    return resultRow(e.result, { thumb: p?.thumbUrl ?? null, name: e.photo.name, error: e.error, working: working.has(e.key), actions });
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
      h('button', { type: 'button', onclick: () => void retryPending(rerender) }, t('inspect.retryPending'))),
    session.length ? list : h('p', { class: 'muted' }, t('inspect.empty')));
}
