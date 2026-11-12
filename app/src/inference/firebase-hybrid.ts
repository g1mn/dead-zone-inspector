// Firebase AI Logic 하이브리드 백엔드. 기기는 ONLY_ON_DEVICE, 클라우드는 ONLY_IN_CLOUD 로 나눠 어느 쪽인지 코드가 안다.
// 기기 모델은 지시문마다 인스턴스(요청마다 SDK 가 세션을 새로 만든다, clone 안 씀: FB04 메모).
import { getGenerativeModel, InferenceMode, type AI, type GenerativeModel } from 'firebase/ai';
import type { BackendStatus, DeviceAvailability, InferenceBackend, InferenceRequest, InferenceResponse, PromptId, Target } from './types';
import { promptDef } from './prompts';
import { parseVerdict } from './verdict';
import { EXPECTED_INPUTS, promptApi } from '../types/prompt-api';
import { CloudQueue, bytesOf, deviceAvailability, toBase64 } from './common';

export interface HybridSettings {
  cloudOn: boolean;
  cloudLight: string;
  cloudStrong: string;
  cloudMinIntervalMs: number;
}

export const DEVICE_MODEL_NAME = 'gemini-nano (chrome)';

export class FirebaseHybridBackend implements InferenceBackend {
  readonly id = 'firebase_hybrid' as const;
  private device = new Map<string, GenerativeModel>();
  private cloud = new Map<string, GenerativeModel>();
  private queue: CloudQueue;
  private downloading: number | null = null;

  constructor(private ai: AI, private appCheck: BackendStatus['appCheck'], private settings: () => HybridSettings) {
    this.queue = new CloudQueue(() => this.settings().cloudMinIntervalMs);
  }

  async status(): Promise<BackendStatus> {
    const s = this.settings();
    const device: DeviceAvailability = this.downloading !== null ? 'downloading' : await deviceAvailability();
    return {
      firebaseConfigured: true,
      appCheck: this.appCheck,
      online: typeof navigator === 'undefined' ? true : navigator.onLine,
      device,
      cloudEnabled: this.appCheck !== 'off' && s.cloudOn,
      models: { device: DEVICE_MODEL_NAME, cloudLight: s.cloudLight, cloudStrong: s.cloudStrong },
    };
  }

  get downloadProgress(): number | null { return this.downloading; }

  async initDevice(onProgress?: (fraction: number) => void): Promise<void> {
    // 사용자 클릭 안에서만 부른다. SDK 의 initializeDeviceModel 이 있으면 그것, 없으면 Prompt API create 로 내려받기를 연다.
    const m = this.deviceModel('a') as unknown as { initializeDeviceModel?: (cb?: (p: number) => void) => Promise<void> };
    this.downloading = 0;
    const cb = (p: number) => { this.downloading = Math.round(p * 100); onProgress?.(p); };
    try {
      if (typeof m.initializeDeviceModel === 'function') {
        await m.initializeDeviceModel(cb);
      } else {
        const lm = promptApi();
        if (!lm) throw new Error('no_api');
        const s = await lm.create({ expectedInputs: EXPECTED_INPUTS, monitor: (t) => t.addEventListener('downloadprogress', (e) => cb((e as unknown as { loaded: number }).loaded)) });
        s.destroy();
      }
    } finally {
      this.downloading = null;
    }
  }

  private deviceModel(prompt: PromptId): GenerativeModel {
    let m = this.device.get(prompt);
    if (!m) {
      const def = promptDef(prompt);
      m = getGenerativeModel(this.ai, {
        mode: InferenceMode.ONLY_ON_DEVICE,
        onDeviceParams: {
          createOptions: { expectedInputs: EXPECTED_INPUTS } as never,
          promptOptions: { responseConstraint: def.schema },
        },
      });
      this.device.set(prompt, m);
    }
    return m;
  }

