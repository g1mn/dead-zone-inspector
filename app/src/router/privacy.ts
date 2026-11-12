// FB09 사람·번호판 의심 판단. 사진이 기기를 떠나기 직전에만 쓴다.
// 두 가지를 합친다: (1) 기기 소견 글에 사람·차량 단어가 있는지(글 검사, 비용 0)
// (2) 글 검사가 못 잡으면 기기에서 privacy 지시문으로 한 번 더 묻는다(self_check.ts).
// 감지 정확도는 재지 않았다. 화면·README 에도 그렇게 적는다(키 privacy.notMeasured).

// spike/l0/probe.mjs PROMPTS.privacy 와 글자가 같아야 한다(test/privacy.test.ts 가 확인).
export const PRIVACY_PROMPT = {
  text: 'Look at the photo and answer only with JSON.\nperson: true if any person or any part of a human face is visible, otherwise false.\nplate: true if any vehicle license plate is visible, even partly, otherwise false.',
  schema: {
    type: 'object',
    properties: {
      person: { type: 'boolean' },
      plate: { type: 'boolean' },
    },
    required: ['person', 'plate'],
    additionalProperties: false,
  },
} as const;

// 단어 하나로 맞춘다(surface 안의 face, parking 안의 car 는 안 잡는다). 복수형 s·es 도 잡는다.
export const PRIVACY_WORDS = [
  'person', 'people', 'man', 'woman', 'men', 'women', 'child', 'children', 'face', 'driver', 'pedestrian', 'worker',
  'plate', 'car', 'vehicle', 'truck', 'van', 'motorcycle', 'motorbike', 'scooter', 'bus', 'taxi', 'bicycle', 'bike',
] as const;

const WORD_RE = new RegExp(`\\b(?:${PRIVACY_WORDS.join('|')})(?:s|es)?\\b`, 'i');

/** 기기 소견 글에 사람·차량 단어가 있으면 true. 빈 값은 건너뛴다. */
export function privacyByText(...notes: Array<string | null | undefined>): boolean {
  return notes.some((n) => typeof n === 'string' && WORD_RE.test(n));
}

export interface PrivacyFlags { person: boolean; plate: boolean }

/** privacy 지시문 응답 원문을 읽는다. 스키마와 다르면 null(라우터는 null 을 '의심'으로 본다). */
export function parsePrivacy(raw: string | null | undefined): PrivacyFlags | null {
  if (typeof raw !== 'string' || !raw.trim()) return null;
  let v: unknown;
  try {
    v = JSON.parse(raw);
  } catch {
    const m = raw.match(/\{[\s\S]*\}/);
    if (!m) return null;
    try { v = JSON.parse(m[0]); } catch { return null; }
  }
  if (!v || typeof v !== 'object') return null;
  const o = v as Record<string, unknown>;
  if (typeof o.person !== 'boolean' || typeof o.plate !== 'boolean') return null;
  return { person: o.person, plate: o.plate };
}
