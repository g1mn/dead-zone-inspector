#!/usr/bin/env python3
"""FB12(11-20) 라우터 고치기 측정의 '판정에 쓰지 않고 함께 적는 것'(spec/fb-router-fix-1120.md 5절)과 판정을 계산한다.

  python3 -I bench/fb12-rule-effect.py --router R.json --cloud C.json [--device D.json] --out OUT.json

- 규칙이 걸린 장(detail 의 result.humanCheck)과 그 장들의 라벨 묶음(고위험 문제·그 밖 문제·정상)
- 강한 모델 단계 수·응답 수·실패 종류별 수(오류 글에서 503·시간 초과·500·429·형식·그 밖으로 나눔, 원문 앞 120자도 남김)
- 걸린 장만 옛 규칙(final = 그 장의 가벼운 모델 판정, normalize 뒤)으로 바꿔 다시 센 router 지표 1~3(같은 기록에서 계산)
- 판정(5절): router 고위험 놓침 k <= cloud_only k 이고 router 항목 정답 k >= cloud_only k 면 채택. 라벨 고위험 문제 0장이면 판정 불가
지표는 bench/aggregate.py 의 metrics() 를 그대로 불러 쓴다. 표준 라이브러리만, 네트워크 없음.
"""
import argparse
import copy
import hashlib
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
_spec = importlib.util.spec_from_file_location("bench_aggregate", os.path.join(HERE, "aggregate.py"))
agg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(agg)

ITEM_KO = {"누수 얼룩": "water_leak", "균열": "crack", "통로 적치": "passage", "열어 고정한 방화문": "fire_door",
           "소화기 접근 막힘": "extinguisher_access", "비상구·유도 표시 가림·훼손": "exit_sign", "배수구 막힘": "drain",
           "소화기 압력계 범위": "extinguisher_gauge"}
RISK_BASE = {"fire_door": "high", "extinguisher_access": "high", "exit_sign": "high", "passage": "high",
             "extinguisher_gauge": "high", "crack": "medium", "drain": "medium", "water_leak": "low"}


def risk_map():
    """run-bench.mjs riskMapOf() 와 같은 값(앱 normalize 도 같은 표)."""
    out = dict(RISK_BASE)
    try:
        with open(os.path.join(REPO, "field", "risk-map.json"), encoding="utf-8") as f:
            r = json.load(f).get("risk_if_problem") or {}
        for ko, code in ITEM_KO.items():
            if r.get(ko) in ("high", "medium", "low"):
                out[code] = r[ko]
    except (OSError, ValueError):
        pass
    return out


