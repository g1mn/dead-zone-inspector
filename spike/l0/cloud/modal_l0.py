"""FB04 L0 클라우드 측정 컴퓨터(Modal C08, x86_64 리눅스).

probe.mjs를 그대로(같은 순서) 리눅스 컨테이너에서 돌린다:
Google Chrome stable .deb + Xvfb 가상 화면 + 전용 프로필 + CDP 클릭.
보내는 것은 probe.mjs와 공개 CC 사진 10장(manifest.json)뿐이다. 팀원 사진·비밀값·토큰은 보내지 않는다.

사용(맥, 이 폴더 밖에서 절대 경로로):
  MODAL_PROFILE=g1mn-ws modal run /Users/g1mn/work/firebase-2026/spike/l0/cloud/modal_l0.py --mode pre
      도구 점검(--smoke, 모델 내려받기 없음). 같은 사양으로 Chrome·플래그·availability·internals만 본다
  MODAL_PROFILE=g1mn-ws modal run /Users/g1mn/work/firebase-2026/spike/l0/cloud/modal_l0.py --mode full
      본 측정(모델 내려받기, 사진 2장 한 요청, 10장 판정) -> ../results/l0-modal-<KST 시각>.json
  MODAL_PROFILE=g1mn-ws modal run /Users/g1mn/work/firebase-2026/spike/l0/cloud/modal_l0.py --mode diag
      full + 오류면 2번까지 다시 묻기 + 지시문 a·b + Chrome 로그(기기 모델·오류 줄만)
  MODAL_PROFILE=g1mn-ws modal run /Users/g1mn/work/firebase-2026/spike/l0/cloud/modal_l0.py --mode diag2
      full + 다시 묻기 2번 + 요청마다 LanguageModel.create()(--session-mode fresh, Firebase 하이브리드에 가까운 쓰임)
      + 기기 모델 서비스 프로세스 2초 간격 메모리 + 크래시 덤프 요약(신호·모듈만, 덤프 원본은 가져오지 않음)
      --session-mode fresh-drop을 붙이면 내려받기 때 만든 처음 세션을 바로 destroy()한다(11-11 diag2 fresh 회차의 크래시 1번 확인용)
      --session-mode firebase는 @firebase/ai 3.0.0 ChromeAdapterImpl과 같은 쓰임(내려받기 세션 참조만 버림, 요청마다 create() 뒤 직전 세션 destroy())
      --prompts a,b를 붙이면 diag2에서도 지시문 b로 한 번 더 묻는다(자기 확인 일치 수 agree_ab, 기본 a)

사양: CPU 4코어(Modal 단위, 요청=상한)·메모리 16GiB 요청(상한 24GiB)·timeout 2시간, 함수 1회. 값은 결과 machine.modal에 같이 적는다.
비용 상한은 이 대회 $5(approvals.json A7). 요율(11-11 modal billing rates): CPU $0.0473/코어/시간, 메모리 $0.008/GiB/시간
-> 2시간을 다 써도 약 $0.63(메모리를 상한 24GiB까지 쓰면 약 $0.76).
11-11 사전 점검(smoke-modal-20261111-0058.json): gVisor 컨테이너, Chrome 157.0.8103.50, GPU blocked인데 Device Capable true,
CPU 백엔드 모델(nano_v3_cpu_model·gemma4_cpu_model)이 목록에 있고 availability downloadable, 디스크 512GiB.
"""

import json
import os
import pathlib
import subprocess
import threading
import time

import modal

HERE = pathlib.Path(__file__).resolve().parent
L0 = HERE.parent
IMAGES = L0 / "images" / "public-cc"
# FB09 덧붙임(11-11): 기본값은 그대로. 환경 변수로 올릴 사진 묶음·결과 폴더·작업 태그만 바꾼다(맥 쪽에서만 읽힌다).
# FB_L0_IMAGES=<probe 꼴 manifest.json 이 든 폴더> FB_L0_RESULTS=<결과 폴더> FB_L0_RUNS=<실행 기록 폴더> FB_L0_TASK=fb09
IMAGES = pathlib.Path(os.environ.get("FB_L0_IMAGES") or IMAGES)
RESULTS_DIR = pathlib.Path(os.environ.get("FB_L0_RESULTS") or (L0 / "results"))
RUNS_DIR = pathlib.Path(os.environ.get("FB_L0_RUNS") or (HERE / "runs"))
TASK_TAG = os.environ.get("FB_L0_TASK") or "fb04"

