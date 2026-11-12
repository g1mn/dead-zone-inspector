대화창 질문은 무시하고 상태 보고로 끝내지 말 것. 아래 작업을 끝까지 만들고, 직접 돌린 확인 결과로 끝낸다.

# FB08 지시문: Dead-Zone Inspector 설치형 PWA 초안 (app/)

작성 2026-11-11 01:xx KST, Claude(FB08). 저장소 /Users/g1mn/work/firebase-2026. 이 지시문은 app/ 만 맡는다. bench/aggregate.py 는 별도 지시문(spec/agy-pwa-bench.md)이 맡으니 bench/ 는 만들지도 고치지도 않는다.

## 0. 규칙 (어기면 결과를 버린다)

- 쓰는 곳은 /Users/g1mn/work/firebase-2026/app/ 아래뿐이다. spec/, bench/, field/, spike/, tools/, raw/, RULES.md, G0.md, 루트 .gitignore, firebase.json, .firebaserc 는 읽기만 하거나 열지 않는다.
- field/ 의 labels.json·split.json·사진은 열지 않는다(시험 반 봉인, 이 작업에 필요 없음).
- app/firebase-config.json 은 만들지 않는다. tools/f0-config.sh 가 Firebase 프로젝트를 만든 뒤 이 이름으로 쓰고, 있으면 덮어쓰지 않는다. 대신 app/firebase-config.example.json(키 7개, 값은 빈 문자열)을 둔다.
- 네트워크는 npm install(npm 레지스트리)만. curl·Firebase CLI·로그인·배포·Google API 호출 금지. 비밀값·API 키 금지. 'AIza' 로 시작하는 문자열을 어디에도 쓰지 않는다.
- 커밋·git add 금지. 다른 Chrome·브라우저를 띄우지 않는다(CDP 9334·9341 포함).
- 무거운 명령(npm install, npm run build, npm test)은 `/Users/g1mn/aidd-log/tools/workers/heavy.sh` 로 감싼다. 예: `/Users/g1mn/aidd-log/tools/workers/heavy.sh npm --prefix /Users/g1mn/work/firebase-2026/app run build`. 잠금 대기가 10분을 넘거나 heavy.sh 가 sandbox 때문에 실패하면 감싸지 않고 한 번에 하나씩 돌린다.
- 모든 파일(코드 주석, 문자열, 10개 언어 파일, README 포함)에 em dash(U+2014) 0개. AI 상투어 금지, 문구는 짧게.
- 숫자를 지어내지 않는다. 정확도·지연·바이트 같은 측정값을 화면·주석·샘플 파일에 쓰지 않는다. 샘플은 null 이나 '-' 로 두고 '형식 샘플, 측정 아님'을 표시한다.
- 외부 CDN·웹 글꼴·외부 이미지 0. 전부 번들 안에.

## 1. 제품 한 줄

지하주차장·계단실처럼 통신이 끊기는 현장에서 점검원이 사진을 찍으면, Chrome 기기 모델(Gemini Nano, Prompt API)이 점검 항목·위험도·한 줄 소견을 바로 낸다. 연결되면 필요한 건만 클라우드 Gemini(Firebase AI Logic, Gemini Developer API)로 올린다. 어느 건이 어디서 돌았고 무엇이 기기를 떠났는지 '라우팅 기록'에 남긴다. 대회: Firebase #BuildHybridAI(심사 기준: 하이브리드 활용, 완성된 제품 경험, 실제 문제, 아이디어).

이번 작업은 껍데기와 화면이다. 승급 라우터(F3)는 Claude가 나중에 `src/router/` 에 끼운다. 그래서 아래 1.3 인터페이스를 글자 그대로 지킨다.

### 1.1 고정 사실 (확인됨, 바꾸지 말 것)

