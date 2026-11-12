// 앱 지시문이 측정 도구(spike/l0/probe.mjs)와 글자 같은지 본다.
import { describe, expect, it } from 'vitest';
import { ITEM_CODES } from '../src/inference/types';
import { ITEM_GUIDE, PROMPTS, RISK_GUIDE, promptDef, textOnlyPrompt } from '../src/inference/prompts';
import probeSrc from '../../spike/l0/probe.mjs?raw';

const src = probeSrc as string;

function probeTemplate(key: 'a' | 'b'): string {
  const block = src.slice(src.indexOf('const PROMPTS = {'));
  const start = block.indexOf(`  ${key}: {`);
  const m = block.slice(start).match(/text: `([\s\S]*?)`,/);
  if (!m) throw new Error(`no template for ${key}`);
  return m[1].replace(/\$\{ITEM_GUIDE\}/g, ITEM_GUIDE).replace(/\$\{RISK_GUIDE\}/g, RISK_GUIDE).replace(/\\n/g, '\n');
}

describe('prompts', () => {
  it('ITEM_GUIDE and RISK_GUIDE lines match probe.mjs', () => {
    for (const line of ITEM_GUIDE.split('\n')) expect(src.includes(`'${line}'`), line).toBe(true);
    expect(src.includes(`const RISK_GUIDE = '${RISK_GUIDE}';`)).toBe(true);
  });
  it('prompt a and b text equal probe.mjs', () => {
    expect(PROMPTS.a.text).toBe(probeTemplate('a'));
    expect(PROMPTS.b.text).toBe(probeTemplate('b'));
  });
  it('schemas use the 8 item codes and every prompt names all codes', () => {
    for (const def of [PROMPTS.a, PROMPTS.b, textOnlyPrompt('x')]) {
      const props = (def.schema as { properties: { item: { enum: string[] } } }).properties;
      expect(props.item.enum).toEqual([...ITEM_CODES]);
      for (const c of ITEM_CODES) expect(def.text.includes(c), c).toBe(true);
    }
  });
  it('text_only carries the description and no image instruction', () => {
    const d = promptDef('text_only', 'a car parked next to a cracked wall');
    expect(d.text).toContain('a car parked next to a cracked wall');
    expect(d.text).toContain('not attached');
  });
  it('privacy prompt is the probe.mjs privacy text', () => {
    expect(src.includes(promptDef('privacy').text.split('\n')[0])).toBe(true);
  });
});
