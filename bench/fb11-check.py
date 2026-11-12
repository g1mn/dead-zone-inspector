"""FB11 결과 점검(측정 도구, 제품 코드 아님). 정확도는 세지 않는다(그건 FB12 aggregate.py). 형식·실행 위치·오류 수만 본다.

사용(python3 -I):
  python3 -I /Users/g1mn/work/firebase-2026/bench/fb11-check.py [--dir bench/results/fb11] [--frames video/inputs/device-run] [--json 출력]

보는 것
  - 조건(device_only·cloud_only·router·router_hint) x 회차(r1~r3) 파일이 있는지, 같은 조건·회차가 둘 이상이면 가장 늦은 것
  - 각 파일 행 수 = split.json 시험 반 수(36), photo_id 집합 = 시험 반, dataset public-cc
  - 모든 행에 ran_on(실행 위치)·image_bytes_out/text_bytes_out(나간 바이트)·latency_ms·offline_complete 키
  - device_only 행의 ran_on 이 device 가 아닌 수, pred 가 비어 있는 수, error 수, 429/RESOURCE_EXHAUSTED 수(detail 파일의 단계 오류까지)
  - smoke 파일은 세지 않는다(이름에 -smoke)
  - 프레임 폴더의 jpg 수
종료 코드: 0(모든 필요 파일 있음), 3(일부 조건 없음, 나머지는 통과), 2(있는 파일에 형식 문제)
"""

import argparse
import glob
import json
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEED_KEYS = ("ran_on", "image_bytes_out", "text_bytes_out", "latency_ms", "offline_complete")
CONDS = ("device_only", "cloud_only", "router", "router_hint")
NAME = re.compile(r"^(device_only|cloud_only|router|router_hint)-(test|walk)-r(\d+)-(\d{8}-\d{4,6})(-offline)?\.json$")
QUOTA = re.compile(r"429|RESOURCE_EXHAUSTED|quota", re.I)


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=os.path.join(REPO, "bench", "results", "fb11"))
    ap.add_argument("--frames", default=os.path.join(REPO, "video", "inputs", "device-run"))
    ap.add_argument("--split-file", default=os.path.join(REPO, "field", "public-cc", "split.json"))
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--need", default="device_only,cloud_only,router")
    ap.add_argument("--json")
    a = ap.parse_args()
    split = load(a.split_file)
    test = sorted(split["test"])
    latest = {}
    for p in sorted(glob.glob(os.path.join(a.dir, "*.json"))):
        m = NAME.match(os.path.basename(p))
        if not m or p.endswith(".detail.json"):
            continue
        key = (m.group(1), m.group(2), int(m.group(3)))
        if key not in latest or os.path.basename(p) > os.path.basename(latest[key]):
            latest[key] = p
    files = []
    bad = 0
    for (cond, sp, rep), p in sorted(latest.items()):
        d = load(p)
        rows = d.get("rows", [])
        ids = sorted(r.get("photo_id") for r in rows)
        missing_keys = sum(1 for r in rows for k in NEED_KEYS if k not in r)
        info = {
            "file": os.path.relpath(p, REPO), "condition": cond, "split": sp, "rep": rep, "rows": len(rows),
            "rows_eq_test": (ids == test) if sp == "test" else None, "dataset": d.get("dataset"),
            "missing_keys": missing_keys,
            "ran_on": {k: sum(1 for r in rows if r.get("ran_on") == k) for k in ("device", "cloud", "mixed", "none")},
            "pred_empty": sum(1 for r in rows if (r.get("pred") or {}).get("item") is None),
            "row_errors": sum(1 for r in rows if r.get("error")),
            "image_bytes_out_sum": sum(int(r.get("image_bytes_out") or 0) for r in rows),
            "cloud_calls_sum": sum(int(r.get("cloud_calls") or 0) for r in rows),
            "offline_complete": sum(1 for r in rows if r.get("offline_complete") is True),
            "machine": d.get("machine"), "models": d.get("models"), "started": d.get("started"),
        }
        q = 0
        retries = 0
        det = p[:-5] + ".detail.json"
        if os.path.exists(det):
            dd = load(det)
            for r in dd.get("rows", []):
                retries += int(r.get("retries") or 0)
                for s in (r.get("result") or {}).get("steps", []):
                    if s.get("error") and QUOTA.search(str(s.get("error"))):
                        q += 1
        info["quota_errors"] = q
        info["quota_retries"] = retries
        if cond == "device_only":
            info["device_rows_not_device"] = len(rows) - info["ran_on"]["device"]
        if missing_keys or (sp == "test" and not info["rows_eq_test"]):
            bad += 1
        files.append(info)
    need = [c for c in a.need.split(",") if c]
    have = {(f["condition"], f["rep"]) for f in files if f["split"] == "test"}
    absent = [f"{c}-r{r}" for c in need for r in range(1, a.reps + 1) if (c, r) not in have]
    frames = sorted(glob.glob(os.path.join(a.frames, "*.jpg"))) if os.path.isdir(a.frames) else []
    out = {
        "dir": os.path.relpath(a.dir, REPO), "test_n": len(test), "files": files, "absent": absent,
        "walk_n": len(split.get("walk") or []), "frames_jpg": len(frames), "format_problems": bad,
    }
    text = json.dumps(out, ensure_ascii=False, indent=1)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            f.write(text)
    print(text)
    return 2 if bad else (3 if absent else 0)


if __name__ == "__main__":
    sys.exit(main())
