// Firebase 앱·App Check·AI Logic 초기화(한 번만).
// 배포 빌드: reCAPTCHA Enterprise 사이트 키가 있으면 그 공급자, 없으면 App Check 끔(클라우드 경로 꺼짐, 배너 noAppCheck).
// 개발 서버·측정 전용 빌드: 디버그 공급자(토큰은 vite.config.ts 가 ~/.config 에서 읽는다. 배포 빌드에는 0).
import { initializeApp, type FirebaseApp } from 'firebase/app';
import { initializeAppCheck, ReCaptchaEnterpriseProvider } from 'firebase/app-check';
import { getAI, GoogleAIBackend, type AI } from 'firebase/ai';
import { APPCHECK_DEBUG_TOKEN, firebaseConfig, recaptchaSiteKey } from './config';

export interface FirebaseHandles { app: FirebaseApp; ai: AI; appCheck: 'debug' | 'recaptcha_enterprise' | 'off' }

let handles: FirebaseHandles | null | undefined;

export function firebaseHandles(): FirebaseHandles | null {
  if (handles !== undefined) return handles;
  const cfg = firebaseConfig();
  if (!cfg) return (handles = null);
  const app = initializeApp(cfg);
  let appCheck: FirebaseHandles['appCheck'] = 'off';
  const siteKey = recaptchaSiteKey();
  try {
    if (APPCHECK_DEBUG_TOKEN !== null) {
      (self as unknown as { FIREBASE_APPCHECK_DEBUG_TOKEN?: string | boolean }).FIREBASE_APPCHECK_DEBUG_TOKEN = APPCHECK_DEBUG_TOKEN;
      initializeAppCheck(app, { provider: new ReCaptchaEnterpriseProvider(siteKey || 'debug-provider'), isTokenAutoRefreshEnabled: true });
      appCheck = 'debug';
    } else if (siteKey) {
      initializeAppCheck(app, { provider: new ReCaptchaEnterpriseProvider(siteKey), isTokenAutoRefreshEnabled: true });
      appCheck = 'recaptcha_enterprise';
    }
  } catch {
    appCheck = 'off';
  }
  const ai = getAI(app, { backend: new GoogleAIBackend(), useLimitedUseAppCheckTokens: true });
  return (handles = { app, ai, appCheck });
}
