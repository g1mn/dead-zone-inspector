// FB09 기록 기기 백엔드. 기기 응답(지시문 a·b·privacy)은 다른 컴퓨터에서 기록한 파일에서 읽고,
// 클라우드 요청은 안에 든 실제 백엔드로 넘긴다(없으면 오류). 쓰는 곳:
//   - /bench '나 안'(spec/fb09-plan.md 2.3): 기기 모델이 안 도는 맥에서 Modal 리눅스 Chrome 기록으로 router·기기만 조건을 돈다.
//     지연은 기록된 기기 지연 + 실제 클라우드 지연. README 에 기기 단계를 잰 컴퓨터를 따로 적는다.
//   - 심사용 기록 만들기(클라우드 없이 기기 단계만 있는 기록).
// 기록에 없는 사진·지시문은 error 'not_recorded' 로 돌려준다(지어내지 않는다).
import type { BackendStatus, InferenceBackend, InferenceRequest, InferenceResponse, Verdict } from './types';
import { ITEM_CODES } from './types';

export interface RecordedCall { raw: string | null; latency_ms: number | null; error: string | null }
export interface RecordedPhoto { sha256?: string | null; a?: RecordedCall; b?: RecordedCall; privacy?: RecordedCall }
export interface DeviceRecord {
  schema: 'dzi-device-record/1';
  machine: string;
  recorded_at: string;
  source: string;
  model: string;
  photos: Record<string, RecordedPhoto>;
}

const PROMPTS_RECORDED = ['a', 'b', 'privacy'] as const;

export function parseDeviceRecord(json: unknown): DeviceRecord {
  if (!json || typeof json !== 'object') throw new Error('device record: not an object');
  const o = json as Record<string, unknown>;
  if (o.schema !== 'dzi-device-record/1') throw new Error(`device record: schema ${String(o.schema)}`);
  for (const k of ['machine', 'recorded_at', 'source', 'model'] as const) {
    if (typeof o[k] !== 'string' || !(o[k] as string)) throw new Error(`device record: ${k} missing`);
  }
  if (!o.photos || typeof o.photos !== 'object') throw new Error('device record: photos missing');
  for (const [id, p] of Object.entries(o.photos as Record<string, unknown>)) {
    if (!p || typeof p !== 'object') throw new Error(`device record: photo ${id} not an object`);
    for (const pk of PROMPTS_RECORDED) {
      const c = (p as Record<string, unknown>)[pk];
      if (c === undefined) continue;
      const cc = c as Record<string, unknown>;
      if (!cc || typeof cc !== 'object') throw new Error(`device record: ${id}.${pk} not an object`);
      if (cc.raw !== null && typeof cc.raw !== 'string') throw new Error(`device record: ${id}.${pk}.raw`);
      if (cc.latency_ms !== null && typeof cc.latency_ms !== 'number') throw new Error(`device record: ${id}.${pk}.latency_ms`);
      if (cc.error !== null && typeof cc.error !== 'string') throw new Error(`device record: ${id}.${pk}.error`);
    }
  }
  return json as DeviceRecord;
}

/** 모델 원문을 Verdict 로. enum 밖이면 null, ok 면 risk none(앱 응답 검증과 같은 규칙). */
export function verdictFromRaw(raw: string | null | undefined): Verdict | null {
  if (typeof raw !== 'string') return null;
  let v: unknown;
  try { v = JSON.parse(raw); } catch { return null; }
  if (!v || typeof v !== 'object') return null;
  const o = v as Record<string, unknown>;
  if (!(ITEM_CODES as readonly string[]).includes(o.item as string)) return null;
  if (o.status !== 'ok' && o.status !== 'problem') return null;
  if (!['high', 'medium', 'low', 'none'].includes(o.risk as string)) return null;
  const note = typeof o.note === 'string' ? o.note : '';
  return { item: o.item as Verdict['item'], status: o.status, risk: o.status === 'ok' ? 'none' : (o.risk as Verdict['risk']), note };
}

const NO_CLOUD_STATUS: BackendStatus = {
  firebaseConfigured: false, appCheck: 'off', online: true, device: 'unavailable', cloudEnabled: false,
  models: { device: '', cloudLight: '', cloudStrong: '' },
};

export class RecordedDeviceBackend implements InferenceBackend {
  readonly id = 'replay' as const;
  constructor(private readonly rec: DeviceRecord, private readonly cloud: InferenceBackend | null = null) {}

  get deviceModel(): string { return `${this.rec.model} (recorded on ${this.rec.machine})`; }

  async status(): Promise<BackendStatus> {
    const base = this.cloud ? await this.cloud.status() : NO_CLOUD_STATUS;
    return { ...base, device: 'available', models: { ...base.models, device: this.deviceModel } };
  }

  async initDevice(): Promise<void> { /* 기록이라 받을 것이 없다 */ }

  async run(req: InferenceRequest): Promise<InferenceResponse> {
    if (req.target !== 'device') {
      if (this.cloud) return this.cloud.run(req);
      return { verdict: null, raw: '', ranOn: 'none', sdkInferenceSource: null, model: '', latencyMs: 0, bytesOutImage: 0, bytesOutText: 0, error: 'no_cloud_backend' };
    }
    const p = req.photo ? this.rec.photos[req.photo.id] : undefined;
    const c = req.prompt === 'a' || req.prompt === 'b' || req.prompt === 'privacy' ? p?.[req.prompt] : undefined;
    const base = { ranOn: 'device' as const, sdkInferenceSource: null, model: this.deviceModel, bytesOutImage: 0, bytesOutText: 0 };
    if (!c) return { ...base, verdict: null, raw: '', latencyMs: 0, error: 'not_recorded' };
    const verdict = req.prompt === 'privacy' || c.error ? null : verdictFromRaw(c.raw);
    const error = c.error ?? (req.prompt !== 'privacy' && verdict === null ? 'parse' : null);
    return { ...base, verdict, raw: c.raw ?? '', latencyMs: c.latency_ms ?? 0, error };
  }
}
