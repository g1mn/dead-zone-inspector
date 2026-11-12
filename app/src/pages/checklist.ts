// #/checklist 점검 목록: 항목마다 이름, 문제일 때 위험도, 사진으로 보는 것, 사람 확인, 출처(원문).
import { ITEM_CODES, RISK_IF_PROBLEM, SOURCES } from '../domain/items';
import { t } from '../i18n';
import { h } from '../ui/dom';

export function checklistPage(): HTMLElement {
  return h('section', { class: 'checklist' },
    h('h1', null, t('nav.checklist')),
    h('ul', { class: 'cards' }, ...ITEM_CODES.map((c) => h('li', { class: 'card' },
      h('div', { class: 'row-head' },
        h('strong', null, t(`item.${c}`)),
        h('span', { class: `chip risk-${RISK_IF_PROBLEM[c]}` }, `${t('checklist.riskIfProblem')}: ${t(`risk.${RISK_IF_PROBLEM[c]}`)}`)),
      h('p', null, h('span', { class: 'label' }, t('checklist.see')), ' ', t(`see.${c}`)),
      h('p', null, h('span', { class: 'label' }, t('inspect.human')), ' ', t(`human.${c}`)),
      h('p', { class: 'sources' }, h('span', { class: 'label' }, t('checklist.sources')), ' ',
        h('a', { href: SOURCES[c].kr.url, target: '_blank', rel: 'noopener', lang: 'ko' }, SOURCES[c].kr.label), ' · ',
        h('a', { href: SOURCES[c].intl.url, target: '_blank', rel: 'noopener', lang: 'en' }, SOURCES[c].intl.label))))));
}
