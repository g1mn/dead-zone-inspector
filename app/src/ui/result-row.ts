// 결과 줄: 썸네일, 항목, 상태, 위험도 칩(색 + 글자), 실행 위치 배지, 모델 소견(EN), 사람 확인, 펼치면 RouteStep 목록.
import type { RoutedResult, RouteStep } from '../inference/types';
import { t } from '../i18n';
import { fmtInt, fmtTime, h } from './dom';

export interface RowOpts { thumb?: string | null; name: string; recorded?: boolean; actions?: Node[]; error?: string | null; working?: boolean; hint?: string | null }

export function stepList(steps: RouteStep[]): HTMLElement {
  return h('ol', { class: 'steps' }, ...steps.map((s) => {
    const why = (s.reasons && s.reasons.length > 1 ? s.reasons : [s.reason]).map((r) => t(`reason.${r}`)).join(', ');
    const where = s.ranOn === 'none' ? t('ranOn.none') : t(`ranOn.${s.ranOn}`);
    const v = s.verdict ? `${t(`item.${s.verdict.item}`)} / ${t(`status.${s.verdict.status}`)}` : s.error ? `${t('log.error')}: ${s.error}` : '-';
    return h('li', null,
      h('span', { class: 'num' }, fmtTime(s.ts)), ' ',
      h('strong', null, `${t(`target.${s.target}`)} · ${s.prompt}`), ' ',
      h('span', null, why), ' · ', h('span', null, where), ' · ', h('span', null, v), ' · ',
      h('span', { class: 'num' }, s.latencyMs === null ? '-' : `${fmtInt(s.latencyMs)} ms`), ' · ',
      h('span', { class: 'num' }, `${t('log.bytesImage')} ${fmtInt(s.bytesOutImage)}`), ' · ',
      h('span', { class: 'num' }, `${t('log.bytesText')} ${fmtInt(s.bytesOutText)}`));
  }));
}

export function resultRow(r: RoutedResult | null, o: RowOpts): HTMLElement {
  const thumb = o.thumb ? h('img', { class: 'thumb', src: o.thumb, alt: o.name }) : h('div', { class: 'thumb empty', 'aria-hidden': 'true' });
  const f = r?.final ?? null;
  const badges: Node[] = [];
  if (r) {
    if (o.recorded) badges.push(h('span', { class: 'badge ran-replay' }, t('ranOn.replay')));
    badges.push(h('span', { class: `badge ran-${r.finalFrom}` }, t(`ranOn.${r.finalFrom}`)));
    if (r.pending !== 'none' && f) badges.push(h('span', { class: 'badge provisional' }, t('badge.provisional')));
    if (r.humanCheck && f) badges.push(h('span', { class: 'badge human-check' }, t('inspect.human')));
    if (r.steps.some((s) => s.reason === 'privacy_text_only' || s.reasons?.includes('privacy_text_only'))) badges.push(h('span', { class: 'badge privacy' }, t('privacy.textOnly')));
  }
  const main = h('div', { class: 'row-main' },
    h('div', { class: 'row-head' },
      h('strong', { class: 'item' }, f ? t(`item.${f.item}`) : o.working ? t('inspect.working') : r ? t(`pending.${r.pending}`) : o.error ? t('log.error') : t('ranOn.none')),
      f ? h('span', { class: `status st-${f.status}` }, t(`status.${f.status}`)) : null,
      f ? h('span', { class: `chip risk-${f.risk}` }, `${t('report.risk')}: ${t(`risk.${f.risk}`)}`) : null,
      ...badges),
    h('div', { class: 'row-name' }, o.name),
    f && f.note ? h('p', { class: 'note' }, h('span', { class: 'label' }, t('inspect.note')), ' ', h('span', { lang: 'en' }, f.note)) : null,
    f ? h('p', { class: 'human' }, h('span', { class: 'label' }, t('inspect.human')), ' ', t(`human.${f.item}`)) : null,
    o.error ? h('p', { class: 'err' }, o.error.startsWith('error.') ? t(o.error) : o.error) : null,
    o.hint ? h('p', { class: 'notice row-hint' }, o.hint) : null,
    r && r.steps.length ? h('details', null, h('summary', null, `${t('inspect.steps')} (${r.steps.length})`), stepList(r.steps)) : null,
    o.actions && o.actions.length ? h('div', { class: 'row-actions' }, ...o.actions) : null);
  return h('li', { class: 'result-row', 'data-testid': 'result-row', 'data-photo': r?.photoId ?? o.name }, thumb, main);
}
