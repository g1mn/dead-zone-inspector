// FB09 측정 페이지 API 시험(DOM 없이). 조건별 모드, 지연, 기록 기기 백엔드 바꾸기.
import { describe, expect, it } from 'vitest';
import type { PhotoInput } from '../src/inference/types';
import { createBenchApi, MODE_OF } from '../src/bench/bench-api';
import { createSelfCheckRouter, DEFAULT_RISK } from '../src/router/self_check';
import { FakeBackend, fakePhoto } from './helpers/fake-backend';

const REC = {
  schema: 'dzi-device-record/1', machine: 'rec-machine', recorded_at: 'x', source: 'unit', model: 'gemini-nano (chrome)',
  photos: { q1: { a: { raw: '{"item":"crack","status":"problem","risk":"medium","note":"c"}', latency_ms: 1234, error: null },
    b: { raw: '{"note":"c","item":"crack","status":"problem","risk":"medium"}', latency_ms: 1000, error: null } } },
};

function setup() {
  const live = new FakeBackend({
    'device:a': { item: 'drain', status: 'ok' }, 'device:b': { item: 'drain', status: 'ok' },
    'cloud_light:a': { item: 'drain', status: 'ok' },
  });
  let t = 0;
  let cloud: { enabled?: boolean; minIntervalMs?: number } = {};
  const api = createBenchApi({
    backend: () => live,
    router: createSelfCheckRouter({ thresholds: { risk_map: DEFAULT_RISK, items: { drain: { escalate: false }, crack: { escalate: false } } } }),
    prepare: async (_blob, name): Promise<PhotoInput> => ({ ...fakePhoto(name.replace(/\.[^.]+$/, ''), 2048) }),
    setCloud: (c) => { cloud = c; },
    fetchFn: async (u: string) => {
      if (u.endsWith('.json')) return new Response(JSON.stringify(REC), { status: 200 });
      if (u.includes('missing')) return new Response('', { status: 404 });
      return new Response(new Uint8Array(10), { status: 200 });
    },
    clock: () => (t += 50),
  });
  return { api, live, cloudCfg: () => cloud };
}

describe('bench api', () => {
  it('조건 이름과 라우터 모드', () => {
    expect(MODE_OF).toEqual({ device: 'device_only', cloud: 'cloud_only', router: 'hybrid', router_hint: 'hybrid' });
  });

  it('load -> judge 세 조건', async () => {
    const { api, live } = setup();
    const meta = await api.load('q1', '/bench-data/q1.jpg');
    expect(meta).toMatchObject({ id: 'q1', bytes: 2048 });
    const d = await api.judge('q1', { condition: 'device', online: true });
    expect(d.opts.mode).toBe('device_only');
    expect(d.result.cloudCalls).toBe(0);
    expect(d.wallMs).toBe(50);
    const c = await api.judge('q1', { condition: 'cloud', online: true });
    expect(c.result.bytesOutImage).toBe(2048);
    const r = await api.judge('q1', { condition: 'router', online: false });
    expect(r.opts).toMatchObject({ mode: 'hybrid', online: false, cloudEnabled: true });
    expect(r.router).toBe('self_check');
    expect(live.count('device', 'a')).toBe(2);
  });

  it('없는 사진·로드 안 한 사진은 오류', async () => {
    const { api } = setup();
    await expect(api.load('missing', '/bench-data/missing.jpg')).rejects.toThrow(/404/);
    await expect(api.judge('zzz', { condition: 'router' })).rejects.toThrow(/not loaded/);
  });

  it('configure: 기록 기기 백엔드로 바꾸고, 클라우드 설정은 앱에 넘김', async () => {
    const { api, live, cloudCfg } = setup();
    const out = await api.configure({ deviceRecordUrl: '/bench-data/device-record.json', cloudEnabled: true, cloudMinIntervalMs: 6000 });
    expect(out.deviceRecord).toBe('unit (rec-machine)');
    expect(cloudCfg()).toEqual({ enabled: true, minIntervalMs: 6000 });
    expect((await api.status()).backend).toBe('replay');
    await api.load('q1', '/bench-data/q1.jpg');
    const r = await api.judge('q1', { condition: 'router', online: true });
    expect(r.result.steps[0].latencyMs).toBe(1234);
    expect(r.result.finalFrom).toBe('device');
    expect(live.count('device')).toBe(0);
    await api.configure({ deviceRecordUrl: null });
    expect((await api.status()).backend).toBe('fake');
  });
});
