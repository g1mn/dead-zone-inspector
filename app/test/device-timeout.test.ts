// 11-16 L3: 기기 호출 시간 제한. FB11(11-12)에서 기기 호출 하나가 20분 넘게 답하지 않았다. 앱은 90초에 끊고 b 로 다시 묻지 않는다.
import { afterEach, describe, expect, it, vi } from 'vitest';
import { withTimeout } from '../src/inference/common';
import { createSelfCheckRouter, DEFAULT_RISK, type Thresholds } from '../src/router/self_check';
import { FakeBackend, fakePhoto } from './helpers/fake-backend';

const captured: Array<{ mode: string; promptOptions?: { signal?: AbortSignal } }> = [];
vi.mock('firebase/ai', () => ({
  InferenceMode: { ONLY_ON_DEVICE: 'only_on_device', ONLY_IN_CLOUD: 'only_in_cloud' },
  getGenerativeModel: (_ai: unknown, p: { mode: string; onDeviceParams?: { promptOptions?: { signal?: AbortSignal } } }) => {
    const rec = { mode: p.mode, promptOptions: p.onDeviceParams?.promptOptions };
    captured.push(rec);
    return { generateContent: () => new Promise(() => { /* 멈춘 기기 호출: 답하지 않는다 */ }) };
  },
}));

afterEach(() => { vi.useRealTimers(); captured.splice(0); });

describe('withTimeout', () => {
  it('시간 안에 끝나면 그 값', async () => {
    vi.useFakeTimers();
    const p = withTimeout(Promise.resolve(7), 1000, () => -1);
    await expect(p).resolves.toBe(7);
  });
  it('시간을 넘기면 onTimeout 값, 뒤늦게 끝나도 바뀌지 않는다', async () => {
    vi.useFakeTimers();
    let late: (v: number) => void = () => undefined;
    const p = withTimeout(new Promise<number>((r) => { late = r; }), 1000, () => -1);
    await vi.advanceTimersByTimeAsync(1000);
    late(5);
    await expect(p).resolves.toBe(-1);
  });
  it('0 이하면 끊지 않는다', async () => {
    const p = withTimeout(Promise.resolve('x'), 0, () => 'timeout');
    await expect(p).resolves.toBe('x');
  });
});

describe('FirebaseHybridBackend 기기 호출 시간 제한', () => {
  it('멈춘 기기 호출은 제한 시간에 device_timeout 으로 끝나고 Prompt API 호출을 abort 한다', async () => {
    vi.useFakeTimers();
    const { FirebaseHybridBackend } = await import('../src/inference/firebase-hybrid');
    const be = new FirebaseHybridBackend({} as never, 'debug', () => ({ cloudOn: false, cloudLight: 'l', cloudStrong: 's', cloudMinIntervalMs: 0, deviceTimeoutMs: 90000 }));
    const p = be.run({ target: 'device', prompt: 'a', photo: fakePhoto() });
    await vi.advanceTimersByTimeAsync(89999);
    let settled = false;
    void p.then(() => { settled = true; });
    await Promise.resolve();
    expect(settled).toBe(false);
    await vi.advanceTimersByTimeAsync(1);
    const r = await p;
    expect(r.error).toBe('device_timeout');
    expect(r.ranOn).toBe('device');
    expect(r.verdict).toBeNull();
    expect(r.bytesOutImage + r.bytesOutText).toBe(0);
    const dev = captured.find((c) => c.mode === 'only_on_device');
    expect(dev?.promptOptions?.signal?.aborted).toBe(true);
  });
});

describe('라우터: device_timeout 이면 b 로 다시 묻지 않는다', () => {
  const th: Thresholds = { risk_map: { ...DEFAULT_RISK }, items: { drain: { escalate: false } } };
  const router = createSelfCheckRouter({ thresholds: th, now: () => '2026-11-16T00:00:00.000Z' });
  it('클라우드 켜짐: 바로 가벼운 모델(error_fallback)', async () => {
    const be = new FakeBackend({ 'device:a': { error: 'device_timeout' }, 'device:b': { item: 'drain', status: 'ok' }, 'cloud_light:a': { item: 'drain', status: 'problem' } });
    const r = await router.judge(fakePhoto(), be, { mode: 'hybrid', online: true, cloudEnabled: true });
    expect(be.count('device', 'b')).toBe(0);
    expect(r.final?.item).toBe('drain');
    expect(r.finalFrom).toBe('cloud');
    expect(r.steps.map((s) => s.reason)).toEqual(['device_first', 'error_fallback']);
  });
  it('클라우드 꺼짐: 대기로', async () => {
    const be = new FakeBackend({ 'device:a': { error: 'device_timeout' } });
    const r = await router.judge(fakePhoto(), be, { mode: 'hybrid', online: true, cloudEnabled: false });
    expect(be.count('device', 'b')).toBe(0);
    expect(r.final).toBeNull();
    expect(r.pending).toBe('needs_network');
  });
  it('다른 기기 오류는 예전처럼 b 로 한 번 더', async () => {
    const be = new FakeBackend({ 'device:a': { error: 'parse' }, 'device:b': { item: 'drain', status: 'ok' }, 'device:privacy': { privacy: { person: false, plate: false } } });
    await router.judge(fakePhoto(), be, { mode: 'hybrid', online: true, cloudEnabled: false });
    expect(be.count('device', 'b')).toBe(1);
  });
});
