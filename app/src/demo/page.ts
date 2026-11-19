// FB09 #/demo 자동 시연 화면(탐색줄에 안 보임). 시작 한 번, Space 로 멈춤·이어가기.
// 결과 줄은 항목·상태·위험도·실행 위치·라우팅 단계(이유)를 크게 보인다. 모델 소견은 영어 원문 그대로.
import type { RoutedResult } from '../inference/types';
import { DemoRunner, type DemoPlan, type DemoPhoto, type DemoState } from './demo-runner';
import type { Translate } from '../bench/page';

export interface DemoPageDeps {
  plan: DemoPlan;
  judgeOne: (p: DemoPhoto) => Promise<RoutedResult>;
  /** 기기 모델이 없어 기록 재생으로 도는지(배너 demo.recorded) */
  recorded: boolean;
}

export function mountDemo(root: HTMLElement, deps: DemoPageDeps, t: Translate): DemoRunner {
  const doc = root.ownerDocument;
  root.replaceChildren();
  const el = <K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string) => {
    const e = doc.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  };
  const title = el('h1', 'demo-title', deps.plan.title || t('demo.title'));
  const intro = el('p', 'demo-intro', t('demo.intro'));
  const banner = el('p', 'demo-recorded', deps.recorded ? t('demo.recorded') : '');
  banner.hidden = !deps.recorded;
  const btn = el('button', 'demo-start', t('demo.start'));
  btn.type = 'button';
  btn.id = 'demo-start';
  const stepLine = el('p', 'demo-step');
  const img = el('img', 'demo-photo');
  img.alt = '';
  const credit = el('p', 'demo-credit'); // 사진 저작자·라이선스 표기(CC BY·BY-SA 조건)
  credit.lang = 'en';
  const list = el('ol', 'demo-results');
  list.setAttribute('aria-live', 'polite');
  root.append(title, intro, banner, btn, stepLine, img, credit, list);

  const photoById = new Map(deps.plan.photos.map((p) => [p.id, p]));
  const render = (s: DemoState) => {
    btn.textContent = s.phase === 'running' ? t('demo.pause') : s.phase === 'paused' ? t('demo.resume') : s.phase === 'done' ? t('demo.done') : t('demo.start');
    btn.disabled = s.phase === 'done';
    stepLine.textContent = s.phase === 'done' ? t('demo.done') : t('demo.step', { n: Math.min(s.index + 1, s.total), total: s.total });
    const cur = s.current ? photoById.get(s.current) : null;
    if (cur) { img.src = cur.url; credit.textContent = cur.caption ?? ''; }
    list.replaceChildren(...s.items.map((it) => {
      const li = el('li', 'demo-row');
      li.dataset.photo = it.photoId;
      const r = it.result;
      if (!r || !r.final) {
        li.textContent = it.error ?? t(`ranOn.none`);
        return li;
      }
      const f = r.final;
      const head = el('div', `demo-verdict risk-${f.risk}`);
      head.append(
        el('strong', 'demo-item', t(`item.${f.item}`)),
        el('span', 'demo-status', t(`status.${f.status}`)),
        el('span', `chip risk-${f.risk}`, t(`risk.${f.risk}`)),
        el('span', `badge ran-${r.finalFrom}`, deps.recorded ? t('ranOn.replay') : t(`ranOn.${r.finalFrom}`)),
      );
      if (r.pending !== 'none') head.append(el('span', 'badge provisional', t('badge.provisional')));
      if (r.humanCheck) head.append(el('span', 'badge human-check', t('inspect.human')));
      const note = el('p', 'demo-note', f.note);
      note.lang = 'en';
      const steps = el('ul', 'demo-steps');
      for (const s2 of r.steps) {
        const reason = t(`reason.${s2.reason}`);
        const where = s2.prompt === 'privacy' ? t('route.privacyCheck') : s2.target === 'device' && s2.prompt === 'b' ? t('route.selfCheck') : t(`ranOn.${s2.ranOn}`);
        steps.append(el('li', 'demo-stepline', `${where}: ${reason}`));
      }
      if (r.steps.some((s2) => s2.prompt === 'text_only')) steps.append(el('li', 'demo-privacy', t('privacy.textOnly')));
      li.append(head, note, steps);
      return li;
    }));
  };
  const runner = new DemoRunner(deps.plan, { judgeOne: deps.judgeOne, onChange: render });
  btn.addEventListener('click', () => runner.toggle());
  doc.addEventListener('keydown', (ev) => {
    if (ev.code === 'Space' && (ev.target as HTMLElement | null)?.tagName !== 'INPUT') { ev.preventDefault(); runner.toggle(); }
  });
  render(runner.state);
  return runner;
}
