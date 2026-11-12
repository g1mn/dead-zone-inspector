// #/report 인쇄 보고서(print.css 가 탐색줄·버튼·배너를 숨긴다).
import { t } from '../i18n';
import { photos, session, settings } from '../state';
import { fmtInt, h } from '../ui/dom';
import { totals } from './log';
import type { RoutedResult } from '../inference/types';

export function reportPage(): HTMLElement {
  const done = session.filter((e) => e.result);
  const results = done.map((e) => e.result as RoutedResult);
  const sum = totals(results);
  const byRisk = (['high', 'medium', 'low'] as const).map((r) => `${t(`risk.${r}`)} ${results.filter((x) => x.final?.status === 'problem' && x.final.risk === r).length}`).join(' · ');
  const cols = ['report.photo', 'report.item', 'report.status', 'report.risk', 'report.ranOn', 'inspect.human', 'inspect.note'];
  return h('section', { class: 'report' },
    h('h1', null, t('report.title')),
    h('button', { type: 'button', class: 'no-print', onclick: () => window.print() }, t('report.print')),
    h('dl', { class: 'totals' },
      h('dt', null, t('settings.site')), h('dd', null, settings.siteName || '-'),
      h('dt', null, t('report.date')), h('dd', { class: 'num' }, new Date().toLocaleString()),
      h('dt', null, t('settings.mode')), h('dd', null, t(`mode.${settings.mode}`)),
      h('dt', null, t('report.byRisk')), h('dd', null, byRisk),
      h('dt', null, t('log.sumDeviceOnly')), h('dd', { class: 'num' }, fmtInt(sum.deviceOnly)),
      h('dt', null, t('log.sumCloudCalls')), h('dd', { class: 'num' }, fmtInt(sum.cloudCalls)),
      h('dt', null, t('log.sumBytes')), h('dd', { class: 'num' }, fmtInt(sum.bytesImage))),
    done.length
      ? h('table', { class: 'table report-table' },
        h('thead', null, h('tr', null, ...cols.map((c) => h('th', null, t(c))))),
        h('tbody', null, ...done.map((e) => {
          const r = e.result as RoutedResult;
          const f = r.final;
          const p = photos.get(e.key);
          return h('tr', null,
            h('td', { 'data-label': t('report.photo') }, p ? h('img', { class: 'thumb small', src: p.thumbUrl, alt: e.photo.name }) : e.photo.name),
            h('td', { 'data-label': t('report.item') }, f ? t(`item.${f.item}`) : t(`pending.${r.pending}`)),
            h('td', { 'data-label': t('report.status') }, f ? t(`status.${f.status}`) : '-'),
            h('td', { 'data-label': t('report.risk') }, f ? t(`risk.${f.risk}`) : '-'),
            h('td', { 'data-label': t('report.ranOn') }, t(`ranOn.${r.finalFrom}`)),
            h('td', { 'data-label': t('inspect.human') }, f ? t(`human.${f.item}`) : '-'),
            h('td', { 'data-label': t('inspect.note'), lang: 'en' }, f?.note || '-'));
        })))
      : h('p', { class: 'muted' }, t('inspect.empty')),
    h('p', { class: 'disclaimer' }, t('report.disclaimer')));
}
