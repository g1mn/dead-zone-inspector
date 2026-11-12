// 모델 응답 검증. 예외를 던지지 않고 { verdict, error } 로 돌려준다.
import { ITEM_CODES, type ItemCode, type Risk, type Status, type Verdict } from './types';

const STATUSES: readonly Status[] = ['ok', 'problem'];
const RISKS: readonly Risk[] = ['high', 'medium', 'low', 'none'];

function stripFence(raw: string): string {
  const m = raw.trim().match(/^```(?:json)?\s*([\s\S]*?)\s*```$/);
  return m ? m[1] : raw.trim();
}

export function parseVerdict(raw: string | null | undefined): { verdict: Verdict | null; error: string | null } {
  if (typeof raw !== 'string' || !raw.trim()) return { verdict: null, error: 'parse' };
  let j: unknown;
  try {
    j = JSON.parse(stripFence(raw));
  } catch {
    return { verdict: null, error: 'parse' };
  }
  if (!j || typeof j !== 'object') return { verdict: null, error: 'parse' };
  const o = j as Record<string, unknown>;
  if (!ITEM_CODES.includes(o.item as ItemCode)) return { verdict: null, error: 'parse' };
  if (!STATUSES.includes(o.status as Status)) return { verdict: null, error: 'parse' };
  if (!RISKS.includes(o.risk as Risk)) return { verdict: null, error: 'parse' };
  const status = o.status as Status;
  const risk: Risk = status === 'ok' ? 'none' : (o.risk as Risk);
  const note = typeof o.note === 'string' ? o.note.slice(0, 200) : '';
  return { verdict: { item: o.item as ItemCode, status, risk, note }, error: null };
}
