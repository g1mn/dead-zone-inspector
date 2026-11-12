#!/usr/bin/env bash
# FB11 맥 단계(A3 뒤에만 돈다): 시험 반 클라우드·라우터 조건 x 3회. 기기 단계는 Modal 기록(bench/records/device-test-public-cc-*.json)에서
# 읽는다(spec/fb09-plan.md 2.3 나 안 ②). 기기 조건 x 3회는 이미 Modal 에서 끝(bench/results/fb11/device_only-test-r1~3-*.json).
#
# 사용(절대 경로, cd 없이):
#   bash /Users/g1mn/work/firebase-2026/bench/fb11-mac.sh              관문(3장) → 통과면 본 측정 → 점검
#   bash /Users/g1mn/work/firebase-2026/bench/fb11-mac.sh --gate-only  관문만
#   --interval-ms M   클라우드 호출 최소 간격(기본 4000 = 분당 15회. 무료 등급 한도가 확인되면 그 값)
#   --hint-live       router_hint 조건 x 3회도 돈다. 힌트는 기기가 실제로 돌아야 효과가 생겨서 기록 재생으로는 못 잰다.
#                     이 맥에 기기 모델이 있을 때만(A1 디스크 정리 뒤 FB03 pass). 없으면 이 조건은 발표·README 에서 뺀다
# 끝나면 bench/results/fb11/gate.json(관문 판정)과 fb11-check.json(형식 점검)을 쓴다. 비밀값을 출력하지 않는다.
# Chrome·vite 는 heavy.sh 로 감싼다(맥 무거운 작업은 한 번에 하나). 예상 잠금 약 45~70분(추정, 클라우드 간격·승급 수에 따라)
set -euo pipefail
R=/Users/g1mn/work/firebase-2026
H=/Users/g1mn/aidd-log/tools/workers/heavy.sh
OUT=$R/bench/results/fb11
GATE=$R/bench/results/fb11-gate
INTERVAL=4000
GATE_ONLY=0
HINT=0
while [ $# -gt 0 ]; do
  case "$1" in
    --gate-only) GATE_ONLY=1 ;;
    --hint-live) HINT=1 ;;
    --interval-ms) INTERVAL=$2; shift ;;
    *) echo "모르는 인자 $1"; exit 2 ;;
  esac
  shift
done

REC=$(ls -1 "$R"/bench/records/device-test-public-cc-*.json 2>/dev/null | tail -1 || true)
[ -n "$REC" ] || { echo "막힘: 시험 반 기기 기록 없음(Modal 단계 먼저)"; exit 4; }
[ -f "$R/app/firebase-config.json" ] || { echo "막힘: app/firebase-config.json 없음(A3 전)"; exit 4; }
[ -f "$HOME/.config/firebase-2026/appcheck.env" ] || { echo "막힘: App Check 디버그 토큰 파일 없음(A3 뒤 등록)"; exit 4; }
mkdir -p "$OUT" "$GATE"

# 측정 빌드(디버그 토큰을 읽는 dist-bench, 배포 안 함)
"$H" env VITE_BENCH=1 npm --prefix "$R/app" run build

# 관문: 시험 반 3장, 클라우드·라우터. 판정이 비지 않으면 통과(smoke 파일은 집계에서 빠진다)
"$H" node "$R/bench/run-bench.mjs" --app-dist "$R/app/dist-bench" --split test --smoke --limit 3 \
  --conditions cloud,router --device-record "$REC" --interval-ms "$INTERVAL" --judge-timeout-s 300 --out "$GATE"
python3 -I -c '
import glob, json, os, sys, time
gate, out, rec = sys.argv[1], sys.argv[2], sys.argv[3]
res = {}
for c in ("cloud_only", "router"):
    fs = sorted(glob.glob(os.path.join(gate, c + "-test-r1-*-smoke.json")))
    rows = json.load(open(fs[-1]))["rows"] if fs else []
    res[c] = {"file": fs[-1] if fs else None, "rows": len(rows), "judged": sum(1 for r in rows if (r.get("pred") or {}).get("item"))}
ok = all(v["rows"] == 3 and v["judged"] == 3 for v in res.values())
doc = {"gate": "pass" if ok else "locked-minimum", "at": time.strftime("%Y-%m-%d %H:%M KST"), "device_record": rec,
       "device_part": "Modal smoke 와 FB11 기기 조건 x3 로 통과(task-FB11.json)", "cloud_router_smoke": res}
json.dump(doc, open(os.path.join(out, "gate.json"), "w"), ensure_ascii=False, indent=1)
print(json.dumps(doc, ensure_ascii=False))
sys.exit(0 if ok else 5)
' "$GATE" "$OUT" "$REC" || { echo "관문 실패: 최소판 잠금(gate.json). FB12·FB14 를 그 범위로"; exit 5; }
[ "$GATE_ONLY" = 1 ] && exit 0

# 본 측정: 클라우드·라우터 x 3회, 라우터 1회차는 심사용 기록(시험 반)으로도 남긴다(공개 빌드에 넣을지는 FB12·FB14)
"$H" node "$R/bench/run-bench.mjs" --app-dist "$R/app/dist-bench" --split test --fb11 --conditions cloud,router --reps 3 \
  --device-record "$REC" --interval-ms "$INTERVAL" --judge-timeout-s 300 --out "$OUT" --record "$OUT/replay/run-public-cc-test.json"

if [ "$HINT" = 1 ]; then
  "$H" node "$R/bench/run-bench.mjs" --app-dist "$R/app/dist-bench" --split test --fb11 --conditions router_hint --reps 3 \
    --interval-ms "$INTERVAL" --judge-timeout-s 300 --out "$OUT" --headed
fi

NEED=device_only,cloud_only,router
[ "$HINT" = 1 ] && NEED=$NEED,router_hint
python3 -I "$R/bench/fb11-check.py" --need "$NEED" --json "$OUT/fb11-check.json" > /dev/null || true
echo "끝: $OUT/fb11-check.json"
