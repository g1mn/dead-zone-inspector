// FB09 기록 기기 백엔드 시험: 기록에서 읽기, 없는 것은 not_recorded, 클라우드는 안쪽 백엔드로, 라우터와 같이.
import { describe, expect, it } from 'vitest';
import { parseDeviceRecord, RecordedDeviceBackend, verdictFromRaw, type DeviceRecord } from '../src/inference/recorded';
import { createSelfCheckRouter, DEFAULT_RISK } from '../src/router/self_check';
import { FakeBackend, fakePhoto } from './helpers/fake-backend';

const REC: DeviceRecord = {
  schema: 'dzi-device-record/1', machine: 'test machine', recorded_at: '2026-11-12 00:20 KST', source: 'unit', model: 'gemini-nano (chrome)',
  photos: {
    p1: {
      a: { raw: '{"item":"passage","status":"problem","risk":"high","note":"Boxes block the corridor"}', latency_ms: 9000, error: null },
      b: { raw: '{"note":"Boxes","item":"passage","status":"problem","risk":"high"}', latency_ms: 9100, error: null },
      privacy: { raw: '{"person": false, "plate": false}', latency_ms: 5100, error: null },
    },
    p2: { a: { raw: null, latency_ms: null, error: 'UnknownError: kErrorUnknown' } },
  },
};

describe('parseDeviceRecord', () => {
  it('맞는 기록은 통과, 틀린 기록은 이유와 함께 실패', () => {
    expect(parseDeviceRecord(JSON.parse(JSON.stringify(REC))).machine).toBe('test machine');
    expect(() => parseDeviceRecord({ ...REC, schema: 'x' })).toThrow(/schema/);
    expect(() => parseDeviceRecord({ ...REC, photos: { p: { a: { raw: 1, latency_ms: null, error: null } } } })).toThrow(/raw/);
  });
});

describe('verdictFromRaw', () => {
  it('enum 밖은 null, ok 면 risk none', () => {
    expect(verdictFromRaw('{"item":"crack","status":"ok","risk":"high","note":"x"}')?.risk).toBe('none');
    expect(verdictFromRaw('{"item":"roof","status":"ok","risk":"none","note":"x"}')).toBeNull();
    expect(verdictFromRaw('broken')).toBeNull();
  });
});

describe('RecordedDeviceBackend', () => {
  it('기기 요청은 기록에서, 지연은 기록값, 나간 바이트 0', async () => {
    const be = new RecordedDeviceBackend(REC, null);
    const r = await be.run({ target: 'device', prompt: 'a', photo: fakePhoto('p1') });
    expect(r).toMatchObject({ ranOn: 'device', latencyMs: 9000, bytesOutImage: 0, error: null });
    expect(r.verdict?.item).toBe('passage');
    expect(r.model).toContain('recorded on test machine');
    const pv = await be.run({ target: 'device', prompt: 'privacy', photo: fakePhoto('p1') });
    expect(pv.verdict).toBeNull();
    expect(pv.error).toBeNull();
    expect((await be.run({ target: 'device', prompt: 'b', photo: fakePhoto('nope') })).error).toBe('not_recorded');
    expect((await be.run({ target: 'device', prompt: 'a', photo: fakePhoto('p2') })).error).toContain('kErrorUnknown');
    expect((await be.run({ target: 'cloud_light', prompt: 'a', photo: fakePhoto('p1') })).error).toBe('no_cloud_backend');
    expect((await be.status()).device).toBe('available');
  });

  it('라우터와 같이: 기기 단계는 기록, 클라우드 단계는 안쪽 백엔드', async () => {
    const cloud = new FakeBackend({ 'cloud_light:a': { item: 'passage', status: 'problem' } }, { device: 'unavailable' });
    const be = new RecordedDeviceBackend(REC, cloud);
    const rt = createSelfCheckRouter({ thresholds: { risk_map: DEFAULT_RISK, items: {} } });
    const r = await rt.judge(fakePhoto('p1', 900), be, { mode: 'hybrid', online: true, cloudEnabled: true });
    expect(r.steps.map((s) => `${s.target}:${s.prompt}`)).toEqual(['device:a', 'device:privacy', 'cloud_light:a']);
    expect(r.steps[0].latencyMs).toBe(9000);
    expect(r.bytesOutImage).toBe(900);
    expect(cloud.count('device')).toBe(0);
  });
});
