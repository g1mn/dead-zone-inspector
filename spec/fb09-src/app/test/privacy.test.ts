// FB09 사람·번호판 의심 판단 시험. 글 예시는 보정 반 기기 소견 원문(spike/router-cal/runs/l0-modal-20261112-0020.json)에서 옮겼다.
// 감지 정확도 시험이 아니다. 단어 규칙이 의도대로 맞는지만 본다.
/// <reference types="vite/client" />
import { describe, expect, it } from 'vitest';
import { parsePrivacy, PRIVACY_PROMPT, privacyByText } from '../src/router/privacy';
// 측정 도구 원문(앱 밖 파일을 글자로만 읽는다. @types/node 없이 되게 vite ?raw 를 쓴다)
import probeSrc from '../../spike/l0/probe.mjs?raw';

describe('privacyByText', () => {
  it('차량·사람 단어(복수형 포함)를 잡는다', () => {
    expect(privacyByText('Motorcycles and other items impede passage through the corridor, potentially blocking evacuation.')).toBe(true);
    expect(privacyByText('The parking garage appears empty with parked vehicles and safety cones.')).toBe(true);
    expect(privacyByText('The parking garage appears clear with parked cars and visible corridors.')).toBe(true);
    expect(privacyByText('A worker stands next to the drain')).toBe(true);
  });
  it('단어 일부(parking, surface, manhole)는 안 잡는다', () => {
    expect(privacyByText('Blocked parking spots restrict access, potentially hindering evacuation efforts.')).toBe(false);
    expect(privacyByText('A significant crack runs horizontally across the concrete surface.')).toBe(false);
    expect(privacyByText('A manhole cover with leaves')).toBe(false);
    expect(privacyByText('Fire extinguisher in its enclosure, appears accessible.')).toBe(false);
  });
  it('빈 값은 건너뛴다', () => {
    expect(privacyByText(undefined, null, '')).toBe(false);
    expect(privacyByText(undefined, 'two people near the exit')).toBe(true);
  });
});

describe('parsePrivacy', () => {
  it('스키마대로면 값을 돌려준다', () => {
    expect(parsePrivacy('{"person": false, "plate": true}')).toEqual({ person: false, plate: true });
    expect(parsePrivacy('answer: {"person": true, "plate": false}')).toEqual({ person: true, plate: false });
  });
  it('틀리면 null', () => {
    expect(parsePrivacy('')).toBeNull();
    expect(parsePrivacy('{"person": "no", "plate": false}')).toBeNull();
    expect(parsePrivacy('{"person": true}')).toBeNull();
    expect(parsePrivacy('nope')).toBeNull();
  });
});

describe('측정 도구와 같은 지시문', () => {
  it('spike/l0/probe.mjs PROMPTS.privacy 글자와 같다', () => {
    expect(probeSrc).toContain(`'${PRIVACY_PROMPT.text.replace(/\n/g, '\\n')}'`);
    expect(PRIVACY_PROMPT.schema.required).toEqual(['person', 'plate']);
  });
});