  private cloudModel(target: Target, prompt: PromptId): GenerativeModel {
    const s = this.settings();
    const name = target === 'cloud_strong' ? s.cloudStrong : s.cloudLight;
    const schemaKey = prompt === 'b' ? 'b' : prompt === 'privacy' ? 'privacy' : 'a';
    const key = `${name}|${schemaKey}`;
    let m = this.cloud.get(key);
    if (!m) {
      const def = promptDef(schemaKey as PromptId);
      m = getGenerativeModel(this.ai, {
        mode: InferenceMode.ONLY_IN_CLOUD,
        inCloudParams: {
          model: name,
          generationConfig: { responseMimeType: 'application/json', responseJsonSchema: def.schema, temperature: 0 },
        },
      });
      this.cloud.set(key, m);
    }
    return m;
  }

  async run(req: InferenceRequest): Promise<InferenceResponse> {
    const s = this.settings();
    const isDevice = req.target === 'device';
    const modelName = isDevice ? DEVICE_MODEL_NAME : req.target === 'cloud_strong' ? s.cloudStrong : s.cloudLight;
    const def = promptDef(req.prompt, isDevice || req.prompt === 'text_only' ? req.text : undefined);
    const parts: Array<string | { type: 'text'; text: string } | { type: 'inlineData'; inlineData: { data: string; mimeType: string } }> = [{ type: 'text', text: def.text }];
    if (req.prompt !== 'text_only') {
      if (!req.photo) return fail(req, modelName, 'no_photo');
      parts.push({ type: 'inlineData', inlineData: { data: toBase64(req.photo.bytes), mimeType: 'image/jpeg' } });
    }
    const bytesOutImage = isDevice || req.prompt === 'text_only' ? 0 : req.photo?.bytes.length ?? 0;
    const bytesOutText = isDevice || req.prompt !== 'text_only' ? 0 : bytesOf(req.text ?? '');
    const go = async (): Promise<InferenceResponse> => {
      const t0 = performance.now();
      try {
        const model = isDevice ? this.deviceModel(req.prompt) : this.cloudModel(req.target, req.prompt);
        const r = await model.generateContent(parts as never);
        const raw = r.response.text();
        const src = (r.response as unknown as { inferenceSource?: 'on_device' | 'in_cloud' }).inferenceSource ?? null;
        const ranOn = src === 'on_device' ? 'device' : src === 'in_cloud' ? 'cloud' : isDevice ? 'device' : 'cloud';
        const mismatch = (isDevice && ranOn !== 'device') || (!isDevice && ranOn !== 'cloud');
        const v = req.prompt === 'privacy' ? { verdict: null, error: null } : parseVerdict(raw);
        return {
          verdict: v.verdict, raw, ranOn, sdkInferenceSource: src, model: modelName,
          latencyMs: Math.round(performance.now() - t0),
          bytesOutImage: ranOn === 'cloud' ? bytesOutImage : 0,
          bytesOutText: ranOn === 'cloud' ? bytesOutText : 0,
          error: mismatch ? 'source_mismatch' : v.error,
        };
      } catch (e) {
        return {
          verdict: null, raw: '', ranOn: isDevice ? 'device' : 'cloud', sdkInferenceSource: null, model: modelName,
          latencyMs: Math.round(performance.now() - t0),
          bytesOutImage, bytesOutText, error: errText(e),
        };
      }
    };
    return isDevice ? go() : this.queue.run(go);
  }
}

function errText(e: unknown): string {
  const m = e instanceof Error ? e.message : String(e);
  if (/429|quota|RESOURCE_EXHAUSTED/i.test(m)) return `429 ${m}`.slice(0, 300);
  return m.slice(0, 300) || 'error';
}

function fail(req: InferenceRequest, model: string, error: string): InferenceResponse {
  return { verdict: null, raw: '', ranOn: req.target === 'device' ? 'device' : 'cloud', sdkInferenceSource: null, model, latencyMs: 0, bytesOutImage: 0, bytesOutText: 0, error };
}
