// FB09 승급 라우터 'self_check'(F3). spec/fb09-plan.md 1절.
// 기기(Gemini Nano, Firebase AI Logic ONLY_ON_DEVICE)가 먼저 판정하고, 아래 셋 중 하나면 클라우드로 올린다.
//   1 mismatch: 같은 사진을 다른 지시문(b)으로 다시 물었을 때 항목이나 위험도가 다르다
//   2 high_risk: 위험도가 high 다(항목에서 정한 위험도)
//   3 low_item_accuracy: 보정 반에서 그 항목의 기기 정확도가 기준 미달(thresholds.json, 보정 반 사진 id 근거)
// 사람·번호판이 의심되면 사진 대신 기기가 쓴 글 설명만 올린다(privacy_text_only). 감지 정확도는 재지 않았다.
// 클라우드 가벼운 모델과 기기가 다르면 강한 모델에 한 번 더 묻는다(second_opinion_split). 강한 모델이 답하지 않으면 가벼운 모델 판정,
// 단 기기가 고위험 '문제'이고 가벼운 모델이 '정상'이면 기기 판정을 남기고 humanCheck 표시(11-20, keepDeviceOnStrongFail).
// 위험도는 모델 원문을 쓰지 않고 항목에서 정한다(problem 이면 risk_map[item], ok 면 none). 원문은 RouteStep.raw 에 남는다.
import type {
  BackendStatus, InferenceBackend, InferenceRequest, InferenceResponse, ItemCode, PhotoInput, PromptId, Risk,
  RoutedResult, RouteReason, RouteStep, Router, RouterOptions, Target, Verdict,
} from '../inference/types';
import { ITEM_CODES } from '../inference/types';
import thresholdsJson from './thresholds.json';
import { parsePrivacy, privacyByText } from './privacy';

export interface ThresholdItem { escalate: boolean; n?: number; correct?: number; accuracy?: number | null; evidence?: string[] }
export interface Thresholds {
  schema?: string;
  dataset?: string;
  risk_map: Partial<Record<ItemCode, Risk>>;
  items: Partial<Record<ItemCode, ThresholdItem>>;
}

// field/risk-map.json 기본값과 같다. thresholds.json 의 risk_map 이 있으면 그것을 쓴다.
export const DEFAULT_RISK: Record<ItemCode, Risk> = {
  water_leak: 'low', crack: 'medium', passage: 'high', fire_door: 'high',
  extinguisher_access: 'high', exit_sign: 'high', drain: 'medium', extinguisher_gauge: 'high',
};

export interface SelfCheckConfig {
  thresholds: Thresholds;
  /** 글 검사가 못 잡았을 때 기기 privacy 지시문으로 한 번 더 묻는다(기본 true) */
  privacyDeviceCheck?: boolean;
  now?: () => string;
}

export interface SelfCheckRouter extends Router {
  readonly id: 'self_check';
  /** 대기(needs_network)로 끝난 결과의 승급만 다시 한다. 기기 단계는 다시 돌리지 않는다. */
  resume(prev: RoutedResult, photo: PhotoInput, backend: InferenceBackend, opts: RouterOptions): Promise<RoutedResult>;
}

export function riskMapOf(th: Thresholds): Record<ItemCode, Risk> {
  const m = { ...DEFAULT_RISK };
  for (const code of ITEM_CODES) {
    const r = th.risk_map?.[code];
    if (r === 'high' || r === 'medium' || r === 'low') m[code] = r;
  }
  return m;
}

export function normalize(v: Verdict, riskMap: Record<ItemCode, Risk>): Verdict {
  return { ...v, risk: v.status === 'problem' ? riskMap[v.item] : 'none' };
}

/** 임계 파일에 그 항목이 없거나 escalate 가 boolean 이 아니면 올린다(보수적). */
export function escalateItem(th: Thresholds, item: ItemCode): boolean {
  const e = th.items?.[item]?.escalate;
  return typeof e === 'boolean' ? e : true;
}

