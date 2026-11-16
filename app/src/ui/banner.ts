// 배너: 우선순위대로 하나만 크게, 나머지는 칩. 플래그 주소는 복사 버튼으로 준다(chrome:// 링크는 웹에서 못 연다).
import type { BackendStatus } from '../inference/types';
import { t } from '../i18n';
import { h } from './dom';
import { flagCopyButton } from './flag-copy';

export interface BannerInput { status: BackendStatus | null; firebaseConfigured: boolean; appCheck: BackendStatus['appCheck']; cloudOn: boolean; online: boolean; downloadPct: number | null }

export function bannerKeys(b: BannerInput): string[] {
  const keys: string[] = [];
  const d = b.status?.device ?? 'no_api';
  // 11-16: 기기 모델이 없을 때 '결과는 클라우드 모델이 냅니다'는 클라우드가 실제로 켜져 있을 때만 맞다. 꺼져 있으면 사진이 기다린다고 말한다
  const cloudReady = b.firebaseConfigured && b.appCheck !== 'off' && b.cloudOn;
  const off = cloudReady ? '' : 'CloudOff';
  if (d === 'no_api') keys.push(`banner.noApi${off}`);
  else if (d === 'unavailable') keys.push(`banner.unavailable${off}`);
  else if (d === 'downloadable') keys.push('banner.downloadable');
  else if (d === 'downloading') keys.push(`banner.downloading${off}`);
  if (!b.online && d !== 'available') keys.unshift('banner.offlineNoDevice');
  if (!b.firebaseConfigured) keys.push('banner.noFirebase');
  else if (b.appCheck === 'off') keys.push('banner.noAppCheck');
  else if (!b.cloudOn && !keys.some((k) => k.endsWith('CloudOff'))) keys.push('banner.cloudOff');
  return keys;
}

export function renderBanners(b: BannerInput): HTMLElement {
  const keys = bannerKeys(b);
  const box = h('div', { class: 'banners', role: 'status' });
  if (!keys.length) return box;
  const [first, ...rest] = keys;
  const big = h('div', { class: 'banner' }, h('p', null, t(first, { pct: b.downloadPct ?? 0 })));
  if (/^banner\.(noApi|unavailable)/.test(first)) big.append(flagCopyButton(document, t));
  box.append(big);
  if (rest.length) box.append(h('div', { class: 'chips' }, ...rest.map((k) => h('span', { class: 'chip', title: t(k, { pct: b.downloadPct ?? 0 }) }, t(`${k}.short`)))));
  return box;
}
