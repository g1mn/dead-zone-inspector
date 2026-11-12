"""공식 배점이 나오면 수상작 서류(A~F)와 우리 계획(final.json)을 같은 가중치로 다시 잰다.

사용(FB05 (1), 11/12 02:00 뒤 규정이 배점을 밝혔을 때):
  python3 -I tools/rescore-rules.py --weights Tech=0.4,Design=0.2,Impact=0.2,Idea=0.2 \
      --quote '<Official Rules 배점 원문 한 줄>' --rules raw/recheck-1112-XXXX/page_rules.txt
  python3 -I tools/rescore-rules.py --selftest   # 균등 가중치로 기존 숫자(B 6.13, 우리 6.42) 재현

입력(읽기만): blind-scores.json(A~F 페르소나별 항목 점수), final.json scores.by_persona(우리 권장 경로).
출력: /Users/g1mn/aidd-log/docs/hackathons/raw/prep-2026-11-10/firebase-buildhybridai-2026/rescore-rules.json
가중치 합은 1이어야 한다. 페르소나는 균등 평균(기존 채점과 같은 규칙). D는 우리 서류(지금 계획)라 수상작 범위에서 뺀다.
"""
import argparse
import json
import os
import sys
import time
from decimal import ROUND_HALF_UP, Decimal

WIN = "/Users/g1mn/aidd-log/docs/hackathons/raw/win-path-2026-11-10/firebase-buildhybridai-2026"
OUT = "/Users/g1mn/aidd-log/docs/hackathons/raw/prep-2026-11-10/firebase-buildhybridai-2026/rescore-rules.json"
FULL = {"Technological Implementation": "Tech", "Design": "Design",
        "Potential Impact": "Impact", "Quality of the Idea": "Idea"}
OURS = "D"


def r2(x):
    """기존 채점 파일과 같은 반올림(0.005는 올림, 6.125 -> 6.13)."""
    return float(Decimal(repr(round(x, 6))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def parse_weights(s):
    w = {}
    for part in s.split(","):
        k, v = part.split("=")
        w[k.strip()] = float(v)
    if set(w) != {"Tech", "Design", "Impact", "Idea"}:
        sys.exit("weights need Tech, Design, Impact, Idea (got %s)" % sorted(w))
    if abs(sum(w.values()) - 1) > 1e-6:
        sys.exit("weights must sum to 1 (got %.4f)" % sum(w.values()))
    return w


def persona_score(sc, w):
    return sum(sc[k] * w[k] for k in w)


def rescore(w):
    blind = json.load(open(os.path.join(WIN, "blind-scores.json"), encoding="utf-8"))
    final = json.load(open(os.path.join(WIN, "final.json"), encoding="utf-8"))
    entries = {}
    for e in blind["entries"]:
        ps = []
        for p in e["by_persona"]:
            sc = {FULL[s["criterion"]]: s["score"] for s in p["scores"]}
            ps.append(persona_score(sc, w))
        entries[e["label"]] = r2(sum(ps) / len(ps))
    ours_after = []
    for p in final["scores"]["by_persona"]:
        ours_after.append(persona_score({k: p[k] for k in w}, w))
    after = r2(sum(ours_after) / len(ours_after))
    winners = {k: v for k, v in entries.items() if k != OURS}
    best = max(winners, key=winners.get)
    floor = min(winners, key=winners.get)
    target = r2(winners[best] + 0.2)
    return {
        "weights": w,
        "entries": entries,
        "winners_only": winners,
        "winner_max": {"label": best, "score": winners[best]},
        "winner_floor": {"label": floor, "score": winners[floor]},
        "target_stretch": target,
        "target_form": r2(winners[floor] + 0.2),
        "ours_now_D": entries.get(OURS),
        "ours_after_final": after,
        "after_vs_target": r2(after - target),
        "ours_after_by_persona": [round(x, 3) for x in ours_after],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights")
    ap.add_argument("--quote", default="")
    ap.add_argument("--rules", default="")
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        r = rescore({"Tech": 0.25, "Design": 0.25, "Impact": 0.25, "Idea": 0.25})
        ok = (r["winner_max"] == {"label": "B", "score": 6.13} and r["winner_floor"]["score"] == 4.63
              and r["ours_after_final"] == 6.42 and r["target_stretch"] == 6.33)
        print(json.dumps(r, ensure_ascii=False))
        print("selftest", "ok" if ok else "FAIL")
        sys.exit(0 if ok else 1)
    if not a.weights:
        sys.exit("--weights required")
    r = rescore(parse_weights(a.weights))
    equal = rescore({"Tech": 0.25, "Design": 0.25, "Impact": 0.25, "Idea": 0.25})
    doc = {
        "file": "docs/hackathons/raw/prep-2026-11-10/firebase-buildhybridai-2026/rescore-rules.json",
        "made": time.strftime("%Y-%m-%d %H:%M KST"),
        "by": "tools/rescore-rules.py (FB05)",
        "rules_quote": a.quote,
        "rules_file": a.rules,
        "equal_weights": equal,
        "official_weights": r,
        "delta_after": r2(r["ours_after_final"] - equal["ours_after_final"]),
        "delta_target": r2(r["target_stretch"] - equal["target_stretch"]),
        "note": "점수 칸은 이름 가린 채점(blind-scores.json)과 final.json의 계획 점수다. 실측이 아니다",
    }
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("wrote", a.out, "after", r["ours_after_final"], "target", r["target_stretch"])


if __name__ == "__main__":
    main()