- firebase JS SDK `13.2.0`(안의 @firebase/ai 3.0.0). `import { getAI, getGenerativeModel, GoogleAIBackend, InferenceMode, InferenceSource } from 'firebase/ai'`, `import { initializeApp } from 'firebase/app'`, `import { initializeAppCheck, ReCaptchaEnterpriseProvider } from 'firebase/app-check'`.
- `getGenerativeModel(ai, HybridParams)`. `HybridParams = { mode: InferenceMode, onDeviceParams?: { createOptions?: LanguageModelCreateOptions, promptOptions?: { responseConstraint?: object } }, inCloudParams?: ModelParams }`. `InferenceMode`: `PREFER_ON_DEVICE`·`ONLY_ON_DEVICE`·`ONLY_IN_CLOUD`·`PREFER_IN_CLOUD`. 응답 `result.response.inferenceSource` 는 `'on_device' | 'in_cloud' | undefined`. `model.initializeDeviceModel(onProgress)` 는 사용자 클릭 안에서만 부른다(진행값 0~1).
- 클라우드 구조화 출력: `generationConfig: { responseMimeType: 'application/json', responseJsonSchema: <JSON Schema>, temperature: 0 }`. 기기 구조화 출력: `onDeviceParams.promptOptions.responseConstraint: <같은 JSON Schema>`.
- 기기 추론은 Chrome 데스크톱 139 이상, 단일 턴, 입력은 글·JPEG/PNG, 토큰 상한 9216. 플래그 `chrome://flags/#prompt-api-for-gemini-nano-multimodal-input`.
- 파트: @firebase/ai 3.0.0 의 `Part` 는 `type` 판별 필드가 필수다. 글 `{ type: 'text', text: <string> }`, 이미지 `{ type: 'inlineData', inlineData: { data: <base64>, mimeType: 'image/jpeg' } }`. `type` 을 빼면 `tsc --noEmit` 가 TS2322("Property 'type' is missing ... InlineDataPart")로 실패한다(11-11 11:0x 툴체인 시험에서 실제로 난 오류). 글은 문자열로 넣어도 된다(`generateContent(request: ... | Array<string | Part>)`).
- 툴체인(11-11 11:0x 맥에서 설치·빌드·시험 확인, node 24.15.0·npm 11.12.1): `firebase@13.2.0`·`vite@8.3.7`·`typescript@7.0.2`·`vitest@5.1.0` 을 이 정확한 버전으로 고정한다. 함께 설치 종료 0, `tsc --noEmit` 통과(위 파트 모양일 때), `vite build` 통과, `vitest run` 통과, node_modules 약 306MB. `import.meta.glob('../firebase-config.json', { eager: true, import: 'default' })` 는 파일이 없으면 빈 객체로 빌드가 되고, 있으면 값이 번들 1곳에 들어간다.
- 클라우드 모델 기본값: 가벼운 쪽 `gemini-3.5-flash-lite`, 강한 쪽 `gemini-3.8-flash`(둘 다 무료 등급에 있음, 11-10 Firebase 모델 표). 설정 화면에서 바꿀 수 있게.
- App Check 는 Firebase AI Logic 에 강제된다(2026-11-02부터). 개발은 디버그 공급자, 배포는 reCAPTCHA Enterprise. (11-12 Devpost Requirements 원문 "Firebase AI Logic requires App Check; debug tokens are accepted in submissions." 그래도 공개 배포 빌드에는 디버그 토큰을 넣지 않는다. 공개 주소에서 토큰이 새면 무료 등급을 남이 쓴다)
- 무료 등급 입력 조항(원문): "Google uses the content you submit ... to provide, improve, and develop Google products", "human reviewers may read, annotate, and process your API input and output", "Do not submit sensitive, confidential, or personal information to the Unpaid Services." 무료 등급은 유럽경제지역·스위스·영국 사용자에게 열지 않는다. 그래서 첫 화면 기본은 심사용 모드(기록 재생)이고, 실시간 클라우드 호출은 사용자가 켜는 스위치 뒤에 둔다(기본 꺼짐).
- 위 SDK 이름은 /Users/g1mn/work/firebase-2026/app/node_modules/@firebase/ai/dist/ai-public.d.ts 로 다시 확인하고, 다르면 d.ts 를 따른다. d.ts 에 없는 API 를 지어 쓰지 않는다.

### 1.2 점검 항목 (enum 8종, 기기 출력은 이 코드만)

| 코드 | 위험도(문제일 때) | 한국어 이름 |
|---|---|---|
| water_leak | low | 누수 얼룩 |
| crack | medium | 균열 |
| passage | high | 통로 적치 |
| fire_door | high | 열어 고정한 방화문 |
| extinguisher_access | high | 소화기 접근 막힘 |
| exit_sign | high | 비상구·유도 표시 가림·훼손 |
| drain | medium | 배수구 막힘 |
| extinguisher_gauge | high | 소화기 압력계 범위 |

status 는 `ok | problem`, risk 는 `high | medium | low | none`(ok 면 none). 위험도 표는 field/risk-map.json 기본값이다. `src/domain/items.ts` 에 상수로 둔다.

지시문 2개(a, b)와 JSON Schema 는 /Users/g1mn/work/firebase-2026/spike/l0/probe.mjs 의 `ITEMS`·`ITEM_GUIDE`·`RISK_GUIDE`·`PROMPTS` 를 글자 그대로 `src/inference/prompts.ts` 로 옮긴다(측정 도구와 같은 지시문이어야 한다). `TWO` 는 옮기지 않는다. 글 설명만 올리는 승급용 지시문 `text_only` 를 하나 더 만든다: "An inspector's on-device model described a photo as follows: ...", 같은 ITEM_GUIDE·RISK_GUIDE, 같은 a 스키마.

