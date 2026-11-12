// Chrome Prompt API(LanguageModel) 최소 타입. 전역 선언 대신 globalThis 에서 꺼내 쓴다(SDK 타입과 겹치지 않게).
export interface LMExpected { type: 'text' | 'image' | 'audio'; languages?: string[] }
export interface LMCreateOptions {
  expectedInputs?: LMExpected[];
  expectedOutputs?: LMExpected[];
  monitor?: (m: EventTarget) => void;
  signal?: AbortSignal;
}
export interface LMSession {
  prompt(input: unknown, opts?: { responseConstraint?: unknown; signal?: AbortSignal }): Promise<string>;
  destroy(): void;
}
export interface LMStatic {
  availability(opts?: LMCreateOptions): Promise<'available' | 'downloadable' | 'downloading' | 'unavailable'>;
  create(opts?: LMCreateOptions): Promise<LMSession>;
}

export const EXPECTED_INPUTS: LMExpected[] = [{ type: 'image' }, { type: 'text', languages: ['en'] }];

export function promptApi(): LMStatic | null {
  const g = globalThis as unknown as { LanguageModel?: LMStatic };
  return g.LanguageModel ?? null;
}
