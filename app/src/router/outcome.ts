// 결과를 화면 동작으로 읽는 작은 판정(11-16). 화면 코드(inspect·home)와 시험이 같은 함수를 쓴다.
import type { BackendStatus, RoutedResult } from '../inference/types';

const QUOTA = /429|RESOURCE_EXHAUSTED|quota/i;

/** 클라우드를 부를 수 있는 빌드인가(Firebase 설정과 App Check 가 있다). 사용자 스위치와는 따로 본다 */
export function cloudConfigured(st: BackendStatus | null): boolean {
  return !!st && st.firebaseConfigured && st.appCheck !== 'off';
}

/** 클라우드 스위치가 꺼져 있어서 기다리는 결과인가(마지막 대기 단계의 이유가 cloud_off) */
export function waitingOnCloudSwitch(r: RoutedResult | null): boolean {
  if (!r || r.pending === 'none') return false;
  const last = r.steps[r.steps.length - 1];
  return !!last && last.ranOn === 'none' && last.reason === 'cloud_off';
}

/** 기기 모델이 없어서 판정이 하나도 없는 채로 클라우드 스위치를 기다리는가 */
export function stuckWithoutDevice(r: RoutedResult | null): boolean {
  return !!r && r.final === null && r.pending === 'needs_device_model' && waitingOnCloudSwitch(r);
}

/** 클라우드 무료 한도(429)에 걸려 끝나지 못한 결과인가. 이때 화면은 심사용 모드(기록 재생)로 안내한다 */
export function cloudLimitHit(r: RoutedResult | null): boolean {
  return !!r && r.pending !== 'none' && r.steps.some((s) => typeof s.error === 'string' && QUOTA.test(s.error));
}
