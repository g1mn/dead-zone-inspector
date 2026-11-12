// FB09 자동 시연. '시작' 한 번 뒤 정해 둔 사진을 정해 둔 순서로 라우터에 넣고, 장마다 정해 둔 시간만큼 결과를 보인다.
// 현장 녹화(FB13)용이라 사람 손이 더 들지 않게 했다. Space 로 멈춤·이어가기(화면 쪽에서 toggle 을 부른다).
// 기기 모델이 없으면 화면 쪽이 judgeOne 을 기록 재생으로 바꿔 넣는다(배지 '기록').
import type { RoutedResult } from '../inference/types';

export interface DemoPhoto { id: string; url: string; dwellMs: number; caption?: string }
export interface DemoPlan { schema: 'dzi-demo/1'; title?: string; photos: DemoPhoto[] }

export function parseDemoPlan(json: unknown): DemoPlan {
  if (!json || typeof json !== 'object') throw new Error('demo plan: not an object');
  const o = json as Record<string, unknown>;
  if (o.schema !== 'dzi-demo/1') throw new Error(`demo plan: schema ${String(o.schema)}`);
  if (!Array.isArray(o.photos) || o.photos.length === 0) throw new Error('demo plan: photos empty');
  const ids = new Set<string>();
  for (const [i, p] of o.photos.entries()) {
    const q = p as Record<string, unknown>;
    if (typeof q.id !== 'string' || !q.id) throw new Error(`demo plan: photos[${i}].id`);
    if (ids.has(q.id)) throw new Error(`demo plan: duplicate id ${q.id}`);
    ids.add(q.id);
    if (typeof q.url !== 'string' || !q.url) throw new Error(`demo plan: photos[${i}].url`);
    if (typeof q.dwellMs !== 'number' || !(q.dwellMs >= 0) || q.dwellMs > 60000) throw new Error(`demo plan: photos[${i}].dwellMs`);
  }
  return json as DemoPlan;
}

export type DemoPhase = 'idle' | 'running' | 'paused' | 'done';
export interface DemoItem { photoId: string; result: RoutedResult | null; error: string | null }
export interface DemoState { phase: DemoPhase; index: number; total: number; current: string | null; items: DemoItem[] }

export interface DemoDeps {
  judgeOne: (p: DemoPhoto) => Promise<RoutedResult>;
  onChange: (s: DemoState) => void;
  setTimer?: (fn: () => void, ms: number) => unknown;
  clearTimer?: (h: unknown) => void;
}

export class DemoRunner {
  private st: DemoState;
  private timer: unknown = null;
  private busy = false;
  private readonly setTimer: (fn: () => void, ms: number) => unknown;
  private readonly clearTimer: (h: unknown) => void;

  constructor(private readonly plan: DemoPlan, private readonly deps: DemoDeps) {
    this.st = { phase: 'idle', index: 0, total: plan.photos.length, current: null, items: [] };
    this.setTimer = deps.setTimer ?? ((fn, ms) => setTimeout(fn, ms));
    this.clearTimer = deps.clearTimer ?? ((h) => clearTimeout(h as ReturnType<typeof setTimeout>));
  }

  get state(): DemoState { return { ...this.st, items: [...this.st.items] }; }

  start(): void {
    if (this.st.phase !== 'idle') return;
    this.st.phase = 'running';
    this.emit();
    void this.step();
  }

  pause(): void {
    if (this.st.phase !== 'running') return;
    this.st.phase = 'paused';
    if (this.timer !== null) { this.clearTimer(this.timer); this.timer = null; }
    this.emit();
  }

  resume(): void {
    if (this.st.phase !== 'paused') return;
    this.st.phase = 'running';
    this.emit();
    if (!this.busy) void this.step();
  }

  toggle(): void {
    if (this.st.phase === 'idle') this.start();
    else if (this.st.phase === 'running') this.pause();
    else if (this.st.phase === 'paused') this.resume();
  }

  private emit(): void {
    try { this.deps.onChange(this.state); } catch { /* 화면 오류가 시연 순서를 끊지 않게 */ }
  }

  private async step(): Promise<void> {
    if (this.st.phase !== 'running' || this.busy) return;
    if (this.st.index >= this.st.total) { this.st.phase = 'done'; this.st.current = null; this.emit(); return; }
    const p = this.plan.photos[this.st.index];
    this.busy = true;
    this.st.current = p.id;
    this.emit();
    let item: DemoItem;
    try { item = { photoId: p.id, result: await this.deps.judgeOne(p), error: null }; }
    catch (e) { item = { photoId: p.id, result: null, error: e instanceof Error ? e.message : String(e) }; }
    this.busy = false;
    this.st.items.push(item);
    this.st.index += 1;
    if (this.st.index >= this.st.total) { this.st.phase = 'done'; this.st.current = null; this.emit(); return; }
    this.emit();
    if (this.st.phase !== 'running') return; // 판정 중에 멈춤을 눌렀다
    this.timer = this.setTimer(() => { this.timer = null; void this.step(); }, p.dwellMs);
  }
}
