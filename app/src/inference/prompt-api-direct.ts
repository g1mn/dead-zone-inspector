// 개발 서버 전용(import.meta.env.DEV 에서만 동적으로 불러 배포 빌드에 안 들어간다).
// 대회 규정: "All of your app's AI inference must go through Firebase AI Logic". Firebase 설정이 없는 개발 때만 Chrome LanguageModel 을 직접 쓴다.
import type { BackendStatus, InferenceBackend, InferenceRequest, InferenceResponse } from './types';
import { promptDef } from './prompts';
import { parseVerdict } from './verdict';
import { EXPECTED_INPUTS, promptApi } from '../types/prompt-api';
import { deviceAvailability } from './common';

export class PromptApiDirectBackend implements InferenceBackend {
  readonly id = 'prompt_api_direct' as const;
  constructor(private models: () => BackendStatus['models']) {}

  async status(): Promise<BackendStatus> {
    return {
      firebaseConfigured: false, appCheck: 'off', online: navigator.onLine, device: await deviceAvailability(),
      cloudEnabled: false, models: { ...this.models(), device: 'gemini-nano (chrome) (direct, dev)' },
    };
  }

  async initDevice(onProgress?: (fraction: number) => void): Promise<void> {
    const lm = promptApi();
    if (!lm) throw new Error('no_api');
    const s = await lm.create({ expectedInputs: EXPECTED_INPUTS, monitor: (t) => t.addEventListener('downloadprogress', (e) => onProgress?.((e as unknown as { loaded: number }).loaded)) });
    s.destroy();
  }

  async run(req: InferenceRequest): Promise<InferenceResponse> {
    const base = { sdkInferenceSource: null, model: 'gemini-nano (chrome) (direct, dev)', bytesOutImage: 0, bytesOutText: 0 } as const;
    if (req.target !== 'device') return { ...base, verdict: null, raw: '', ranOn: 'none', latencyMs: 0, error: 'no_cloud' };
    const lm = promptApi();
    if (!lm) return { ...base, verdict: null, raw: '', ranOn: 'device', latencyMs: 0, error: 'no_api' };
    const def = promptDef(req.prompt, req.text);
    const content: Array<{ type: string; value: unknown }> = [{ type: 'text', value: def.text }];
    if (req.photo) content.push({ type: 'image', value: new Blob([req.photo.bytes as BlobPart], { type: 'image/jpeg' }) });
    const t0 = performance.now();
    let s: Awaited<ReturnType<typeof lm.create>> | null = null;
    try {
      s = await lm.create({ expectedInputs: EXPECTED_INPUTS });
      const raw = await s.prompt([{ role: 'user', content }], { responseConstraint: def.schema, signal: req.signal });
      const v = req.prompt === 'privacy' ? { verdict: null, error: null } : parseVerdict(raw);
      return { ...base, verdict: v.verdict, raw, ranOn: 'device', latencyMs: Math.round(performance.now() - t0), error: v.error };
    } catch (e) {
      return { ...base, verdict: null, raw: '', ranOn: 'device', latencyMs: Math.round(performance.now() - t0), error: e instanceof Error ? e.message : String(e) };
    } finally {
      s?.destroy();
    }
  }
}
