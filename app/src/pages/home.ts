// #/ 첫 화면: 심사용 모드(기록 재생)와 현장 점검 시작.
import { t } from '../i18n';
import { h } from '../ui/dom';

export function homePage(): HTMLElement {
  return h('section', { class: 'home' },
    h('h1', null, t('app.name')),
    h('p', { class: 'lead' }, t('home.tagline')),
    h('div', { class: 'big-actions' },
      h('a', { class: 'big primary', href: '#/judge', id: 'go-judge' }, h('strong', null, t('home.judge')), h('span', null, t('judge.intro'))),
      h('a', { class: 'big', href: '#/inspect', id: 'go-inspect' }, h('strong', null, t('home.inspect')), h('span', null, t('home.inspectSub')))),
    h('p', { class: 'muted' }, t('privacy.notMeasured')),
    h('p', null, h('a', { href: '#/demo' }, t('demo.title'))));
}
