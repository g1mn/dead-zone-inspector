// FB09 승급 라우터 self_check 시험(spec/fb09-plan.md 1.6 표). 가짜 백엔드, 고정 입력, 임계는 시험 안에서 만든 객체.
import { describe, expect, it } from 'vitest';
import type { ItemCode, RouterOptions } from '../src/inference/types';
import { createSelfCheckRouter, DEFAULT_RISK, escalateItem, keepDeviceOnStrongFail, type Thresholds } from '../src/router/self_check';
import shipped from '../src/router/thresholds.json';
import { FakeBackend, fakePhoto, type Ans } from './helpers/fake-backend';

const ON: RouterOptions = { mode: 'hybrid', online: true, cloudEnabled: true };
const TRUSTED: ItemCode[] = ['water_leak', 'crack', 'drain', 'passage', 'fire_door', 'extinguisher_access', 'exit_sign', 'extinguisher_gauge'];

function th(escalate: ItemCode[] = [], drop: ItemCode[] = []): Thresholds {
  const items: Thresholds['items'] = {};
  for (const c of TRUSTED) if (!drop.includes(c)) items[c] = { escalate: escalate.includes(c) };
  return { risk_map: { ...DEFAULT_RISK }, items };
}
const router = (t: Thresholds = th()) => createSelfCheckRouter({ thresholds: t, now: () => '2026-11-12T00:00:00.000Z' });
const NO_PRIV: Ans = { privacy: { person: false, plate: false } };

describe('self_check: 기기 확정', () => {
  it('1 a·b 같음, 믿는 항목 -> 기기 확정, 클라우드 0', async () => {
    const be = new FakeBackend({ 'device:a': { item: 'drain', status: 'ok' }, 'device:b': { item: 'drain', status: 'ok' } });
    const r = await router().judge(fakePhoto(), be, ON);
    expect(r.final?.item).toBe('drain');
    expect(r.finalFrom).toBe('device');
    expect(r.offlineComplete).toBe(true);
    expect(r.cloudCalls).toBe(0);
    expect(r.bytesOutImage + r.bytesOutText).toBe(0);
    expect(be.count('device', 'b')).toBe(1);
    expect(r.steps.map((s) => s.reason)).toEqual(['device_first', 'device_first']);
    expect(r.pending).toBe('none');
  });
});

describe('self_check: 승급 3조건', () => {
  it('2 조건1 mismatch: a drain ok, b crack problem -> 사진 올림', async () => {
    const be = new FakeBackend({
      'device:a': { item: 'drain', status: 'ok' }, 'device:b': { item: 'crack', status: 'problem' },
      'device:privacy': NO_PRIV, 'cloud_light:a': { item: 'drain', status: 'ok' },
    });
    const p = fakePhoto('p2', 1234);
    const r = await router().judge(p, be, ON);
    const cloud = r.steps.filter((s) => s.target === 'cloud_light');
    expect(cloud).toHaveLength(1);
    expect(cloud[0].reason).toBe('mismatch');
    expect(cloud[0].reasons).toEqual(['mismatch']);
    expect(cloud[0].prompt).toBe('a');
    expect(r.bytesOutImage).toBe(1234);
    expect(r.bytesOutText).toBe(0);
    expect(r.finalFrom).toBe('cloud');
    expect(r.offlineComplete).toBe(false);
  });

  it('3 조건2 high_risk: passage problem -> b 안 묻고 승급', async () => {
    const be = new FakeBackend({
      'device:a': { item: 'passage', status: 'problem' }, 'device:privacy': NO_PRIV,
      'cloud_light:a': { item: 'passage', status: 'problem' },
    });
    const r = await router().judge(fakePhoto(), be, ON);
    expect(be.count('device', 'b')).toBe(0);
    const c = r.steps.find((s) => s.target === 'cloud_light');
    expect(c?.reasons).toEqual(['high_risk']);
    expect(r.cloudCalls).toBe(1);
  });

  it('4 조건3 low_item_accuracy: water_leak 이 임계 미달이면 승급', async () => {
    const be = new FakeBackend({
      'device:a': { item: 'water_leak', status: 'problem', risk: 'low' }, 'device:privacy': NO_PRIV,
      'cloud_light:a': { item: 'water_leak', status: 'problem' },
    });
    const r = await router(th(['water_leak'])).judge(fakePhoto(), be, ON);
    expect(be.count('device', 'b')).toBe(0);
    expect(r.steps.find((s) => s.target === 'cloud_light')?.reasons).toEqual(['low_item_accuracy']);
  });

  it('5 조건2+3 이유 둘 다 기록', async () => {
    const be = new FakeBackend({
      'device:a': { item: 'exit_sign', status: 'problem' }, 'device:privacy': NO_PRIV,
      'cloud_light:a': { item: 'exit_sign', status: 'problem' },
    });
    const r = await router(th(['exit_sign'])).judge(fakePhoto(), be, ON);
    const c = r.steps.find((s) => s.target === 'cloud_light');
    expect(c?.reason).toBe('high_risk');
    expect(c?.reasons).toEqual(['high_risk', 'low_item_accuracy']);
  });
});

