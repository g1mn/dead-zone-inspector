// #/ 첫 화면: 심사용 모드(기록 재생), 예시 사진으로 바로 해 보기(11-16), 현장 점검 시작.
import { t } from '../i18n';
import { h } from '../ui/dom';
import { runSample } from './inspect';

export function homePage(rerender: () => void = () => undefined): HTMLElement {
  const sample = h('button', { type: 'button', class: 'big', id: 'go-sample' }, h('strong', null, t('home.sample')), h('span', null, t('home.sampleSub')));
  sample.addEventListener('click', () => { location.hash = '#/inspect'; void runSample(rerender); });
  return h('section', { class: 'home' },
    h('h1', null, t('app.name')),
    h('p', { class: 'lead' }, t('home.tagline')),
    h('div', { class: 'big-actions' },
      h('a', { class: 'big primary', href: '#/judge', id: 'go-judge' }, h('strong', null, t('home.judge')), h('span', null, t('judge.intro'))),
      sample,
      h('a', { class: 'big', href: '#/inspect', id: 'go-inspect' }, h('strong', null, t('home.inspect')), h('span', null, t('home.inspectSub')))),
    h('p', { class: 'muted' }, t('privacy.notMeasured')),
    h('p', null, h('a', { href: '#/demo' }, t('demo.title'))));
}
