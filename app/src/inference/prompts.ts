// 지시문 a·b 와 JSON Schema 는 spike/l0/probe.mjs 의 ITEMS·ITEM_GUIDE·RISK_GUIDE·PROMPTS 와 글자가 같다(test/prompts.test.ts 가 확인).
// 측정 도구와 앱이 같은 지시문을 써야 측정값이 앱을 설명한다. text_only 는 글 설명만 올리는 승급용(앱에만 있음).
import { ITEM_CODES, type PromptId } from './types';
import { PRIVACY_PROMPT } from '../router/privacy';
import { HINT_HEADER } from '../router/hint';

const ITEMS = [...ITEM_CODES];
const RISKS = ['high', 'medium', 'low', 'none'];

export const ITEM_GUIDE = [
  'water_leak: water stain, damp patch or leak on a ceiling or wall',
  'crack: crack or spalling in concrete, wall, ceiling or floor',
  'passage: corridor, exit route or exit door, possibly blocked by objects',
  'fire_door: fire door or stairwell door, possibly propped, tied or wedged open',
  'extinguisher_access: fire extinguisher or hose cabinet, possibly blocked by objects',
  'exit_sign: exit or evacuation sign, possibly covered, unlit or broken',
  'drain: floor drain or gutter, possibly clogged',
  'extinguisher_gauge: extinguisher pressure gauge, needle in or out of the green range',
].join('\n');
export const RISK_GUIDE = 'risk: high for a blocked exit route, a propped fire door, a blocked extinguisher, a covered or broken exit sign, or a gauge outside the green range; medium for a crack or a clogged drain; low for a water stain; none when status is ok.';

export interface PromptDef { text: string; schema: Record<string, unknown> }

const SCHEMA_A = {
  type: 'object',
  properties: {
    item: { type: 'string', enum: ITEMS },
    status: { type: 'string', enum: ['ok', 'problem'] },
    risk: { type: 'string', enum: RISKS },
    note: { type: 'string', maxLength: 160 },
  },
  required: ['item', 'status', 'risk', 'note'],
  additionalProperties: false,
};

const SCHEMA_B = {
  type: 'object',
  properties: {
    note: { type: 'string', maxLength: 160 },
    item: { type: 'string', enum: ITEMS },
    status: { type: 'string', enum: ['ok', 'problem'] },
    risk: { type: 'string', enum: RISKS },
  },
  required: ['note', 'item', 'status', 'risk'],
  additionalProperties: false,
};

export const PROMPTS: Record<'a' | 'b', PromptDef> = {
  a: {
    text: `You check building safety photos (underground parking garages, stairwells, corridors). Look at the photo and answer only with JSON.\nitem: the inspection item the photo is mainly about, one of:\n${ITEM_GUIDE}\nstatus: problem if a defect or hazard is visible, ok otherwise.\n${RISK_GUIDE}\nnote: one short sentence (max 20 words) about what you see.`,
    schema: SCHEMA_A,
  },
  b: {
    text: `A facility inspector took this photo. First describe in one short sentence what is in the photo, then pick the checklist item it belongs to, then decide whether it fails the check.\nChecklist items:\n${ITEM_GUIDE}\nstatus: problem when the item fails the check, ok when it passes.\n${RISK_GUIDE}\nAnswer only with JSON.`,
    schema: SCHEMA_B,
  },
};

/** 글 설명만 올리는 승급(사람·번호판 의심). 사진은 붙이지 않는다. 스키마는 a 와 같다. */
export function textOnlyPrompt(description: string): PromptDef {
  return {
    text: `An inspector's on-device model described a photo as follows:\n${description}\nThe photo itself is not attached. Using only this description, answer only with JSON.\nitem: the inspection item the description is mainly about, one of:\n${ITEM_GUIDE}\nstatus: problem if the description shows a defect or hazard, ok otherwise.\n${RISK_GUIDE}\nnote: one short sentence (max 20 words) about what was described.`,
    schema: SCHEMA_A,
  };
}

/** text: text_only 는 글 설명, 기기 a 는 C1 힌트 줄(있을 때만 원문 끝에 붙인다) */
export function promptDef(id: PromptId, text?: string): PromptDef {
  if (id === 'text_only') return textOnlyPrompt(text ?? '');
  if (id === 'a' && text) return { text: `${PROMPTS.a.text}${HINT_HEADER}${text}`, schema: PROMPTS.a.schema };
  if (id === 'privacy') return { text: PRIVACY_PROMPT.text, schema: PRIVACY_PROMPT.schema as unknown as Record<string, unknown> };
  return PROMPTS[id];
}