### 1.3 인터페이스 (src/inference/types.ts, 글자 그대로)

```ts
export const ITEM_CODES = ['water_leak', 'crack', 'passage', 'fire_door', 'extinguisher_access', 'exit_sign', 'drain', 'extinguisher_gauge'] as const;
export type ItemCode = (typeof ITEM_CODES)[number];
export type Status = 'ok' | 'problem';
export type Risk = 'high' | 'medium' | 'low' | 'none';
export type PromptId = 'a' | 'b' | 'text_only';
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
}

export interface RouterOptions { mode: 'hybrid' | 'device_only' | 'cloud_only'; online: boolean; cloudEnabled: boolean }

export interface Router {
  readonly id: string;                // FB08 'simple', FB09 'self_check'
  judge(photo: PhotoInput, backend: InferenceBackend, opts: RouterOptions): Promise<RoutedResult>;
}
```

화면·보고서·라우팅 기록·심사용 재생은 `RoutedResult`·`RouteStep` 만 읽는다. 라우터 교체는 `src/router/index.ts` 의 `export const activeRouter: Router` 한 줄로 끝나야 한다.

## 2. 만들 것

### 2.1 뼈대

- Vite + TypeScript, 프레임워크 없음(바닐라 TS, 작은 렌더 함수). 의존성은 `firebase`(13.2.0), `vite`(8.3.7), `typescript`(7.0.2), `vitest`(5.1.0) 만(1.1 툴체인 줄, 이 조합만 확인됨). 설치는 `npm install --no-audit --no-fund --save-exact firebase@13.2.0` 와 `npm install --no-audit --no-fund --save-exact -D vite@8.3.7 typescript@7.0.2 vitest@5.1.0` 두 번(둘 다 heavy.sh 로 감싸고 `--prefix /Users/g1mn/work/firebase-2026/app`). package.json 버전은 전부 정확히 고정(^·~ 금지). package-lock.json 포함.
- scripts: `dev`, `build`(= `tsc --noEmit && vite build`), `preview`, `test`(= `vitest run`), `icons`(= `node scripts/make-icons.mjs`).
- app/.gitignore 에는 `node_modules/` 와 `dist/` 두 줄만. `firebase-config.json` 은 적지 않는다(공개 설정값이라 추적 여부는 메인이 정한다).
- 설정 읽기(`src/config.ts`): `import.meta.glob('../firebase-config.json', { eager: true, import: 'default' })` 와 `import.meta.glob('../appcheck-config.json', ...)` 로 있으면 읽고 없으면 빈 값. 그래서 파일이 없어도 빌드가 된다. app/appcheck-config.example.json = `{ "recaptchaEnterpriseSiteKey": "" }`.
- App Check(`src/firebase.ts`): 개발 서버(`import.meta.env.DEV`)에서만 디버그 공급자. 토큰은 vite.config.ts 가 `command === 'serve'` 일 때만 `~/.config/firebase-2026/appcheck.env` 의 `FIREBASE_APPCHECK_DEBUG_TOKEN` 값을 읽어 `define` 으로 넣고, 파일이 없으면 `true`. `vite build` 에서는 절대 읽지 않고 `null` 로 둔다(빌드 결과에 토큰 0). 배포 빌드는 사이트 키가 있으면 `ReCaptchaEnterpriseProvider`, 없으면 App Check 끔 + 클라우드 경로 꺼짐(배너 `banner.noAppCheck`).
- Firebase 설정이 없으면 기기 경로는 `PromptApiDirectBackend`(Chrome `LanguageModel` 직접, 같은 지시문·스키마, `responseConstraint`)로 돌고 배지에 '(direct, dev)' 를 붙인다. 클라우드 경로는 꺼짐(배너 `banner.noFirebase`).
- (11-12 02:00 규정 반영, FB09) Devpost Requirements 원문: "All of your app's AI inference must go through Firebase AI Logic, so don't call other model APIs directly." 그래서 `PromptApiDirectBackend` 는 개발 서버 전용이다: `if (import.meta.env.DEV) { const m = await import('./inference/prompt-api-direct'); ... }` 꼴로 불러 배포 빌드(`vite build`)에 들어가지 않게 한다. 배포 빌드에서 Firebase 설정이 없으면 기기·클라우드 경로 모두 꺼짐 + 배너 `banner.noFirebase`, 심사용 모드(기록 재생)는 그대로 된다. 확인: `vite build` 뒤 dist 에 `LanguageModel.create` 를 직접 부르는 코드가 Firebase SDK 밖에 없다(파일 이름에 prompt-api-direct 0).
- `FirebaseHybridBackend`: 기기는 `ONLY_ON_DEVICE`(지시문마다 인스턴스, `createOptions.expectedInputs: [{ type: 'image' }, { type: 'text', languages: ['en'] }]`), 클라우드는 `ONLY_IN_CLOUD` + `inCloudParams: { model, generationConfig }`(가벼운·강한 각 인스턴스). 어느 쪽인지 코드가 알도록 모드를 나눈다. `inferenceSource` 가 오면 `sdkInferenceSource` 에 적고, 요청한 대상과 다르면 `error` 에 'source_mismatch' 를 적는다.
- 클라우드 호출 간격: 설정값 `cloudMinIntervalMs`(기본 4000) 를 지키는 큐. 기본값일 뿐 측정값이 아니다.
- 응답 검증: JSON.parse 뒤 item 이 ITEM_CODES 안, status·risk 가 enum 안, status ok 면 risk none 으로 맞춘다. 실패하면 verdict null, error 'parse'. 예외는 던지지 않고 error 로 돌려준다.
- `src/router/simple.ts`(FB08 임시 라우터, id 'simple'):
  - mode device_only: 기기 가능하면 device·a(reason mode_device_only), 아니면 pending needs_device_model.
  - mode cloud_only: online·cloudEnabled 면 cloud_light·a(reason mode_cloud_only), 아니면 pending needs_network(reason offline_queued 또는 cloud_off).
  - mode hybrid: 기기 available 이면 device·a(reason device_first, offlineComplete true). 아니면 online·cloudEnabled 면 cloud_light·a(reason no_device_model). 아니면 pending(needs_network, reason offline_queued 또는 cloud_off).
  - 기기 실행이 error 면 같은 조건에서 cloud_light 로 한 번(reason error_fallback).
