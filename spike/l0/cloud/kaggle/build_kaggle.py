"""FB04 ⓐ Kaggle CPU 노트북용 커널 묶음 만들기(토큰 없이 돈다. 푸시는 kaggle_run.sh).

만드는 것(이 폴더 build/ 아래):
  kernel-metadata.json  비공개, 인터넷 켬, GPU 끔, 스크립트 커널
  l0_kaggle.py          커널 본문. probe.mjs(gzip+base64)와 공개 CC 사진 manifest를 품고,
                        Kaggle 안에서 Chrome stable .deb·Xvfb·node를 깔고 사진 10장을 원 출처(file_url)에서 받아
                        sha256을 manifest와 대조한 뒤 probe.mjs를 Modal 회차와 같은 순서로 돌린다.
보내는 것은 probe.mjs와 공개 CC 사진 정보뿐이다. 팀원 사진·비밀값·토큰은 넣지 않는다.

사용:
  python3 -I build_kaggle.py --user <kaggle 사용자명> [--session-mode clone|fresh|fresh-drop|firebase(기본, 제품과 같은 쓰임)] [--selftest]
  --selftest: 만든 l0_kaggle.py를 --selftest로 돌려 probe.mjs 복원·node --check만 확인(네트워크·apt 없음)
"""
import argparse
import ast
import base64
import gzip
import hashlib
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
L0 = HERE.parent.parent
PROBE = L0 / "probe.mjs"
MANIFEST = L0 / "images" / "public-cc" / "manifest.json"
MODAL = HERE.parent / "modal_l0.py"
SLUG = "fb04-l0-cloud"