describe('self_check: 글 설명만 승급(사람·번호판)', () => {
  it('6 소견에 차량 단어 -> text_only, 사진 0바이트, 기기 privacy 안 물음', async () => {
    const note = 'Water stain on the wall behind a car parked by the wall';
    const be = new FakeBackend({
      'device:a': { item: 'water_leak', status: 'problem', note },
      'cloud_light:text_only': { item: 'water_leak', status: 'problem' },
    });
    const p = fakePhoto();
    const r = await router(th(['water_leak'])).judge(p, be, ON);
    const c = r.steps.find((s) => s.target === 'cloud_light');
    expect(c?.prompt).toBe('text_only');
    expect(c?.reason).toBe('privacy_text_only');
    expect(c?.reasons).toEqual(['low_item_accuracy', 'privacy_text_only']);
    expect(r.bytesOutImage).toBe(0);
    expect(r.bytesOutText).toBe(new TextEncoder().encode(note).length);
    expect(be.count('device', 'privacy')).toBe(0);
    expect(be.calls.find((q) => q.target === 'cloud_light')?.photo).toBeUndefined();
    expect(p.privacyFlag).toBe(true);
  });

  it('7 글 검사 통과, 기기 privacy plate true -> text_only', async () => {
    const be = new FakeBackend({
      'device:a': { item: 'water_leak', status: 'problem', note: 'Damp patch on the ceiling' },
      'device:privacy': { privacy: { person: false, plate: true } },
      'cloud_light:text_only': { item: 'water_leak', status: 'problem' },
    });
    const r = await router(th(['water_leak'])).judge(fakePhoto(), be, ON);
    expect(be.count('device', 'privacy')).toBe(1);
    expect(r.steps.find((s) => s.target === 'cloud_light')?.prompt).toBe('text_only');
    expect(r.bytesOutImage).toBe(0);
    expect(r.bytesOutText).toBe(new TextEncoder().encode('Damp patch on the ceiling').length);
  });

  it('7b 기기 privacy 응답이 깨지면 사진을 보내지 않는다', async () => {
    const be = new FakeBackend({
      'device:a': { item: 'passage', status: 'problem', note: 'Boxes in the corridor' },
      'device:privacy': { raw: 'not json' },
      'cloud_light:text_only': { item: 'passage', status: 'problem' },
    });
    const r = await router().judge(fakePhoto(), be, ON);
    expect(r.steps.find((s) => s.target === 'cloud_light')?.prompt).toBe('text_only');
    expect(r.bytesOutImage).toBe(0);
  });

  it('7c privacyDeviceCheck false 면 기기 privacy 를 묻지 않는다', async () => {
    const be = new FakeBackend({
      'device:a': { item: 'passage', status: 'problem', note: 'Boxes in the corridor' },
      'cloud_light:a': { item: 'passage', status: 'problem' },
    });
    const r = await createSelfCheckRouter({ thresholds: th(), privacyDeviceCheck: false }).judge(fakePhoto('p', 77), be, ON);
    expect(be.count('device', 'privacy')).toBe(0);
    expect(r.bytesOutImage).toBe(77);
  });
});