/**
 * 11-20 보수적 판정(spec/fb-router-fix-1120.md, 보정 반 20장만 보고 정함). 가벼운 모델(c)과 기기(d)가 갈려 부른 강한 모델이
 * 판정을 못 냈을 때(503·시간 초과·500·429·형식 오류), d 가 고위험 '문제'이고 c 가 '정상'이면 d 를 남긴다. 그 밖에는 c.
 * d·c 는 normalize 를 거친 값이라 위험도는 항목에서 나온다.
 */
export function keepDeviceOnStrongFail(d: Verdict, c: Verdict): boolean {
  return d.status === 'problem' && d.risk === 'high' && c.status === 'ok';
}

const usable = (r: InferenceResponse): r is InferenceResponse & { verdict: Verdict } => r.verdict !== null && !r.error;
const errText = (e: unknown): string => (e instanceof Error ? `${e.name}: ${e.message}` : String(e));

class Trail {
  readonly steps: RouteStep[];
  constructor(private photo: PhotoInput, private backend: InferenceBackend, private now: () => string, prior: RouteStep[] = []) {
    this.steps = [...prior];
  }

  async call(target: Target, prompt: PromptId, reason: RouteReason, reasons: RouteReason[] | null,
    input: { photo?: PhotoInput; text?: string }): Promise<InferenceResponse> {
    const req: InferenceRequest = { target, prompt };
    if (input.photo) req.photo = input.photo;
    if (input.text !== undefined) req.text = input.text;
    let res: InferenceResponse;
    try {
      res = await this.backend.run(req);
    } catch (e) {
      res = { verdict: null, raw: '', ranOn: 'none', sdkInferenceSource: null, model: '', latencyMs: 0, bytesOutImage: 0, bytesOutText: 0, error: errText(e) };
    }
    const step: RouteStep = {
      ts: this.now(), photoId: this.photo.id, target, prompt, reason, ranOn: res.ranOn, model: res.model,
      latencyMs: res.latencyMs, bytesOutImage: res.bytesOutImage, bytesOutText: res.bytesOutText,
      verdict: res.verdict, error: res.error, raw: res.raw ?? null,
    };
    if (reasons && reasons.length) step.reasons = [...reasons];
    this.steps.push(step);
    return res;
  }

  /** 보내지 않고 기다리는 단계(네트워크·클라우드 스위치·기기 모델 대기)를 기록에 남긴다 */
  queued(target: Target, prompt: PromptId, reason: RouteReason, reasons: RouteReason[] | null): void {
    const step: RouteStep = {
      ts: this.now(), photoId: this.photo.id, target, prompt, reason, ranOn: 'none', model: '',
      latencyMs: null, bytesOutImage: 0, bytesOutText: 0, verdict: null, error: null,
    };
    if (reasons && reasons.length) step.reasons = [...reasons];
    this.steps.push(step);
  }

  result(final: Verdict | null, finalFrom: RoutedResult['finalFrom'], pending: RoutedResult['pending'], offlineComplete: boolean): RoutedResult {
    let img = 0;
    let txt = 0;
    for (const s of this.steps) { img += s.bytesOutImage; txt += s.bytesOutText; }
    return {
      photoId: this.photo.id, final, finalFrom, pending, steps: this.steps,
      cloudCalls: this.steps.filter((s) => s.ranOn === 'cloud').length,
      bytesOutImage: img, bytesOutText: txt, offlineComplete,
    };
  }
}

function joinNotes(notes: Array<string | null | undefined>): string {
  const seen = new Set<string>();
  const out: string[] = [];
  for (const n of notes) {
    const t = typeof n === 'string' ? n.trim() : '';
    if (t && !seen.has(t)) { seen.add(t); out.push(t); }
  }
  return out.join(' ');
}

