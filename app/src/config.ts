// 공개 설정 읽기. 파일이 없어도 빌드가 된다(import.meta.glob 은 없는 파일이면 빈 객체).
// app/firebase-config.json 은 tools/f0-config.sh 가 A3 뒤에 쓴다. 이 코드는 만들지 않는다.
export interface FirebaseWebConfig {
  apiKey: string;
  authDomain: string;
  projectId: string;
  storageBucket: string;
  messagingSenderId: string;
  appId: string;
  measurementId?: string;
}

const fb = import.meta.glob('../firebase-config.json', { eager: true, import: 'default' }) as Record<string, Partial<FirebaseWebConfig>>;
const ac = import.meta.glob('../appcheck-config.json', { eager: true, import: 'default' }) as Record<string, { recaptchaEnterpriseSiteKey?: string }>;

declare const __DEVICE_BENCH__: boolean;
/** 기기 전용 측정 빌드(VITE_DEVICE_BENCH=1). 실제 프로젝트가 아닌 자리표시 값이라 클라우드 호출은 되지 않는다 */
export const DEVICE_BENCH: boolean = __DEVICE_BENCH__;
const DEVICE_BENCH_CONFIG: FirebaseWebConfig = {
  apiKey: 'device-bench-placeholder', authDomain: '', projectId: 'dzi-device-bench', storageBucket: '', messagingSenderId: '0', appId: '1:0:web:device-bench',
};

export function firebaseConfig(): FirebaseWebConfig | null {
  if (DEVICE_BENCH) return DEVICE_BENCH_CONFIG;
  const c = Object.values(fb)[0];
  if (!c || !c.apiKey || !c.projectId || !c.appId) return null;
  return c as FirebaseWebConfig;
}

export function recaptchaSiteKey(): string {
  if (DEVICE_BENCH) return '';
  return Object.values(ac)[0]?.recaptchaEnterpriseSiteKey ?? '';
}

declare const __APPCHECK_DEBUG_TOKEN__: string | boolean | null;
declare const __BENCH_BUILD__: boolean;
declare const __REPLAY_RUNS__: string[];

/** 개발 서버와 측정 전용 빌드에서만 값이 있다. 배포 빌드는 null. */
export const APPCHECK_DEBUG_TOKEN: string | boolean | null = __APPCHECK_DEBUG_TOKEN__;
export const BENCH_BUILD: boolean = __BENCH_BUILD__;
/** public/replay/run-*.json 파일 이름(빌드 때 목록). 마지막이 최신 */
export const REPLAY_RUNS: string[] = __REPLAY_RUNS__;
