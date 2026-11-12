#!/bin/bash
# FB09 done_check 묶음(Claude 작성 11-11). app/ 이 생긴 뒤 FB09 끝에 한 번 돌린다. 값(토큰)은 출력하지 않는다.
# 사용: bash /Users/g1mn/work/firebase-2026/spec/check-fb09.sh [--dataset public-cc|field] [--site https://<ID>.web.app]
# 시험용: FB09_REPO=<가짜 저장소> FB09_HEAVY=env (heavy.sh 대신 env 로 바로 실행)
# 결과: 줄마다 PASS·FAIL·SKIP, 끝에 '결과: 모두 통과' 또는 'FAIL n개'. 종료 코드 0 또는 1.
set -u
REPO="${FB09_REPO:-/Users/g1mn/work/firebase-2026}"
HEAVY="${FB09_HEAVY:-/Users/g1mn/aidd-log/tools/workers/heavy.sh}"
DATASET=public-cc
SITE=""
while [ $# -gt 0 ]; do
  case "$1" in
    --dataset) DATASET="$2"; shift 2 ;;
    --site) SITE="$2"; shift 2 ;;
    *) echo "모르는 인자 $1"; exit 2 ;;
  esac
done
if [ "$DATASET" = field ]; then SPLIT="$REPO/field/split.json"; else SPLIT="$REPO/field/public-cc/split.json"; fi
FAILS=0
ok() { echo "PASS $*"; }
bad() { echo "FAIL $*"; FAILS=$((FAILS+1)); }
skip() { echo "SKIP $*"; }

if [ ! -d "$REPO/app" ]; then
  bad "app/ 없음(FB08 결과 전)"
  echo "결과: FAIL $FAILS개"; exit 1
fi

# 0. FB09 측정 도구 자기 시험(가짜 앱, Chrome 9341 빈 프로필)
for T in run-bench ui-check; do
  OUT=$("$HEAVY" node "$REPO/bench/$T.mjs" --selftest 2>&1); RC=$?
  if [ $RC -eq 0 ]; then ok "$T --selftest"; else bad "$T --selftest 종료 $RC: $(printf '%s' "$OUT" | tail -2 | tr '\n' ' ')"; fi
done

# 1. 단위 시험(router.test.ts 통과 수를 같이 찍는다)
OUT=$("$HEAVY" npm --prefix "$REPO/app" test 2>&1); RC=$?
ROUTER=$(printf '%s\n' "$OUT" | grep -E 'router(-self-check|\.test|_self_check)' | tail -3 | tr '\n' ' ')
TOTAL=$(printf '%s\n' "$OUT" | grep -E '^ *Tests ' | tail -1)
if [ $RC -eq 0 ]; then ok "npm test 종료 0 | $TOTAL | $ROUTER"; else bad "npm test 종료 $RC | $TOTAL"; fi

# 2. 빌드
OUT=$("$HEAVY" npm --prefix "$REPO/app" run build 2>&1); RC=$?
if [ $RC -eq 0 ]; then ok "npm run build 종료 0"; else bad "npm run build 종료 $RC: $(printf '%s' "$OUT" | tail -3 | tr '\n' ' ')"; fi

# 3. 임계 근거 id 가 보정 반 안·시험 반 밖
THR="$REPO/app/src/router/thresholds.json"
if [ -f "$THR" ]; then
  OUT=$(python3 -I "$REPO/spike/router-cal/thresholds.py" --check "$THR" --split "$SPLIT" 2>&1); RC=$?
  if [ $RC -eq 0 ]; then ok "thresholds --check $OUT"; else bad "thresholds --check $OUT"; fi
else
  bad "app/src/router/thresholds.json 없음"
fi

