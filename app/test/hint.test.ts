// C1 힌트 루프(spec/agy-hint.md 3절). 효과가 아니라 동작만 본다.
import { describe, expect, it } from 'vitest';
import type { InferenceBackend, InferenceRequest, InferenceResponse } from '../src/inference/types';
import { PROMPTS, promptDef } from '../src/inference/prompts';
import { HintStore, HINT_HEADER, makeHint } from '../src/router/hint';
import { createSelfCheckRouter, DEFAULT_RISK } from '../src/router/self_check';
import { createHintRouter } from '../src/router/self_check_hint';
import { FakeBackend, fakePhoto } from './helpers/fake-backend';

const v = (item: 'crack' | 'drain' | 'passage', status: 'ok' | 'problem', note = 'a grey concrete wall with a thin dark line') =>
  ({ item, status, risk: status === 'ok' ? 'none' as const : DEFAULT_RISK[item], note });
const words = (s: string) => s.trim().split(/\s+/).length;

describe('makeHint', () => {
  it('null when the cloud agrees', () => {
    expect(makeHint(v('crack', 'problem'), v('crack', 'problem'))).toBeNull();
  });
  it('text when only the item or only the status differs', () => {
    expect(makeHint(v('crack', 'problem'), v('drain', 'problem'))).toContain('as drain (problem), not crack (problem)');
    expect(makeHint(v('crack', 'ok'), v('crack', 'problem'))).toContain('as crack (problem), not crack (ok)');
  });
  it('40 words or fewer even with a long note', () => {
    const long = v('crack', 'ok', Array.from({ length: 60 }, (_, i) => `word${i}`).join(' '));
    const h = makeHint(long, v('passage', 'problem')) as string;
    expect(words(h)).toBeLessThanOrEqual(40);
  });
});

describe('HintStore', () => {
  it('no duplicates, keeps the newest 3', () => {
    const s = new HintStore(false);
    expect(s.add('h1')).toBe(true);
    expect(s.add('h1')).toBe(false);
    s.add('h2'); s.add('h3'); s.add('h4');
    expect(s.list()).toEqual(['h2', 'h3', 'h4']);
    s.clear();
    expect(s.list()).toEqual([]);
  });
});

describe('prompt a with hints', () => {
  it('no hint: device prompt a is the original text', () => {
    expect(promptDef('a').text).toBe(PROMPTS.a.text);
  });
  it('hints are appended only to a', () => {
    const d = promptDef('a', '- x\n- y');
    expect(d.text).toBe(`${PROMPTS.a.text}${HINT_HEADER}- x\n- y`);
    expect(promptDef('b', '- x').text).toBe(PROMPTS.b.text);
  });
});

class Spy implements InferenceBackend {
  readonly id = 'fake' as const;
  seen: InferenceRequest[] = [];
  constructor(private inner: FakeBackend) {}
  status() { return this.inner.status(); }
  initDevice() { return this.inner.initDevice(); }
  run(req: InferenceRequest): Promise<InferenceResponse> { this.seen.push(req); return this.inner.run(req); }
}

describe('self_check_hint router', () => {
  const th = { risk_map: { ...DEFAULT_RISK }, items: { crack: { escalate: false }, drain: { escalate: false } } };
  it('a cloud flip on photo 1 adds one hint line to the device prompt a of photo 2, b stays plain', async () => {
    const base = createSelfCheckRouter({ thresholds: th, privacyDeviceCheck: false });
    const r = createHintRouter(base, new HintStore(false));
    const on = { mode: 'hybrid' as const, online: true, cloudEnabled: true };
    // 1장째: 기기 a drain ok, b crack problem -> 불일치 승급, 클라우드 crack problem(기기와 다름)
    const fb1 = new FakeBackend({
      'device:a': { item: 'drain', status: 'ok', note: 'a floor drain grate' },
      'device:b': { item: 'crack', status: 'problem' },
      'cloud_light:a': { item: 'crack', status: 'problem' },
      'cloud_strong:a': { item: 'crack', status: 'problem' },
    });
    const r1 = await r.judge(fakePhoto('p1'), new Spy(fb1), on);
    expect(r1.finalFrom).toBe('cloud');
    expect(r.store.list().length).toBe(1);
    expect(r1.steps.find((s) => s.target === 'device' && s.prompt === 'a')?.hintsUsed).toBe(0);
    // 2장째: 기기 a 요청 글에 힌트 1줄, b 는 글 없음
    const fb2 = new FakeBackend({ 'device:a': { item: 'crack', status: 'problem' }, 'device:b': { item: 'crack', status: 'problem' } });
    const spy = new Spy(fb2);
    const r2 = await r.judge(fakePhoto('p2'), spy, on);
    const a = spy.seen.find((q) => q.target === 'device' && q.prompt === 'a');
    const b = spy.seen.find((q) => q.target === 'device' && q.prompt === 'b');
    expect(a?.text?.split('\n').length).toBe(1);
    expect(a?.text).toContain('as crack (problem), not drain (ok)');
    expect(b?.text).toBeUndefined();
    expect(r2.steps.find((s) => s.target === 'device' && s.prompt === 'a')?.hintsUsed).toBe(1);
  });
});
