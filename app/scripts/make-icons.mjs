#!/usr/bin/env node
// 단순한 도형 PNG 아이콘 3개(192, 512, maskable 512)를 public/icons/ 에 쓴다. node 내장 zlib 만 쓴다.
// 그림: 어두운 바탕, 경고 삼각형(주황) 안에 신호 끊김 막대 3개.
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';

const OUT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'public', 'icons');
const CRC = new Int32Array(256).map((_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c; });
const crc32 = (buf) => { let c = -1; for (const b of buf) c = CRC[(c ^ b) & 0xff] ^ (c >>> 8); return (c ^ -1) >>> 0; };
function chunk(type, data) {
  const len = Buffer.alloc(4); len.writeUInt32BE(data.length);
  const td = Buffer.concat([Buffer.from(type, 'ascii'), data]);
  const crc = Buffer.alloc(4); crc.writeUInt32BE(crc32(td));
  return Buffer.concat([len, td, crc]);
}
function png(size, pad) {
  const bg = [15, 20, 23], tri = [255, 159, 67], bar = [15, 20, 23], dim = [90, 60, 30];
  const raw = Buffer.alloc((size * 3 + 1) * size);
  const inset = size * pad;
  const ax = size / 2, ay = inset + size * 0.08, by = size - inset - size * 0.1, half = (by - ay) * 0.62;
  for (let y = 0; y < size; y++) {
    raw[y * (size * 3 + 1)] = 0;
    for (let x = 0; x < size; x++) {
      let c = bg;
      const t = (y - ay) / (by - ay);
      if (t >= 0 && t <= 1 && Math.abs(x - ax) <= half * t) {
        c = tri;
        // 막대 3개(낮은 것부터), 셋째는 흐리게(신호 없음)
        const bw = (by - ay) * 0.09, gap = bw * 0.6, base = by - (by - ay) * 0.12;
        for (let i = 0; i < 3; i++) {
          const x0 = ax - (bw * 1.5 + gap) + i * (bw + gap), hgt = (by - ay) * (0.16 + 0.12 * i);
          if (x >= x0 && x < x0 + bw && y <= base && y >= base - hgt) c = i === 2 ? dim : bar;
        }
      }
      const o = y * (size * 3 + 1) + 1 + x * 3;
      raw[o] = c[0]; raw[o + 1] = c[1]; raw[o + 2] = c[2];
    }
  }
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(size, 0); ihdr.writeUInt32BE(size, 4); ihdr[8] = 8; ihdr[9] = 2; ihdr[10] = 0; ihdr[11] = 0; ihdr[12] = 0;
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ihdr), chunk('IDAT', zlib.deflateSync(raw, { level: 9 })), chunk('IEND', Buffer.alloc(0))]);
}
fs.mkdirSync(OUT, { recursive: true });
for (const [name, size, pad] of [['icon-192.png', 192, 0.06], ['icon-512.png', 512, 0.06], ['icon-maskable-512.png', 512, 0.18]]) {
  fs.writeFileSync(path.join(OUT, name), png(size, pad));
  console.log(name);
}
