// C1 힌트 루프(시험, 기본 꺼짐): 클라우드가 기기 판정을 뒤집으면 그 사실을 40단어 이하 영어 한 문장으로 남겨
// 다음 사진의 기기 지시문 a 끝에 붙인다. 효과는 FB11 router_hint 조건 측정으로만 말한다(여기 수치 없음).
import type { ItemCode, Verdict } from '../inference/types';

export const HINT_HEADER = '\nHints from earlier checks on this site:\n';
export const MAX_HINTS = 3;
const MAX_WORDS = 40;

const ITEM_EN: Record<ItemCode, string> = {
  water_leak: 'water_leak', crack: 'crack', passage: 'passage', fire_door: 'fire_door',
  extinguisher_access: 'extinguisher_access', exit_sign: 'exit_sign', drain: 'drain', extinguisher_gauge: 'extinguisher_gauge',
};

const words = (s: string) => s.trim().split(/\s+/).filter(Boolean);

/** 클라우드 최종 판정이 기기 판정과 항목이나 상태가 다를 때만 힌트 문장을 만든다 */
export function makeHint(device: Verdict, final: Verdict): string | null {
  if (device.item === final.item && device.status === final.status) return null;
  for (let n = 12; n >= 0; n--) {
    const note = words(device.note.replace(/"/g, "'")).slice(0, n).join(' ');
    const s = `A stronger check on this site judged a photo you described as "${note}" as ${ITEM_EN[final.item]} (${final.status}), not ${ITEM_EN[device.item]} (${device.status}).`;
    if (words(s).length <= MAX_WORDS) return s;
  }
  return null;
}

export function hintBlock(hints: readonly string[]): string {
  return hints.map((h) => `- ${h}`).join('\n');
}

const KEY = 'dzi.hints.v1';

/** 최근 3개만. localStorage 는 try/catch, 실패해도 메모리로 동작 */
export class HintStore {
  private items: string[];
  constructor(private persist = true) {
    let saved: string[] = [];
    if (persist) {
      try { saved = JSON.parse(localStorage.getItem(KEY) ?? '[]') as string[]; } catch { saved = []; }
    }
    this.items = Array.isArray(saved) ? saved.filter((x) => typeof x === 'string').slice(-MAX_HINTS) : [];
  }
  list(): string[] { return [...this.items]; }
  add(h: string | null): boolean {
    if (!h || this.items.includes(h)) return false;
    this.items.push(h);
    while (this.items.length > MAX_HINTS) this.items.shift();
    this.save();
    return true;
  }
  clear(): void { this.items = []; this.save(); }
  private save(): void {
    if (!this.persist) return;
    try { localStorage.setItem(KEY, JSON.stringify(this.items)); } catch { /* 저장 안 돼도 동작 */ }
  }
}
