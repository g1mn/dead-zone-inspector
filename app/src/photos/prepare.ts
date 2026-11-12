// 사진 준비: JPEG·PNG 만, 긴 변 1024px 이하로 다시 그려 JPEG 0.85(EXIF 없음), sha256 은 crypto.subtle.
import type { PhotoInput } from '../inference/types';

export class FormatError extends Error {
  constructor() { super('error.format'); }
}

export async function sha256Hex(data: ArrayBuffer | Uint8Array): Promise<string> {
  const buf = data instanceof Uint8Array ? data : new Uint8Array(data);
  const d = await crypto.subtle.digest('SHA-256', buf as BufferSource);
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, '0')).join('');
}

export function idOf(name: string): string {
  return name.replace(/\.[^.]+$/, '');
}

export async function preparePhoto(blob: Blob, name: string): Promise<PhotoInput> {
  const okType = /^image\/(jpeg|png)$/.test(blob.type) || (!blob.type && /\.(jpe?g|png)$/i.test(name));
  if (!okType) throw new FormatError();
  const original = new Uint8Array(await blob.arrayBuffer());
  const bmp = await createImageBitmap(blob);
  const scale = Math.min(1, 1024 / Math.max(bmp.width, bmp.height));
  const w = Math.max(1, Math.round(bmp.width * scale));
  const h = Math.max(1, Math.round(bmp.height * scale));
  let jpeg: Blob;
  if (typeof OffscreenCanvas !== 'undefined') {
    const c = new OffscreenCanvas(w, h);
    c.getContext('2d')!.drawImage(bmp, 0, 0, w, h);
    jpeg = await c.convertToBlob({ type: 'image/jpeg', quality: 0.85 });
  } else {
    const c = document.createElement('canvas');
    c.width = w;
    c.height = h;
    c.getContext('2d')!.drawImage(bmp, 0, 0, w, h);
    jpeg = await new Promise<Blob>((res, rej) => c.toBlob((b) => (b ? res(b) : rej(new Error('encode'))), 'image/jpeg', 0.85));
  }
  bmp.close();
  const bytes = new Uint8Array(await jpeg.arrayBuffer());
  return {
    id: idOf(name), name, mime: 'image/jpeg', bytes, width: w, height: h,
    sha256Original: await sha256Hex(original), sha256Sent: await sha256Hex(bytes),
    thumbUrl: URL.createObjectURL(jpeg), privacyFlag: false,
  };
}
