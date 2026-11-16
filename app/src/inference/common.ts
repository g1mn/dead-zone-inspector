// 백엔드 공용: 클라우드 호출 간격 큐, 바이트 계산, 기기 상태.
import type { DeviceAvailability } from './types';
import { EXPECTED_INPUTS, promptApi } from '../types/prompt-api';

/** 클라우드 호출 사이 최소 간격을 지키는 큐(기본 4000ms 는 설정값이지 측정값이 아니다) */
export class CloudQueue {
  private tail: Promise<unknown> = Promise.resolve();
  private last = 0;
  constructor(private minMs: () => number, private now: () => number = () => Date.now(), private wait: (ms: number) => Promise<void> = (ms) => new Promise((r) => setTimeout(r, ms))) {}
  run<T>(fn: () => Promise<T>): Promise<T> {
    const p = this.tail.then(async () => {
      const gap = this.minMs() - (this.now() - this.last);
      if (this.last > 0 && gap > 0) await this.wait(gap);
      try {
        return await fn();
      } finally {
        this.last = this.now();
      }
    });
    this.tail = p.catch(() => undefined);
    return p;
  }
}

/**
 * 11-16: p 가 ms 안에 안 끝나면 onTimeout() 값으로 끝낸다(p 는 버린다). 기기 모델 호출이 답 없이 멈춘 적이 있어서
 * (FB11 11-12, 20분 넘게) 앱도 측정기처럼 시간을 끊는다. ms 가 0 이하면 끊지 않는다.
 */
export function withTimeout<T>(p: Promise<T>, ms: number, onTimeout: () => T): Promise<T> {
  if (!(ms > 0)) return p;
  return new Promise<T>((resolve, reject) => {
    let done = false;
    const timer = setTimeout(() => {
      if (done) return;
      done = true;
      resolve(onTimeout());
    }, ms);
    p.then(
      (v) => { if (!done) { done = true; clearTimeout(timer); resolve(v); } },
      (e) => { if (!done) { done = true; clearTimeout(timer); reject(e); } },
    );
  });
}

export function bytesOf(s: string): number {
  return new TextEncoder().encode(s).length;
}

export function toBase64(bytes: Uint8Array): string {
  let s = '';
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(s);
}

export async function deviceAvailability(): Promise<DeviceAvailability> {
  const lm = promptApi();
  if (!lm) return 'no_api';
  try {
    return await lm.availability({ expectedInputs: EXPECTED_INPUTS });
  } catch {
    return 'unavailable';
  }
}
