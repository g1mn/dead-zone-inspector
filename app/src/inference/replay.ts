// 심사용 기록 형식 dzi-replay/1 검증. 틀리면 이유를 담은 Error 를 던진다.
import { ITEM_CODES, type ItemCode, type RoutedResult, type Verdict } from './types';

export interface ReplayPhoto { id: string; file: string | null; license: string | null; author: string | null; source_url: string | null }
export interface Replay {
  schema: 'dzi-replay/1';
  sample: boolean;
  title: string;
  recorded_at: string | null;
  machine: string | null;
  router: string;
  models: { device: string; cloudLight: string; cloudStrong: string };
  photos: ReplayPhoto[];
  results: RoutedResult[];
}

const RAN = ['device', 'cloud', 'replay', 'none'];
const PENDING = ['none', 'needs_network', 'needs_device_model'];

function checkVerdict(v: unknown, where: string): asserts v is Verdict | null {
  if (v === null) return;
  const o = v as Record<string, unknown>;
  if (!o || typeof o !== 'object') throw new Error(`${where}: verdict not an object`);
  if (!ITEM_CODES.includes(o.item as ItemCode)) throw new Error(`${where}: item ${String(o.item)} not in enum`);
  if (!['ok', 'problem'].includes(o.status as string)) throw new Error(`${where}: status ${String(o.status)}`);
  if (!['high', 'medium', 'low', 'none'].includes(o.risk as string)) throw new Error(`${where}: risk ${String(o.risk)}`);
  if (typeof o.note !== 'string') throw new Error(`${where}: note`);
}

export function parseReplay(json: unknown): Replay {
  const j = json as Record<string, unknown>;
  if (!j || typeof j !== 'object') throw new Error('not an object');
  if (j.schema !== 'dzi-replay/1') throw new Error(`schema ${String(j.schema)}`);
  if (typeof j.sample !== 'boolean') throw new Error('sample must be boolean');
  if (!Array.isArray(j.photos)) throw new Error('photos must be an array');
  if (!Array.isArray(j.results)) throw new Error('results must be an array');
  j.results.forEach((r: unknown, i: number) => {
    const o = r as Record<string, unknown>;
    const w = `results[${i}]`;
    if (!o || typeof o.photoId !== 'string') throw new Error(`${w}: photoId`);
    checkVerdict(o.final, `${w}.final`);
    if (!RAN.includes(o.finalFrom as string)) throw new Error(`${w}: finalFrom`);
    if (!PENDING.includes(o.pending as string)) throw new Error(`${w}: pending`);
    if (!Array.isArray(o.steps)) throw new Error(`${w}: steps`);
    (o.steps as unknown[]).forEach((s, k) => {
      const st = s as Record<string, unknown>;
      if (!st || typeof st.reason !== 'string' || !RAN.includes(st.ranOn as string)) throw new Error(`${w}.steps[${k}]`);
      checkVerdict(st.verdict ?? null, `${w}.steps[${k}].verdict`);
    });
    for (const k of ['cloudCalls', 'bytesOutImage', 'bytesOutText']) if (typeof o[k] !== 'number') throw new Error(`${w}: ${k}`);
    if (typeof o.offlineComplete !== 'boolean') throw new Error(`${w}: offlineComplete`);
  });
  const models = (j.models ?? {}) as Replay['models'];
  return {
    schema: 'dzi-replay/1', sample: j.sample as boolean, title: String(j.title ?? ''),
    recorded_at: (j.recorded_at as string | null) ?? null, machine: (j.machine as string | null) ?? null,
    router: String(j.router ?? ''), models, photos: j.photos as ReplayPhoto[], results: j.results as RoutedResult[],
  };
}
