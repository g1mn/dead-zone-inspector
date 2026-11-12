import { describe, expect, it } from 'vitest';
import { parseVerdict } from '../src/inference/verdict';
import { CloudQueue } from '../src/inference/common';

describe('parseVerdict', () => {
  it('accepts valid JSON', () => {
    const r = parseVerdict('{"item":"crack","status":"problem","risk":"medium","note":"line crack"}');
    expect(r).toEqual({ verdict: { item: 'crack', status: 'problem', risk: 'medium', note: 'line crack' }, error: null });
  });
  it('rejects an item outside the enum', () => {
    expect(parseVerdict('{"item":"roof","status":"ok","risk":"none","note":""}').error).toBe('parse');
  });
  it('forces risk none when status is ok', () => {
    expect(parseVerdict('{"item":"drain","status":"ok","risk":"high","note":"x"}').verdict?.risk).toBe('none');
  });
  it('broken JSON gives parse error, no throw', () => {
    expect(parseVerdict('{"item":').verdict).toBeNull();
    expect(parseVerdict('').error).toBe('parse');
  });
  it('accepts a fenced JSON block', () => {
    expect(parseVerdict('```json\n{"item":"passage","status":"problem","risk":"high","note":"boxes"}\n```').verdict?.item).toBe('passage');
  });
});

describe('CloudQueue', () => {
  it('keeps the minimum gap between calls', async () => {
    let now = 0;
    const waits: number[] = [];
    const q = new CloudQueue(() => 4000, () => now, async (ms) => { waits.push(ms); now += ms; });
    await q.run(async () => { now += 100; });
    await q.run(async () => { now += 100; });
    expect(waits).toEqual([4000]);
  });
});
