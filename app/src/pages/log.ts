// #/log 라우팅 기록: 단계 표와 합계(세션에서 계산만), JSON 내보내기.
import type { RoutedResult } from '../inference/types';
import { t } from '../i18n';
import { session } from '../state';
import { download, fmtInt, fmtTime, h } from '../ui/dom';

export function totals(results: RoutedResult[]) {
  return {
    photos: results.length,
    deviceOnly: results.filter((r) => r.final && r.offlineComplete).length,
    cloudCalls: results.reduce((a, r) => a + r.cloudCalls, 0),
    bytesImage: results.reduce((a, r) => a + r.bytesOutImage, 0),
    bytesText: results.reduce((a, r) => a + r.bytesOutText, 0),
  };
}

export function logPage(): HTMLElement {
  const results = session.map((e) => e.result).filter((r): r is RoutedResult => !!r);
  const sum = totals(results);
  const cols = ['log.time', 'log.photo', 'log.target', 'log.reason', 'log.ranOn', 'log.model', 'log.latency', 'log.bytesImage', 'log.bytesText', 'log.error'];
  const rows = results.flatMap((r) => r.steps.map((s) => h('tr', null,
    h('td', { class: 'num', 'data-label': t('log.time') }, fmtTime(s.ts)),
    h('td', { 'data-label': t('log.photo') }, s.photoId),
    h('td', { 'data-label': t('log.target') }, `${t(`target.${s.target}`)} · ${s.prompt}`),
    h('td', { 'data-label': t('log.reason') }, (s.reasons && s.reasons.length ? s.reasons : [s.reason]).map((x) => t(`reason.${x}`)).join(', ')),
    h('td', { 'data-label': t('log.ranOn') }, t(`ranOn.${s.ranOn}`)),
    h('td', { 'data-label': t('log.model') }, s.model || '-'),
    h('td', { class: 'num', 'data-label': t('log.latency') }, s.latencyMs === null ? '-' : fmtInt(s.latencyMs)),
    h('td', { class: 'num', 'data-label': t('log.bytesImage') }, fmtInt(s.bytesOutImage)),
    h('td', { class: 'num', 'data-label': t('log.bytesText') }, fmtInt(s.bytesOutText)),
    h('td', { 'data-label': t('log.error') }, s.error ?? '-'))));
  return h('section', { class: 'log' },
    h('h1', null, t('nav.log')),
    h('dl', { class: 'totals' },
      h('dt', null, t('log.sumPhotos')), h('dd', { class: 'num' }, fmtInt(sum.photos)),
      h('dt', null, t('log.sumDeviceOnly')), h('dd', { class: 'num' }, fmtInt(sum.deviceOnly)),
      h('dt', null, t('log.sumCloudCalls')), h('dd', { class: 'num' }, fmtInt(sum.cloudCalls)),
      h('dt', null, t('log.sumBytes')), h('dd', { class: 'num' }, fmtInt(sum.bytesImage))),
    h('button', { type: 'button', onclick: () => download('dzi-routing-log.json', JSON.stringify({ schema: 'dzi-log/1', exported_at: new Date().toISOString(), results }, null, 1)) }, t('log.export')),
    rows.length
      ? h('table', { class: 'table' }, h('thead', null, h('tr', null, ...cols.map((c) => h('th', null, t(c))))), h('tbody', null, ...rows))
      : h('p', { class: 'muted' }, t('log.empty')));
}