- 사진 준비(`src/photos/prepare.ts`): JPEG·PNG 만(그 밖은 화면 오류 `error.format`). createImageBitmap → canvas(OffscreenCanvas 가능하면) 긴 변 1024px 이하 → JPEG 0.85. sha256 은 crypto.subtle.

### 2.2 화면 (해시 경로)

- `#/` 첫 화면: 큰 버튼 2개. ① 심사용 모드(기록된 실행 재생, 네트워크·모델 호출 없음) ② 현장 점검 시작. 한 줄 설명과 기기 상태 칩.
- `#/inspect` 점검: 사진 고르기(`input type=file accept="image/jpeg,image/png" multiple`)와 찍기(`capture="environment"`). 건마다 결과 줄: 썸네일, 항목 이름(번역), 위험도 칩(색 + 글자, 색만으로 구분 금지), 한 줄 소견(모델 원문 영어, '모델 소견(EN)' 라벨), 실행 위치 배지(기기/클라우드/기록/대기), 그 항목의 '사람 확인' 한 줄. 펼치면 RouteStep 목록. 다시 돌리기·지우기. 차례대로 처리, 대기 중인 건은 `online` 이벤트 때 다시 시도. 상단에 클라우드 스위치(기본 꺼짐)와 무료 등급 고지 `notice.cloudData`.
- `#/checklist` 점검 목록: 8개 항목마다 이름, 문제일 때 위험도, 사진으로 보는 것, 사람 확인, 출처(국내 법령 이름과 OSHA 조항, 번역하지 않고 원문 그대로, 링크). 출처 줄은 아래 2.4 표.
- `#/log` 라우팅 기록: 표(시각, 사진, 대상·지시문, 이유(번역), 실행 위치, 모델, 지연, 나간 이미지 바이트, 나간 글 바이트, 오류). 아래 합계(사진 수, 기기만으로 확정한 수, 클라우드 호출 수, 나간 이미지 바이트 합). 합계는 세션 자료에서 계산만 한다. JSON 내보내기 버튼(파일 저장).
- `#/report` 인쇄 보고서: 현장 이름(설정), 날짜·시각, 모드, 요약(위험도별 문제 수, 기기만으로 확정한 수, 클라우드 호출 수, 나간 이미지 바이트), 표(썸네일 작게, 항목, 상태, 위험도, 실행 위치, 사람 확인, 소견), 면책 `report.disclaimer`. '인쇄' 버튼 = window.print(). `src/styles/print.css`(`@media print`): 탐색줄·버튼·배너 숨김, 흰 바탕 검정 글자, A4, 표 줄이 페이지에서 잘리지 않게(`break-inside: avoid`), 썸네일 최대 25mm.
- `#/settings` 설정: 언어(10개), 테마(다크 기본, 라이트 전환), 모드(hybrid·device_only·cloud_only), 클라우드 스위치, 모델 이름 2개, cloudMinIntervalMs, 현장 이름, '기기 모델 준비' 버튼(클릭 안에서 initDevice, 진행률 표시), 상태 표(Chrome 버전(UA), LanguageModel 유무, availability, 온라인, Firebase 설정, App Check), 세션 지우기, 기록 JSON 불러오기.
- `#/judge` 심사용 모드: `public/replay/sample-format.json` 을 fetch 해 결과 줄과 RouteStep 을 '기록' 배지로 그린다. '재생' 버튼은 줄을 차례로 보여 준다(기록된 지연, null 이면 600ms, 최대 1500ms). 파일로 다른 기록 JSON 을 열 수 있다. `sample: true` 면 맨 위에 `replay.sampleBanner`.
- `#/bench` 는 자리만(제목과 'FB09' 한 줄, 탐색줄에 안 보임).
- 배너(`src/ui/banner.ts`), 우선순위대로 하나만 크게, 나머지는 칩: `banner.noApi`, `banner.unavailable`, `banner.downloadable`, `banner.downloading`(진행률), `banner.offlineNoDevice`, `banner.noFirebase`, `banner.noAppCheck`, `banner.cloudOff`. 기기 상태는 `LanguageModel.availability({ expectedInputs: [{ type: 'image' }, { type: 'text', languages: ['en'] }] })`(전역 타입은 `src/types/prompt-api.d.ts` 에 최소한만 선언).
- 공통: 머리줄(앱 이름, 언어 고르기, 테마 토글, 온라인 표시, 기기 상태 칩), 탐색줄(점검·점검 목록·라우팅 기록·보고서·설정). 결과 영역 `aria-live="polite"`, 버튼은 글자 라벨, 키보드 초점 보이게.
- 세션 저장: 결과(RoutedResult, 사진 메타)만 localStorage 에(try/catch, 실패해도 동작). 사진 바이트는 저장하지 않는다.

