"""영상 v2 s06 조각: capture-judge.mjs 녹화(심사용 재생, 시험 반 router 기록) -> inputs/cloud.mp4(1920x1080, 30fps, 소리 없음).
  python3 -I make_cloud_clip.py <녹화 폴더(capture/v2-judge)> <출력 폴더(inputs)> [--pad 14.0]
cast.start 부터 end 까지 프레임을 표시 시각 그대로 잇는다(자르지 않음). 모자라면 마지막 화면을 늘린다.
"""
import json
import os
import subprocess
import sys

cap, out = sys.argv[1:3]
pad = float(sys.argv[sys.argv.index("--pad") + 1]) if "--pad" in sys.argv else 14.0
FPS = 30
fr = sorted(json.load(open(os.path.join(cap, "frames.json")))["frames"], key=lambda f: f["ts"])
mk = {m["name"]: m for m in json.load(open(os.path.join(cap, "marks.json")))}
a, b = mk["cast.start"]["ts"], mk["end"]["ts"]
before = [f for f in fr if f["ts"] <= a]
seq = ([before[-1]] if before else []) + [f for f in fr if a < f["ts"] < b]
if not seq:
    raise SystemExit("프레임 없음")
lst = os.path.join(out, "cloud.concat.txt")
total = 0.0
with open(lst, "w") as fh:
    for i, f in enumerate(seq):
        s = max(a, f["ts"])
        e = seq[i + 1]["ts"] if i + 1 < len(seq) else b
        d = max(0.0, e - s)
        if d <= 0:
            continue
        fh.write(f"file '{os.path.abspath(os.path.join(cap, 'frames', f['file']))}'\nduration {d:.4f}\n")
        total += d
    fh.write(f"file '{os.path.abspath(os.path.join(cap, 'frames', seq[-1]['file']))}'\n")
vf = f"fps={FPS},scale=1920:1080:force_original_aspect_ratio=decrease:flags=lanczos,pad=1920:1080:0:0:color=0x0D1117,format=yuv420p"
if pad > total:
    vf += f",tpad=stop_mode=clone:stop_duration={pad - total:.3f}"
dst = os.path.join(out, "cloud.mp4")
p = subprocess.run(["ffmpeg", "-hide_banner", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-vf", vf, "-r", str(FPS),
                    "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", "-an", dst], capture_output=True, text=True)
if p.returncode != 0:
    raise SystemExit(p.stderr[-2000:])
os.remove(lst)
opened = {k: round(v["ts"] - a, 2) for k, v in mk.items() if k.startswith("row.")}
info = {"from": os.path.basename(os.path.abspath(cap)), "content_s": round(total, 2), "padded_to": pad, "rows_opened_at_s": opened}
json.dump(info, open(os.path.join(out, "cloud-clip.json"), "w"), indent=1)
print(f"[cloud] cloud.mp4 내용 {total:.2f}s, 줄 펼침 {opened}", flush=True)
