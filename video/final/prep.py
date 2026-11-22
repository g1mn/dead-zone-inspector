"""FB14 렌더 준비: 숫자·결과 줄 값·내레이션 문장을 원자료에서만 채운다(손으로 적은 숫자 0).
  python3 -I prep.py <repo 폴더> <inputs 폴더>
읽는 것: <repo>/bench/summary.json(+ 있으면 summary-cc2.json 을 cc2 칸으로), <repo>/app/src/locales/*.json, <inputs>/capture-results.json(cards.py 가 녹화 session.json 에서 만든 것)
쓰는 것: <inputs>/summary.json(사본), <inputs>/results.json(결과 줄 값·언어 수), tts/lines.filled.json
멈춤(종료 2): 내레이션이 말하는 사실과 녹화 결과가 다를 때(예: 비상구가 고위험·대기열이 아님), 숫자 키가 없을 때, em dash
"""
import glob
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from render import dig  # noqa: E402  같은 키 경로 규칙

repo, inp = sys.argv[1:3]
EM = chr(0x2014)  # em dash 검사용(파일에 글자를 직접 두지 않음)


def die(m):
    print(f"[prep] 멈춤: {m}", flush=True)
    sys.exit(2)


# 11-22 v2d: 새 35장 집계(bench/summary-cc2.json, 11-20 측정)가 있으면 inputs/summary.json 의 "cc2" 칸에 넣는다.
# 숫자 키 'cc2.conditions...' 가 그 칸을 읽는다(render.py dig 그대로). 옛 키(conditions...)는 36장 집계 그대로
S = json.load(open(os.path.join(repo, "bench/summary.json"), encoding="utf-8"))
cc2 = os.path.join(repo, "bench/summary-cc2.json")
if os.path.exists(cc2):
    S["cc2"] = json.load(open(cc2, encoding="utf-8"))
json.dump(S, open(os.path.join(inp, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
cfg = json.load(open(os.path.join(HERE, "scenes.json"), encoding="utf-8"))
vals = {}
for k, p in cfg["numbers"].items():
    v = dig(S, p)
    if v is None:
        die(f"숫자 키 없음 {k} = {p}")
    vals[k] = v

cap = json.load(open(os.path.join(inp, "capture-results.json"), encoding="utf-8"))
res = {"n_locales": len(glob.glob(os.path.join(repo, "app/src/locales/*.json")))}
for n, pid in ((1, "q-exit-6"), (2, "q2-crack-5"), (3, "q2-leak-2"), (4, "drain-5"), (5, "q-passage-1")):
    r = cap.get(pid)
    if not r or not r.get("item"):
        die(f"녹화 결과 없음 {pid}")
    res[f"item_{n}"] = r["item"]
    res[f"status_{n}"] = r["status"]
    res[f"risk_{n}"] = r["risk"]
    res[f"ran_{n}"] = r["ran"]
    queued = r["pending"] == "needs_network"
    res[f"queue_{n}"] = "Offline, queued" if queued and "Offline, queued" in r["reasons"] else (r["pending_text"] if queued else "Settled on device")
    res[f"riskkey_{n}"] = r["risk_key"]

# 내레이션이 말하는 사실 대조
h = cap["q-exit-6"]
if not (h["risk_key"] == "high" and h["pending"] == "needs_network" and "exit" in h["item"].lower()):
    die(f"L1 '비상구 고위험·대기열' 과 녹화가 다름: {h['item']} {h['risk_key']} {h['pending']}")
if vals["stay_true_high"] != 0:
    die("L5 '실제 고위험이 클라우드 확인 없이 남은 것 없음' 과 summary 가 다름")
res["three_queued"] = sum(1 for p in ("q2-leak-2", "drain-5", "q-passage-1") if cap[p]["pending"] == "needs_network")
json.dump(res, open(os.path.join(inp, "results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

allv = {**vals, **res}
L = json.load(open(os.path.join(HERE, "tts/lines.json"), encoding="utf-8"))
for ln in L["lines"]:
    def rep(m):
        k = m.group(1)
        if k not in allv:
            die(f"내레이션 {ln['id']} 값 없음 {k}")
        return str(allv[k])
    ln["text"] = re.sub(r"\{([a-zA-Z0-9_]+)\}", rep, ln["text"])
    if EM in ln["text"]:
        die(f"em dash {ln['id']}")
L["filled_from"] = "bench/summary.json + inputs/results.json (prep.py)"
json.dump(L, open(os.path.join(HERE, "tts/lines.filled.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"[prep] 숫자 {len(vals)}개, 결과 줄 {len(res)}개, 내레이션 {len(L['lines'])}줄", flush=True)
for ln in L["lines"]:
    print(f"[prep] {ln['id']}: {ln['text']}", flush=True)