def sha(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def err_kind(e):
    s = str(e)
    if re.search(r"\b429\b|RESOURCE_EXHAUSTED|quota", s, re.I):
        return "429"
    if re.search(r"\b503\b|UNAVAILABLE|overloaded", s, re.I):
        return "503"
    if re.search(r"time ?out|timed out|deadline|AbortError|abort", s, re.I):
        return "timeout"
    if re.search(r"\b500\b|INTERNAL", s):
        return "500"
    if re.search(r"parse|JSON|format|schema|verdict", s, re.I):
        return "format"
    return "other"


def label_class(t):
    if t["status"] == "problem" and t["risk"] == "high":
        return "high_risk_problem"
    if t["status"] == "problem":
        return "other_problem"
    return "ok"


def brief(m):
    return {"item_acc": {"k": m["item_acc"]["k"], "n": m["item_acc"]["n"]},
            "high_risk_missed": {"k": m["high_risk_missed"]["k"], "n": m["high_risk_missed"]["n"]},
            "false_alarm": {"k": m["false_alarm"]["k"], "n": m["false_alarm"]["n"]},
            "status_acc": {"k": m["status_acc"]["k"], "n": m["status_acc"]["n"]},
            "cloud_calls": m["cloud_calls"]["sum"], "offline_complete": {"k": m["offline_complete"]["k"], "n": m["offline_complete"]["n"]}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--router", required=True)
    ap.add_argument("--cloud", required=True)
    ap.add_argument("--device")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rm = risk_map()
    rdoc, cdoc = agg.load(a.router), agg.load(a.cloud)
    rdet = load(a.router.replace(".json", ".detail.json"))
    det = {r["photo_id"]: r for r in rdet["rows"]}
    rows = rdoc["rows"]

    hits, strong, alt_rows = [], [], []
    kinds = {}
    for row in rows:
        res = det[row["photo_id"]]["result"]
        steps = res.get("steps") or []
        for s in steps:
            if s.get("target") == "cloud_strong":
                ok = s.get("verdict") is not None and not s.get("error")
                k = None if ok else err_kind(s.get("error") or "no verdict")
                if k:
                    kinds[k] = kinds.get(k, 0) + 1
                strong.append({"photo_id": row["photo_id"], "ran_on": s.get("ranOn"), "responded": ok, "kind": k,
                               "latency_ms": s.get("latencyMs"), "error_head": (str(s.get("error"))[:120] if s.get("error") else None)})
        alt = copy.deepcopy(row)
        if res.get("humanCheck"):
            light = [s for s in steps if s.get("target") == "cloud_light" and s.get("verdict") is not None and not s.get("error")]
            dev = [s for s in steps if s.get("target") in ("device", "replay") and s.get("verdict") is not None and not s.get("error")]
            c = light[-1]["verdict"] if light else None
            cn = {"item": c["item"], "status": c["status"], "risk": rm[c["item"]] if c["status"] == "problem" else "none"} if c else None
            if cn:
                alt["pred"] = cn
            hits.append({"photo_id": row["photo_id"], "truth": row["truth"], "label_class": label_class(row["truth"]),
                         "final_new_rule": row["pred"], "light_model_normalized": cn,
                         "device_raw": ({k: dev[-1]["verdict"].get(k) for k in ("item", "status", "risk")} if dev else None),
                         "item_right_new": row["pred"]["item"] == row["truth"]["item"],
                         "item_right_old": (cn or {}).get("item") == row["truth"]["item"]})
        alt_rows.append(alt)

    m_new, m_old, m_cloud = agg.metrics(rows), agg.metrics(alt_rows), agg.metrics(cdoc["rows"])
    hr_n = m_new["high_risk_missed"]["n"]
    if hr_n == 0:
        verdict = "판정 불가(라벨 고위험 문제 0장)"
    else:
        c1 = m_new["high_risk_missed"]["k"] <= m_cloud["high_risk_missed"]["k"]
        c2 = m_new["item_acc"]["k"] >= m_cloud["item_acc"]["k"]
        verdict = "채택" if (c1 and c2) else "불채택"
    out = {
        "schema": "fb12-rule-effect/1",
        "spec": "spec/fb-router-fix-1120.md 5절(sha256 %s)" % sha(os.path.join(REPO, "spec", "fb-router-fix-1120.md")),
        "inputs": {k: {"path": agg.rel(p), "sha256": sha(p)} for k, p in
                   (("router", a.router), ("router_detail", a.router.replace(".json", ".detail.json")), ("cloud_only", a.cloud))
                   + ((("device_only", a.device),) if a.device else ())},
        "photos": len(rows),
        "decision": {
            "rule": "router high_risk_missed.k <= cloud_only high_risk_missed.k AND router item_acc.k >= cloud_only item_acc.k",
            "router": brief(m_new), "cloud_only": brief(m_cloud),
            "high_risk_missed_ok": m_new["high_risk_missed"]["k"] <= m_cloud["high_risk_missed"]["k"],
            "item_acc_ok": m_new["item_acc"]["k"] >= m_cloud["item_acc"]["k"],
            "label_high_risk_problems": hr_n,
            "verdict": verdict,
            "rule_fired_photos": len(hits),
            "note_if_zero": "이번 측정에서 규칙이 걸린 장 0. 채택이어도 규칙 덕이라고 쓰지 않는다" if not hits else None,
        },
        "not_for_decision": {
            "human_check": {"photos": len(hits),
                            "by_label": {c: sum(1 for h in hits if h["label_class"] == c) for c in ("high_risk_problem", "other_problem", "ok")},
                            "rows": hits},
            "strong_model": {"steps": len(strong), "responded": sum(1 for s in strong if s["responded"]),
                             "failed_by_kind": kinds, "steps_detail": strong},
            "router_old_rule_same_record": {"how": "규칙이 걸린 장만 pred 를 그 장의 가벼운 모델 판정(normalize 뒤)으로 바꿔 aggregate.metrics 로 다시 셈. 클라우드 호출 0",
                                            "metrics": brief(m_old)},
            "rule_share": {"item_acc_k": m_new["item_acc"]["k"] - m_old["item_acc"]["k"],
                           "high_risk_missed_k": m_new["high_risk_missed"]["k"] - m_old["high_risk_missed"]["k"],
                           "false_alarm_k": m_new["false_alarm"]["k"] - m_old["false_alarm"]["k"]},
            "router_false_alarm_minus_cloud_only": m_new["false_alarm"]["k"] - m_cloud["false_alarm"]["k"],
        },
    }
    if a.device:
        out["device_only"] = brief(agg.metrics(agg.load(a.device)["rows"]))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps({"verdict": verdict, "router": brief(m_new), "cloud_only": brief(m_cloud), "rule_fired": len(hits),
                      "old_rule_same_record": brief(m_old), "strong": {"steps": len(strong), "failed": kinds}}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
