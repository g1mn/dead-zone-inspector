// C1: self_check 를 감싼 라우터(id 'self_check_hint'). 기기 지시문 a 요청에만 힌트 줄을 req.text 로 넣는다(백엔드가 a 원문 끝에 붙임).
// 지시문 b·privacy·text_only 와 클라우드 요청은 그대로(자기 확인이 힌트에 끌려가지 않게). self_check.ts 는 고치지 않는다.
import type { InferenceBackend, InferenceRequest, PhotoInput, RoutedResult, Router, RouterOptions } from '../inference/types';
import type { SelfCheckRouter } from './self_check';
import { HintStore, hintBlock, makeHint } from './hint';

class HintingBackend implements InferenceBackend {
  constructor(private inner: InferenceBackend, private text: string | null) {}
  get id() { return this.inner.id; }
  status() { return this.inner.status(); }
  initDevice(p?: (f: number) => void) { return this.inner.initDevice(p); }
  run(req: InferenceRequest) {
    if (this.text && req.target === 'device' && req.prompt === 'a') return this.inner.run({ ...req, text: this.text });
    return this.inner.run(req);
  }
}

export interface HintRouter extends Router {
  readonly id: 'self_check_hint';
  readonly store: HintStore;
  resume(prev: RoutedResult, photo: PhotoInput, backend: InferenceBackend, opts: RouterOptions): Promise<RoutedResult>;
}

export function createHintRouter(base: SelfCheckRouter, store: HintStore = new HintStore()): HintRouter {
  const after = (r: RoutedResult, used: number | null): RoutedResult => {
    if (used !== null) for (const s of r.steps) if (s.target === 'device' && s.prompt === 'a') s.hintsUsed = used;
    const dev = r.steps.find((s) => s.target === 'device' && s.prompt === 'a' && s.verdict)?.verdict;
    if (dev && r.final && r.finalFrom === 'cloud' && r.pending === 'none') store.add(makeHint(dev, r.final));
    return r;
  };
  const wrap = (b: InferenceBackend) => {
    const hints = store.list();
    return { backend: new HintingBackend(b, hints.length ? hintBlock(hints) : null), used: hints.length };
  };
  return {
    id: 'self_check_hint',
    store,
    async judge(photo, b, opts) {
      const w = wrap(b);
      return after(await base.judge(photo, w.backend, opts), w.used);
    },
    async resume(prev, photo, b, opts) {
      const w = wrap(b);
      // 다시 연결 때는 기기 단계를 다시 돌리지 않으니 이전 단계의 hintsUsed 를 건드리지 않는다
      return after(await base.resume(prev, photo, w.backend, opts), null);
    },
  };
}
