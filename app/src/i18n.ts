// 화면 10개 언어. en 이 기준. 모델 소견(영어)은 번역하지 않는다.
import en from './locales/en.json';
import ko from './locales/ko.json';
import ja from './locales/ja.json';
import zhCN from './locales/zh-CN.json';
import zhTW from './locales/zh-TW.json';
import es from './locales/es.json';
import fr from './locales/fr.json';
import de from './locales/de.json';
import ptBR from './locales/pt-BR.json';
import vi from './locales/vi.json';

export const LOCALES = ['en', 'ko', 'ja', 'zh-CN', 'zh-TW', 'es', 'fr', 'de', 'pt-BR', 'vi'] as const;
export type Locale = (typeof LOCALES)[number];
export const LOCALE_NAMES: Record<Locale, string> = {
  en: 'English', ko: '한국어', ja: '日本語', 'zh-CN': '简体中文', 'zh-TW': '繁體中文',
  es: 'Español', fr: 'Français', de: 'Deutsch', 'pt-BR': 'Português (Brasil)', vi: 'Tiếng Việt',
};

const TABLE: Record<Locale, Record<string, string>> = { en, ko, ja, 'zh-CN': zhCN, 'zh-TW': zhTW, es, fr, de, 'pt-BR': ptBR, vi };

export function pickLocale(saved: string | null, nav: readonly string[]): Locale {
  if (saved && (LOCALES as readonly string[]).includes(saved)) return saved as Locale;
  for (const raw of nav) {
    const l = raw.toLowerCase();
    if (l.startsWith('zh')) return /tw|hk|mo|hant/.test(l) ? 'zh-TW' : 'zh-CN';
    if (l.startsWith('pt')) return 'pt-BR';
    const two = l.slice(0, 2);
    const hit = LOCALES.find((c) => c.toLowerCase() === two);
    if (hit) return hit;
  }
  return 'en';
}

let current: Locale = 'en';
export function setLocale(l: Locale): void {
  current = l;
  if (typeof document !== 'undefined') document.documentElement.lang = l;
}
export function locale(): Locale { return current; }

export function t(key: string, vars?: Record<string, string | number>): string {
  const s = TABLE[current][key] ?? TABLE.en[key] ?? key;
  return vars ? s.replace(/\{(\w+)\}/g, (m, k: string) => (k in vars ? String(vars[k]) : m)) : s;
}