# 4. 짧은 /bench 회차(smoke) 파일 스키마
SMOKE=$(ls "$REPO"/bench/results/*smoke*.json 2>/dev/null | grep -v '\.detail\.json$')
if [ -n "$SMOKE" ]; then
  N=$(printf '%s\n' "$SMOKE" | wc -l | tr -d ' ')
  # aggregate.py(FB08 bench 갈래)가 공식 검사, 없으면 run-bench.mjs 의 같은 규칙 검사
  if [ -f "$REPO/bench/aggregate.py" ]; then CHK="python3 -I $REPO/bench/aggregate.py --check"; else CHK="node $REPO/bench/run-bench.mjs --check"; fi
  # shellcheck disable=SC2086
  OUT=$($CHK $SMOKE 2>&1); RC=$?
  CONDS=$(python3 -I -c 'import json,sys; print(sorted({json.load(open(p))["condition"] for p in sys.argv[1:]}))' $SMOKE 2>&1)
  if [ $RC -eq 0 ]; then ok "bench smoke $N개 --check 통과, 조건 $CONDS"; else bad "bench smoke --check 종료 $RC: $OUT"; fi
else
  bad "bench/results/*smoke*.json 없음"
fi

# 5. dist: 디버그 토큰 값 0, AIza 는 firebaseConfig 1곳
ENVF="$HOME/.config/firebase-2026/appcheck.env"
if [ -d "$REPO/app/dist" ]; then
  R=$(python3 -I -c '
import os,re,sys,json
dist,envf,cfg=sys.argv[1:4]
tok=None
if os.path.exists(envf):
    for ln in open(envf,encoding="utf-8"):
        m=re.match(r"\s*FIREBASE_APPCHECK_DEBUG_TOKEN\s*=\s*\"?([^\"\s]+)",ln)
        if m: tok=m.group(1)
key=None
if os.path.exists(cfg):
    key=json.load(open(cfg)).get("apiKey") or None
tokn=0; aiza=0; aiza_other=0; files=0
for root,_,fs in os.walk(dist):
    for f in fs:
        b=open(os.path.join(root,f),"rb").read().decode("utf-8","replace"); files+=1
        if tok: tokn+=b.count(tok)
        for m in re.finditer(r"AIza[0-9A-Za-z_\-]{20,}",b):
            aiza+=1
            if key is None or m.group(0)!=key: aiza_other+=1
print(json.dumps({"files":files,"debug_token_file":os.path.exists(envf),"debug_token_hits":tokn,"aiza":aiza,"aiza_not_config":aiza_other}))
' "$REPO/app/dist" "$ENVF" "$REPO/app/firebase-config.json" 2>&1)
  if printf '%s' "$R" | python3 -I -c 'import json,sys; d=json.load(sys.stdin); sys.exit(0 if d["debug_token_hits"]==0 and d["aiza"]<=1 and d["aiza_not_config"]==0 else 1)'; then
    ok "dist 토큰·키 $R"
  else
    bad "dist 토큰·키 $R"
  fi
else
  bad "app/dist 없음"
fi

# 6. em dash 0(app 은 node_modules·dist·lock 제외)
R=$(python3 -I -c '
import os,sys
bad=[]
for top in sys.argv[1:]:
    if not os.path.exists(top): continue
    for root,dirs,fs in os.walk(top):
        dirs[:]=[d for d in dirs if d not in ("node_modules","dist","dist-bench",".vite")]
        for f in fs:
            if f=="package-lock.json" or f.endswith((".jpg",".png",".webp")): continue
            p=os.path.join(root,f)
            try: s=open(p,encoding="utf-8").read()
            except Exception: continue
            n=s.count(chr(0x2014))
            if n: bad.append("%s:%d"%(os.path.relpath(p,sys.argv[1]),n))
print(len(bad), " ".join(bad[:10]))
' "$REPO/app" "$REPO/bench" "$REPO/spec" "$REPO/spike/router-cal")
if [ "${R%% *}" = 0 ]; then ok "em dash 0(app·bench·spec·spike/router-cal)"; else bad "em dash $R"; fi

# 7. CDP 화면 검사(오프라인 심사용 모드, 10개 언어 빈 키)
if [ -f "$REPO/bench/ui-check.mjs" ]; then
  OUT=$("$HEAVY" node "$REPO/bench/ui-check.mjs" --offline-judge --locales 2>&1); RC=$?
  if [ $RC -eq 0 ]; then ok "ui-check $(printf '%s' "$OUT" | tail -1)"; else bad "ui-check 종료 $RC: $(printf '%s' "$OUT" | tail -2 | tr '\n' ' ')"; fi
else
  bad "bench/ui-check.mjs 없음"
fi

# 8. 배포 주소(A5 뒤)
if [ -n "$SITE" ]; then
  CODE=$(curl -s -o /dev/null -w '%{http_code}' -I "$SITE")
  if [ "$CODE" = 200 ]; then ok "배포 주소 $SITE 200"; else bad "배포 주소 $SITE $CODE"; fi
else
  skip "배포 주소(A5 승인 전)"
fi

# 9. git 상태(커밋은 대회 끝 단계에서 한 번에. 남은 변경을 목록으로만)
echo "INFO git status(이 작업 경로):"
git -C "$REPO" status --short -- app bench spec spike/router-cal | sed 's/^/  /'

if [ $FAILS -eq 0 ]; then echo "결과: 모두 통과"; exit 0; else echo "결과: FAIL ${FAILS}개"; exit 1; fi
