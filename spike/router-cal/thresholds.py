"""FB09 라우터 임계 만들기(측정 도구, 제품 코드 아님).

보정 반 사진에 기기 모델을 지시문 a·b 로 돌린 probe 결과(l0-*.json, pilot 행)에서
라우터 승급 조건 ③ '보정 반에서 그 항목 정확도 기준 미달'을 항목별로 정한다.
시험 반 사진 id 가 결과에 하나라도 있으면 멈춘다(시험 반 봉인).

정의(사전에 정함, 11-11 13:5x KST, 보정 결과를 보기 전):
  - 위험도는 모델 원문이 아니라 항목에서 정한다: status problem 이면 risk-map[item], ok 면 none.
    라벨도 같은 규칙(field/risk-map.json)이라 원문 위험도를 비교하면 규칙과 어긋난 말투까지 불일치로 센다.
  - 항목 정확도는 '기기(지시문 a)가 그 항목이라고 답한 보정 사진' 중 항목과 상태가 둘 다 라벨과 맞은 비율이다.
    실행 중 라우터는 기기가 낸 항목만 알기 때문에 예측 항목 기준으로 센다.
  - escalate = n < min_n(근거 부족) 또는 accuracy < min_accuracy. 기본 min_n 2, min_accuracy 0.75.
  - 근거 사진 id(evidence)는 보정 반 안에만 있어야 한다. 시험 반과 교집합 0.

사용(python3 -I):
  python3 -I thresholds.py --result <probe 결과 json> --cal-set <cal-set.json> --split <split.json> \
      --risk-map <field/risk-map.json> --out <thresholds.json> [--min-accuracy 0.75] [--min-n 2]
  python3 -I thresholds.py --check <thresholds.json> --split <split.json>   근거 id 가 보정 반 안·시험 반 밖인지
  python3 -I thresholds.py --selftest
  python3 -I thresholds.py --slim-from <전체 판 json> --out <app/src/router/thresholds.json>   앱용 작은 판(rows·모의 계수 뺌)
"""

import argparse
import hashlib
import json
import os
import sys
import time

