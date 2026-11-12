"""FB09 측정 도구를 Modal C08 x86_64 리눅스 Chrome 에서 돌린다(FB11 측정 컴퓨터 후보, FB04 판정 pass).

spike/l0/cloud/modal_l0.py 와 같은 이미지(Google Chrome stable .deb + Xvfb + node v24.15.0)에 bench/ 를 올린다.
비밀값·토큰·팀원 사진은 보내지 않는다. 클라우드 조건(App Check 디버그 토큰 필요)은 맥에서만 돈다(spec/fb09-plan.md 2.3 나 안).

사용(맥, 절대 경로):
  MODAL_PROFILE=g1mn-ws modal run /Users/g1mn/work/firebase-2026/bench/modal_bench.py --mode selftest
      run-bench.mjs --selftest + ui-check.mjs --selftest (가짜 앱, 기기 모델 없음). 리눅스 경로 점검
  MODAL_PROFILE=g1mn-ws modal run /Users/g1mn/work/firebase-2026/bench/modal_bench.py --mode run --args "--split calibration --conditions device --reps 1"
      app/dist 와 고른 반의 공개 사진만 올려 run-bench.mjs 를 돌리고 결과를 bench/results/modal/ 에 받는다(FB11, 기기 모델 내려받기 포함)
사양: CPU 4(요청=상한), 메모리 16GiB 요청(상한 24GiB), timeout 2시간. 비용 상한 이 대회 $5(approvals.json A7), 쓴 값은 task 파일에.
"""

import json
import os
import pathlib
import shlex
import subprocess
import time

import modal

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
CHROME_DEB = "https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb"
NODE_VER = "v24.15.0"
NODE_URL = f"https://nodejs.org/dist/{NODE_VER}/node-{NODE_VER}-linux-x64.tar.xz"
CPU = (4.0, 4.0)
MEM_MIB = (16384, 24576)
TIMEOUT_S = 7200
CHROME_ARGS = "--no-sandbox --disable-dev-shm-usage --ozone-platform=x11"
TASK_TAG = os.environ.get("FB_BENCH_TASK") or "fb09"
MODE = os.environ.get("FB_BENCH_MODE") or "selftest"
UPLOAD_SPLIT = os.environ.get("FB_BENCH_SPLIT") or ""

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("ca-certificates", "curl", "xz-utils", "xvfb", "xauth", "procps")
    .run_commands(
        f"curl -fsSL -o /tmp/chrome.deb {CHROME_DEB}",
        "apt-get update && apt-get install -y --no-install-recommends /tmp/chrome.deb && rm -f /tmp/chrome.deb && rm -rf /var/lib/apt/lists/*",
        f"curl -fsSL {NODE_URL} | tar -xJ -C /opt && ln -sf /opt/node-{NODE_VER}-linux-x64/bin/node /usr/local/bin/node",
        "google-chrome --version && node --version",
    )
    .add_local_dir(str(HERE), "/work/bench", ignore=["results", "results/**", "*.pyc", "__pycache__", "records/**"])
    .add_local_file(str(REPO / "field" / "risk-map.json"), "/work/field/risk-map.json")
)
if MODE == "run":
    # 앱 빌드와 고른 반 사진만(시험 반 봉인 규칙은 run-bench.mjs 가 다시 본다)
    dist = REPO / "app" / (os.environ.get("FB_BENCH_DIST") or "dist")  # 기기 전용 측정 빌드는 dist-device-bench
    if not (dist / "index.html").exists():
        raise SystemExit("app/dist 없음: 앱 빌드 뒤에 run 모드")
    image = image.add_local_dir(str(dist), "/work/app/dist")
    pc = REPO / "field" / "public-cc"
    split = json.loads((pc / "split.json").read_text())
    ids = split.get(UPLOAD_SPLIT, []) if UPLOAD_SPLIT else []
    if not ids:
        raise SystemExit("FB_BENCH_SPLIT=calibration|test 로 올릴 반을 정한다")
    for f in ("split.json", "labels.json", "manifest.json"):
        image = image.add_local_file(str(pc / f), f"/work/field/public-cc/{f}")
    for i in ids:
        image = image.add_local_file(str(pc / "images" / f"{i}.jpg"), f"/work/field/public-cc/images/{i}.jpg")

