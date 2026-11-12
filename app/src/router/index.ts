// 라우터 교체는 이 한 줄로 끝난다(FB08 'simple' -> FB09 'self_check').
import type { Router } from '../inference/types';
import { selfCheckRouter } from './self_check';
import { createHintRouter } from './self_check_hint';

export { simpleRouter } from './simple';
export { selfCheckRouter };

export const activeRouter: Router = selfCheckRouter;

// C1 힌트 루프(시험, 설정 스위치 기본 꺼짐, /bench 조건 router_hint)
export const hintRouter = createHintRouter(selfCheckRouter);
