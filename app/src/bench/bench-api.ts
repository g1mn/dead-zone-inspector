// FB09 측정 페이지(#/bench)가 내놓는 window.__bench. bench/run-bench.mjs 가 CDP 로 부른다.
// 페이지는 정답을 모른다(run-bench.mjs 가 파일을 쓸 때 라벨을 붙인다). 숫자는 이 페이지가 잰 그대로 돌려준다.
import type { BackendStatus, InferenceBackend, PhotoInput, RoutedResult, Router, RouterOptions } from '../inference/types';
import type { SelfCheckRouter } from '../router/self_check';
import { RecordedDeviceBackend, parseDeviceRecord } from '../inference/recorded';

export type BenchCondition = 'device' | 'cloud' | 'router' | 'router_hint';
export const BENCH_PAGE_VERSION = 'dzi-bench-page/1';

export interface BenchDeps {
  /** 지금 앱이 쓰는 실제 백엔드(FirebaseHybridBackend 등) */
  backend: () => InferenceBackend;
  router: SelfCheckRouter;
  /** C1 힌트 라우터(조건 router_hint). 없으면 router 로 */
  hintRouter?: Router;
  /** 앱의 사진 준비(긴 변 1024px, JPEG 0.85, sha256). 이름의 확장자를 뺀 값이 id */
  prepare: (blob: Blob, name: string) => Promise<PhotoInput>;
  /** 클라우드 스위치·간격. 앱 설정을 바꾼다 */
  setCloud?: (cfg: { enabled?: boolean; minIntervalMs?: number }) => void | Promise<void>;
  fetchFn?: (url: string) => Promise<Response>;
  clock?: () => number;
  onProgress?: (line: string) => void;
}

export interface BenchJudgeOut {
  result: RoutedResult;
  wallMs: number;
  opts: RouterOptions;
  backend: InferenceBackend['id'];
  router: string;
}

export interface BenchApi {
  readonly ready: true;
  readonly version: string;
  status(): Promise<BackendStatus & { router: string; backend: InferenceBackend['id']; deviceRecord: string | null }>;
  configure(cfg: { cloudEnabled?: boolean; cloudMinIntervalMs?: number; deviceRecordUrl?: string | null }): Promise<{ deviceRecord: string | null }>;
  load(photoId: string, url: string): Promise<{ id: string; bytes: number; width: number; height: number; sha256Original: string; sha256Sent: string }>;
  judge(photoId: string, cfg: { condition: BenchCondition; online?: boolean }): Promise<BenchJudgeOut>;
  initDevice(): Promise<{ ok: boolean; ms: number; error: string | null }>;
  forget(photoId?: string): void;
}

export const MODE_OF: Record<BenchCondition, RouterOptions['mode']> = { device: 'device_only', cloud: 'cloud_only', router: 'hybrid', router_hint: 'hybrid' };

export function createBenchApi(deps: BenchDeps): BenchApi {
  const photos = new Map<string, PhotoInput>();
  const clock = deps.clock ?? (() => performance.now());
  const fetchFn = deps.fetchFn ?? ((u: string) => fetch(u));
  let recorded: RecordedDeviceBackend | null = null;
  let recordName: string | null = null;
  const backend = (): InferenceBackend => recorded ?? deps.backend();
  const say = (s: string) => { try { deps.onProgress?.(s); } catch { /* 화면 갱신 실패는 측정과 무관 */ } };

  return {
    ready: true,
    version: BENCH_PAGE_VERSION,
    async status() {
      const st = await backend().status();
      return { ...st, router: deps.router.id, backend: backend().id, deviceRecord: recordName };
    },
    async configure(cfg) {
      if (deps.setCloud && (cfg.cloudEnabled !== undefined || cfg.cloudMinIntervalMs !== undefined)) {
        await deps.setCloud({ enabled: cfg.cloudEnabled, minIntervalMs: cfg.cloudMinIntervalMs });
      }
      if (cfg.deviceRecordUrl === null) { recorded = null; recordName = null; }
      else if (cfg.deviceRecordUrl) {
        const r = await fetchFn(cfg.deviceRecordUrl);
        if (!r.ok) throw new Error(`device record ${r.status}`);
        const rec = parseDeviceRecord(await r.json());
        // 클라우드 요청은 앱의 실제 백엔드로 넘긴다
        recorded = new RecordedDeviceBackend(rec, deps.backend());
        recordName = `${rec.source} (${rec.machine})`;
      }
      say(`configured: record ${recordName ?? 'none'}`);
      return { deviceRecord: recordName };
    },
    async load(photoId, url) {
      const r = await fetchFn(url);
      if (!r.ok) throw new Error(`photo ${photoId} ${r.status}`);
      const photo = await deps.prepare(await r.blob(), `${photoId}.jpg`);
      photo.id = photoId;
      photos.set(photoId, photo);
      say(`loaded ${photoId}`);
      return { id: photoId, bytes: photo.bytes.length, width: photo.width, height: photo.height, sha256Original: photo.sha256Original, sha256Sent: photo.sha256Sent };
    },
    async judge(photoId, cfg) {
      const photo = photos.get(photoId);
      if (!photo) throw new Error(`photo ${photoId} not loaded`);
      photo.privacyFlag = false; // 조건마다 새로
      const b = backend();
      const st = await b.status();
      const opts: RouterOptions = {
        mode: MODE_OF[cfg.condition],
        online: cfg.online ?? (typeof navigator !== 'undefined' ? navigator.onLine : true),
        cloudEnabled: st.cloudEnabled,
      };
      const t0 = clock();
      const rt: Router = cfg.condition === 'router_hint' && deps.hintRouter ? deps.hintRouter : deps.router;
      const result = await rt.judge(photo, b, opts);
      const wallMs = Math.round(clock() - t0);
      say(`${cfg.condition} ${photoId}: ${result.final ? `${result.final.item}/${result.final.status}` : result.pending} ${wallMs}ms`);
      return { result, wallMs, opts, backend: b.id, router: rt.id };
    },
    async initDevice() {
      const t0 = clock();
      try { await backend().initDevice(); return { ok: true, ms: Math.round(clock() - t0), error: null }; }
      catch (e) { return { ok: false, ms: Math.round(clock() - t0), error: e instanceof Error ? `${e.name}: ${e.message}` : String(e) }; }
    },
    forget(photoId) {
      if (photoId) photos.delete(photoId); else photos.clear();
    },
  };
}

/** #/bench 화면이 부른다. window.__bench 를 단다(탐색줄에는 안 보이는 화면). */
export function installBench(win: { __bench?: BenchApi }, deps: BenchDeps): BenchApi {
  const api = createBenchApi(deps);
  win.__bench = api;
  return api;
}
