// #/judge 심사용 모드: 기록된 실행을 재생한다. 네트워크·모델 호출 없음(서비스 워커가 기록과 사진을 미리 받아 둔다).
import { REPLAY_RUNS } from '../config';
import { parseReplay, type Replay } from '../inference/replay';
import { t } from '../i18n';
import { fmtInt, h } from '../ui/dom';
import { resultRow } from '../ui/result-row';
import { totals } from './log';

export function replayUrl(): string {
  return REPLAY_RUNS.length ? `/replay/${REPLAY_RUNS[REPLAY_RUNS.length - 1]}` : '/replay/sample-format.json';
}

let loaded: { url: string; replay: Replay } | null = null;

export async function loadReplay(url = replayUrl()): Promise<Replay> {
  if (loaded && loaded.url === url) return loaded.replay;
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${r.status}`);
  const replay = parseReplay(await r.json());
  loaded = { url, replay };
  return replay;
}

function photoSrc(rep: Replay, id: string, base: string): string | null {
  const p = rep.photos.find((x) => x.id === id);
  return p && p.file ? new URL(p.file, new URL(base, location.href)).pathname : null;
}

function credit(rep: Replay, id: string): string {
  const p = rep.photos.find((x) => x.id === id);
  if (!p || (!p.author && !p.license)) return id;
  return `${id} · ${[p.author, p.license].filter(Boolean).join(', ')}`;
}

function view(rep: Replay, base: string, shown: number): HTMLElement {
  const sum = totals(rep.results);
  const list = h('ol', { class: 'results', 'aria-live': 'polite' },
    ...rep.results.slice(0, shown).map((r) => resultRow(r, { thumb: photoSrc(rep, r.photoId, base), name: credit(rep, r.photoId), recorded: true })));
  return h('div', null,
    rep.sample ? h('p', { class: 'banner sample' }, t('replay.sampleBanner')) : null,
    h('p', { class: 'muted' }, rep.title),
    rep.machine ? h('p', { class: 'muted' }, t('replay.recordedOn', { machine: rep.machine })) : null,
    h('dl', { class: 'totals' },
      h('dt', null, t('log.sumPhotos')), h('dd', { class: 'num' }, fmtInt(sum.photos)),
      h('dt', null, t('log.sumDeviceOnly')), h('dd', { class: 'num' }, fmtInt(sum.deviceOnly)),
      h('dt', null, t('log.sumCloudCalls')), h('dd', { class: 'num' }, fmtInt(sum.cloudCalls)),
      h('dt', null, t('log.sumBytes')), h('dd', { class: 'num' }, fmtInt(sum.bytesImage))),
    list);
}

export function judgePage(): HTMLElement {
  const box = h('div', { class: 'judge-body' }, h('p', { class: 'muted' }, t('judge.loading')));
  let rep: Replay | null = null;
  let base = replayUrl();
  const show = (n: number) => { if (rep) box.replaceChildren(view(rep, base, n)); };
  const play = h('button', { type: 'button', class: 'primary', id: 'judge-play' }, t('judge.play'));
  play.addEventListener('click', async () => {
    if (!rep) return;
    play.disabled = true;
    for (let i = 0; i <= rep.results.length; i++) {
      show(i);
      const step = rep.results[i];
      const ms = step ? Math.min(1500, step.steps.reduce((a, s) => a + (s.latencyMs ?? 0), 0) || 600) : 0;
      if (step) await new Promise((r) => setTimeout(r, ms));
    }
    play.disabled = false;
  });
  const file = h('input', { type: 'file', accept: 'application/json', id: 'judge-file' });
  file.addEventListener('change', async () => {
    const f = file.files?.[0];
    if (!f) return;
    try {
      rep = parseReplay(JSON.parse(await f.text()));
      base = '/replay/';
      show(rep.results.length);
    } catch (e) {
      box.replaceChildren(h('p', { class: 'err' }, `${t('judge.loadError')}: ${e instanceof Error ? e.message : String(e)}`));
    }
  });
  loadReplay().then((r) => { rep = r; show(r.results.length); })
    .catch((e) => box.replaceChildren(h('p', { class: 'err' }, `${t('judge.loadError')}: ${e instanceof Error ? e.message : String(e)}`)));
  return h('section', { class: 'judge' },
    h('h1', null, t('home.judge')),
    h('p', null, t('judge.intro')),
    h('div', { class: 'pick-row' }, play, h('label', { class: 'button', for: 'judge-file' }, t('judge.open')), file),
    box);
}