CHROME_DEB = "https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb"
NODE_VER = "v24.15.0"  # 맥 측정 때와 같은 판
NODE_URL = f"https://nodejs.org/dist/{NODE_VER}/node-{NODE_VER}-linux-x64.tar.xz"
CPU = (4.0, 4.0)  # (요청, 상한). 상한이 없으면 남는 코어를 더 써서 지연이 4코어 값이 아니게 된다
MEM_MIB = (16384, 24576)  # 요청 16GiB. 상한은 OOM으로 결과를 잃지 않으려고 넉넉히, 실제 최대치는 chrome_rss로 잰다
TIMEOUT_S = 7200
CHROME_ARGS = ["--no-sandbox", "--disable-dev-shm-usage", "--ozone-platform=x11"]

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("ca-certificates", "curl", "xz-utils", "xvfb", "xauth", "procps")
    .run_commands(
        f"curl -fsSL -o /tmp/chrome.deb {CHROME_DEB}",
        "apt-get update && apt-get install -y --no-install-recommends /tmp/chrome.deb && rm -f /tmp/chrome.deb && rm -rf /var/lib/apt/lists/*",
        f"curl -fsSL {NODE_URL} | tar -xJ -C /opt && ln -sf /opt/node-{NODE_VER}-linux-x64/bin/node /usr/local/bin/node",
        "google-chrome --version && node --version",
    )
    .add_local_file(str(L0 / "probe.mjs"), "/work/spike/l0/probe.mjs")
    .add_local_dir(str(IMAGES), "/work/spike/l0/images/public-cc", ignore=["rejected.json", "*.part"])
)

app = modal.App("fb04-l0-cloud", tags={"contest": "firebase-buildhybridai-2026", "task": TASK_TAG})


def _read(p, limit=4000):
    try:
        return pathlib.Path(p).read_text(errors="replace")[:limit]
    except Exception as e:  # noqa: BLE001
        return f"(읽기 실패: {e})"


def _run(cmd, timeout=30):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return (r.stdout + r.stderr).strip()[:4000]
    except Exception as e:  # noqa: BLE001
        return f"(실패: {e})"


def _env_facts():
    """컨테이너가 실제로 받은 사양. 환경 변수는 지역·클라우드 두 개만 읽는다(토큰이 든 변수를 적지 않으려고)."""
    meminfo = _read("/proc/meminfo", 800)
    cpuinfo = _read("/proc/cpuinfo", 200000)
    models = sorted({ln.split(":", 1)[1].strip() for ln in cpuinfo.splitlines() if ln.startswith("model name")})
    return {
        "at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "os_cpu_count": os.cpu_count(),
        "sched_affinity": len(os.sched_getaffinity(0)),
        "cpuinfo_processors": sum(1 for ln in cpuinfo.splitlines() if ln.startswith("processor")),
        "cpu_models": models,
        "cgroup_cpu_max": _read("/sys/fs/cgroup/cpu.max", 200).strip(),
        "cgroup_memory_max": _read("/sys/fs/cgroup/memory.max", 200).strip(),
        "meminfo_head": meminfo.splitlines()[:4],
        "df": _run(["df", "-B1", "/", "/work", "/tmp"]),
        "uname": _run(["uname", "-a"]),
        "dmesg_head": _run(["dmesg"])[:600],
        "os_release": _read("/etc/os-release", 400),
        "chrome": _run(["google-chrome", "--version"]),
        "node": _run(["node", "--version"]),
        "modal_region": os.environ.get("MODAL_REGION"),
        "modal_cloud": os.environ.get("MODAL_CLOUD_PROVIDER"),
    }


