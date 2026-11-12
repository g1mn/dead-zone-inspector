// #/settings 설정과 상태 표. '기기 모델 준비'는 클릭 안에서 initDevice 를 부른다.
import { cachedStatus, getBackend, refreshStatus } from '../app';
import { firebaseConfig } from '../config';
import { LOCALES, LOCALE_NAMES, t } from '../i18n';
import { promptApi } from '../types/prompt-api';
import { hintRouter } from '../router';
import { clearSession, saveSession, saveSettings, session, settings } from '../state';
import { h } from '../ui/dom';

export function settingsPage(rerender: () => void, setLang: (l: string) => void, setTheme: (th: 'dark' | 'light') => void): HTMLElement {
  const st = cachedStatus();
  const yes = (b: boolean) => (b ? t('common.yes') : t('common.no'));
  const lang = h('select', { id: 'settings-lang' }, ...LOCALES.map((l) => h('option', { value: l, selected: document.documentElement.lang === l }, LOCALE_NAMES[l])));
  lang.addEventListener('change', () => setLang(lang.value));
  const theme = h('select', { id: 'settings-theme' },
    h('option', { value: 'dark', selected: settings.theme === 'dark' }, t('settings.themeDark')),
    h('option', { value: 'light', selected: settings.theme === 'light' }, t('settings.themeLight')));
  theme.addEventListener('change', () => setTheme(theme.value as 'dark' | 'light'));
  const mode = h('select', { id: 'settings-mode' }, ...(['hybrid', 'device_only', 'cloud_only'] as const).map((m) => h('option', { value: m, selected: settings.mode === m }, t(`mode.${m}`))));
  mode.addEventListener('change', () => saveSettings({ mode: mode.value as typeof settings.mode }));
  const cloud = h('input', { type: 'checkbox', id: 'settings-cloud', checked: settings.cloudOn });
  cloud.addEventListener('change', async () => { saveSettings({ cloudOn: cloud.checked }); await refreshStatus(); rerender(); });
  const text = (id: string, v: string, on: (s: string) => void) => {
    const i = h('input', { type: 'text', id, value: v });
    i.addEventListener('change', () => on(i.value.trim()));
    return i;
  };
  const interval = h('input', { type: 'number', id: 'settings-interval', min: 0, step: 500, value: settings.cloudMinIntervalMs });
  interval.addEventListener('change', () => saveSettings({ cloudMinIntervalMs: Math.max(0, Number(interval.value) || 0) }));
  const progress = h('p', { class: 'muted', 'aria-live': 'polite' });
  const prep = h('button', { type: 'button', id: 'prepare-device' }, t('settings.prepare'));
  prep.addEventListener('click', async () => {
    prep.disabled = true;
    try {
      const b = await getBackend();
      await b.initDevice((p) => { progress.textContent = t('settings.preparing', { pct: Math.round(p * 100) }); });
      progress.textContent = t('settings.prepared');
    } catch (e) {
      progress.textContent = `${t('log.error')}: ${e instanceof Error ? e.message : String(e)}`;
    }
    prep.disabled = false;
    await refreshStatus();
    rerender();
  });
  const imp = h('input', { type: 'file', accept: 'application/json', id: 'settings-import' });
  imp.addEventListener('change', async () => {
    const f = imp.files?.[0];
    if (!f) return;
    try {
      const j = JSON.parse(await f.text()) as { results?: unknown[] };
      for (const r of j.results ?? []) {
        const rr = r as { photoId?: string };
        if (rr && typeof rr.photoId === 'string') session.push({ key: `import-${rr.photoId}-${Date.now()}`, photo: { id: rr.photoId, name: rr.photoId, width: 0, height: 0, bytes: 0, sha256Sent: '' }, result: r as never, error: null, at: new Date().toISOString() });
      }
      saveSession();
      progress.textContent = t('settings.imported');
    } catch (e) {
      progress.textContent = `${t('log.error')}: ${e instanceof Error ? e.message : String(e)}`;
    }
  });
  const hint = h('input', { type: 'checkbox', id: 'settings-hint', checked: settings.hintLoop });
  hint.addEventListener('change', () => { saveSettings({ hintLoop: hint.checked }); rerender(); });
  const hints = hintRouter.store.list();
  const field = (label: string, ctl: Node) => h('label', { class: 'field' }, h('span', null, label), ctl);
  const row = (k: string, v: string) => h('tr', null, h('th', null, t(k)), h('td', null, v));
  return h('section', { class: 'settings' },
    h('h1', null, t('nav.settings')),
    h('div', { class: 'form' },
      field(t('settings.language'), lang),
      field(t('settings.theme'), theme),
      field(t('settings.mode'), mode),
      h('label', { class: 'field switch' }, cloud, h('span', null, t('settings.cloud'))),
      field(t('settings.cloudLight'), text('settings-light', settings.cloudLight, (v) => saveSettings({ cloudLight: v || settings.cloudLight }))),
      field(t('settings.cloudStrong'), text('settings-strong', settings.cloudStrong, (v) => saveSettings({ cloudStrong: v || settings.cloudStrong }))),
      field(t('settings.interval'), interval),
      field(t('settings.site'), text('settings-site', settings.siteName, (v) => saveSettings({ siteName: v })))),
    h('label', { class: 'field switch' }, hint, h('span', null, t('settings.hintLoop'))),
    h('div', { class: 'hints' }, h('p', { class: 'label' }, t('settings.hints')),
      hints.length ? h('ol', null, ...hints.map((x) => h('li', { lang: 'en' }, x))) : h('p', { class: 'muted' }, t('settings.noHints')),
      h('button', { type: 'button', onclick: () => { hintRouter.store.clear(); rerender(); } }, t('settings.clearHints'))),
    h('p', { class: 'notice' }, t('notice.cloudData')),
    h('div', { class: 'pick-row' }, prep, h('button', { type: 'button', onclick: () => { clearSession(); rerender(); } }, t('settings.clear')),
      h('label', { class: 'button', for: 'settings-import' }, t('settings.import')), imp),
    progress,
    h('h2', null, t('settings.status')),
    h('table', { class: 'table status' }, h('tbody', null,
      row('settings.chrome', (navigator.userAgent.match(/Chrome\/[\d.]+/) ?? ['-'])[0]),
      row('settings.lmApi', yes(!!promptApi())),
      row('settings.availability', st ? t(`device.${st.device}`) : '-'),
      row('settings.online', yes(navigator.onLine)),
      row('settings.firebase', yes(!!firebaseConfig())),
      row('settings.appCheck', st ? st.appCheck : '-'))));
}
