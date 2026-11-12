// FB09 자동 시연 순서 시험. 타이머는 손으로 돌리는 가짜.
import { describe, expect, it } from 'vitest';
import type { RoutedResult } from '../src/inference/types';
import { DemoRunner, parseDemoPlan, type DemoPlan, type DemoState } from '../src/demo/demo-runner';
import shippedPlan from '../public/demo/demo.json';
import thresholds from '../src/router/thresholds.json';

const PLAN: DemoPlan = {
  schema: 'dzi-demo/1',
  photos: [
    { id: 'a', url: '/demo/a.jpg', dwellMs: 3000 },
    { id: 'b', url: '/demo/b.jpg', dwellMs: 4000 },
    { id: 'c', url: '/demo/c.jpg', dwellMs: 5000 },
  ],
};
const res = (id: string): RoutedResult => ({
  photoId: id, final: { item: 'crack', status: 'problem', risk: 'medium', note: 'n' }, finalFrom: 'device', pending: 'none',
  steps: [], cloudCalls: 0, bytesOutImage: 0, bytesOutText: 0, offlineComplete: true,
});

function harness(fail: string | null = null) {
  const timers: Array<{ fn: () => void; ms: number; live: boolean }> = [];
  const states: DemoState[] = [];
  const judged: string[] = [];
  const runner = new DemoRunner(PLAN, {
    judgeOne: async (p) => { judged.push(p.id); if (p.id === fail) throw new Error('boom'); return res(p.id); },
    onChange: (s) => states.push(s),
    setTimer: (fn, ms) => { const h = { fn, ms, live: true }; timers.push(h); return h; },
    clearTimer: (h) => { (h as { live: boolean }).live = false; },
  });
  const fire = async () => {
    const h = timers.find((x) => x.live);
    if (!h) return false;
    h.live = false;
    h.fn();
    await new Promise((r) => setTimeout(r, 0));
    return true;
  };
  return { runner, timers, states, judged, fire };
}
const tick = () => new Promise((r) => setTimeout(r, 0));

describe('parseDemoPlan', () => {
  it('맞는 계획은 통과, 중복 id·dwell 범위 밖은 실패', () => {
    expect(parseDemoPlan(PLAN).photos).toHaveLength(3);
    expect(() => parseDemoPlan({ ...PLAN, photos: [PLAN.photos[0], PLAN.photos[0]] })).toThrow(/duplicate/);
    expect(() => parseDemoPlan({ ...PLAN, photos: [{ id: 'x', url: '/x', dwellMs: 999999 }] })).toThrow(/dwellMs/);
    expect(() => parseDemoPlan({ schema: 'x', photos: [] })).toThrow();
  });
  it('앱에 넣는 시연 계획: 형식 통과, 사진은 보정 반만, 장마다 저작자·라이선스 표기', () => {
    const p = parseDemoPlan(shippedPlan);
    const cal = new Set(thresholds.calibration_ids);
    for (const x of p.photos) {
      expect(cal.has(x.id)).toBe(true);
      expect(x.caption).toMatch(/^Photo: .+, (CC0|CC BY[^,]*), via /);
    }
  });
});

describe('DemoRunner', () => {
  it('시작 한 번으로 정해진 순서·시간대로 끝까지', async () => {
    const h = harness();
    h.runner.start();
    await tick();
    expect(h.judged).toEqual(['a']);
    expect(h.timers[0].ms).toBe(3000);
    await h.fire();
    expect(h.judged).toEqual(['a', 'b']);
    expect(h.timers[1].ms).toBe(4000);
    await h.fire();
    expect(h.judged).toEqual(['a', 'b', 'c']);
    expect(h.runner.state.phase).toBe('done');
    expect(h.runner.state.items.map((i) => i.photoId)).toEqual(['a', 'b', 'c']);
  });

  it('멈춤이면 다음 사진으로 안 가고, 이어가면 다음 사진', async () => {
    const h = harness();
    h.runner.start();
    await tick();
    h.runner.toggle(); // 멈춤
    expect(h.runner.state.phase).toBe('paused');
    expect(await h.fire()).toBe(false); // 타이머가 꺼졌다
    expect(h.judged).toEqual(['a']);
    h.runner.toggle(); // 이어가기
    await tick();
    expect(h.judged).toEqual(['a', 'b']);
  });

  it('한 장이 실패해도 다음 장으로 간다', async () => {
    const h = harness('b');
    h.runner.start();
    await tick();
    await h.fire();
    await h.fire();
    expect(h.runner.state.phase).toBe('done');
    expect(h.runner.state.items[1]).toMatchObject({ photoId: 'b', result: null, error: 'boom' });
  });

  it('start 를 두 번 눌러도 한 번만 돈다', async () => {
    const h = harness();
    h.runner.start();
    h.runner.start();
    await tick();
    expect(h.judged).toEqual(['a']);
  });
});
