"""영상 v2: v1 화면 조각에 보이는 기기 측정 빌드의 알림 줄('The cloud path is off because App Check is not set up in this build.',
언어별 같은 자리)을 같은 크기의 고지 줄로 덮는다. 그 녹화는 기기 전용 측정 빌드(dist-device-bench)를 네트워크를 끈 채 돌린 것이라
덮는 글은 그 사실만 적는다: 'On-device bench build, network off'.
  python3 -I cover_banner.py <inputs 폴더> <출력 폴더> [--probe]
알림 줄이 보이는 프레임만 덮는다(왼쪽 주황 테두리 색을 프레임마다 재서 구간을 만든다). 스크롤로 자리가 바뀐 프레임은 덮지 않는다.
--probe 는 구간만 출력하고 영상은 만들지 않는다. 결과: <출력>/<이름>-v2.mp4, <출력>/cover-banner.json
"""
import json
import os
import subprocess
import sys

inp, out = sys.argv[1:3]
probe = "--probe" in sys.argv[3:]
os.makedirs(out, exist_ok=True)
FPS = 30
FONT = "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"
NOTE = "On-device bench build, network off"
# 알림 줄 자리(조각 좌표). 원본 1920x1080 화면: x 24..1872, y 204..270(11-17 v1 프레임 화소로 잼, 테두리 색 239,180,42).
# hook.mp4 는 앱 화면을 2/3 로 줄여 (592,190) 에 얹은 합성이라 같은 자리를 옮긴 값.
# 덮개는 둥근 모서리 테두리까지 덮도록 사방 4px 넓힌다(11-17 첫 렌더 0px·둘째 2px 에서 모서리 주황 줄이 남았다)
BASE = (20, 200, 1856, 74)
HOOK = (592 + round(BASE[0] * 2 / 3), 190 + round(BASE[1] * 2 / 3), round(BASE[2] * 2 / 3), round(BASE[3] * 2 / 3))
CLIPS = {"hook": HOOK, "device": BASE, "log": BASE, "three": BASE, "report": BASE}


def amber(px):
    r, g, b = px
    return r > 200 and 140 < g < 215 and b < 100


def windows(name, rect):
    x, y, w, h = rect
    sx, sy, sh = x + 6, y + 10, h - 20  # 왼쪽 주황 테두리(원본 x 24~31) 안쪽 세로 띠(폭 2)
    cmd = ["ffmpeg", "-hide_banner", "-v", "error", "-i", os.path.join(inp, f"{name}.mp4"),
           "-vf", f"format=rgb24,crop=2:{sh}:{sx}:{sy}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    fsz = 2 * sh * 3
    hits = []
    for i in range(len(raw) // fsz):
        fr = raw[i * fsz:(i + 1) * fsz]
        px = [tuple(fr[j:j + 3]) for j in range(0, fsz, 6)]  # 띠의 왼쪽 열
        hits.append(sum(1 for p in px if amber(p)) / len(px) >= 0.8)
    wins, start = [], None
    for i, on in enumerate(hits + [False]):
        if on and start is None:
            start = i
        if not on and start is not None:
            wins.append((round(start / FPS, 3), round(i / FPS, 3)))
            start = None
    return wins, len(hits)


report = {"note": NOTE, "rects": {}, "windows": {}, "frames": {}}
for name, rect in CLIPS.items():
    wins, n = windows(name, rect)
    report["rects"][name] = rect
    report["windows"][name] = wins
    report["frames"][name] = n
    print(f"[cover] {name}: 프레임 {n}, 덮는 구간 {wins}", flush=True)
    if probe:
        continue
    x, y, w, h = rect
    fs = round(h * 0.45)
    # 구간 끝에 한 프레임 여유(스크롤 직전 프레임까지)
    en = "+".join(f"between(t,{a:.3f},{b + 1 / FPS:.3f})" for a, b in wins) or "0"
    tf = os.path.join(out, f"{name}-note.txt")
    open(tf, "w", encoding="utf-8").write(NOTE)
    vf = (f"drawbox=x={x}:y={y}:w={w}:h={h}:color=0x161B22@1.0:t=fill:enable='{en}',"
          f"drawbox=x={x}:y={y}:w={w}:h={h}:color=0x30363D@1.0:t=2:enable='{en}',"
          f"drawtext=fontfile={FONT}:textfile={tf}:expansion=none:fontsize={fs}:fontcolor=0x9DA7B3:x={x + round(h * 0.4)}:y={y}+({h}-th)/2:enable='{en}'")
    dst = os.path.join(out, f"{name}-v2.mp4")
    subprocess.run(["ffmpeg", "-hide_banner", "-y", "-v", "error", "-i", os.path.join(inp, f"{name}.mp4"), "-vf", vf,
                    "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", "-an", dst], check=True)
    print(f"[cover] {name}-v2.mp4", flush=True)
json.dump(report, open(os.path.join(out, "cover-banner.json"), "w"), indent=1)
