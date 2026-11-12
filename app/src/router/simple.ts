// FB08 임시 라우터(id 'simple'). 시험 비교용으로 남긴다. 앱 기본은 index.ts 의 activeRouter(self_check).
import type { InferenceBackend, InferenceResponse, PhotoInput, RouteReason, RouteStep, RoutedResult, Router, RouterOptions, Target } from '../inference/types';

function step(photo: PhotoInput, target: Target, reason: RouteReason, r: InferenceResponse): RouteStep {
  return {
    ts: new Date().toISOString(), photoId: photo.id, target, prompt: 'a', reason, ranOn: r.ranOn, model: r.model,
    latencyMs: r.latencyMs, bytesOutImage: r.bytesOutImage, bytesOutText: r.bytesOutText, verdict: r.verdict, error: r.error,
  };
}

function queued(photo: PhotoInput, target: Target, reason: RouteReason): RouteStep {
  return {
    ts: new Date().toISOString(), photoId: photo.id, target, prompt: 'a', reason, ranOn: 'none', model: '',
    latencyMs: null, bytesOutImage: 0, bytesOutText: 0, verdict: null, error: null,
  };
}

function done(photo: PhotoInput, steps: RouteStep[], pending: RoutedResult['pending']): RoutedResult {
  const last = [...steps].reverse().find((s) => s.verdict);
  const cloudCalls = steps.filter((s) => s.ranOn === 'cloud').length;
  return {
    photoId: photo.id,
    final: pending === 'none' && last ? last.verdict : null,
    finalFrom: pending === 'none' && last ? last.ranOn : 'none',
    pending,
    steps,
    cloudCalls,
    bytesOutImage: steps.reduce((a, s) => a + s.bytesOutImage, 0),
    bytesOutText: steps.reduce((a, s) => a + s.bytesOutText, 0),
    offlineComplete: pending === 'none' && !!last && cloudCalls === 0,
  };
}

async function cloud(photo: PhotoInput, b: InferenceBackend, reason: RouteReason, steps: RouteStep[]): Promise<RoutedResult> {
  const r = await b.run({ target: 'cloud_light', prompt: 'a', photo });
  steps.push(step(photo, 'cloud_light', reason, r));
  return done(photo, steps, r.verdict ? 'none' : 'needs_network');
}

export const simpleRouter: Router = {
  id: 'simple',
  async judge(photo, b, opts: RouterOptions) {
    const st = await b.status();
    const steps: RouteStep[] = [];
    const canCloud = opts.online && opts.cloudEnabled;
    const waitReason: RouteReason = opts.online ? 'cloud_off' : 'offline_queued';
    if (opts.mode === 'cloud_only') {
      if (!canCloud) { steps.push(queued(photo, 'cloud_light', waitReason)); return done(photo, steps, 'needs_network'); }
      return cloud(photo, b, 'mode_cloud_only', steps);
    }
    if (st.device !== 'available') {
      if (opts.mode === 'device_only') return done(photo, steps, 'needs_device_model');
      if (canCloud) return cloud(photo, b, 'no_device_model', steps);
      steps.push(queued(photo, 'cloud_light', waitReason));
      return done(photo, steps, 'needs_network');
    }
    const r = await b.run({ target: 'device', prompt: 'a', photo });
    steps.push(step(photo, 'device', opts.mode === 'device_only' ? 'mode_device_only' : 'device_first', r));
    if (r.verdict) return done(photo, steps, 'none');
    if (opts.mode !== 'device_only' && canCloud) return cloud(photo, b, 'error_fallback', steps);
    return done(photo, steps, opts.mode === 'device_only' ? 'needs_device_model' : 'needs_network');
  },
};