ITEM_CODES = ["water_leak", "crack", "passage", "fire_door", "extinguisher_access", "exit_sign", "drain", "extinguisher_gauge"]
ITEM_KO = {
    "water_leak": "누수 얼룩", "crack": "균열", "passage": "통로 적치", "fire_door": "열어 고정한 방화문",
    "extinguisher_access": "소화기 접근 막힘", "exit_sign": "비상구·유도 표시 가림·훼손", "drain": "배수구 막힘",
    "extinguisher_gauge": "소화기 압력계 범위",
}
DEFAULT_RISK = {"fire_door": "high", "extinguisher_access": "high", "exit_sign": "high", "passage": "high",
                "extinguisher_gauge": "high", "crack": "medium", "drain": "medium", "water_leak": "low"}


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def sha256_file(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def risk_map_from(path):
    if not path:
        return dict(DEFAULT_RISK), "기본값"
    r = load(path).get("risk_if_problem", {})
    m = dict(DEFAULT_RISK)
    for code, ko in ITEM_KO.items():
        if r.get(ko) in ("high", "medium", "low"):
            m[code] = r[ko]
    return m, path


def norm_risk(v, rmap):
    return "none" if v["status"] == "ok" else rmap[v["item"]]


def valid(v):
    return isinstance(v, dict) and v.get("item") in ITEM_CODES and v.get("status") in ("ok", "problem")


def build(result, split, rmap, min_acc, min_n):
    cal, test = set(split["calibration"]), set(split["test"])
    rows = result["pilot"]
    ids = [r["id"] for r in rows]
    leaked = sorted(set(ids) & test)
    if leaked:
        raise SystemExit(f"시험 반 사진이 결과에 있다: {leaked}. 멈춤(시험 반 봉인)")
    outside = sorted(set(ids) - cal)
    if outside:
        raise SystemExit(f"보정 반이 아닌 사진이 결과에 있다: {outside}. 멈춤")
    per = {c: {"n": 0, "correct": 0, "evidence": [], "wrong": []} for c in ITEM_CODES}
    truth_per = {c: {"n": 0, "item_hit": 0, "full_hit": 0} for c in ITEM_CODES}
    agree = {"n": 0, "item_and_risk_norm": 0, "item_and_risk_raw": 0, "item_and_status": 0, "b_missing": 0}
    rows_out = []
    for r in rows:
        lab = r["label"]
        a = r.get("parsed") if r.get("ok") else None
        b = (r.get("b") or {}).get("parsed") if (r.get("b") or {}).get("ok") else None
        a = a if valid(a) else None
        b = b if valid(b) else None
        t = truth_per[lab["item"]]
        t["n"] += 1
        row = {"id": r["id"], "truth": {"item": lab["item"], "status": lab["status"], "risk": norm_risk(lab, rmap)},
               "a": None, "b": None}
        if a:
            row["a"] = {"item": a["item"], "status": a["status"], "risk_raw": a.get("risk"), "risk": norm_risk(a, rmap)}
            ok_full = a["item"] == lab["item"] and a["status"] == lab["status"]
            p = per[a["item"]]
            p["n"] += 1
            p["evidence"].append(r["id"])
            if ok_full:
                p["correct"] += 1
            else:
                p["wrong"].append(r["id"])
            t["item_hit"] += a["item"] == lab["item"]
            t["full_hit"] += ok_full
        if b:
            row["b"] = {"item": b["item"], "status": b["status"], "risk_raw": b.get("risk"), "risk": norm_risk(b, rmap)}
        if a and b:
            agree["n"] += 1
            agree["item_and_risk_norm"] += a["item"] == b["item"] and norm_risk(a, rmap) == norm_risk(b, rmap)
            agree["item_and_risk_raw"] += a["item"] == b["item"] and a.get("risk") == b.get("risk")
            agree["item_and_status"] += a["item"] == b["item"] and a["status"] == b["status"]
        elif a:
            agree["b_missing"] += 1
        rows_out.append(row)
    items = {}
    for c in ITEM_CODES:
        p = per[c]
        acc = round(p["correct"] / p["n"], 4) if p["n"] else None
        if p["n"] < min_n:
            esc, why = True, f"근거 부족(n {p['n']} < {min_n})"
        elif acc < min_acc:
            esc, why = True, f"정확도 {p['correct']}/{p['n']} < {min_acc}"
        else:
            esc, why = False, f"정확도 {p['correct']}/{p['n']} >= {min_acc}"
        items[c] = {"n": p["n"], "correct": p["correct"], "accuracy": acc, "escalate": esc, "why": why,
                    "evidence": p["evidence"], "wrong": p["wrong"]}
    # 보정 반 안에서 라우터 승급 조건을 그대로 세어 본다(표본 안 값, 시험 반 아님)
    sim = {"n": 0, "device_kept": 0, "escalated": 0, "by_reason": {"device_error": 0, "mismatch": 0, "high_risk": 0, "low_item_accuracy": 0},
           "device_kept_wrong": 0, "device_kept_ids": [], "note": "보정 반 표본 안에서 센 값. 임계를 이 사진으로 정했으니 낙관적이다. 시험 반 숫자가 아니다"}
    for row in rows_out:
        sim["n"] += 1
        a, b = row["a"], row["b"]
        reasons = []
        if not a or not b:
            reasons.append("device_error")
        else:
            if a["item"] != b["item"] or a["risk"] != b["risk"]:
                reasons.append("mismatch")
            if a["risk"] == "high" or b["risk"] == "high":
                reasons.append("high_risk")
            if items[a["item"]]["escalate"]:
                reasons.append("low_item_accuracy")
        for x in reasons:
            sim["by_reason"][x] += 1
        if reasons:
            sim["escalated"] += 1
        else:
            sim["device_kept"] += 1
            sim["device_kept_ids"].append(row["id"])
            tr = row["truth"]
            if not (a["item"] == tr["item"] and a["status"] == tr["status"]):
                sim["device_kept_wrong"] += 1
    return items, agree, truth_per, sim, rows_out


def make(a):
    result = load(a.result)
    split = load(a.split)
    calset = load(a.cal_set)
    test_hash = hashlib.sha256("\n".join(sorted(split["test"])).encode()).hexdigest()
    if test_hash != split.get("test_sha256"):
        raise SystemExit("split.json 시험 반 목록이 test_sha256 과 다르다. 멈춤")
    if sorted(calset["calibration"]) != sorted(split["calibration"]):
        raise SystemExit("cal-set.json 과 split.json 보정 반이 다르다. 멈춤")
    rmap, rsrc = risk_map_from(a.risk_map)
    items, agree, truth_per, sim, rows_out = build(result, split, rmap, a.min_accuracy, a.min_n)
    facts = result.get("internals_facts") or {}
    m = result.get("machine") or {}
    out = {
        "schema": "dzi-thresholds/1",
        "made_by": "spike/router-cal/thresholds.py (FB09)",
        "made_at": time.strftime("%Y-%m-%d %H:%M:%S KST", time.localtime()),
        "dataset": split.get("dataset"), "split_seed": split.get("seed"), "test_sha256": split.get("test_sha256"),
        "calibration_ids": sorted(split["calibration"]),
        "params": {"min_accuracy": a.min_accuracy, "min_n": a.min_n, "risk_from": "item(risk-map), 모델 원문 위험도는 쓰지 않음",
                   "accuracy_by": "기기 지시문 a 가 낸 항목 기준, 항목과 상태가 둘 다 맞아야 정답",
                   "preregistered": "2026-11-11 13:5x KST, 보정 결과를 보기 전에 정함"},
        "risk_map": rmap, "risk_map_source": rsrc,
        "source_run": {"file": os.path.relpath(a.result, a.repo) if a.repo else a.result, "sha256": sha256_file(a.result),
                       "verdict": result.get("verdict"), "finished": result.get("finished"),
                       "session_mode": (result.get("options") or {}).get("session_mode") or result.get("session_mode"),
                       "prompts": result.get("prompts"), "chrome": (m.get("chrome") or m.get("browser")),
                       "modal_region": ((m.get("modal") or {}).get("region")),
                       "device_model_note": "Modal CPU 컨테이너는 nano_v3_cpu 모델(FB04). 맥 GPU 모델(nano_v3_gpu_low_tier)과 판정이 다를 수 있다(미확인)",
                       "internals_facts": facts},
        "items": items,
        "agreement_ab": agree,
        "truth_side": truth_per,
        "simulate_on_calibration": sim,
        "rows": rows_out,
        "note": "우리 라벨(Claude 육안, 독립 2인 라벨 아님) 기준. 보정 반 20장 안팎이라 항목별 n 이 작다. 실촬영 사진이 오면 같은 명령으로 다시 만든다",
    }
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps({"out": a.out, "escalate": {c: v["escalate"] for c, v in items.items()},
                      "agreement": agree, "simulate": {k: sim[k] for k in ("n", "device_kept", "escalated", "by_reason", "device_kept_wrong")}},
                     ensure_ascii=False))