export function createSelfCheckRouter(cfg: SelfCheckConfig): SelfCheckRouter {
  const th = cfg.thresholds;
  const riskMap = riskMapOf(th);
  const now = cfg.now ?? (() => new Date().toISOString());
  const norm = (v: Verdict) => normalize(v, riskMap);
  const privacyDevice = cfg.privacyDeviceCheck !== false;

  async function cloudOnly(t: Trail, photo: PhotoInput, opts: RouterOptions): Promise<RoutedResult> {
    if (!opts.online || !opts.cloudEnabled) {
      t.queued('cloud_light', 'a', opts.online ? 'cloud_off' : 'offline_queued', ['mode_cloud_only']);
      return t.result(null, 'none', 'needs_network', false);
    }
    const c = await t.call('cloud_light', 'a', 'mode_cloud_only', null, { photo });
    return usable(c) ? t.result(norm(c.verdict), 'cloud', 'none', false) : t.result(null, 'none', 'needs_network', false);
  }

  // 기기 판정 D 를 클라우드로 올리는 단계. 오프라인·클라우드 꺼짐이면 D 를 잠정 결과로 두고 대기.
  async function escalate(t: Trail, photo: PhotoInput, d: Verdict, notes: Array<string | null | undefined>,
    reasons: RouteReason[], opts: RouterOptions, deviceOk: boolean): Promise<RoutedResult> {
    if (!opts.online) {
      t.queued('cloud_light', 'a', 'offline_queued', reasons);
      return t.result(d, 'device', 'needs_network', false);
    }
    if (!opts.cloudEnabled) {
      t.queued('cloud_light', 'a', 'cloud_off', reasons);
      return t.result(d, 'device', 'needs_network', false);
    }
    let textOnly = privacyByText(...notes);
    if (!textOnly && privacyDevice && deviceOk) {
      const p = await t.call('device', 'privacy', reasons[0], reasons, { photo });
      const flags = p.error ? null : parsePrivacy(p.raw);
      textOnly = !flags || flags.person || flags.plate; // 검사가 실패하면 사진을 보내지 않는다
    }
    photo.privacyFlag = textOnly;
    const all: RouteReason[] = textOnly ? [...reasons, 'privacy_text_only'] : [...reasons];
    const prompt: PromptId = textOnly ? 'text_only' : 'a';
    const input = textOnly ? { text: joinNotes(notes) } : { photo };
    const c = await t.call('cloud_light', prompt, textOnly ? 'privacy_text_only' : reasons[0], all, input);
    if (!usable(c)) return t.result(d, 'device', 'needs_network', false); // 429 등: 기기 판정을 잠정으로 두고 다음 연결 때 다시
    const cn = norm(c.verdict);
    if (cn.item === d.item && cn.risk === d.risk) return t.result(cn, 'cloud', 'none', false);
    const s = await t.call('cloud_strong', prompt, 'second_opinion_split', all, input);
    if (usable(s)) return t.result(norm(s.verdict), 'cloud', 'none', false);
    if (keepDeviceOnStrongFail(d, cn)) return { ...t.result(d, 'device', 'none', false), humanCheck: 'strong_failed_kept_device' };
    return t.result(cn, 'cloud', 'none', false);
  }

  async function judge(photo: PhotoInput, backend: InferenceBackend, opts: RouterOptions): Promise<RoutedResult> {
    const t = new Trail(photo, backend, now);
    if (opts.mode === 'cloud_only') return cloudOnly(t, photo, opts);
    let st: BackendStatus | null = null;
    try { st = await backend.status(); } catch { st = null; }
    const deviceOk = st?.device === 'available';

    if (opts.mode === 'device_only') {
      if (!deviceOk) {
        t.queued('device', 'a', 'mode_device_only', null);
        return t.result(null, 'none', 'needs_device_model', false);
      }
      const a = await t.call('device', 'a', 'mode_device_only', null, { photo });
      return usable(a) ? t.result(norm(a.verdict), 'device', 'none', true) : t.result(null, 'none', 'none', false);
    }

    // hybrid, 기기 모델 없음: 클라우드 가벼운 모델로 사진을 올린다(화면 고지 notice.cloudData)
    if (!deviceOk) {
      if (opts.online && opts.cloudEnabled) {
        const c = await t.call('cloud_light', 'a', 'no_device_model', null, { photo });
        return usable(c) ? t.result(norm(c.verdict), 'cloud', 'none', false) : t.result(null, 'none', 'needs_network', false);
      }
      if (!opts.cloudEnabled) {
        t.queued('cloud_light', 'a', 'cloud_off', ['no_device_model']);
        return t.result(null, 'none', 'needs_device_model', false);
      }
      t.queued('cloud_light', 'a', 'offline_queued', ['no_device_model']);
      return t.result(null, 'none', 'needs_network', false);
    }

    // 기기 먼저
    const a = await t.call('device', 'a', 'device_first', null, { photo });
    const notes: Array<string | null | undefined> = [a.verdict?.note];
    let d: Verdict | null = usable(a) ? norm(a.verdict) : null;
    let dPrompt: PromptId = 'a';
    // 11-16: 기기 호출이 시간 제한(device_timeout)에 걸렸으면 b 로 다시 묻지 않는다(같은 모델이 또 멈출 수 있다). 바로 클라우드나 대기로
    if (!d && a.error !== 'device_timeout') {
      const bf = await t.call('device', 'b', 'error_fallback', null, { photo });
      notes.push(bf.verdict?.note);
      if (usable(bf)) { d = norm(bf.verdict); dPrompt = 'b'; }
    }
    if (!d) {
      // 기기 두 지시문 모두 실패
      if (opts.online && opts.cloudEnabled) {
        const c = await t.call('cloud_light', 'a', 'error_fallback', ['error_fallback'], { photo });
        return usable(c) ? t.result(norm(c.verdict), 'cloud', 'none', false) : t.result(null, 'none', 'needs_network', false);
      }
      t.queued('cloud_light', 'a', opts.online ? 'cloud_off' : 'offline_queued', ['error_fallback']);
      return t.result(null, 'none', 'needs_network', false);
    }

    const reasons: RouteReason[] = [];
    if (d.risk === 'high') reasons.push('high_risk');
    if (escalateItem(th, d.item)) reasons.push('low_item_accuracy');
    if (reasons.length === 0) {
      // 사진을 기기에 남기려 할 때만 다른 지시문으로 자기 확인
      const other: PromptId = dPrompt === 'a' ? 'b' : 'a';
      const b = await t.call('device', other, 'device_first', null, { photo });
      notes.push(b.verdict?.note);
      if (!usable(b)) reasons.push('mismatch');
      else {
        const bn = norm(b.verdict);
        if (bn.item !== d.item || bn.risk !== d.risk) reasons.push('mismatch');
      }
    }
    if (reasons.length === 0) return t.result(d, 'device', 'none', true);
    return escalate(t, photo, d, notes, reasons, opts, true);
  }

  async function resume(prev: RoutedResult, photo: PhotoInput, backend: InferenceBackend, opts: RouterOptions): Promise<RoutedResult> {
    if (prev.pending === 'none') return prev;
    const last = [...prev.steps].reverse().find((s) => s.target !== 'device' && s.target !== 'replay' && s.reasons && s.reasons.length);
    const deviceKept = prev.final !== null && prev.finalFrom === 'device';
    if (!deviceKept || !last || !last.reasons) return judge(photo, backend, opts);
    if (!opts.online || !opts.cloudEnabled) return prev;
    let st: BackendStatus | null = null;
    try { st = await backend.status(); } catch { st = null; }
    const reasons = last.reasons.filter((r) => r !== 'privacy_text_only');
    const notes = prev.steps.filter((s) => s.target === 'device').map((s) => s.verdict?.note);
    const t = new Trail(photo, backend, now, prev.steps);
    return escalate(t, photo, prev.final as Verdict, notes, reasons.length ? reasons : [last.reason], opts, st?.device === 'available');
  }

  return { id: 'self_check', judge, resume };
}

export const selfCheckRouter: SelfCheckRouter = createSelfCheckRouter({ thresholds: thresholdsJson as unknown as Thresholds });