describe('self_check: 클라우드 단계', () => {
  it('8 가벼운 모델과 기기가 갈리면 강한 모델', async () => {
    const be = new FakeBackend({
      'device:a': { item: 'passage', status: 'problem' }, 'device:privacy': NO_PRIV,
      'cloud_light:a': { item: 'crack', status: 'problem' }, 'cloud_strong:a': { item: 'passage', status: 'ok' },
    });
    const r = await router().judge(fakePhoto(), be, ON);
    const s = r.steps.find((x) => x.target === 'cloud_strong');
    expect(s?.reason).toBe('second_opinion_split');
    expect(r.final).toMatchObject({ item: 'passage', status: 'ok', risk: 'none' });
    expect(r.cloudCalls).toBe(2);
  });

  it('8b 강한 모델이 실패하면 가벼운 모델 판정', async () => {
    const be = new FakeBackend({
      'device:a': { item: 'passage', status: 'problem' }, 'device:privacy': NO_PRIV,
      'cloud_light:a': { item: 'crack', status: 'problem' }, 'cloud_strong:a': { error: '429' },
    });
    const r = await router().judge(fakePhoto(), be, ON);
    expect(r.final?.item).toBe('crack');
    expect(r.pending).toBe('none');
    expect(r.finalFrom).toBe('cloud');
    expect(r.humanCheck).toBeUndefined(); // 가벼운 모델도 '문제'라 기기 판정을 남길 이유가 없다
  });

  it('9 클라우드가 기기와 같으면 클라우드 판정으로 확정', async () => {
    const be = new FakeBackend({
      'device:a': { item: 'passage', status: 'problem' }, 'device:privacy': NO_PRIV,
      'cloud_light:a': { item: 'passage', status: 'problem' },
    });
    const r = await router().judge(fakePhoto(), be, ON);
    expect(r.finalFrom).toBe('cloud');
    expect(r.cloudCalls).toBe(1);
    expect(be.count('cloud_strong')).toBe(0);
  });

  it('10 오프라인: 기기 판정을 잠정으로, 대기', async () => {
    const be = new FakeBackend({ 'device:a': { item: 'passage', status: 'problem' } });
    const r = await router().judge(fakePhoto(), be, { ...ON, online: false });
    expect(r.final?.item).toBe('passage');
    expect(r.finalFrom).toBe('device');
    expect(r.pending).toBe('needs_network');
    expect(r.offlineComplete).toBe(false);
    expect(r.cloudCalls).toBe(0);
    const q = r.steps[r.steps.length - 1];
    expect(q).toMatchObject({ reason: 'offline_queued', ranOn: 'none', reasons: ['high_risk'] });
  });

  it('11 클라우드 꺼짐: 대기, 이유 cloud_off', async () => {
    const be = new FakeBackend({ 'device:a': { item: 'passage', status: 'problem' } });
    const r = await router().judge(fakePhoto(), be, { ...ON, cloudEnabled: false });
    expect(r.pending).toBe('needs_network');
    expect(r.steps[r.steps.length - 1].reason).toBe('cloud_off');
    expect(r.cloudCalls).toBe(0);
  });

  it('12 클라우드 429: 잠정, 대기, 나간 바이트는 셈', async () => {
    const be = new FakeBackend({
      'device:a': { item: 'passage', status: 'problem' }, 'device:privacy': NO_PRIV,
      'cloud_light:a': { error: '429 RESOURCE_EXHAUSTED' },
    });
    const r = await router().judge(fakePhoto('p', 500), be, ON);
    expect(r.final?.item).toBe('passage');
    expect(r.pending).toBe('needs_network');
    expect(r.cloudCalls).toBe(1);
    expect(r.bytesOutImage).toBe(500);
  });
});