### 2.3 스타일

- `:root` 색 토큰, `[data-theme="light"]` 에서 다시 정의, 기본 다크(`<html data-theme="dark">`), 선택은 localStorage(try/catch). body 에 배경색 명시.
- 시스템 글꼴만. `:lang(ko)` 에만 `word-break: keep-all`(ja·zh 에는 걸지 않는다). body `overflow-wrap: break-word`(anywhere 금지). 숫자·시각 칸 `white-space: nowrap` + `font-variant-numeric: tabular-nums`.
- 390px 폭에서 가로 스크롤 0, 좌우 여백 16px, 표는 좁으면 카드 꼴로. 큰 화면은 전체 너비를 쓴다(ch 최대폭 금지).
- 위험도 색: high 빨강 계열, medium 주황, low 노랑, none 회색. 글자와 함께.

### 2.4 점검 목록 출처 줄 (원문 그대로, 번역 안 함)

| 코드 | 국내 | 해외 |
|---|---|---|
| water_leak | 공동주택 하자의 조사, 보수비용 산정 및 하자판정기준 제48조 https://www.law.go.kr/행정규칙/공동주택하자의조사,보수비용산정및하자판정기준 | 29 CFR 1910.22(a)(3) https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1910/subpart-D/section-1910.22 |
| crack | 같은 기준 제7조 | 29 CFR 1910.22(d)(3) (같은 주소) |
| passage | 소방시설 설치 및 관리에 관한 법률 제16조① https://www.law.go.kr/법령/소방시설설치및관리에관한법률 | 29 CFR 1910.37(a)(3) https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1910/subpart-E/section-1910.37 |
| fire_door | 건축물의 피난·방화구조 등의 기준에 관한 규칙 제14조② https://www.law.go.kr/법령/건축물의피난ㆍ방화구조등의기준에관한규칙 | 29 CFR 1910.37(a)(4) (같은 주소) |
| extinguisher_access | NFTC 101 2.1.1.6 https://www.law.go.kr/행정규칙/소화기구및자동소화장치의화재안전기술기준%28NFTC101%29 | 29 CFR 1910.157(c)(1) https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1910/subpart-L/section-1910.157 |
| exit_sign | NFTC 303 2.3.1.5 https://www.law.go.kr/행정규칙/유도등및유도표지의화재안전기술기준%28NFTC303%29 | 29 CFR 1910.37(b)(4) (1910.37 주소) |
| drain | 공동주택 하자판정기준 제20조① (water_leak 주소) | 29 CFR 1910.22(a)(2) (1910.22 주소) |
| extinguisher_gauge | 소방시설 자체점검사항 등에 관한 고시 별지 제6호 https://www.law.go.kr/행정규칙/소방시설자체점검사항등에관한고시 | 29 CFR 1910.157(c)(4) (1910.157 주소) |

