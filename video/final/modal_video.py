"""FB14 영상 최종 렌더를 Modal C08 에서 돌린다(11-12: oci-devbase·vipart-dev SSH 가 포트 22 시간 초과라 서버 대신).

  MODAL_PROFILE=g1mn-ws modal run /Users/g1mn/work/firebase-2026/video/final/modal_video.py --step capture --run r1
      실제 앱(app/dist-device-bench, Firebase AI Logic ONLY_ON_DEVICE)을 Chrome 157 에서 기기 모델(Gemini Nano)로 돌리며
      네트워크를 끈 채 화면을 녹화한다. 결과는 Modal 볼륨 fb14-video:/<run>/capture/
  MODAL_PROFILE=g1mn-ws modal run /Users/g1mn/work/firebase-2026/video/final/modal_video.py --step render --run r1
      볼륨의 녹화 + 이 폴더(장면표·대본·카드·render.py)로 render.sh 를 돌린다(카드 그림, 장면 조각, TTS, 최종 렌더, v0, 검사 프레임,
      PWA 설치 가능 검사). 결과는 fb14-video:/<run>/final/ 에 두고, 맥으로는 modal volume get 으로 받는다.
비밀값·토큰·팀원 사진은 보내지 않는다(올리는 것: 앱 빌드 2개, 공개 CC 사진, bench/summary.json, 앱 소스 일부, 이 폴더 스크립트).
비용 상한은 이 대회 Modal $5(approvals.json A7). 쓴 값은 task-FB14.json 에 적는다.
"""

import json
import os
import pathlib
import shutil
import subprocess
import time

import modal

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1] if len(HERE.parents) > 1 else HERE  # 컨테이너 안에서는 /root/modal_video.py 로 다시 읽힌다
CHROME_DEB = "https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb"
NODE_VER = "v24.15.0"
NODE_URL = f"https://nodejs.org/dist/{NODE_VER}/node-{NODE_VER}-linux-x64.tar.xz"
KOKORO = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"
KOKORO_SHA = {
    "kokoro-v1.0.onnx": "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5",
    "voices-v1.0.bin": "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
}
CHROME_ARGS = "--no-sandbox --disable-dev-shm-usage --ozone-platform=x11"
PHOTOS = ["q-exit-6", "q2-crack-5", "q2-leak-2", "drain-5", "q-passage-1", "q-garage-5", "q-garage-4", "q2-leak-5", "q-door-4"]

base = (
    # modal_bench.py 와 같은 앞부분(이미지 층 재사용)
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("ca-certificates", "curl", "xz-utils", "xvfb", "xauth", "procps")
    .run_commands(
        f"curl -fsSL -o /tmp/chrome.deb {CHROME_DEB}",
        "apt-get update && apt-get install -y --no-install-recommends /tmp/chrome.deb && rm -f /tmp/chrome.deb && rm -rf /var/lib/apt/lists/*",
        f"curl -fsSL {NODE_URL} | tar -xJ -C /opt && ln -sf /opt/node-{NODE_VER}-linux-x64/bin/node /usr/local/bin/node",
        "google-chrome --version && node --version",
    )
)
image = (
    base.apt_install("fonts-noto-core", "fonts-noto-cjk", "fonts-noto-mono")
    .run_commands(
        # ffmpeg 7 이상 정적 빌드(render.py 의 -/vf, drawtext y_align). 데비안 12 기본 ffmpeg 은 5.1 이라 쓰지 않는다.
        # 11-12: johnvansickle 7.0.2 정적 빌드에는 drawtext 가 없어(No such filter) BtbN GPL 빌드(libfreetype 포함)로 바꿈
        "curl -fsSL --retry 3 -o /tmp/ff.txz https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-linux64-gpl.tar.xz"
        " && mkdir -p /tmp/ff && tar -xJf /tmp/ff.txz -C /tmp/ff"
        " && cp $(find /tmp/ff -type f -name ffmpeg | head -1) /usr/local/bin/ffmpeg && cp $(find /tmp/ff -type f -name ffprobe | head -1) /usr/local/bin/ffprobe"
        " && rm -r /tmp/ff /tmp/ff.txz && ffmpeg -hide_banner -version | head -1 && ffmpeg -hide_banner -filters | grep -E ' (drawtext|zoompan|loudnorm|ebur128|xfade) '",
        "mkdir -p /models"
        + "".join(f" && curl -fsSL --retry 3 -o /models/{n} {KOKORO}/{n} && echo '{h}  /models/{n}' | sha256sum -c -" for n, h in KOKORO_SHA.items()),
    )
    .pip_install("kokoro-onnx==0.6.1", "soundfile")
    .apt_install("fonts-dejavu-core")
    .pip_install("Pillow==11.3.0")  # video-kit review/extract.py
)

vol = modal.Volume.from_name("fb14-video", create_if_missing=True)
app = modal.App("fb14-video", tags={"contest": "firebase-buildhybridai-2026", "task": "fb14"})