// 11-20 보수적 판정(spec/fb-router-fix-1120.md): 강한 모델이 답하지 않으면 기기의 고위험 '문제'를 남기고 사람 확인 표시
describe('self_check: 강한 모델 실패(11-20)', () => {
  const S_FAILS: Array<[string, Ans]> = [
    ['503', { error: 'FirebaseError: [503 Service Unavailable] The model is overloaded' }],
    ['시간 초과', { error: 'AbortError: cloud request timed out' }],
    ['500', { error: 'FirebaseError: [500 Internal Server Error]' }],
    ['429', { error: '429 RESOURCE_EXHAUSTED' }],
    ['던짐', { throws: 'network down' }],
    ['형식 오류', { raw: 'not json' }],
  ];

  for (const [name, fail] of S_FAILS) {
    it(`21 ${name}: 기기 passage 문제(high), 가벼운 모델 정상 -> 기기 판정 유지, 사람 확인`, async () => {
      const be = new FakeBackend({
        'device:a': { item: 'passage', status: 'problem' }, 'device:privacy': NO_PRIV,
        'cloud_light:a': { item: 'passage', status: 'ok' }, 'cloud_strong:a': fail,
      });
      const r = await router().judge(fakePhoto('p21', 400), be, ON);
      expect(r.final).toMatchObject({ item: 'passage', status: 'problem', risk: 'high' });
      expect(r.finalFrom).toBe('device');
      expect(r.humanCheck).toBe('strong_failed_kept_device');
      expect(r.pending).toBe('none');
      expect(r.offlineComplete).toBe(false);
      // 던짐은 Trail 이 ranOn none·0바이트로 적는다(응답이 없어 나간 것을 셀 수 없음). 나머지는 가벼운 모델·강한 모델에 같은 사진
      const thrown = 'throws' in fail;
      expect(r.cloudCalls).toBe(thrown ? 1 : 2);
      expect(r.bytesOutImage).toBe(thrown ? 400 : 800);
      expect(r.steps.map((x) => `${x.target}:${x.reason}`)).toEqual([
        'device:device_first', 'device:high_risk', 'cloud_light:high_risk', 'cloud_strong:second_opinion_split',
      ]);
      expect(r.steps[3].verdict).toBeNull();
    });
  }

  it('22 항목이 달라도 같은 규칙: 기기 fire_door 문제, 가벼운 모델 exit_sign 정상 -> 기기 fire_door', async () => {
    const be = new FakeBackend({
      'device:a': { item: 'fire_door', status: 'problem' }, 'device:privacy': NO_PRIV,
      'cloud_light:a': { item: 'exit_sign', status: 'ok' }, 'cloud_strong:a': { error: '503' },
    });
    const r = await router().judge(fakePhoto(), be, ON);
    expect(r.final).toMatchObject({ item: 'fire_door', status: 'problem', risk: 'high' });
    expect(r.humanCheck).toBe('strong_failed_kept_device');
  });

  it('23 기기 문제가 고위험이 아니면(drain medium) 가벼운 모델 정상 판정', async () => {
    const be = new FakeBackend({
      'device:a': { item: 'drain', status: 'problem' }, 'device:privacy': NO_PRIV,
      'cloud_light:a': { item: 'drain', status: 'ok' }, 'cloud_strong:a': { error: '503' },
    });
    const r = await router(th(['drain'])).judge(fakePhoto(), be, ON);
    expect(r.final).toMatchObject({ item: 'drain', status: 'ok', risk: 'none' });
    expect(r.finalFrom).toBe('cloud');
    expect(r.humanCheck).toBeUndefined();
  });

  it('24 기기 정상, 가벼운 모델 문제 -> 가벼운 모델 판정(이미 문제라 바꾸지 않음)', async () => {
    const be = new FakeBackend({
      'device:a': { item: 'exit_sign', status: 'ok' }, 'device:privacy': NO_PRIV,
      'cloud_light:a': { item: 'exit_sign', status: 'problem' }, 'cloud_strong:a': { error: '503' },
    });
    const r = await router(th(['exit_sign'])).judge(fakePhoto(), be, ON);
    expect(r.final).toMatchObject({ item: 'exit_sign', status: 'problem', risk: 'high' });
    expect(r.finalFrom).toBe('cloud');
    expect(r.humanCheck).toBeUndefined();
  });

  it('25 강한 모델이 답하면 규칙은 안 걸린다: 강한 모델 정상이면 정상', async () => {
    const be = new FakeBackend({
      'device:a': { item: 'passage', status: 'problem' }, 'device:privacy': NO_PRIV,
      'cloud_light:a': { item: 'passage', status: 'ok' }, 'cloud_strong:a': { item: 'passage', status: 'ok' },
    });
    const r = await router().judge(fakePhoto(), be, ON);
    expect(r.final).toMatchObject({ item: 'passage', status: 'ok' });
    expect(r.finalFrom).toBe('cloud');
    expect(r.humanCheck).toBeUndefined();
  });

  it('26 글 설명 승급(text_only)에서도 같은 규칙, 사진 0바이트', async () => {
    const note = 'Boxes stacked in front of the exit next to a parked car';
    const be = new FakeBackend({
      'device:a': { item: 'passage', status: 'problem', note },
      'cloud_light:text_only': { item: 'passage', status: 'ok' }, 'cloud_strong:text_only': { error: '503' },
    });
    const r = await router().judge(fakePhoto(), be, ON);
    expect(r.final).toMatchObject({ item: 'passage', status: 'problem' });
    expect(r.humanCheck).toBe('strong_failed_kept_device');
    expect(r.bytesOutImage).toBe(0);
    expect(r.steps.filter((x) => x.ranOn === 'cloud').map((x) => x.prompt)).toEqual(['text_only', 'text_only']);
  });

  it('27 오프라인 대기 뒤 resume 에서도 같은 규칙, 기기 단계는 다시 안 돌림', async () => {
    const be = new FakeBackend({
      'device:a': { item: 'extinguisher_access', status: 'problem' }, 'device:privacy': NO_PRIV,
      'cloud_light:a': { item: 'extinguisher_access', status: 'ok' }, 'cloud_strong:a': { error: 'AbortError: cloud request timed out' },
    });
    const rt = router();
    const p = fakePhoto();
    const first = await rt.judge(p, be, { ...ON, online: false });
    expect(first.humanCheck).toBeUndefined();
    const done = await rt.resume(first, p, be, ON);
    expect(be.count('device', 'a')).toBe(1);
    expect(done.final).toMatchObject({ item: 'extinguisher_access', status: 'problem', risk: 'high' });
    expect(done.finalFrom).toBe('device');
    expect(done.humanCheck).toBe('strong_failed_kept_device');
    expect(done.pending).toBe('none');
    expect(await rt.resume(done, p, be, ON)).toBe(done);
  });

  it('28 가벼운 모델이 실패하면 지금처럼 기기 잠정·대기(규칙과 무관)', async () => {
    const be = new FakeBackend({
      'device:a': { item: 'passage', status: 'problem' }, 'device:privacy': NO_PRIV,
      'cloud_light:a': { error: '503' },
    });
    const r = await router().judge(fakePhoto(), be, ON);
    expect(r.pending).toBe('needs_network');
    expect(r.humanCheck).toBeUndefined();
    expect(be.count('cloud_strong')).toBe(0);
  });

  it('29 keepDeviceOnStrongFail 표: 기기 고위험 문제이고 가벼운 모델 정상일 때만', () => {
    const v = (item: ItemCode, status: 'ok' | 'problem', risk: 'high' | 'medium' | 'low' | 'none') => ({ item, status, risk, note: '' });
    expect(keepDeviceOnStrongFail(v('passage', 'problem', 'high'), v('passage', 'ok', 'none'))).toBe(true);
    expect(keepDeviceOnStrongFail(v('passage', 'problem', 'high'), v('crack', 'ok', 'none'))).toBe(true);
    expect(keepDeviceOnStrongFail(v('passage', 'problem', 'high'), v('crack', 'problem', 'medium'))).toBe(false);
    expect(keepDeviceOnStrongFail(v('drain', 'problem', 'medium'), v('drain', 'ok', 'none'))).toBe(false);
    expect(keepDeviceOnStrongFail(v('water_leak', 'problem', 'low'), v('water_leak', 'ok', 'none'))).toBe(false);
    expect(keepDeviceOnStrongFail(v('passage', 'ok', 'none'), v('passage', 'ok', 'none'))).toBe(false);
  });
});