class _RssSampler(threading.Thread):
    """gVisor의 /proc/meminfo는 호스트 값이라 쓸모가 없다. Chrome 프로세스 RSS 합을 10초마다 잰다."""

    def __init__(self):
        super().__init__(daemon=True)
        self.stop = threading.Event()
        self.max_mb = 0
        self.timeline = []
        self.t0 = time.time()

    def run(self):
        n = 0
        while not self.stop.wait(10):
            try:
                out = subprocess.run(["ps", "-eo", "rss=,args="], capture_output=True, text=True, timeout=10).stdout
                mb = round(sum(int(ln.split(None, 1)[0]) for ln in out.splitlines()
                               if ln.strip() and "chrome" in ln) / 1024)
            except Exception:  # noqa: BLE001
                continue
            self.max_mb = max(self.max_mb, mb)
            if n % 6 == 0:
                self.timeline.append({"t_s": round(time.time() - self.t0), "chrome_rss_mb": mb})
            n += 1


class _SvcSampler(threading.Thread):
    """기기 모델 서비스(utility on_device_model) 프로세스만 2초마다 pid·RSS를 적는다. pid가 바뀌면 서비스가 다시 뜬 것이다."""

    def __init__(self):
        super().__init__(daemon=True)
        self.stop = threading.Event()
        self.rows = []
        self.t0 = time.time()

    def run(self):
        while not self.stop.wait(2):
            try:
                out = subprocess.run(["ps", "-eo", "pid=,rss=,args="], capture_output=True, text=True, timeout=10).stdout
            except Exception:  # noqa: BLE001
                continue
            for ln in out.splitlines():
                if "on_device_model" in ln and "chrome" in ln:
                    pid, rss_kb = ln.split(None, 2)[:2]
                    self.rows.append({"t_s": round(time.time() - self.t0, 1), "pid": int(pid), "rss_mb": round(int(rss_kb) / 1024)})

    def summary(self):
        pids = []
        for r in self.rows:
            if not pids or pids[-1]["pid"] != r["pid"]:
                pids.append({"pid": r["pid"], "first_t_s": r["t_s"], "last_t_s": r["t_s"], "max_rss_mb": r["rss_mb"], "samples": 0})
            p = pids[-1]
            p["last_t_s"] = r["t_s"]
            p["max_rss_mb"] = max(p["max_rss_mb"], r["rss_mb"])
            p["samples"] += 1
        return {"how": "ps rss, 2초 간격, args에 on_device_model이 든 chrome 프로세스", "service_pids": pids,
                "distinct_pids": len({r["pid"] for r in self.rows}),
                "note": "pid 줄은 표본 순서대로 묶은 것이라 두 프로세스가 같이 있으면 번갈아 나온다. 크래시 수는 crash_dumps.count로 본다",
                "rows": self.rows[-400:]}


def _minidump(p):
    """minidump에서 예외 신호·주소·모듈 이름·pid만 읽는다(원본은 가져오지 않는다)."""
    import re
    import struct
    b = pathlib.Path(p).read_bytes()
    out = {"file": pathlib.Path(p).name, "bytes": len(b), "mtime_utc": time.strftime("%H:%M:%S", time.gmtime(pathlib.Path(p).stat().st_mtime))}
    if b[:4] != b"MDMP":
        out["error"] = "MDMP 아님"
        return out
    n, drva = struct.unpack_from("<II", b, 8)
    streams = {}
    for i in range(n):
        st, size, rva = struct.unpack_from("<III", b, drva + 12 * i)
        streams.setdefault(st, (size, rva))
    mods = []
    if 4 in streams:
        mrva = streams[4][1]
        (nm,) = struct.unpack_from("<I", b, mrva)
        for j in range(nm):
            off = mrva + 4 + 108 * j
            base, size = struct.unpack_from("<QI", b, off)
            (name_rva,) = struct.unpack_from("<I", b, off + 20)
            (ln,) = struct.unpack_from("<I", b, name_rva)
            mods.append((base, size, b[name_rva + 4:name_rva + 4 + ln].decode("utf-16-le", "replace")))
    if 15 in streams:
        mi = streams[15][1]
        flags1, pid = struct.unpack_from("<II", b, mi + 4)
        if flags1 & 1:
            out["pid"] = pid
    if 6 in streams:
        erva = streams[6][1]
        tid, _al, code, flags, _rec, addr = struct.unpack_from("<IIIIQQ", b, erva)
        sig = {4: "SIGILL", 5: "SIGTRAP", 6: "SIGABRT", 7: "SIGBUS", 8: "SIGFPE", 11: "SIGSEGV", 31: "SIGSYS"}
        e = {"signal": sig.get(code, str(code)), "code": code, "si_code": flags, "address": hex(addr)}
        for base, size, name in mods:
            if base <= addr < base + size:
                e["module"] = name.rsplit("/", 1)[-1]
                e["module_offset"] = hex(addr - base)
        out["exception"] = e
    out["modules_n"] = len(mods)
    out["process_args_seen"] = sorted({m.decode() for m in re.findall(rb"--(?:type|utility-sub-type)=[A-Za-z0-9_.\-]{1,80}", b)})[:6]
    return out


