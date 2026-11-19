// spec/agy-pwa.md 1.3 인터페이스 그대로 + FB09 덧붙임 3곳(뒤 호환). 덧붙인 줄에는 'FB09' 주석이 있다.
export const ITEM_CODES = ['water_leak', 'crack', 'passage', 'fire_door', 'extinguisher_access', 'exit_sign', 'drain', 'extinguisher_gauge'] as const;
export type ItemCode = (typeof ITEM_CODES)[number];
export type Status = 'ok' | 'problem';
export type Risk = 'high' | 'medium' | 'low' | 'none';
export type PromptId = 'a' | 'b' | 'text_only' | 'privacy'; // FB09: 'privacy' (사람·번호판 기기 검사, verdict 없음, raw 에 JSON)
export type Target = 'device' | 'cloud_light' | 'cloud_strong';
export type RanOn = 'device' | 'cloud' | 'replay' | 'none';

export interface Verdict { item: ItemCode; status: Status; risk: Risk; note: string }

export interface PhotoInput {
  id: string;             // 파일 이름에서 확장자를 뺀 값(측정 도구가 manifest id 와 맞춘다)
  name: string;
  mime: 'image/jpeg';     // 항상 다시 인코딩한 JPEG
  bytes: Uint8Array;      // 긴 변 최대 1024px, 품질 0.85 로 다시 인코딩(EXIF 없음)
  width: number;
  height: number;
  sha256Original: string; // 고른 파일 그대로의 sha256 hex
  sha256Sent: string;     // bytes 의 sha256 hex
  thumbUrl: string;       // object URL, 화면용
  privacyFlag: boolean;   // 사람·번호판 의심(FB08 은 늘 false, 라우터가 채운다)
}

export interface InferenceRequest {
  target: Target;
  prompt: PromptId;
  photo?: PhotoInput;     // text_only 면 없음
  text?: string;          // text_only 때 기기가 쓴 글 설명
  signal?: AbortSignal;
}

export interface InferenceResponse {
  verdict: Verdict | null;            // 파싱·검증 실패면 null
  raw: string;                        // 모델 원문
  ranOn: RanOn;                       // sdkInferenceSource 가 있으면 그것 기준
  sdkInferenceSource: 'on_device' | 'in_cloud' | null;
  model: string;                      // 'gemini-nano (chrome)' 또는 클라우드 모델 이름
  latencyMs: number;                  // performance.now() 차이
  bytesOutImage: number;              // 기기 밖으로 나간 JPEG 바이트(기기 실행이면 0)
  bytesOutText: number;               // 기기 밖으로 나간 글 UTF-8 바이트(기기 실행이면 0)
  error: string | null;
}

export type DeviceAvailability = 'available' | 'downloadable' | 'downloading' | 'unavailable' | 'no_api';

export interface BackendStatus {
  firebaseConfigured: boolean;
  appCheck: 'debug' | 'recaptcha_enterprise' | 'off';
  online: boolean;
  device: DeviceAvailability;
  cloudEnabled: boolean;              // 설정이 있고 사용자가 클라우드 스위치를 켰다
  models: { device: string; cloudLight: string; cloudStrong: string };
}

export interface InferenceBackend {
  readonly id: 'firebase_hybrid' | 'prompt_api_direct' | 'replay' | 'fake';
  status(): Promise<BackendStatus>;
  initDevice(onProgress?: (fraction: number) => void): Promise<void>;
  run(req: InferenceRequest): Promise<InferenceResponse>;
}

export type RouteReason =
  | 'device_first' | 'mismatch' | 'high_risk' | 'low_item_accuracy' | 'privacy_text_only'
  | 'no_device_model' | 'offline_queued' | 'cloud_off' | 'mode_cloud_only' | 'mode_device_only'
  | 'second_opinion_split' | 'replay' | 'error_fallback';

export interface RouteStep {
  ts: string;                         // ISO 8601
  photoId: string;
  target: Target | 'replay';
  prompt: PromptId;
  reason: RouteReason;
  ranOn: RanOn;
  model: string;
  latencyMs: number | null;
  bytesOutImage: number;
  bytesOutText: number;
  verdict: Verdict | null;
  error: string | null;
  reasons?: RouteReason[];            // FB09: 승급 이유 전부(reason 은 그중 첫째)
  raw?: string | null;                // FB09: 모델 원문(위험도 정규화 전 값, privacy 응답)
  hintsUsed?: number;                 // C1: 그 기기 a 호출에 붙인 힌트 수(힌트 라우터일 때만)
}

export interface RoutedResult {
  photoId: string;
  final: Verdict | null;              // null 이면 아직 판정 없음
  finalFrom: RanOn;
  pending: 'none' | 'needs_network' | 'needs_device_model';
  steps: RouteStep[];
  cloudCalls: number;                 // steps 중 ranOn === 'cloud' 수
  bytesOutImage: number;              // steps 합
  bytesOutText: number;               // steps 합
  offlineComplete: boolean;           // 클라우드 없이 final 이 나왔다
  humanCheck?: 'strong_failed_kept_device'; // 11-20: 강한 모델 무응답으로 기기의 고위험 '문제' 판정을 남겼다. 화면은 '사람 확인' 배지(spec/fb-router-fix-1120.md)
}

export interface RouterOptions { mode: 'hybrid' | 'device_only' | 'cloud_only'; online: boolean; cloudEnabled: boolean }

export interface Router {
  readonly id: string;                // FB08 'simple', FB09 'self_check'
  judge(photo: PhotoInput, backend: InferenceBackend, opts: RouterOptions): Promise<RoutedResult>;
}