describe('self_check: 기기 없음·오류', () => {
  it('13 기기 없음, 연결됨 -> 클라우드 가벼운 모델', async () => {
    const be = new FakeBackend({ 'cloud_light:a': { item: 'crack', status: 'problem' } }, { device: 'downloadable' });
    const r = await router().judge(fakePhoto(), be, ON);
    expect(r.steps.map((s) => s.reason)).toEqual(['no_device_model']);
    expect(r.finalFrom).toBe('cloud');
  });

  it('13b 기기 없음, 클라우드 꺼짐 -> needs_device_model', async () => {
    const be = new FakeBackend({}, { device: 'unavailable' });
    const r = await router().judge(fakePhoto(), be, { ...ON, cloudEnabled: false });
    expect(r.final).toBeNull();
    expect(r.pending).toBe('needs_device_model');
    expect(be.calls).toHaveLength(0);
  });

  it('14 a 오류, b 성공 -> b 판정으로 같은 규칙(자기 확인은 a 로 다시)', async () => {
    const be = new FakeBackend({
      'device:a': [{ error: 'kErrorUnknown' }, { item: 'crack', status: 'problem' }],
      'device:b': { item: 'crack', status: 'problem' },
    });
    const r = await router().judge(fakePhoto(), be, ON);
    expect(r.steps.map((s) => `${s.prompt}:${s.reason}`)).toEqual(['a:device_first', 'b:error_fallback', 'a:device_first']);
    expect(r.finalFrom).toBe('device');
    expect(r.final?.item).toBe('crack');
  });

  it('15 a·b 모두 오류 -> error_fallback 클라우드', async () => {
    const be = new FakeBackend({
      'device:a': { error: 'x' }, 'device:b': { throws: 'boom' }, 'cloud_light:a': { item: 'drain', status: 'problem' },
    });
    const r = await router().judge(fakePhoto(), be, ON);
    expect(r.steps[1].error).toContain('boom');
    expect(r.steps[2]).toMatchObject({ target: 'cloud_light', reason: 'error_fallback' });
    expect(r.finalFrom).toBe('cloud');
  });

  it('16 임계에 항목이 없으면 low_item_accuracy 로 승급', async () => {
    const be = new FakeBackend({
      'device:a': { item: 'crack', status: 'problem' }, 'device:privacy': NO_PRIV, 'cloud_light:a': { item: 'crack', status: 'problem' },
    });
    const t = th([], ['crack']);
    expect(escalateItem(t, 'crack')).toBe(true);
    const r = await router(t).judge(fakePhoto(), be, ON);
    expect(r.steps.find((s) => s.target === 'cloud_light')?.reasons).toEqual(['low_item_accuracy']);
  });

  it('17 위험도는 항목에서: water_leak 원문 high 여도 low, high_risk 아님', async () => {
    const be = new FakeBackend({
      'device:a': { item: 'water_leak', status: 'problem', risk: 'high' }, 'device:b': { item: 'water_leak', status: 'problem', risk: 'medium' },
    });
    const r = await router().judge(fakePhoto(), be, ON);
    expect(r.final?.risk).toBe('low');
    expect(r.finalFrom).toBe('device');
    expect(r.steps[0].raw).toContain('"risk":"high"');
  });
});

