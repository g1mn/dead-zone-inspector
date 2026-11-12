#!/usr/bin/env bash
# render.py 최종 경로 연기 시험(FB10, 서버에서 selftest/work 안에서 돈다. 맥에서는 remote.sh 로 부른다).
# 거부 시험 3개(숫자 키 없음·em dash·글꼴에 없는 글자는 종료 2) 뒤 최종 모드(medium, crf 18)로 장면 몇 개를 렌더해 걸린 시간을 잰다.
#   bash run.sh [장면 id,...]   기본 s01_hook,s05_text_only,s07_bench(mp4 입력 2개, png 입력 1개)
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
cd "$here"
only="${1:-s01_hook,s05_text_only,s07_bench}"
python3 -I mk_inputs.py || exit 1
fail=0
neg() {  # $1 이름, $2 summary 파일, $3 results 파일, $4 기대 문구
  cp "inputs/$2" inputs/summary.json; cp "inputs/$3" inputs/results.json
  python3 -I render.py --only s01_hook > "neg-$1.log" 2>&1; rc=$?
  if [ $rc -eq 2 ] && grep -q "$4" "neg-$1.log"; then echo "[smoke] neg $1 ok (rc 2): $(tail -1 "neg-$1.log")"
  else echo "[smoke] neg $1 FAIL rc $rc: $(tail -2 "neg-$1.log")"; fail=1; fi
}
neg missing-key summary-missing.json results-good.json "숫자 키 경로 없음"
neg emdash summary-good.json results-emdash.json "em dash"
neg hangul summary-good.json results-hangul.json "글꼴에 없는 글자"
cp inputs/summary-good.json inputs/summary.json; cp inputs/results-good.json inputs/results.json
bash render.sh --only "$only"; rc=$?
echo "[smoke] final partial rc $rc, negatives fail=$fail"
[ $rc -eq 0 ] && [ $fail -eq 0 ]