@app.function(image=image, cpu=CPU, memory=MEM_MIB, timeout=TIMEOUT_S)
def probe(mode: str, session_mode: str = "fresh", prompts: str = "a") -> dict:
    t0 = time.time()
    env_before = _env_facts()
    rss = _RssSampler()
    rss.start()
    svc = _SvcSampler()
    if mode == "diag2":
        svc.start()
    xvfb = subprocess.Popen(
        ["Xvfb", ":99", "-screen", "0", "1280x1024x24", "-nolisten", "tcp"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    time.sleep(2)
    out_dir = "/work/spike/l0/results"
    args = ["node", "/work/spike/l0/probe.mjs", "--tag", "modal", "--out", out_dir]
    for a in CHROME_ARGS:
        args += ["--chrome-arg", a]
    chrome_log = "/work/chrome.log"
    if mode == "pre":
        args += ["--smoke", "--smoke-wait-s", "300"]
    else:
        args += ["--images", "/work/spike/l0/images/public-cc", "--download-timeout-min", "35", "--prompt-timeout-s", "400"]
    if mode == "diag":
        # 11-11 full 회차에서 10장 중 3장이 'UnknownError: kErrorUnknown'. 같은 장에서 되풀이되는지(다시 묻기 2번),
        # Chrome 로그에 이유가 있는지, 지시문 b로 자기 확인 일치가 어떤지 한 번에 본다
        args += ["--retry-errors", "2", "--prompts", "a,b", "--chrome-log", chrome_log,
                 "--chrome-arg", "--enable-logging=stderr", "--chrome-arg", "--v=0"]
    if mode == "diag2":
        # 11-11 diag: Chrome 로그에 'Base model disconnected unexpectedly'와 crashpad 줄이 요청 3번마다 한 번씩 나왔다(서비스 프로세스 크래시).
        # 세션을 clone() 대신 매번 create()로 만들면 달라지는지, 크래시 신호·모듈이 무엇인지 본다
        args += ["--retry-errors", "2", "--session-mode", session_mode, "--chrome-log", chrome_log,
                 "--chrome-arg", "--enable-logging=stderr", "--chrome-arg", "--v=0"]
        if prompts != "a":
            args += ["--prompts", prompts]
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG", "TZ")}
    env["DISPLAY"] = ":99"
    print("run:", " ".join(args), flush=True)
    try:
        p = subprocess.run(args, env=env, stdout=subprocess.PIPE, stderr=None, text=True, timeout=TIMEOUT_S - 300)
        rc, stdout = p.returncode, p.stdout
    except subprocess.TimeoutExpired as e:
        rc, stdout = "timeout", (e.stdout or "") if isinstance(e.stdout, str) else ""
    leftover = _run(["pgrep", "-fa", "chrome"])[:1500]
    rss.stop.set()
    svc.stop.set()
    dumps = []
    for root in ("/work/.chrome-bench", "/tmp", "/root"):
        for f in sorted(pathlib.Path(root).rglob("*.dmp")) if pathlib.Path(root).exists() else []:
            try:
                dumps.append(_minidump(f))
            except Exception as e:  # noqa: BLE001
                dumps.append({"file": f.name, "error": str(e)[:200]})
    xvfb.terminate()
    results = {}
    for f in sorted(pathlib.Path(out_dir).glob("*.json")) if pathlib.Path(out_dir).exists() else []:
        results[f.name] = json.loads(f.read_text())
    # Chrome 로그는 기기 모델·오류 줄만 골라 가져온다(URL 질의 문자열은 지운다)
    log_lines = []
    if pathlib.Path(chrome_log).exists():
        import re
        keep = re.compile(r"on_device|optimization_guide|model_execution|OnDevice|ml/|tflite|litert|ERROR|FATAL|kError", re.I)
        for ln in pathlib.Path(chrome_log).read_text(errors="replace").splitlines():
            if keep.search(ln):
                log_lines.append(re.sub(r"\?[^\s\"']+", "?...", ln)[:400])
    return {
        "chrome_log": {"lines_kept": len(log_lines), "head": log_lines[:150], "tail": log_lines[-150:]},
        "mode": mode, "rc": rc, "stdout_tail": stdout[-4000:], "wall_s": round(time.time() - t0),
        "env_before": env_before, "env_after": _env_facts(), "chrome_left_after_probe": leftover,
        "chrome_rss": {"max_mb": rss.max_mb, "timeline": rss.timeline, "how": "ps rss 합, 10초 간격(표는 60초마다)"},
        "service_rss": svc.summary() if mode == "diag2" else None,
        "crash_dumps": {"count": len(dumps), "dumps": dumps[:20]},
        "spec": {"cpu_request": CPU, "memory_mib": MEM_MIB, "timeout_s": TIMEOUT_S, "chrome_args": CHROME_ARGS,
                 "chrome_deb": CHROME_DEB, "node": NODE_VER},
        "results": results,
    }


@app.local_entrypoint()
def main(mode: str = "pre", session_mode: str = "fresh", prompts: str = "a"):
    if mode not in ("pre", "full", "diag", "diag2"):
        raise SystemExit("--mode pre|full|diag|diag2")
    if prompts not in ("a", "a,b", "a,b,privacy"):
        raise SystemExit("--prompts a|a,b|a,b,privacy")
    r = probe.remote(mode, session_mode, prompts)
    res_dir = RESULTS_DIR
    runs_dir = RUNS_DIR
    res_dir.mkdir(parents=True, exist_ok=True)
    runs_dir.mkdir(parents=True, exist_ok=True)
    saved = []
    for name, data in r["results"].items():
        m = data.setdefault("machine", {})
        m["modal"] = {**r["spec"], "region": r["env_before"].get("modal_region"), "cloud": r["env_before"].get("modal_cloud")}
        m["container"] = {k: r["env_before"].get(k) for k in (
            "os_cpu_count", "sched_affinity", "cpuinfo_processors", "cpu_models", "cgroup_cpu_max",
            "cgroup_memory_max", "meminfo_head", "df", "uname", "dmesg_head")}
        m["chrome_rss"] = r.get("chrome_rss")
        if r.get("service_rss"):
            m["service_rss"] = r["service_rss"]
        if r.get("crash_dumps"):
            data["crash_dumps"] = r["crash_dumps"]
        m["latency_note"] = ("지연은 이 사양(Modal CPU 4코어 요청·상한, 메모리 16GiB 요청·24GiB 상한, GPU 없음, gVisor, Xvfb)에서만 뜻이 있다. "
                             "cpus 4·ram_gb 25.8은 상한 값이다(gVisor가 상한을 보여 준다). 상한 없이 요청만 준 pre 회차는 호스트 값(20코어·425.7GB)이 보였다")
        data["run_via"] = "spike/l0/cloud/modal_l0.py (Modal C08, 프로필 g1mn-ws)"
        (res_dir / name).write_text(json.dumps(data, ensure_ascii=False, indent=1))
        saved.append(str(res_dir / name))
    meta = {k: v for k, v in r.items() if k != "results"}
    meta["saved"] = saved
    stamp = time.strftime("%Y%m%d-%H%M", time.localtime())
    suffix = (f"-{session_mode}" + {"a,b": "-ab", "a,b,privacy": "-abp"}.get(prompts, "")) if mode == "diag2" else ""
    (runs_dir / f"{stamp}-{mode}{suffix}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    print(json.dumps({"mode": mode, "rc": r["rc"], "wall_s": r["wall_s"], "saved": saved,
                      "verdicts": {n: d.get("verdict") for n, d in r["results"].items()}}, ensure_ascii=False))
