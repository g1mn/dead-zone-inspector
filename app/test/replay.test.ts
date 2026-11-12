import { describe, expect, it } from 'vitest';
import { parseReplay } from '../src/inference/replay';
import sample from '../public/replay/sample-format.json';

const runs = import.meta.glob('../public/replay/run-*.json', { eager: true, import: 'default' }) as Record<string, unknown>;

describe('replay format dzi-replay/1', () => {
  it('sample-format.json passes and is marked as a sample', () => {
    const r = parseReplay(sample);
    expect(r.sample).toBe(true);
    expect(r.results.length).toBe(3);
    expect(r.results.every((x) => x.steps.every((s) => s.latencyMs === null))).toBe(true);
  });
  it('rejects an item outside the enum', () => {
    const bad = JSON.parse(JSON.stringify(sample));
    bad.results[0].final.item = 'roof';
    expect(() => parseReplay(bad)).toThrow(/item/);
  });
  it('rejects a wrong schema', () => {
    expect(() => parseReplay({ ...sample, schema: 'x' })).toThrow(/schema/);
  });
  it('recorded runs in public/replay pass', () => {
    for (const [p, j] of Object.entries(runs)) {
      const r = parseReplay(j);
      expect(r.sample, p).toBe(false);
      expect(r.photos.length, p).toBe(r.results.length);
    }
  });
});