app = modal.App("fb09-bench", tags={"contest": "firebase-buildhybridai-2026", "task": TASK_TAG})


@app.function(image=image, cpu=CPU, memory=MEM_MIB, timeout=TIMEOUT_S)
def bench(mode: str, args: str = "") -> dict:
    t0 = time.time()
    xvfb = subprocess.Popen(["Xvfb", ":99", "-screen", "0", "1280x1024x24", "-nolisten", "tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG", "TZ")}
    env.update({"DISPLAY": ":99", "BENCH_CHROME_ARGS": CHROME_ARGS})
    runs = []
    if mode == "selftest":
        cmds = [["node", "/work/bench/run-bench.mjs", "--selftest"], ["node", "/work/bench/ui-check.mjs", "--selftest"]]
    else:
        cmds = [["node", "/work/bench/run-bench.mjs", "--app-dist", "/work/app/dist", "--out", "/work/out", *shlex.split(args)]]
    for c in cmds:
        p = subprocess.run(c, env=env, capture_output=True, text=True, timeout=TIMEOUT_S - 300)
        runs.append({"cmd": " ".join(c), "rc": p.returncode, "stdout_tail": p.stdout[-3000:], "stderr_tail": p.stderr[-3000:]})
    files = {}
    out = pathlib.Path("/work/out")
    if out.exists():
        for f in sorted(out.glob("*.json")):
            files[f.name] = f.read_text()
    # FB11: --screencast /work/out/frames 를 주면 화면 프레임(jpg)과 frames.json 도 돌려준다
    frames = {}
    fdir = out / "frames"
    if fdir.exists():
        for f in sorted(fdir.iterdir()):
            if f.suffix in (".jpg", ".json"):
                frames[f.name] = f.read_bytes()
    xvfb.terminate()
    return {"runs": runs, "files": files, "frames": frames, "wall_s": round(time.time() - t0),
            "chrome": subprocess.run(["google-chrome", "--version"], capture_output=True, text=True).stdout.strip(),
            "region": os.environ.get("MODAL_REGION")}


@app.local_entrypoint()
def main(mode: str = "selftest", args: str = ""):
    if mode not in ("selftest", "run"):
        raise SystemExit("--mode selftest|run")
    if mode != MODE:
        raise SystemExit(f"FB_BENCH_MODE={mode} 환경 변수도 같이 준다(이미지에 올릴 파일이 달라서)")
    r = bench.remote(mode, args)
    stamp = time.strftime("%Y%m%d-%H%M", time.localtime())
    # FB11: FB_BENCH_DEST(결과 폴더)·FB_BENCH_FRAMES_DEST(프레임 폴더)는 맥 쪽에서만 읽는다. 기본은 예전 그대로 results/modal
    dest = pathlib.Path(os.environ.get("FB_BENCH_DEST") or (HERE / "results" / "modal"))
    dest.mkdir(parents=True, exist_ok=True)
    for name, text in r.pop("files").items():
        (dest / name).write_text(text)
    frames = r.pop("frames", None) or {}
    if frames:
        fd = pathlib.Path(os.environ.get("FB_BENCH_FRAMES_DEST") or (dest / f"frames-{stamp}"))
        fd.mkdir(parents=True, exist_ok=True)
        for name, data in frames.items():
            (fd / name).write_bytes(data)
        r["frames_saved"] = {"dir": str(fd), "files": len(frames)}
    (dest / f"modal-{mode}-{stamp}.log.json").write_text(json.dumps(r, ensure_ascii=False, indent=1))
    print(json.dumps({"mode": mode, "rcs": [x["rc"] for x in r["runs"]], "wall_s": r["wall_s"], "chrome": r["chrome"], "region": r["region"],
                      "frames_saved": r.get("frames_saved"), "tails": [x["stderr_tail"][-300:] for x in r["runs"]]}, ensure_ascii=False, indent=1))