## 3. 10개 언어

- 파일: `src/locales/{en,ko,ja,zh-CN,zh-TW,es,fr,de,pt-BR,vi}.json`, 평평한 키 → 문자열. en 이 기준이고 기본값. 10개 파일의 키 집합이 같고 빈 값 0. 자리표시는 `{name}` 꼴, 언어마다 같은 자리표시 집합.
- 언어 고르기: 저장값 → `navigator.language` 앞부분 맞춤(zh-TW·zh-HK → zh-TW, zh 그 밖 → zh-CN, pt → pt-BR) → en. 바꾸면 `<html lang>` 도 바꾼다.
- 언어 이름은 그 언어로: English, 한국어, 日本語, 简体中文, 繁體中文, Español, Français, Deutsch, Português (Brasil), Tiếng Việt.
- 모델 출력은 enum 코드라 화면 라벨만 번역한다. 모델의 한 줄 소견(영어)은 번역하지 않는다.
- 아래 키는 en·ko 문구를 그대로 쓰고 나머지 8개 언어로 옮긴다. 그 밖 키(탐색, 버튼, 표 머리, 상태 표 등)는 직접 쓴다.

| 키 | en | ko |
|---|---|---|
| app.name | Dead-Zone Inspector | Dead-Zone Inspector |
| item.water_leak | Water stain or leak | 누수 얼룩 |
| item.crack | Crack | 균열 |
| item.passage | Blocked passage | 통로 적치 |
| item.fire_door | Fire door propped open | 열어 고정한 방화문 |
| item.extinguisher_access | Blocked fire extinguisher | 소화기 접근 막힘 |
| item.exit_sign | Exit sign covered or damaged | 비상구·유도 표시 가림·훼손 |
| item.drain | Clogged drain | 배수구 막힘 |
| item.extinguisher_gauge | Extinguisher gauge out of range | 소화기 압력계 범위 |
| see.water_leak | Water stains, drip marks or wet patches on a ceiling, wall or floor | 천장·벽·바닥의 물 얼룩, 물 흐른 자국, 젖은 면 |
| see.crack | Line cracks in walls, columns, ceilings or floors, and water marks along a crack | 벽·기둥·천장·바닥의 선 모양 균열, 균열을 따라 난 물 자국 |
| see.passage | Objects on or in front of an exit, stair door or marked escape route | 비상구·계단 출입구·피난 통로 위나 앞의 물건 |
| see.fire_door | A fire door held open by a wedge, chock, strap or object | 쐐기·고임목·끈·물건으로 열어 둔 방화문 |
| see.extinguisher_access | Objects in front of an extinguisher or cabinet, a locked cabinet, an empty bracket | 소화기·소화기함 앞 물건, 잠긴 함, 빈 거치대 |
| see.exit_sign | An exit sign or marker covered by objects or posters, broken or fallen | 물건·게시물로 가린 유도등·유도표지, 깨짐·떨어짐 |
| see.drain | Soil, trash or leaves on a trench or drain cover, standing water around a drain | 트렌치·배수구 덮개 위 흙·쓰레기·낙엽, 배수구 둘레 고인 물 |
| see.extinguisher_gauge | The gauge needle outside the green band | 바늘이 녹색 칸 밖(빨강·노랑 칸) |
| human.water_leak | A person checks by touch whether it leaks now, and the cause | 지금 새는지(감촉)와 원인은 사람이 확인 |
| human.crack | A person measures whether the crack is 0.3 mm wide or more | 균열 폭 0.3mm 이상인지는 사람이 확인 |
| human.passage | A person confirms the spot is an escape route and checks the width left | 그 자리가 피난시설인지, 남은 통로 폭은 사람이 확인 |
| human.fire_door | Open with no wedge may be a detector-linked self-closing door. A person tests it | 고정물 없이 열린 문은 감지기 연동 자동폐쇄일 수 있어 사람이 확인 |
| human.extinguisher_access | A person checks the number of extinguishers and walking distance | 설치 개수·보행거리는 사람이 확인 |
| human.exit_sign | An unlit sign may be a 3-wire type that is off by design. A person tests it | 불 꺼진 유도등(3선식일 수 있음)은 사람이 확인 |
| human.drain | A person checks long standing water, reverse slope and clogs inside the pipe | 장시간 고임·역물매·관 속 막힘은 사람이 확인 |
| human.extinguisher_gauge | Unreadable needle, no gauge (for example CO2) and the 10-year service life need a person | 바늘이 안 읽히거나 압력계가 없는 소화기, 내용연수(10년)는 사람이 확인 |
| status.ok | OK | 정상 |
| status.problem | Problem | 문제 |
| risk.high | High | 높음 |
| risk.medium | Medium | 중간 |
| risk.low | Low | 낮음 |
| risk.none | None | 없음 |
| ranOn.device | On device | 기기 |
| ranOn.cloud | Cloud | 클라우드 |
| ranOn.replay | Recorded | 기록 |
| ranOn.none | Waiting | 대기 |
| banner.noApi | This browser has no on-device model API. Results come from the cloud model. On-device needs desktop Chrome 139 or later with chrome://flags/#prompt-api-for-gemini-nano-multimodal-input set to Enabled. | 이 브라우저에는 기기 모델 API가 없습니다. 결과는 클라우드 모델이 냅니다. 기기 모델은 데스크톱 Chrome 139 이상에서 chrome://flags/#prompt-api-for-gemini-nano-multimodal-input 을 Enabled로 바꾸면 쓸 수 있습니다. |
| banner.unavailable | The on-device model is not available on this computer. Results come from the cloud model. | 이 컴퓨터에서는 기기 모델을 쓸 수 없습니다. 결과는 클라우드 모델이 냅니다. |
| banner.downloadable | The on-device model is not downloaded yet. Open Settings and press Prepare on-device model. | 기기 모델을 아직 받지 않았습니다. 설정에서 '기기 모델 준비'를 누르세요. |
| banner.downloading | Downloading the on-device model ({pct}%). Until it finishes, results come from the cloud model. | 기기 모델을 받는 중입니다({pct}%). 끝날 때까지 결과는 클라우드 모델이 냅니다. |
| banner.offlineNoDevice | Offline and no on-device model. Photos wait in the queue until you are online. | 오프라인이고 기기 모델이 없습니다. 연결될 때까지 사진은 대기합니다. |
| banner.noFirebase | The cloud path is not set up in this build. | 이 빌드에는 클라우드 경로 설정이 없습니다. |
| banner.noAppCheck | The cloud path is off because App Check is not set up in this build. | 이 빌드에 App Check 설정이 없어 클라우드 경로가 꺼져 있습니다. |
| banner.cloudOff | Cloud is off. Only on-device results are shown. | 클라우드가 꺼져 있습니다. 기기 결과만 보입니다. |
| notice.cloudData | When cloud is on, photos sent up go to the Gemini Developer API free tier. Google may use free tier inputs to improve its products, and human reviewers may read them. Do not send photos with faces, license plates or personal information. | 클라우드를 켜면 올리는 사진은 Gemini Developer API 무료 등급으로 갑니다. 무료 등급 입력은 Google 제품 개선에 쓰일 수 있고 사람 검토자가 볼 수 있습니다. 얼굴·번호판·개인정보가 담긴 사진은 보내지 마세요. |
| judge.intro | Judge mode replays a recorded run. No photo leaves this browser and no model is called. | 심사용 모드는 기록된 실행을 재생합니다. 사진이 이 브라우저를 떠나지 않고 모델도 부르지 않습니다. |
| replay.sampleBanner | Format sample. Not a measurement. | 형식 샘플입니다. 측정값이 아닙니다. |
| report.disclaimer | This report does not replace a legal fire safety inspection or a defect assessment. Items marked for a person need someone on site. | 이 보고서는 법정 소방 점검이나 하자 판정을 대신하지 않습니다. 사람 확인 표시가 있는 항목은 현장에서 사람이 확인해야 합니다. |
| error.format | Only JPEG and PNG photos are supported. | JPEG·PNG 사진만 됩니다. |

