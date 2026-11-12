// FB09 시험용 가짜 백엔드. (target:prompt) 표로 답한다. 배열이면 차례로 꺼낸다.
// 나간 바이트는 앱 정의대로: 클라우드 요청의 사진 JPEG 길이, 글 설명 UTF-8 길이. 기기 요청은 0.
import type { BackendStatus, InferenceBackend, InferenceRequest, InferenceResponse, ItemCode, PhotoInput, RanOn, Risk, Status, Verdict } from '../../src/inference/types';

export type Ans =
  | { item: ItemCode; status: Status; risk?: Risk; note?: string }
  | { error: string; ranOn?: RanOn }
  | { privacy: { person: boolean; plate: boolean } }
  | { raw: string }
  | { throws: string };

export class FakeBackend implements InferenceBackend {
  readonly id = 'fake' as const;
  calls: InferenceRequest[] = [];
  constructor(public table: Record<string, Ans | Ans[]>, public st: Partial<BackendStatus> = {}) {}

  async status(): Promise<BackendStatus> {
    return {
      firebaseConfigured: true, appCheck: 'debug', online: true, device: 'available', cloudEnabled: true,
      models: { device: 'gemini-nano (fake)', cloudLight: 'fake-light', cloudStrong: 'fake-strong' }, ...this.st,
    };
  }

  async initDevice(): Promise<void> { /* 없음 */ }

  count(target: string, prompt?: string): number {
    return this.calls.filter((c) => c.target === target && (prompt === undefined || c.prompt === prompt)).length;
  }

  async run(req: InferenceRequest): Promise<InferenceResponse> {
    this.calls.push(req);
    const key = `${req.target}:${req.prompt}`;
    const slot = this.table[key];
    const ans = Array.isArray(slot) ? slot.shift() : slot;
    const cloud = req.target !== 'device';
    const base = {
      ranOn: (cloud ? 'cloud' : 'device') as RanOn,
      sdkInferenceSource: (cloud ? 'in_cloud' : 'on_device') as 'in_cloud' | 'on_device',
      model: cloud ? `fake-${req.target}` : 'gemini-nano (fake)',
      latencyMs: 5,
      bytesOutImage: cloud && req.photo ? req.photo.bytes.length : 0,
      bytesOutText: cloud && req.text ? new TextEncoder().encode(req.text).length : 0,
    };
    if (!ans) return { ...base, verdict: null, raw: '', error: `no_answer ${key}` };
    if ('throws' in ans) throw new Error(ans.throws);
    if ('error' in ans) return { ...base, ranOn: ans.ranOn ?? base.ranOn, verdict: null, raw: '', error: ans.error };
    if ('privacy' in ans) return { ...base, verdict: null, raw: JSON.stringify(ans.privacy), error: null };
    if ('raw' in ans) return { ...base, verdict: null, raw: ans.raw, error: null };
    const v: Verdict = { item: ans.item, status: ans.status, risk: ans.status === 'ok' ? 'none' : (ans.risk ?? 'medium'), note: ans.note ?? `${ans.item} ${ans.status}` };
    return { ...base, verdict: v, raw: JSON.stringify(v), error: null };
  }
}

export function fakePhoto(id = 'p1', n = 1000): PhotoInput {
  return {
    id, name: `${id}.jpg`, mime: 'image/jpeg', bytes: new Uint8Array(n), width: 1024, height: 768,
    sha256Original: 'a'.repeat(64), sha256Sent: 'b'.repeat(64), thumbUrl: '', privacyFlag: false,
  };
}
