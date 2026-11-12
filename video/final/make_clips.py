"""FB14 장면 조각: 녹화 프레임(Page.startScreencast, 시각 ts) -> 30fps mp4. 기기 응답을 기다리는 구간은 잘라 낸다(장면에 'waits cut' 표시).
  python3 -I make_clips.py <녹화 폴더> <repo 폴더> <출력 폴더(inputs)>
만드는 것(1920x1080, 30fps, 소리 없음):
  app-hook.mp4    비상구 결과가 뜬 뒤(자르지 않음)
  hook.mp4        첫 장면: 지하주차장 사진(어둡게) 위에 app-hook 을 오른쪽 2/3 크기로
  device.mp4      균열: 사진 넣기 -> (대기 잘림) -> 결과 -> 단계 펼침
  three.mp4       오프라인 세 장: 넣기 -> 결과 1·2·3(대기 잘림)
  log.mp4         라우팅 기록 화면과 스크롤
  report.mp4      보고서와 언어 10개 전환
  broll-01.mp4    공개 CC 사진 세 장(주차장·누수·방화문), 0.5초 겹침
  clips.json      조각마다 원본 구간, 잘린 대기 초(장면 표시 근거)
"""
import json
import os
import subprocess
import sys

cap, repo, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True)
FPS = 30
fr = json.load(open(os.path.join(cap, "frames.json")))["frames"]
fr = sorted(fr, key=lambda f: f["ts"])
mk = {m["name"]: m for m in json.load(open(os.path.join(cap, "marks.json")))}
M = lambda n: mk[n]["ts"]
info = {}


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        print(p.stderr[-2000:], flush=True)
        raise SystemExit(f"ffmpeg 실패: {' '.join(cmd[:8])}")


def frames_in(a, b):
    """[a,b] 동안 보인 프레임과 각 표시 시간. 시작 시각에 보이던 프레임(a 이전 마지막)부터."""
    before = [f for f in fr if f["ts"] <= a]
    inside = [f for f in fr if a < f["ts"] < b]
    seq = ([before[-1]] if before else []) + inside
    if not seq:
        raise SystemExit(f"프레임 없음 {a}..{b}")
    out_ = []
    for i, f in enumerate(seq):
        s = max(a, f["ts"])
        e = seq[i + 1]["ts"] if i + 1 < len(seq) else b
        out_.append((f["file"], max(0.0, e - s)))
    return out_


def clip(name, segs, pad_to=None):
    lst = os.path.join(out, f"{name}.concat.txt")
    total, parts, cut = 0.0, [], 0.0
    with open(lst, "w") as fh:
        last = None
        for i, (a, b) in enumerate(segs):
            if i:
                cut += a - segs[i - 1][1]
            parts.append({"src_a": round(a - M("cast.start"), 3), "src_b": round(b - M("cast.start"), 3), "clip_at": round(total, 3)})
            for f, d in frames_in(a, b):
                if d <= 0:
                    continue
                fh.write(f"file '{os.path.join(cap, 'frames', f)}'\nduration {d:.4f}\n")
                total += d
                last = f
        fh.write(f"file '{os.path.join(cap, 'frames', last)}'\n")
    # 프레임이 1920x1080 이 아니면(창 크기 차이) 비율을 지키고 아래를 앱 배경색으로 채운다(늘리지 않음)
    vf = f"fps={FPS},scale=1920:1080:force_original_aspect_ratio=decrease:flags=lanczos,pad=1920:1080:0:0:color=0x0D1117,format=yuv420p"
    if pad_to and pad_to > total:
        vf += f",tpad=stop_mode=clone:stop_duration={pad_to - total:.3f}"
    dst = os.path.join(out, f"{name}.mp4")
    run(["ffmpeg", "-hide_banner", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-vf", vf, "-r", str(FPS),
         "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", "-an", dst])
    os.remove(lst)
    info[name] = {"segments": parts, "content_s": round(total, 2), "padded_to": pad_to, "waits_cut_s": round(cut, 1)}
    print(f"[clips] {name}: {total:.1f}s 내용, 대기 잘림 {cut:.1f}s", flush=True)


# 첫 장면: 결과가 뜬 순간부터(0.15초 앞) 다음 사진 넣기 전까지, 모자라면 마지막 화면 유지
clip("app-hook", [(M("hook.result") - 0.15, M("device.add") - 0.1)], pad_to=14.5)
# 균열: 넣고 1.5초 -> 결과 0.3초 앞부터 끝까지
clip("device", [(M("device.add") - 0.3, M("device.add") + 1.5), (M("device.result") - 0.3, M("device.end"))], pad_to=20.0)
# 세 장
segs = [(M("three.add") - 0.3, M("three.add") + 1.2)]
for i in (1, 2, 3):
    r = M(f"three.result.{i}")
    segs.append((r - 0.3, r + 1.6))
segs[-1] = (segs[-1][0], M("three.end"))
clip("three", segs, pad_to=16.0)
clip("log", [(M("log.start"), M("log.end"))], pad_to=26.0)
clip("report", [(M("report.start"), M("report.end"))], pad_to=16.0)

# hook 합성: 배경 사진 꽉 채움(어둡게) + 앱 화면 1280x720 을 (592,190) 에, 테두리
bg = os.path.join(repo, "field/public-cc/images/q-garage-4.jpg")
run(["ffmpeg", "-hide_banner", "-y", "-v", "error", "-loop", "1", "-framerate", str(FPS), "-t", "14.5", "-i", bg, "-i", os.path.join(out, "app-hook.mp4"),
     "-filter_complex",
     "[0:v]scale=1920:1080:force_original_aspect_ratio=increase:flags=lanczos,crop=1920:1080,eq=brightness=-0.18:saturation=0.85,"
     "drawbox=x=580:y=178:w=1304:h=744:color=black@0.55:t=fill[bg];"
     "[1:v]scale=1280:720:flags=lanczos,drawbox=x=0:y=0:w=1280:h=720:color=0x4DA3FF@0.9:t=3[app];"
     "[bg][app]overlay=x=592:y=190:shortest=1,format=yuv420p",
     "-t", "14.5", "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-an", os.path.join(out, "hook.mp4")])
info["hook"] = {"background": "q-garage-4", "app_rect_px": [592, 190, 1280, 720], "from": "app-hook.mp4"}
print("[clips] hook 합성", flush=True)

# B롤: 세 장 4.5초씩, 0.5초 겹침 = 12.5초
ph = [os.path.join(repo, f"field/public-cc/images/{i}.jpg") for i in ("q-garage-5", "q2-leak-5", "q-door-4")]
cover = "scale=1920:1080:force_original_aspect_ratio=increase:flags=lanczos,crop=1920:1080,setsar=1,fps=30,format=yuv420p"
args = ["ffmpeg", "-hide_banner", "-y", "-v", "error"]
for p in ph:
    args += ["-loop", "1", "-framerate", str(FPS), "-t", "4.5", "-i", p]
fc = f"[0:v]{cover}[a];[1:v]{cover}[b];[2:v]{cover}[c];[a][b]xfade=transition=fade:duration=0.5:offset=4.0[ab];[ab][c]xfade=transition=fade:duration=0.5:offset=8.0,format=yuv420p"
run(args + ["-filter_complex", fc, "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-an", os.path.join(out, "broll-01.mp4")])
info["broll-01"] = {"photos": ["q-garage-5", "q2-leak-5", "q-door-4"], "each_s": 4.5, "xfade_s": 0.5}
print("[clips] broll-01", flush=True)
json.dump(info, open(os.path.join(out, "clips.json"), "w"), indent=1)
