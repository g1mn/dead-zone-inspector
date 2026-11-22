// Dead-Zone Inspector 진입점: 머리줄·탐색줄·배너·해시 경로 화면.
import './styles/main.css';
import './styles/print.css';
import { cachedStatus, currentBackend, downloadPct, getBackend, judgePhoto, refreshStatus } from './app';
import { mountBench } from './bench/page';
import { parseDemoPlan } from './demo/demo-runner';
import { mountDemo } from './demo/page';
import { firebaseConfig } from './config';
import { LOCALES, LOCALE_NAMES, pickLocale, setLocale, t, type Locale } from './i18n';
import { preparePhoto } from './photos/prepare';
import { hintRouter, selfCheckRouter } from './router';
import { saveSettings, settings } from './state';
import { renderBanners } from './ui/banner';
import { h } from './ui/dom';
import { checklistPage } from './pages/checklist';
import { homePage } from './pages/home';
import { inspectPage, retryPending } from './pages/inspect';
import { judgePage, loadReplay } from './pages/judge';
import { logPage } from './pages/log';
import { reportPage } from './pages/report';
import { settingsPage } from './pages/settings';

const root = document.getElementById('app') as HTMLElement;
const NAV = [['#/inspect', 'nav.inspect'], ['#/checklist', 'nav.checklist'], ['#/log', 'nav.log'], ['#/report', 'nav.report'], ['#/settings', 'nav.settings']] as const;

function applyTheme(th: 'dark' | 'light'): void {
  document.documentElement.dataset.theme = th;
}
function setLang(l: string): void {
  const loc = (LOCALES as readonly string[]).includes(l) ? (l as Locale) : 'en';
  setLocale(loc);
  saveSettings({ lang: loc });
  render();
}
function setTheme(th: 'dark' | 'light'): void {
  saveSettings({ theme: th });
  applyTheme(th);
  render();
}

/** 브랜드 워드마크(11-20 키트): 'Dead-Zone ' 은 글자색, 'Inspector' 는 강조색. 이름이 다르게 번역되면 그대로 한 덩어리로 */
function brandName(name: string): (HTMLElement | string)[] {
  const i = name.lastIndexOf(' ');
  return i > 0 ? [name.slice(0, i + 1), h('span', { class: 'brand-accent' }, name.slice(i + 1))] : [name];
}

function header(): HTMLElement {
  const st = cachedStatus();
  const lang = h('select', { id: 'lang', 'aria-label': t('settings.language') }, ...LOCALES.map((l) => h('option', { value: l, selected: document.documentElement.lang === l }, LOCALE_NAMES[l])));
  lang.addEventListener('change', () => setLang(lang.value));
  const theme = h('button', { type: 'button', id: 'theme-toggle', onclick: () => setTheme(settings.theme === 'dark' ? 'light' : 'dark') }, settings.theme === 'dark' ? t('settings.themeLight') : t('settings.themeDark'));
  const online = navigator.onLine;
  return h('header', { class: 'top' },
    h('a', { class: 'brand', href: '#/' },
      h('img', { class: 'brand-mark', src: '/icons/icon-192.png', alt: '', width: '28', height: '28' }),
      ...brandName(t('app.name'))),
    h('div', { class: 'top-tools' },
      h('span', { class: `chip ${online ? 'ok' : 'warn'}`, id: 'net' }, online ? t('net.online') : t('net.offline')),
      h('span', { class: 'chip', id: 'device-chip' }, `${t('chip.device')}: ${st ? t(`device.${st.device}`) : '-'}`),
      lang, theme));
}

function nav(route: string): HTMLElement {
  return h('nav', { class: 'nav', 'aria-label': 'main' }, ...NAV.map(([href, key]) => h('a', { href, 'aria-current': route === href ? 'page' : undefined }, t(key))));
}

let benchMounted = false;
let demoMounted = false;

function view(route: string): HTMLElement {
  switch (route) {
    case '#/inspect': return inspectPage(render);
    case '#/checklist': return checklistPage();
    case '#/log': return logPage();
    case '#/report': return reportPage();
    case '#/settings': return settingsPage(render, setLang, setTheme);
    case '#/judge': return judgePage();
    default: return homePage(render);
  }
}

async function demoJudge(id: string, url: string, recorded: boolean) {
  if (recorded) {
    const rep = await loadReplay();
    const r = rep.results.find((x) => x.photoId === id);
    if (!r) throw new Error(`no recorded result for ${id}`);
    return r;
  }
  const res = await fetch(url);
  const photo = await preparePhoto(await res.blob(), `${id}.jpg`);
  photo.id = id;
  return judgePhoto(photo);
}

async function mountSpecial(route: string, main: HTMLElement): Promise<void> {
  await getBackend();
  if (route === '#/bench') {
    mountBench(main, {
      backend: () => currentBackend(),
      router: selfCheckRouter,
      hintRouter,
      prepare: preparePhoto,
      setCloud: async (c) => {
        saveSettings({ ...(c.enabled !== undefined ? { cloudOn: c.enabled } : {}), ...(c.minIntervalMs !== undefined ? { cloudMinIntervalMs: c.minIntervalMs } : {}) });
        await refreshStatus();
      },
    }, t);
    return;
  }
  const st = await refreshStatus();
  const plan = parseDemoPlan(await (await fetch('/demo/demo.json')).json());
  const recorded = st.device !== 'available';
  demoRunner = mountDemo(main, { plan, recorded, judgeOne: (p) => demoJudge(p.id, p.url, recorded) }, t);
}

let demoRunner: { toggle(): void } | null = null;
document.addEventListener('keydown', (e) => {
  if (e.code === 'Space' && location.hash === '#/demo' && demoRunner) { e.preventDefault(); demoRunner.toggle(); }
});

function render(): void {
  const route = location.hash || '#/';
  if (route === '#/bench' || route === '#/demo') {
    if ((route === '#/bench' && benchMounted) || (route === '#/demo' && demoMounted)) return;
    const main = h('main', { id: 'main', class: route === '#/demo' ? 'demo' : 'bench' });
    root.replaceChildren(main);
    if (route === '#/bench') benchMounted = true; else demoMounted = true;
    void mountSpecial(route, main);
    return;
  }
  benchMounted = demoMounted = false;
  const st = cachedStatus();
  const banners = renderBanners({
    status: st, firebaseConfigured: !!firebaseConfig(), appCheck: st?.appCheck ?? 'off', cloudOn: settings.cloudOn, online: navigator.onLine, downloadPct: downloadPct(),
  });
  root.replaceChildren(header(), nav(route), banners, h('main', { id: 'main' }, view(route)));
}

setLocale(pickLocale(settings.lang, navigator.languages ?? [navigator.language]));
applyTheme(settings.theme);
window.addEventListener('hashchange', render);
window.addEventListener('online', () => { void refreshStatus().then(render).then(() => retryPending(render)); });
window.addEventListener('offline', () => { void refreshStatus().then(render); });
render();
void refreshStatus().then(render).catch(() => undefined);

if (import.meta.env.PROD && 'serviceWorker' in navigator) {
  navigator.serviceWorker.register('/sw.js').catch(() => undefined);
}
