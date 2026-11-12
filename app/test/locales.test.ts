import { describe, expect, it } from 'vitest';
import { LOCALES, pickLocale } from '../src/i18n';

const files = import.meta.glob('../src/locales/*.json', { eager: true, import: 'default' }) as Record<string, Record<string, string>>;
const byLang = Object.fromEntries(Object.entries(files).map(([p, v]) => [p.replace(/^.*\/(.+)\.json$/, '$1'), v]));
const ph = (s: string) => [...new Set(s.match(/\{\w+\}/g) ?? [])].sort().join(',');

describe('locales', () => {
  it('has the 10 locale files', () => {
    expect(Object.keys(byLang).sort()).toEqual([...LOCALES].sort());
  });
  const en = byLang.en;
  for (const l of LOCALES) {
    it(`${l}: same keys as en, no empty value, no em dash, same placeholders`, () => {
      const d = byLang[l];
      expect(Object.keys(d).sort()).toEqual(Object.keys(en).sort());
      for (const [k, v] of Object.entries(d)) {
        expect(typeof v === 'string' && v.trim().length > 0, `${l} ${k} empty`).toBe(true);
        expect(v.includes(String.fromCharCode(0x2014)), `${l} ${k} em dash`).toBe(false);
        expect(ph(v), `${l} ${k} placeholders`).toBe(ph(en[k]));
      }
    });
  }
  it('picks a locale from navigator languages', () => {
    expect(pickLocale(null, ['zh-HK'])).toBe('zh-TW');
    expect(pickLocale(null, ['zh'])).toBe('zh-CN');
    expect(pickLocale(null, ['pt-PT'])).toBe('pt-BR');
    expect(pickLocale(null, ['ko-KR'])).toBe('ko');
    expect(pickLocale(null, ['xx'])).toBe('en');
    expect(pickLocale('de', ['ko'])).toBe('de');
  });
});