def check(path, split_path):
    t = load(path)
    split = load(split_path)
    cal, test = set(split["calibration"]), set(split["test"])
    ev = set()
    for c, v in t["items"].items():
        if c not in ITEM_CODES:
            raise SystemExit(f"모르는 항목 {c}")
        ev |= set(v["evidence"]) | set(v["wrong"])
    bad_test = sorted(ev & test)
    bad_out = sorted(ev - cal)
    ok = not bad_test and not bad_out and set(t["calibration_ids"]) == cal
    print(json.dumps({"file": path, "evidence_ids": len(ev), "in_calibration": len(ev & cal), "overlap_test": len(bad_test),
                      "outside_calibration": bad_out, "calibration_ids_match_split": set(t["calibration_ids"]) == cal, "ok": ok},
                     ensure_ascii=False))
    return 0 if ok else 1


SLIM_KEYS = ["schema", "made_by", "made_at", "dataset", "split_seed", "test_sha256", "calibration_ids", "params",
             "risk_map", "risk_map_source", "items", "agreement_ab", "note"]
SLIM_RUN_KEYS = ["file", "sha256", "verdict", "finished", "session_mode", "prompts", "modal_region", "device_model_note"]


def slim(full_path, out_path):
    """앱에 넣을 작은 판(FB09 2회차 덧붙임): 행별 기록·모의 계수는 빼고 라우터가 읽는 items 와 근거만 남긴다."""
    t = load(full_path)
    out = {k: t[k] for k in SLIM_KEYS if k in t}
    # 공개 저장소에 들어가는 파일이라 맥 절대 경로(사용자 이름)를 저장소 기준 경로로 바꾼다(FB09 3회차)
    src = out.get("risk_map_source")
    if isinstance(src, str) and os.path.isabs(src):
        out["risk_map_source"] = "field/risk-map.json" if src.endswith(os.path.join("field", "risk-map.json")) else os.path.basename(src)
    out["source_run"] = {k: t["source_run"].get(k) for k in SLIM_RUN_KEYS}
    out["slim_of"] = {"file": os.path.basename(full_path), "sha256": sha256_file(full_path)}
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps({"out": out_path, "bytes": os.path.getsize(out_path), "items": len(out["items"])}, ensure_ascii=False))


