"""PWA 검사기 자체 시험용 작은 사이트 두 개(FB10). 표준 라이브러리만.
  python3 -I make-fixture.py <출력 폴더>
good/: manifest(아이콘 192·512·maskable 512, standalone) + 서비스 워커(index 사전 캐시) -> 설치 가능 오류 0, 워커 등록, 서버를 꺼도 다시 열림이 기대값.
bad/: manifest 도 워커도 없음 -> 설치 가능 오류 1개 이상이 기대값. 검사기가 오류를 실제로 잡는지 본다.
"""
import json, os, struct, sys, zlib


def png(path, size, rgb):
    raw = b"".join(b"\x00" + bytes(rgb) * size for _ in range(size))
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)) \
        + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(data)


out = sys.argv[1]
g, b = os.path.join(out, "good"), os.path.join(out, "bad")
os.makedirs(os.path.join(g, "icons"), exist_ok=True)
os.makedirs(b, exist_ok=True)
png(os.path.join(g, "icons", "192.png"), 192, (31, 111, 235))
png(os.path.join(g, "icons", "512.png"), 512, (31, 111, 235))
png(os.path.join(g, "icons", "maskable-512.png"), 512, (31, 111, 235))
manifest = {
    "name": "PWA check fixture", "short_name": "Fixture", "start_url": "/", "scope": "/", "display": "standalone",
    "background_color": "#0b0f14", "theme_color": "#0b0f14",
    "icons": [
        {"src": "/icons/192.png", "sizes": "192x192", "type": "image/png"},
        {"src": "/icons/512.png", "sizes": "512x512", "type": "image/png"},
        {"src": "/icons/maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
    ],
}
with open(os.path.join(g, "manifest.webmanifest"), "w") as f:
    json.dump(manifest, f, indent=1)
page = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>{head}</head><body><h1>{title}</h1><p>fixture page for the PWA checker</p>{body}</body></html>
"""
with open(os.path.join(g, "index.html"), "w") as f:
    f.write(page.format(title="Fixture good", head='<link rel="manifest" href="/manifest.webmanifest"><meta name="theme-color" content="#0b0f14">',
                        body="<script>if('serviceWorker' in navigator){navigator.serviceWorker.register('/sw.js');}</script>"))
sw = """const C='fixture-v1';const P=['/','/index.html','/manifest.webmanifest','/icons/192.png','/icons/512.png'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(C).then(c=>c.addAll(P)).then(()=>self.skipWaiting()));});
self.addEventListener('activate',e=>{e.waitUntil(self.clients.claim());});
self.addEventListener('fetch',e=>{if(e.request.method!=='GET')return;const u=new URL(e.request.url);if(u.origin!==location.origin)return;
if(e.request.mode==='navigate'){e.respondWith(fetch(e.request).catch(()=>caches.match('/index.html')));return;}
e.respondWith(caches.match(e.request).then(r=>r||fetch(e.request)));});
"""
with open(os.path.join(g, "sw.js"), "w") as f:
    f.write(sw)
with open(os.path.join(b, "index.html"), "w") as f:
    f.write(page.format(title="Fixture bad", head="", body=""))
print(f"[fixture] {g} {b}")