describe('self_check: 모드', () => {
  it('18a device_only: 기기 a 한 번', async () => {
    const be = new FakeBackend({ 'device:a': { item: 'passage', status: 'problem' } });
    const r = await router().judge(fakePhoto(), be, { ...ON, mode: 'device_only' });
    expect(r.steps.map((s) => s.reason)).toEqual(['mode_device_only']);
    expect(r.final?.risk).toBe('high');
    expect(r.offlineComplete).toBe(true);
    expect(r.cloudCalls).toBe(0);
  });

  it('18b device_only, 기기 없음 -> needs_device_model', async () => {
    const be = new FakeBackend({}, { device: 'no_api' });
    const r = await router().judge(fakePhoto(), be, { ...ON, mode: 'device_only' });
    expect(r.pending).toBe('needs_device_model');
    expect(be.calls).toHaveLength(0);
  });

  it('18c cloud_only: 클라우드 a 한 번, 사진 바이트', async () => {
    const be = new FakeBackend({ 'cloud_light:a': { item: 'drain', status: 'ok' } });
    const r = await router().judge(fakePhoto('p', 321), be, { ...ON, mode: 'cloud_only' });
    expect(r.steps.map((s) => s.reason)).toEqual(['mode_cloud_only']);
    expect(r.bytesOutImage).toBe(321);
    expect(be.count('device')).toBe(0);
  });

  it('18d cloud_only 오프라인 -> 대기', async () => {
    const be = new FakeBackend({});
    const r = await router().judge(fakePhoto(), be, { ...ON, mode: 'cloud_only', online: false });
    expect(r.pending).toBe('needs_network');
    expect(be.calls).toHaveLength(0);
  });
});

