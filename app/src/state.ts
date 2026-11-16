// 설정과 세션(결과·사진 메타만). localStorage 는 try/catch, 실패해도 메모리로 동작한다. 사진 바이트는 저장하지 않는다.
import type { PhotoInput, RoutedResult, RouterOptions } from './inference/types';

export interface Settings {
  lang: string | null;
  theme: 'dark' | 'light';
  mode: RouterOptions['mode'];
  cloudOn: boolean;
  cloudLight: string;
  cloudStrong: string;
  cloudMinIntervalMs: number;
  /** 기기 호출 시간 제한(ms, 11-16). firebase-hybrid.ts DEFAULT_DEVICE_TIMEOUT_MS 와 같은 값 */
  deviceTimeoutMs: number;
  siteName: string;
  hintLoop: boolean;
}

export const DEFAULT_SETTINGS: Settings = {
  lang: null,
  theme: 'dark',
  mode: 'hybrid',
  cloudOn: false,
  cloudLight: 'gemini-3.5-flash-lite',
  cloudStrong: 'gemini-3.8-flash',
  cloudMinIntervalMs: 4000,
  deviceTimeoutMs: 90000,
  siteName: '',
  hintLoop: false,
};

export interface PhotoMeta { id: string; name: string; width: number; height: number; bytes: number; sha256Sent: string }
export interface SessionEntry { key: string; photo: PhotoMeta; result: RoutedResult | null; error: string | null; at: string }

const KS = 'dzi.settings.v1';
const KE = 'dzi.session.v1';

function load<T>(k: string): T | null {
  try {
    const s = localStorage.getItem(k);
    return s ? (JSON.parse(s) as T) : null;
  } catch {
    return null;
  }
}
function save(k: string, v: unknown): void {
  try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* 저장 안 돼도 동작 */ }
}

export const settings: Settings = { ...DEFAULT_SETTINGS, ...(load<Partial<Settings>>(KS) ?? {}) };
export function saveSettings(patch: Partial<Settings>): void {
  Object.assign(settings, patch);
  save(KS, settings);
}

export const session: SessionEntry[] = load<SessionEntry[]>(KE) ?? [];
/** 화면용 썸네일·재시도용 사진(메모리에만) */
export const photos = new Map<string, PhotoInput>();

export function saveSession(): void { save(KE, session); }
export function clearSession(): void {
  session.splice(0);
  for (const p of photos.values()) { try { URL.revokeObjectURL(p.thumbUrl); } catch { /* 없음 */ } }
  photos.clear();
  saveSession();
}
export function metaOf(p: PhotoInput): PhotoMeta {
  return { id: p.id, name: p.name, width: p.width, height: p.height, bytes: p.bytes.length, sha256Sent: p.sha256Sent };
}