KERNEL = r'''"""FB04 L0 Kaggle CPU 측정(자동 생성, build_kaggle.py). 비공개 커널."""
import base64, gzip, hashlib, json, os, pathlib, re, shutil, struct, subprocess, sys, threading, time, urllib.request

PROBE_B64 = "__PROBE_B64__"
PROBE_SHA = "__PROBE_SHA__"
MANIFEST = json.loads(__MANIFEST_JSON__)
SESSION_MODE = "__SESSION_MODE__"
NODE_VER = "v24.15.0"
CHROME_DEB = "https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb"
ROOT = pathlib.Path(os.environ.get("L0_ROOT") or ("/kaggle/tmp/l0" if pathlib.Path("/kaggle").exists() else "/tmp/l0"))
OUT = pathlib.Path("/kaggle/working/results") if pathlib.Path("/kaggle/working").exists() else ROOT / "results"

__MINIDUMP_SRC__


def sh(cmd, timeout=1800):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
    return r.returncode, (r.stdout + r.stderr)[-3000:]


def read(p, n=4000):
    try:
        return pathlib.Path(p).read_text(errors="replace")[:n]
    except Exception as e:
        return f"(읽기 실패: {e})"


def env_facts():
    cpuinfo = read("/proc/cpuinfo", 400000)
    return {
        "nproc": os.cpu_count(), "sched_affinity": len(os.sched_getaffinity(0)),
        "cpu_models": sorted({l.split(":", 1)[1].strip() for l in cpuinfo.splitlines() if l.startswith("model name")}),
        "meminfo_head": read("/proc/meminfo", 600).splitlines()[:3],
        "cgroup_cpu_max": read("/sys/fs/cgroup/cpu.max", 100).strip(),
        "cgroup_memory_max": read("/sys/fs/cgroup/memory.max", 100).strip(),
        "df": sh(f"df -B1 / /tmp {ROOT.parent}")[1],
        "uname": sh("uname -a")[1].strip(),
        "os_release": read("/etc/os-release", 300),
        "kaggle_env": {k: os.environ.get(k) for k in ("KAGGLE_KERNEL_RUN_TYPE", "KAGGLE_DOCKER_IMAGE") if os.environ.get(k)},
    }


def write_probe():
    raw = gzip.decompress(base64.b64decode(PROBE_B64))
    assert hashlib.sha256(raw).hexdigest() == PROBE_SHA, "probe.mjs sha 불일치"
    d = ROOT / "spike" / "l0"
    d.mkdir(parents=True, exist_ok=True)
    (d / "probe.mjs").write_bytes(raw)
    return d / "probe.mjs"


def fetch_images():
    d = ROOT / "spike" / "l0" / "images" / "public-cc"
    d.mkdir(parents=True, exist_ok=True)
    (d / "manifest.json").write_text(json.dumps(MANIFEST, ensure_ascii=False, indent=1))
    rows = []
    for r in MANIFEST:
        p = d / r["file"]
        ok, err = False, None
        for url in (r.get("file_url"), r.get("original_url")):
            if not url:
                continue
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "l0-bench/1.0 (research; contact via kaggle)"})
                data = urllib.request.urlopen(req, timeout=120).read()
                if hashlib.sha256(data).hexdigest() == r["sha256"]:
                    p.write_bytes(data)
                    ok = True
                    break
                err = "sha256 불일치"
            except Exception as e:
                err = str(e)[:200]
        rows.append({"file": r["file"], "ok": ok, "error": None if ok else err})
    return rows


def main():
    t0 = time.time()
    if "--selftest" in sys.argv:
        p = write_probe()
        rc, out = sh(f"node --check {p}" if shutil.which("node") else "true")
        print(json.dumps({"selftest": True, "probe": str(p), "node_check_rc": rc, "manifest_rows": len(MANIFEST)}))
        return 0 if rc == 0 else 1
    OUT.mkdir(parents=True, exist_ok=True)
    log = {"started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "env_before": env_facts(), "steps": []}
    steps = [
        "apt-get update -qq",
        "DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends xvfb xauth procps ca-certificates curl xz-utils",
        f"curl -fsSL -o /tmp/chrome.deb {CHROME_DEB}",
        "DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends /tmp/chrome.deb",
        f"curl -fsSL https://nodejs.org/dist/{NODE_VER}/node-{NODE_VER}-linux-x64.tar.xz | tar -xJ -C /opt",
        "google-chrome --version",
        f"/opt/node-{NODE_VER}-linux-x64/bin/node --version",
    ]
    for s in steps:
        rc, out = sh(s)
        log["steps"].append({"cmd": s[:160], "rc": rc, "tail": out[-600:]})
        if rc != 0:
            log["failed_at"] = s[:160]
            (OUT / "kaggle-run.json").write_text(json.dumps(log, ensure_ascii=False, indent=1))
            print(json.dumps({"failed_at": s[:160], "rc": rc, "tail": out[-600:]}, ensure_ascii=False))
            return 1
    probe = write_probe()
    log["images"] = fetch_images()
    if not all(r["ok"] for r in log["images"]):
        log["failed_at"] = "사진 받기"
        (OUT / "kaggle-run.json").write_text(json.dumps(log, ensure_ascii=False, indent=1))
        print(json.dumps(log["images"], ensure_ascii=False))
        return 1
    xvfb = subprocess.Popen(["Xvfb", ":99", "-screen", "0", "1280x1024x24", "-nolisten", "tcp"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)
    node = f"/opt/node-{NODE_VER}-linux-x64/bin/node"
    chrome_log = str(ROOT / "chrome.log")
    args = [node, str(probe), "--tag", "kaggle", "--out", str(ROOT / "results"),
            "--images", str(ROOT / "spike" / "l0" / "images" / "public-cc"),
            "--download-timeout-min", "35", "--prompt-timeout-s", "400", "--retry-errors", "2",
            "--session-mode", SESSION_MODE, "--chrome-log", chrome_log]
    for a in ("--no-sandbox", "--disable-dev-shm-usage", "--ozone-platform=x11", "--enable-logging=stderr", "--v=0"):
        args += ["--chrome-arg", a]
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG", "TZ")}
    env["DISPLAY"] = ":99"
    p = subprocess.run(args, env=env, stdout=subprocess.PIPE, stderr=None, text=True, timeout=6600)
    xvfb.terminate()
    log["probe_rc"] = p.returncode
    log["probe_stdout_tail"] = p.stdout[-3000:]
    dumps = []
    for root in (ROOT, pathlib.Path("/tmp"), pathlib.Path("/root")):
        for f in sorted(root.rglob("*.dmp")) if root.exists() else []:
            try:
                dumps.append(_minidump(f))
            except Exception as e:
                dumps.append({"file": f.name, "error": str(e)[:200]})
    keep = re.compile(r"on_device|optimization_guide|model_execution|OnDevice|litert|ERROR|FATAL|kError", re.I)
    lines = [re.sub(r"\?[^\s\"']+", "?...", l)[:400] for l in read(chrome_log, 50_000_000).splitlines() if keep.search(l)]
    lines = [l for l in lines if "dbus" not in l and "inotify" not in l]
    env_after = env_facts()
    for f in sorted((ROOT / "results").glob("*.json")):
        d = json.loads(f.read_text())
        m = d.setdefault("machine", {})
        m["kaggle"] = {"env_before": log["env_before"], "env_after_df": env_after["df"], "session_mode": SESSION_MODE,
                       "chrome_args": ["--no-sandbox", "--disable-dev-shm-usage", "--ozone-platform=x11"], "node": NODE_VER}
        m["latency_note"] = "지연은 이 Kaggle CPU 노트북 사양(nproc·meminfo·cgroup는 machine.kaggle.env_before)에서만 뜻이 있다. GPU 없음, Xvfb"
        d["crash_dumps"] = {"count": len(dumps), "dumps": dumps[:20]}
        d["chrome_log_kept"] = {"n": len(lines), "head": lines[:80], "tail": lines[-80:]}
        d["run_via"] = "spike/l0/cloud/kaggle (Kaggle CPU 노트북, 비공개 커널)"
        (OUT / f.name).write_text(json.dumps(d, ensure_ascii=False, indent=1))
    log["wall_s"] = round(time.time() - t0)
    (OUT / "kaggle-run.json").write_text(json.dumps(log, ensure_ascii=False, indent=1))
    print(json.dumps({"rc": p.returncode, "wall_s": log["wall_s"], "dumps": len(dumps)}, ensure_ascii=False))
    return 0


sys.exit(main())
'''


