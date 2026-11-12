// 앱 상태: 지금 쓰는 백엔드, 마지막 상태, 대기 건 다시 시도.
import type { BackendStatus, InferenceBackend, InferenceResponse, PhotoInput, RoutedResult, RouterOptions } from './inference/types';
import { FirebaseHybridBackend } from './inference/firebase-hybrid';
import { deviceAvailability } from './inference/common';
import { firebaseHandles } from './firebase';
import { activeRouter, hintRouter } from './router';
import type { SelfCheckRouter } from './router/self_check';
import { settings } from './state';

class OffBackend implements InferenceBackend {
  readonly id = 'fake' as const;
  async status(): Promise<BackendStatus> {
    const d = await deviceAvailability();
    return {
      firebaseConfigured: false, appCheck: 'off', online: navigator.onLine, device: d === 'no_api' ? 'no_api' : 'unavailable', cloudEnabled: false,
      models: { device: '', cloudLight: settings.cloudLight, cloudStrong: settings.cloudStrong },
    };
  }
  async initDevice(): Promise<void> { throw new Error('no_firebase'); }
  async run(): Promise<InferenceResponse> {
    return { verdict: null, raw: '', ranOn: 'none', sdkInferenceSource: null, model: '', latencyMs: 0, bytesOutImage: 0, bytesOutText: 0, error: 'no_backend' };
  }
}

let backend: InferenceBackend | null = null;
let lastStatus: BackendStatus | null = null;

export async function getBackend(): Promise<InferenceBackend> {
  if (backend) return backend;
  const fb = firebaseHandles();
  if (fb) {
    backend = new FirebaseHybridBackend(fb.ai, fb.appCheck, () => settings);
  } else if (import.meta.env.DEV) {
    // 개발 서버 전용. 배포 빌드에는 이 모듈이 안 들어간다(대회 규정: 추론은 Firebase AI Logic 으로)
    const m = await import('./inference/prompt-api-direct');
    backend = new m.PromptApiDirectBackend(() => ({ device: 'gemini-nano (chrome)', cloudLight: settings.cloudLight, cloudStrong: settings.cloudStrong }));
  } else {
    backend = new OffBackend();
  }
  return backend;
}

export function currentBackend(): InferenceBackend {
  return backend ?? new OffBackend();
}

export async function refreshStatus(): Promise<BackendStatus> {
  const b = await getBackend();
  lastStatus = await b.status();
  return lastStatus;
}
export function cachedStatus(): BackendStatus | null { return lastStatus; }

export function downloadPct(): number | null {
  const b = backend as unknown as { downloadProgress?: number | null } | null;
  return b && typeof b.downloadProgress === 'number' ? b.downloadProgress : null;
}

export function routerOptions(st: BackendStatus): RouterOptions {
  return { mode: settings.mode, online: navigator.onLine, cloudEnabled: st.cloudEnabled };
}

export async function judgePhoto(photo: PhotoInput, prev: RoutedResult | null = null): Promise<RoutedResult> {
  const b = await getBackend();
  const st = await refreshStatus();
  const opts = routerOptions(st);
  const r: Pick<SelfCheckRouter, 'judge' | 'resume'> = settings.hintLoop ? hintRouter : (activeRouter as SelfCheckRouter);
  if (prev && prev.pending === 'needs_network') return r.resume(prev, photo, b, opts);
  return r.judge(photo, b, opts);
}
