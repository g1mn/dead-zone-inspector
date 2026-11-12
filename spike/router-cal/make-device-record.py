"""FB09 기기 기록 만들기(측정 도구, 제품 코드 아님).

probe.mjs 결과(l0-*.json pilot 행)의 기기 응답 원문을 앱의 RecordedDeviceBackend 가 읽는 꼴(dzi-device-record/1)로 옮긴다.
지어내는 값 없이 원문·지연·오류만 옮긴다. 시험 반 사진이 있으면 멈춘다(--allow-test 를 줄 때만 통과, FB11 전 금지).

사용(python3 -I):
  python3 -I make-device-record.py --result <l0-*.json> --split <split.json> --out <bench/records/device-*.json> [--allow-test]
  python3 -I make-device-record.py --selftest
"""

import argparse
import json
import os
import sys
import tempfile


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def call_of(part):
    if not isinstance(part, dict):
        return None
    return {"raw": part.get("response_raw"), "latency_ms": part.get("latency_ms"), "error": part.get("error")}


def build(result, split, allow_test):
    rows = result.get("pilot") or []
    ids = [r["id"] for r in rows]
    test = set(split.get("test", []))
    leaked = sorted(set(ids) & test)
    if leaked and not allow_test:
        raise SystemExit(f"시험 반 사진이 결과에 있다: {leaked}. 멈춤(시험 반 봉인, FB11 에서만 --allow-test)")
    m = result.get("machine") or {}
    modal = m.get("modal") or {}
    chrome = (result.get("chrome") or {}).get("version") or "Chrome ?"
    facts = result.get("internals_facts") or {}
    if modal:
        cpu = modal.get("cpu_request", [None])[0]
        machine = f"Modal CPU {cpu:g} cores, x86_64 Linux (gVisor), no GPU, {chrome}, region {modal.get('region')}"
    else:
        machine = f"{m.get('hw_model') or m.get('os') or 'unknown machine'}, {chrome}"
    photos = {}
    for r in rows:
        p = {"sha256": r.get("image_sha256")}
        a = call_of(r)
        if a is not None:
            p["a"] = a
        for k in ("b", "privacy"):
            c = call_of(r.get(k))
            if c is not None:
                p[k] = c
        photos[r["id"]] = p
    return {
        "schema": "dzi-device-record/1",
        "machine": machine,
        "recorded_at": result.get("finished") or result.get("started") or "",
        "source": os.path.basename(result.get("file") or "probe result"),
        "model": f"gemini-nano (chrome, performance class {facts.get('performance_class') or '?'})",
        "session_mode": result.get("session_mode"),
        "prompts": result.get("prompts"),
        "split_seed": split.get("seed"),
        "test_sha256": split.get("test_sha256"),
        "note": "Raw on-device answers copied from the probe result. Latency is prompt() time on the machine above.",
        "photos": photos,
    }


def selftest():
    res = {"file": "l0-x.json", "finished": "t", "session_mode": "firebase", "prompts": ["a", "privacy"],
           "chrome": {"version": "Chrome/1"}, "machine": {"modal": {"cpu_request": [4.0, 4.0], "region": "r"}},
           "internals_facts": {"performance_class": "GpuBlocked"},
           "pilot": [{"id": "c1", "image_sha256": "s", "response_raw": "{}", "latency_ms": 5, "error": None,
                      "privacy": {"response_raw": "{\"person\": false, \"plate\": false}", "latency_ms": 3, "error": None}}]}
    out = build(res, {"calibration": ["c1"], "test": ["t1"], "seed": 1, "test_sha256": "x"}, False)
    assert out["photos"]["c1"]["a"]["latency_ms"] == 5
    assert out["photos"]["c1"]["privacy"]["raw"].startswith("{")
    assert "b" not in out["photos"]["c1"]
    assert "Modal CPU 4 cores" in out["machine"], out["machine"]
    res["pilot"].append({"id": "t1", "response_raw": "{}", "latency_ms": 1, "error": None})
    try:
        build(res, {"calibration": ["c1"], "test": ["t1"]}, False)
        raise AssertionError("시험 반을 막지 못함")
    except SystemExit:
        pass
    assert "t1" in build(res, {"calibration": ["c1"], "test": ["t1"]}, True)["photos"]
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "o.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(out, f)
        assert load(p)["schema"] == "dzi-device-record/1"
    print("selftest 통과(원문 옮기기, b 없음 처리, 시험 반 거부·허용)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--result")
    ap.add_argument("--split")
    ap.add_argument("--out")
    ap.add_argument("--allow-test", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return 0
    if not (a.result and a.split and a.out):
        ap.error("--result --split --out 필요")
    rec = build(load(a.result), load(a.split), a.allow_test)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    n = len(rec["photos"])
    k = {pk: sum(1 for p in rec["photos"].values() if pk in p) for pk in ("a", "b", "privacy")}
    print(json.dumps({"out": a.out, "photos": n, "calls": k, "machine": rec["machine"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
