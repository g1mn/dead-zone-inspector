// FB09 #/bench 화면(탐색줄에 안 보임). 진행 줄, 마지막 줄, '기기 모델 준비' 버튼만 둔다.
// 버튼은 run-bench.mjs 가 CDP 마우스 클릭으로 누른다(initializeDeviceModel 은 사용자 클릭 안에서만 부른다).
import { installBench, type BenchApi, type BenchDeps } from './bench-api';

export type Translate = (key: string, vars?: Record<string, string | number>) => string;

export function mountBench(root: HTMLElement, deps: BenchDeps, t: Translate): BenchApi {
  const doc = root.ownerDocument;
  root.replaceChildren();
  const h = doc.createElement('h1');
  h.textContent = t('bench.title');
  const init = doc.createElement('button');
  init.id = 'bench-init';
  init.type = 'button';
  init.textContent = t('bench.initDevice');
  const progress = doc.createElement('p');
  progress.id = 'bench-progress';
  progress.setAttribute('aria-live', 'polite');
  const last = doc.createElement('pre');
  last.id = 'bench-last';
  root.append(h, init, progress, last);
  const api = installBench(doc.defaultView as unknown as { __bench?: BenchApi }, {
    ...deps,
    onProgress: (line) => { last.textContent = line; deps.onProgress?.(line); },
  });
  init.addEventListener('click', async () => {
    init.disabled = true;
    const r = await api.initDevice();
    progress.textContent = r.ok ? t('bench.ready') : (r.error ?? '');
    init.disabled = false;
    (doc.defaultView as unknown as { __benchInit?: unknown }).__benchInit = r;
  });
  progress.textContent = t('bench.ready');
  return api;
}