def minidump_src():
    tree = ast.parse(MODAL.read_text())
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_minidump")
    return ast.get_source_segment(MODAL.read_text(), fn)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", required=True, help="Kaggle 사용자명(커널 id 앞부분)")
    ap.add_argument("--session-mode", default="firebase", choices=["clone", "fresh", "fresh-drop", "firebase"])
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--selftest-root", help="--selftest 때 probe.mjs를 풀 폴더(기본 build/selftest)")
    a = ap.parse_args()
    if not a.user.replace("-", "").replace("_", "").isalnum():
        sys.exit("사용자명은 영문·숫자·-·_만")
    raw = PROBE.read_bytes()
    manifest = json.loads(MANIFEST.read_text())
    src = (KERNEL.replace("__PROBE_B64__", base64.b64encode(gzip.compress(raw, 9)).decode())
           .replace("__PROBE_SHA__", hashlib.sha256(raw).hexdigest())
           .replace("__MANIFEST_JSON__", repr(json.dumps(manifest, ensure_ascii=False)))
           .replace("__SESSION_MODE__", a.session_mode)
           .replace("__MINIDUMP_SRC__", minidump_src()))
    out = HERE / "build"
    out.mkdir(exist_ok=True)
    (out / "l0_kaggle.py").write_text(src)
    meta = {
        "id": f"{a.user}/{SLUG}", "title": SLUG, "code_file": "l0_kaggle.py", "language": "python", "kernel_type": "script",
        "is_private": True, "enable_gpu": False, "enable_tpu": False, "enable_internet": True,
        "dataset_sources": [], "competition_sources": [], "kernel_sources": [], "model_sources": [],
    }
    (out / "kernel-metadata.json").write_text(json.dumps(meta, indent=1))
    compile(src, "l0_kaggle.py", "exec")
    info = {"out": str(out), "kernel_bytes": len(src.encode()), "probe_sha256": hashlib.sha256(raw).hexdigest(),
            "manifest_rows": len(manifest), "session_mode": a.session_mode, "id": meta["id"]}
    if a.selftest:
        import os
        env = dict(os.environ, L0_ROOT=a.selftest_root or str(out / "selftest"))
        r = subprocess.run([sys.executable, "-I", str(out / "l0_kaggle.py"), "--selftest"], capture_output=True, text=True, timeout=120, env=env)
        info["selftest"] = {"rc": r.returncode, "out": (r.stdout + r.stderr).strip()[-500:]}
    print(json.dumps(info, ensure_ascii=False))
    return 0 if not a.selftest or info["selftest"]["rc"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
