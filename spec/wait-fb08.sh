#!/bin/bash
# FB08 한 번 예약: KST 시각(기본 2026-11-14 14:20, argon 쿼터가 풀리는 11/14 14:1x 바로 뒤)까지 60초 간격으로 기다렸다가
#   1) tools/rules-1112.sh(규정 재수집, 기록만: .agy/fb08-rules-1112.txt, 종료 0 공개·3 미공개)
#   2) caffeinate -i bash spec/run-fb08.sh(잠금이 있어 메인이 먼저 돌렸으면 겹치지 않는다. 디스크 부족(4)이나 모든 모델 쿼터(6)면
#      30분마다 최대 96번(48시간) 다시. 11-11 11:09 실측으로 flash 는 11/14 22:3x, opus·sonnet 은 11/17 10:2x 에 풀린다)
# 띄우기: nohup bash spec/wait-fb08.sh [YYYYmmddHHMM] >/dev/null 2>&1 &
# 취소:   touch /Users/g1mn/work/firebase-2026/.agy/fb08-timer.cancel   (60초 안에 멈춘다)
# 상태:   cat .agy/fb08-timer.pid · tail .agy/fb08-run.log
# 착수 제한(RULES.md 맨 위, KST 11/12 02:00)보다 이른 시각은 받지 않는다. 커밋·push·배포 안 함.
R=/Users/g1mn/work/firebase-2026
LOG=$R/.agy/fb08-run.log
AT=${1:-202611141420}
say() { echo "$(TZ=Asia/Seoul date '+%m-%d %H:%M:%S') [예약] $*" >> "$LOG"; }
mkdir -p "$R/.agy"
[ "$AT" -ge 202611120200 ] || { say "예약 시각 $AT 이 착수 제한(202611120200)보다 이르다. 멈춤"; exit 3; }
PIDF=$R/.agy/fb08-timer.pid
if [ -f "$PIDF" ] && kill -0 "$(cat "$PIDF")" 2>/dev/null; then say "예약이 이미 있다(pid $(cat "$PIDF")). 멈춤"; exit 5; fi
echo $$ > "$PIDF"
trap 'rm -f "$PIDF"' EXIT
rm -f "$R/.agy/fb08-timer.cancel"
say "예약: KST $AT 뒤 rules-1112.sh 기록 → run-fb08.sh (pid $$)"
while [ "$(TZ=Asia/Seoul date +%Y%m%d%H%M)" -lt "$AT" ]; do
  [ -f "$R/.agy/fb08-timer.cancel" ] && { say "취소 파일이 있어 멈춤"; exit 0; }
  sleep 60
done
[ -f "$R/.agy/fb08-timer.cancel" ] && { say "취소 파일이 있어 멈춤"; exit 0; }
bash "$R/tools/rules-1112.sh" > "$R/.agy/fb08-rules-1112.txt" 2>&1; rr=$?
say "규정 재수집 종료 $rr (0 공개, 3 미공개). 원문 줄은 .agy/fb08-rules-1112.txt. 공개됐으면 FB09 첫머리에 앱 범위 대조"
# 디스크 부족(종료 4)·모든 모델 쿼터(종료 6)면 30분 간격으로 최대 96번(48시간) 다시 본다. 그 밖 종료는 한 번으로 끝.
for k in $(seq 1 97); do
  caffeinate -i bash "$R/spec/run-fb08.sh"; rc=$?
  say "run-fb08.sh 종료 $rc (0 통과, 1 FAIL 남음, 3 착수 제한, 4 디스크, 5 이미 실행 중, 6 모든 모델 쿼터)"
  { [ "$rc" = 4 ] || [ "$rc" = 6 ]; } && [ "$k" -lt 97 ] || break
  for j in $(seq 1 30); do [ -f "$R/.agy/fb08-timer.cancel" ] && { say "취소 파일이 있어 멈춤"; exit 0; }; sleep 60; done
done
exit $rc
