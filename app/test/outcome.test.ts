// 11-16: 막다른 길 없애기(L4). 기기 모델이 없고 클라우드가 꺼진 노트북, 무료 한도에 걸린 예시 사진, 클라우드 상태에 맞는 배너 문구.
import { describe, expect, it } from 'vitest';
import type { BackendStatus, RouterOptions } from '../src/inference/types';
import { createSelfCheckRouter, DEFAULT_RISK, type Thresholds } from '../src/router/self_check';
import { cloudConfigured, cloudLimitHit, stuckWithoutDevice, waitingOnCloudSwitch } from '../src/router/outcome';
import { bannerKeys } from '../src/ui/banner';
import { FakeBackend, fakePhoto } from './helpers/fake-backend';

const th: Thresholds = { risk_map: { ...DEFAULT_RISK }, items: { drain: { escalate: false }, crack: { escalate: false } } };
const router = createSelfCheckRouter({ thresholds: th, now: () => '2026-11-16T00:00:00.000Z' });
const OFF: RouterOptions = { mode: 'hybrid', online: true, cloudEnabled: false };
const ON: RouterOptions = { mode: 'hybrid', online: true, cloudEnabled: true };
const st = (p: Partial<BackendStatus>): BackendStatus => ({
  firebaseConfigured: true, appCheck: 'recaptcha_enterprise', online: true, device: 'unavailable', cloudEnabled: false,
  models: { device: '', cloudLight: 'l', cloudStrong: 's' }, ...p,
});

describe('기기 모델 없음 + 클라우드 꺼짐', () => {
  it('판정 없이 기다리는 줄로 끝나고, 그 줄은 이 사진만 클라우드로 보낼 수 있다', async () => {
    const be = new FakeBackend({ 'cloud_light:a': { item: 'drain', status: 'problem' } }, { device: 'unavailable' });
    const r = await router.judge(fakePhoto(), be, OFF);
    expect(r.final).toBeNull();
    expect(r.pending).toBe('needs_device_model');
    expect(be.calls.length).toBe(0);
    expect(waitingOnCloudSwitch(r)).toBe(true);
    expect(stuckWithoutDevice(r)).toBe(true);
    // 버튼(cloudOnce)은 같은 사진을 클라우드 허용으로 다시 판정한다: 가벼운 모델 한 번
    const r2 = await router.judge(fakePhoto(), be, ON);
    expect(r2.final?.item).toBe('drain');
    expect(r2.cloudCalls).toBe(1);
    expect(r2.steps[0].reason).toBe('no_device_model');
    expect(waitingOnCloudSwitch(r2)).toBe(false);
  });
  it('기기 판정은 있고 승급만 클라우드 스위치를 기다리면 버튼은 보이되 막다른 길 안내는 없다', async () => {
    const be = new FakeBackend({ 'device:a': { item: 'exit_sign', status: 'problem' } });
    const r = await router.judge(fakePhoto(), be, OFF);
    expect(r.final?.item).toBe('exit_sign');
    expect(r.pending).toBe('needs_network');
    expect(waitingOnCloudSwitch(r)).toBe(true);
    expect(stuckWithoutDevice(r)).toBe(false);
  });
  it('오프라인 대기는 클라우드 스위치 문제가 아니다', async () => {
    const be = new FakeBackend({}, { device: 'unavailable' });
    const r = await router.judge(fakePhoto(), be, { mode: 'hybrid', online: false, cloudEnabled: true });
    expect(r.pending).toBe('needs_network');
    expect(waitingOnCloudSwitch(r)).toBe(false);
  });
});

describe('무료 한도(429)', () => {
  it('가벼운 모델이 429 면 끝나지 못한 줄이고 심사용 모드로 안내한다', async () => {
    const be = new FakeBackend({ 'cloud_light:a': { error: '429 RESOURCE_EXHAUSTED: quota exceeded' } }, { device: 'unavailable' });
    const r = await router.judge(fakePhoto(), be, ON);
    expect(r.final).toBeNull();
    expect(cloudLimitHit(r)).toBe(true);
  });
  it('끝난 줄과 다른 오류는 한도 안내를 안 띄운다', async () => {
    const be = new FakeBackend({ 'cloud_light:a': [{ item: 'crack', status: 'problem' }, { error: 'network down' }] }, { device: 'unavailable' });
    expect(cloudLimitHit(await router.judge(fakePhoto(), be, ON))).toBe(false);
    expect(cloudLimitHit(await router.judge(fakePhoto(), be, ON))).toBe(false);
    expect(cloudLimitHit(null)).toBe(false);
  });
});

describe('클라우드를 부를 수 있는 빌드', () => {
  it('설정과 App Check 가 있어야 한다(스위치와 무관)', () => {
    expect(cloudConfigured(st({}))).toBe(true);
    expect(cloudConfigured(st({ appCheck: 'off' }))).toBe(false);
    expect(cloudConfigured(st({ firebaseConfigured: false }))).toBe(false);
    expect(cloudConfigured(null)).toBe(false);
  });
});

describe('배너 문구는 클라우드 상태와 맞는다', () => {
  const base = { firebaseConfigured: true, appCheck: 'recaptcha_enterprise' as const, online: true, downloadPct: null };
  it('기기 모델 없음 + 클라우드 켜짐: 결과는 클라우드가 낸다는 원래 문구', () => {
    expect(bannerKeys({ ...base, status: st({ device: 'unavailable' }), cloudOn: true })[0]).toBe('banner.unavailable');
    expect(bannerKeys({ ...base, status: st({ device: 'no_api' }), cloudOn: true })[0]).toBe('banner.noApi');
  });
  it('기기 모델 없음 + 클라우드 꺼짐: 사진이 기다린다는 문구, 클라우드 꺼짐 칩은 겹치지 않음', () => {
    const k = bannerKeys({ ...base, status: st({ device: 'unavailable' }), cloudOn: false });
    expect(k[0]).toBe('banner.unavailableCloudOff');
    expect(k).not.toContain('banner.cloudOff');
    expect(bannerKeys({ ...base, status: st({ device: 'no_api' }), cloudOn: false })[0]).toBe('banner.noApiCloudOff');
    expect(bannerKeys({ ...base, status: st({ device: 'downloading' }), cloudOn: false })[0]).toBe('banner.downloadingCloudOff');
  });
  it('기기 모델 있음 + 클라우드 꺼짐: 클라우드 꺼짐 칩만', () => {
    expect(bannerKeys({ ...base, status: st({ device: 'available' }), cloudOn: false })).toEqual(['banner.cloudOff']);
  });
});