RouteReason 13개도 `reason.<코드>` 키로 짧게 번역한다(예: reason.device_first 'Device first' / '기기 먼저').

## 4. 오프라인·설치

- `public/manifest.webmanifest`: name 'Dead-Zone Inspector', short_name 'DZ Inspector', start_url '/', scope '/', display 'standalone', 다크 배경색·테마색, 아이콘 192·512 png 와 maskable 512 png.
- 아이콘: `scripts/make-icons.mjs`(node 내장 zlib 만, 의존성 0)가 단순한 도형 PNG 3개를 `public/icons/` 에 쓴다. 만든 PNG 를 저장소에 둔다.
- 서비스 워커: vite.config.ts 안의 작은 플러그인이 빌드 때 `dist/sw.js` 를 만든다. 사전 캐시 목록 = 빌드 산출 파일 전부 + '/', '/index.html', manifest, 아이콘, `replay/sample-format.json`. 캐시 이름에 목록 해시. 탐색 요청은 네트워크 먼저, 실패하면 캐시한 index.html. 같은 출처 정적 GET 은 캐시 먼저. 다른 출처(firebase·googleapis 등)와 GET 아닌 요청은 건드리지 않는다(캐시 금지). activate 때 옛 캐시 삭제. 등록은 `import.meta.env.PROD` 일 때만.
- 오프라인에서: 껍데기·점검 목록·보고서·심사용 모드가 열린다. 기기 모델이 있으면 판정도 된다.

