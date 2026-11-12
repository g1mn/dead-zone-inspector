import { describe, expect, it } from 'vitest';
import { simpleRouter } from '../src/router/simple';
import { FakeBackend, fakePhoto } from './helpers/fake-backend';

const on = { mode: 'hybrid' as const, online: true, cloudEnabled: true };

describe('simple router (FB08)', () => {
  it('device available: device first, no cloud', async () => {
    const b = new FakeBackend({ 'device:a': { item: 'crack', status: 'problem', risk: 'medium' } });
    const r = await simpleRouter.judge(fakePhoto(), b, on);
    expect(r.finalFrom).toBe('device');
    expect(r.steps.map((s) => s.reason)).toEqual(['device_first']);
    expect([r.cloudCalls, r.bytesOutImage, r.offlineComplete]).toEqual([0, 0, true]);
  });
  it('no device model: cloud light with the photo bytes', async () => {
    const b = new FakeBackend({ 'cloud_light:a': { item: 'drain', status: 'ok' } }, { device: 'downloadable' });
    const r = await simpleRouter.judge(fakePhoto('p', 1234), b, on);
    expect(r.steps.map((s) => s.reason)).toEqual(['no_device_model']);
    expect([r.cloudCalls, r.bytesOutImage, r.offlineComplete, r.finalFrom]).toEqual([1, 1234, false, 'cloud']);
  });
  it('offline and no device: queued', async () => {
    const b = new FakeBackend({}, { device: 'unavailable' });
    const r = await simpleRouter.judge(fakePhoto(), b, { ...on, online: false });
    expect([r.pending, r.final, r.steps[0].reason, r.cloudCalls]).toEqual(['needs_network', null, 'offline_queued', 0]);
  });
  it('cloud off and no device: queued with cloud_off', async () => {
    const b = new FakeBackend({}, { device: 'unavailable' });
    const r = await simpleRouter.judge(fakePhoto(), b, { ...on, cloudEnabled: false });
    expect([r.pending, r.steps[0].reason]).toEqual(['needs_network', 'cloud_off']);
  });
  it('device_only without device: needs_device_model', async () => {
    const b = new FakeBackend({}, { device: 'downloadable' });
    const r = await simpleRouter.judge(fakePhoto(), b, { ...on, mode: 'device_only' });
    expect([r.pending, r.steps.length, b.calls.length]).toEqual(['needs_device_model', 0, 0]);
  });
  it('cloud_only: cloud light', async () => {
    const b = new FakeBackend({ 'cloud_light:a': { item: 'passage', status: 'problem', risk: 'high' } });
    const r = await simpleRouter.judge(fakePhoto('p', 500), b, { ...on, mode: 'cloud_only' });
    expect([r.steps[0].reason, r.cloudCalls, r.bytesOutImage, b.count('device')]).toEqual(['mode_cloud_only', 1, 500, 0]);
  });
  it('device error: one cloud fallback', async () => {
    const b = new FakeBackend({ 'device:a': { error: 'boom' }, 'cloud_light:a': { item: 'crack', status: 'ok' } });
    const r = await simpleRouter.judge(fakePhoto(), b, on);
    expect(r.steps.map((s) => s.reason)).toEqual(['device_first', 'error_fallback']);
    expect([r.cloudCalls, r.finalFrom, r.offlineComplete]).toEqual([1, 'cloud', false]);
  });
});