def selftest():
    import tempfile
    rmap = dict(DEFAULT_RISK)
    split = {"calibration": ["c1", "c2", "c3", "c4"], "test": ["t1"]}

    def row(pid, truth, a, b):
        return {"id": pid, "label": {"item": truth[0], "status": truth[1]}, "ok": a is not None,
                "parsed": None if a is None else {"item": a[0], "status": a[1], "risk": a[2], "note": "x"},
                "b": None if b is None else {"ok": True, "parsed": {"item": b[0], "status": b[1], "risk": b[2], "note": "x"}}}

    res = {"pilot": [
        row("c1", ("crack", "problem"), ("crack", "problem", "high"), ("crack", "problem", "medium")),
        row("c2", ("crack", "ok"), ("crack", "ok", "none"), ("crack", "ok", "none")),
        row("c3", ("drain", "problem"), ("crack", "problem", "medium"), ("drain", "problem", "medium")),
        row("c4", ("passage", "ok"), ("passage", "ok", "low"), ("passage", "problem", "high")),
    ]}
    items, agree, truth_per, sim, _ = build(res, split, rmap, 0.75, 2)
    assert items["crack"]["n"] == 3 and items["crack"]["correct"] == 2, items["crack"]
    assert items["crack"]["escalate"] is True and "2/3" in items["crack"]["why"], "2/3 < 0.75 이면 승급"
    assert items["passage"]["escalate"] is True and "근거 부족" in items["passage"]["why"], "n 1 < 2 이면 승급"
    assert items["drain"]["n"] == 0 and items["drain"]["escalate"] is True, "예측 0 이면 승급"
    # 원문 위험도는 다르지만(high·medium) 항목 기준 위험도는 같다: 정규화 일치
    assert agree["item_and_risk_norm"] == 2 and agree["item_and_risk_raw"] == 1 and agree["item_and_status"] == 2, agree
    items2, *_ = build(res, split, rmap, 0.6, 2)
    assert items2["crack"]["escalate"] is False, "2/3 >= 0.6 이면 기기 유지"
    assert sim["by_reason"]["mismatch"] == 2 and sim["by_reason"]["high_risk"] == 1, sim
    # 시험 반이 섞이면 거부
    bad = {"pilot": res["pilot"] + [row("t1", ("crack", "ok"), ("crack", "ok", "none"), ("crack", "ok", "none"))]}
    try:
        build(bad, split, rmap, 0.75, 2)
        raise AssertionError("시험 반을 못 잡음")
    except SystemExit as e:
        assert "시험 반" in str(e)
    # 보정 반 밖 id 거부
    bad2 = {"pilot": res["pilot"] + [row("x9", ("crack", "ok"), ("crack", "ok", "none"), None)]}
    try:
        build(bad2, split, rmap, 0.75, 2)
        raise AssertionError("보정 반 밖을 못 잡음")
    except SystemExit as e:
        assert "보정 반이 아닌" in str(e)
    # --check: 근거가 시험 반이면 실패
    d = tempfile.mkdtemp(prefix="thr-")
    try:
        sp = os.path.join(d, "split.json")
        with open(sp, "w") as f:
            json.dump(split, f)
        good = {"calibration_ids": split["calibration"], "items": {c: {"evidence": v["evidence"], "wrong": v["wrong"]} for c, v in items.items()}}
        gp = os.path.join(d, "good.json")
        with open(gp, "w") as f:
            json.dump(good, f)
        assert check(gp, sp) == 0
        good["items"]["crack"]["evidence"].append("t1")
        with open(gp, "w") as f:
            json.dump(good, f)
        assert check(gp, sp) == 1
    finally:
        for n in os.listdir(d):
            os.remove(os.path.join(d, n))
        os.rmdir(d)
    print("selftest 통과(정확도·근거 부족·예측 0 승급, 정규화 일치, 승급 사유 계수, 시험 반 거부, 보정 반 밖 거부, --check)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--result")
    ap.add_argument("--cal-set")
    ap.add_argument("--split")
    ap.add_argument("--risk-map")
    ap.add_argument("--out")
    ap.add_argument("--repo", default="/Users/g1mn/work/firebase-2026")
    ap.add_argument("--min-accuracy", type=float, default=0.75)
    ap.add_argument("--min-n", type=int, default=2)
    ap.add_argument("--check")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--slim-from", help="전체 판 thresholds json 에서 앱용 작은 판을 --out 에 쓴다")
    a = ap.parse_args()
    if a.slim_from:
        if not a.out:
            ap.error("--slim-from 에는 --out 이 필요하다")
        slim(a.slim_from, a.out)
        return 0
    if a.selftest:
        selftest()
        return 0
    if a.check:
        if not a.split:
            ap.error("--check 에는 --split 이 필요하다")
        return check(a.check, a.split)
    if not (a.result and a.cal_set and a.split and a.out):
        ap.error("--result --cal-set --split --out 이 필요하다")
    make(a)
    return 0


if __name__ == "__main__":
    sys.exit(main())