cap_image = (
    image.add_local_dir(str(REPO / "app" / "dist-device-bench"), "/work/site")
    .add_local_file(str(REPO / "bench" / "lib-cdp.mjs"), "/work/bench/lib-cdp.mjs")
    .add_local_file(str(HERE / "capture" / "capture.mjs"), "/work/capture/capture.mjs")
)
for p in PHOTOS[:5]:
    cap_image = cap_image.add_local_file(str(REPO / "field" / "public-cc" / "images" / f"{p}.jpg"), f"/work/photos/{p}.jpg")

ren_image = (
    image.add_local_dir(str(HERE), "/work/final", ignore=["out", "out/**", "inputs/*", "build", "build/**", "tts/*.wav", "__pycache__", "job.log", "review", "review/**"])
    .add_local_dir(str(REPO / "app" / "dist"), "/work/app-dist")
    .add_local_dir(str(REPO / "video" / "template" / "pwa-check"), "/work/pwa-check", ignore=["build", "build/**", "dist", "dist/**", "job.log"])
    .add_local_file(str(REPO / "bench" / "summary.json"), "/work/repo/bench/summary.json")
    .add_local_file(str(REPO / "field" / "public-cc" / "manifest.json"), "/work/repo/field/public-cc/manifest.json")
    .add_local_file(str(REPO / "app" / "src" / "inference" / "firebase-hybrid.ts"), "/work/repo/app/src/inference/firebase-hybrid.ts")
    .add_local_file(str(REPO / "app" / "src" / "router" / "self_check.ts"), "/work/repo/app/src/router/self_check.ts")
    .add_local_file(str(pathlib.Path.home() / "work" / "video-kit" / "review" / "extract.py"), "/work/review/extract.py")
)
for p in PHOTOS:
    ren_image = ren_image.add_local_file(str(REPO / "field" / "public-cc" / "images" / f"{p}.jpg"), f"/work/repo/field/public-cc/images/{p}.jpg")
for f in sorted((REPO / "app" / "src" / "locales").glob("*.json")):
    ren_image = ren_image.add_local_file(str(f), f"/work/repo/app/src/locales/{f.name}")


def _env():
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG", "TZ")}
    env.update({"BENCH_CHROME_ARGS": CHROME_ARGS, "LANG": "C.UTF-8"})
    return env


@app.function(image=cap_image, cpu=(4.0, 4.0), memory=(16384, 24576), timeout=3600, volumes={"/vol": vol})
def capture(run: str) -> dict:
    t0 = time.time()
    out = pathlib.Path(f"/vol/{run}/capture")
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    p = subprocess.run(["node", "/work/capture/capture.mjs", "--site", "/work/site", "--photos", "/work/photos", "--out", str(out),
                        "--lib", "/work/bench/lib-cdp.mjs"], env=_env(), capture_output=True, text=True, timeout=3300)
    (out / "capture.log").write_text(p.stdout + "\n--- stderr ---\n" + p.stderr)
    vol.commit()
    return {"rc": p.returncode, "wall_s": round(time.time() - t0), "tail": p.stderr[-1500:],
            "chrome": subprocess.run(["google-chrome", "--version"], capture_output=True, text=True).stdout.strip(),
            "region": os.environ.get("MODAL_REGION")}


@app.function(image=ren_image, cpu=(8.0, 8.0), memory=(8192, 16384), timeout=3600, volumes={"/vol": vol})
def render(run: str, args: str = "") -> dict:
    t0 = time.time()
    vol.reload()
    cap = pathlib.Path(f"/vol/{run}/capture")
    if not (cap / "frames.json").exists():
        raise SystemExit(f"녹화 없음: {cap}")
    work = pathlib.Path("/tmp/final")
    if work.exists():
        shutil.rmtree(work)
    shutil.copytree("/work/final", work)
    env = _env()
    env.update({"CAPTURE_DIR": str(cap), "REPO_DIR": "/work/repo", "APP_DIST": "/work/app-dist", "PWA_DIR": "/work/pwa-check",
                "KOKORO_PY": "/usr/local/bin/python", "KOKORO_DIR": "/models", "CHROME": "/usr/bin/google-chrome"})
    log = work / "job.log"
    with open(log, "w") as fh:
        p = subprocess.run(["bash", str(work / "render.sh"), *args.split()], cwd=str(work), env=env, stdout=fh, stderr=subprocess.STDOUT, timeout=3400)
    with open(log, "a") as fh:
        fh.write(f"exit {p.returncode}\n")
    dest = pathlib.Path(f"/vol/{run}/final")
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(work, dest, ignore=shutil.ignore_patterns("build", "__pycache__"))
    vol.commit()
    return {"rc": p.returncode, "wall_s": round(time.time() - t0), "log_tail": log.read_text()[-2500:]}


@app.local_entrypoint()
def main(step: str = "capture", run: str = "r1", args: str = ""):
    if step == "capture":
        r = capture.remote(run)
    elif step == "render":
        r = render.remote(run, args)
    else:
        raise SystemExit("--step capture|render")
    print(json.dumps(r, ensure_ascii=False, indent=1))