describe('self_check: 다시 연결되면 승급만', () => {
  it('19 오프라인 대기 뒤 resume: 기기 단계는 다시 안 돌림', async () => {
    const be = new FakeBackend({
      'device:a': { item: 'passage', status: 'problem' }, 'device:privacy': NO_PRIV,
      'cloud_light:a': { item: 'passage', status: 'problem' },
    });
    const rt = router();
    const p = fakePhoto();
    const first = await rt.judge(p, be, { ...ON, online: false });
    expect(be.count('device', 'a')).toBe(1);
    const still = await rt.resume(first, p, be, { ...ON, online: false });
    expect(still).toBe(first);
    const done = await rt.resume(first, p, be, ON);
    expect(be.count('device', 'a')).toBe(1);
    expect(done.pending).toBe('none');
    expect(done.finalFrom).toBe('cloud');
    expect(done.steps.find((s) => s.target === 'cloud_light' && s.ranOn === 'cloud')?.reasons).toEqual(['high_risk']);
    expect(done.cloudCalls).toBe(1);
  });

  it('20 기기 없이 대기한 건은 resume 이 judge 를 다시 한다', async () => {
    const be = new FakeBackend({ 'cloud_light:a': { item: 'crack', status: 'problem' } }, { device: 'unavailable' });
    const rt = router();
    const first = await rt.judge(fakePhoto(), be, { ...ON, online: false });
    expect(first.final).toBeNull();
    const done = await rt.resume(first, fakePhoto(), be, ON);
    expect(done.final?.item).toBe('crack');
  });
});

describe('thresholds.json(앱에 넣는 보정 반 판)', () => {
  it('항목 8개 모두 escalate 가 boolean, risk_map 8개', () => {
    const t = shipped as unknown as Thresholds;
    for (const c of TRUSTED) {
      expect(typeof t.items[c]?.escalate).toBe('boolean');
      expect(['high', 'medium', 'low']).toContain(t.risk_map[c]);
    }
  });
});