## 5. 심사용 샘플 (public/replay/sample-format.json)

스키마 `dzi-replay/1`:

```json
{
  "schema": "dzi-replay/1",
  "sample": true,
  "title": "Format sample",
  "recorded_at": null,
  "machine": null,
  "router": "simple",
  "models": { "device": "gemini-nano (chrome)", "cloudLight": "gemini-3.5-flash-lite", "cloudStrong": "gemini-3.8-flash" },
  "photos": [ { "id": "sample-1", "file": null, "license": null, "author": null, "source_url": null } ],
  "results": [ "RoutedResult 꼴" ]
}
```

결과 3줄(기기 확정 1, 클라우드 1, 대기 1). latencyMs 는 null, 바이트는 0, note 는 'sample'. 사진 파일 없음(회색 자리). 재생 화면은 `sample: true` 면 샘플 배너를 띄운다. `src/inference/replay.ts` 에 이 형식의 검증 함수(`parseReplay(json): Replay`, 틀리면 이유를 담은 Error).

## 6. 시험 (vitest, node 환경, DOM 없이)

- `test/locales.test.ts`: 파일 10개, en 과 키 집합 같음, 빈 값 0, U+2014 0, 자리표시 집합 같음.
- `test/prompts.test.ts`: a·b·text_only 스키마 enum = ITEM_CODES, 지시문에 코드 8개가 다 들어 있음, probe.mjs 지시문 a·b 와 글자 같음(probe.mjs 를 fs 로 읽어 템플릿 문자열을 비교하거나, 비교가 어려우면 ITEM_GUIDE·RISK_GUIDE 줄 비교).
- `test/router-simple.test.ts`: 가짜 백엔드로 2.1 의 모든 갈래(기기 확정, 기기 없음 → 클라우드, 오프라인 대기, 클라우드 꺼짐 대기, device_only 기기 없음, cloud_only, 기기 오류 → error_fallback). cloudCalls·bytesOutImage(= 사진 bytes 길이)·offlineComplete 값 확인.
- `test/replay.test.ts`: sample-format.json 이 parseReplay 통과, 틀린 예(item 이 enum 밖) 실패.
- `test/verdict.test.ts`: 응답 검증(정상 JSON, enum 밖, ok 인데 risk high → none, 깨진 JSON).

## 7. 끝내기 전에 직접 돌릴 것 (결과를 그대로 적는다)

1. `/Users/g1mn/aidd-log/tools/workers/heavy.sh npm --prefix /Users/g1mn/work/firebase-2026/app install` 뒤 package.json 에 ^·~ 0.
2. `.../heavy.sh npm --prefix /Users/g1mn/work/firebase-2026/app run build` 종료 0.
3. `.../heavy.sh npm --prefix /Users/g1mn/work/firebase-2026/app test` 종료 0(통과 수 적기).
4. `grep -rn 'AIza' app/src app/dist` 0줄(설정 파일이 없으니 0).
5. python3 -I 로 app/ 에서 node_modules·dist·package-lock.json 을 뺀 파일을 읽어 U+2014 개수 0 확인(맥 bash 3.2 는 $'\u2014' 꼴을 모르니 파이썬에서 chr(0x2014) 로 센다).
6. dist 에 sw.js, manifest.webmanifest, icons/ 3개, replay/sample-format.json 있음. dist 에 PromptApiDirectBackend 코드가 없음(`grep -rl 'direct, dev' app/dist` 0줄, 2.1 규정 반영 줄).
7. `git -C /Users/g1mn/work/firebase-2026 status --short` 에서 이 작업이 바꾼 것이 app/ 안뿐.

마지막 보고: 바꾼 파일 목록, 위 7개를 실제로 돌린 명령과 결과(통과·실패 그대로), 못 한 것과 이유, d.ts 와 이 지시문이 달라서 따른 곳. 추정·자기평가 점수는 쓰지 않는다.
