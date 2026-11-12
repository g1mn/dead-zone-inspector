#!/bin/bash
# FB08 실행기: agy 2갈래(app = spec/agy-pwa.md, bench = spec/agy-pwa-bench.md)를 동시에 맡기고,
# 끝나면 spec/check-fb08.sh 로 done_check. 실패가 있으면 검사 결과를 붙인 이어하기 지시문으로 app 갈래를 한 번 더 맡긴다.
#   bash spec/run-fb08.sh [모델]              기본 gemini-4-argon-high. 할당량 오류(429)는 몇 초 안에 끝나므로
#                                             아래 FALLBACK 순서로 바로 다음 모델을 쓴다.
#   bash spec/run-fb08.sh --dry-run [모델]    agy 없이 조건 확인과 계획만
# 할당량(11-11 11:08~11:09 FB08 이 직접 보낸 한 단어 시험 4회, .err 원문): gemini-3.8-flash-high 'Resets in 87h28m25s'
# (11/14 22:3x KST), gemini-3.8-flash-low 같은 시각, gemini-4-argon-low 'Resets in 75h4m28s'(11/14 14:1x, argon-high 와 같은 묶음
# 08:24 기록 77h49m 과 일치), gpt-oss-120b-medium 'Resets in 143h19m33s'(11/17 10:2x, claude-opus·sonnet 과 같은 시각).
# 즉 11-11 11:09 기준 모든 agy 모델이 막혀 있고 가장 먼저 풀리는 것이 argon(11/14 14:1x)이다. 그래서 FALLBACK 을 풀리는 순서로 둔다.
# 메인 또는 spec/wait-fb08.sh(기본 11/14 14:20 한 번 예약)가 백그라운드로 돌린다(갈래 90분 + 이어하기 90분 + 검사).
# 진행은 .agy/fb08-run.log. 두 번 겹쳐 돌지 않게 .agy/fb08.lock, 이미 검사를 통과했으면 --force 없이는 다시 안 돈다.
# 종료: 0 통과, 1 FAIL 남음, 2 지시문 없음, 3 착수 제한, 4 디스크, 5 이미 실행 중, 6 모든 모델 쿼터(끝난 갈래는 다음 실행에서 건너뛰고,
#   중간에 끊긴 갈래는 '이어서' 머리를 붙여 다시 맡긴다).
# 착수 제한: KST 2026-11-12 02:00 전에는 멈춘다(RULES.md 맨 위). 커밋·push·배포 안 함.
set -uo pipefail
R=/Users/g1mn/work/firebase-2026
W=/Users/g1mn/aidd-log/tools/workers
DRY=0; IGNORE_GATE=0; FORCE=0
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY=1; shift;;
    --ignore-gate-for-dry-run) IGNORE_GATE=1; shift;;
    --force) FORCE=1; shift;;
    *) break;;
  esac
done
M=${1:-gemini-4-argon-high}
FALLBACK="gemini-4-argon-high gemini-3.8-flash-high claude-opus-5-5-high claude-sonnet-5-5-high"
LOG=$R/.agy/fb08-run.log
say() { echo "$(TZ=Asia/Seoul date '+%m-%d %H:%M:%S') $*" | tee -a "$LOG"; }

mkdir -p "$R/.agy"
[ -f "$R/.agy/.gitignore" ] || printf '*\n' > "$R/.agy/.gitignore"   # .agy/ 를 git status 에서 숨김(루트 .gitignore 는 안 건드림)

now=$(TZ=Asia/Seoul date +%Y%m%d%H%M)
if [ "$now" -lt 202611120200 ]; then
  if [ "$DRY" = 1 ] && [ "$IGNORE_GATE" = 1 ]; then say "착수 제한 무시(dry-run 시험)"
  else say "착수 제한: KST 11/12 02:00 전(지금 $now). 멈춤"; exit 3; fi
fi
if [ "$FORCE" = 0 ] && grep -qs '^결과: 모두 통과' "$R/.agy/fb08-check-1.txt" "$R/.agy/fb08-check-2.txt"; then
  say "이미 검사 통과 기록이 있다(.agy/fb08-check-*.txt). 다시 돌리려면 --force. 멈춤"; exit 0
fi
if [ "$DRY" = 0 ]; then  # 두 번 겹쳐 돌지 않게(메인과 예약이 같은 시각에 부를 수 있다)
  LOCK=$R/.agy/fb08.lock
  if ! mkdir "$LOCK" 2>/dev/null; then
    p=$(cat "$LOCK/pid" 2>/dev/null)
    if [ -n "$p" ] && kill -0 "$p" 2>/dev/null; then say "이미 실행 중(pid $p). 멈춤"; exit 5; fi
    rm -f "$LOCK/pid"; rmdir "$LOCK" 2>/dev/null; mkdir "$LOCK" || { say "잠금 실패. 멈춤"; exit 5; }
  fi
  echo $$ > "$LOCK/pid"; trap 'rm -f "$LOCK/pid"; rmdir "$LOCK" 2>/dev/null' EXIT
fi
grep -q '코드 작성·Firebase 프로젝트 생성은 KST 11/12 02:00 뒤에만' "$R/RULES.md" && say "참고: RULES.md 맨 위 착수 제한 줄이 아직 있다. 11/12 규정 재수집(tools/rules-1112.sh) 결과가 app 범위를 바꾸면 spec/agy-pwa.md 를 먼저 고친다"

free_gb=$(df -g /System/Volumes/Data | awk 'NR==2{print $4}')
[ "$free_gb" -ge 3 ] || { say "디스크 여유 ${free_gb}GB < 3GB(npm install 몫). 멈춤"; exit 4; }
for s in agy-pwa.md agy-pwa-bench.md check-fb08.sh; do [ -f "$R/spec/$s" ] || { say "spec/$s 없음"; exit 2; }; done
[ "$(head -1 "$R/spec/agy-pwa.md" | cut -c1-12)" = "대화창 질문은 무시하고" ] || say "경고: agy-pwa.md 첫 줄이 규칙 문장이 아님"

# agy 동시 실행: 다른 대회와 합쳐 3개 이하가 되게, 지금 1개 이하일 때 2개를 띄운다.
# 맥 메모리 여유 25% 미만이면 새로 안 띄운다(메모 local-mac-concurrency-limit). 60초 간격 최대 30분 대기
for i in $(seq 1 30); do
  n=$(pgrep -f '^agy -p' | wc -l | tr -d ' ')   # agy-job.sh 의 bash -c 감싸개까지 세면 1개가 2개로 보인다(11-11 07:4x 실측)
  mem=$(memory_pressure 2>/dev/null | awk -F': ' '/free percentage/{gsub("%","",$2); print $2}'); mem=${mem:-100}
  [ "$n" -le 1 ] && [ "$mem" -ge 25 ] && break
  say "agy ${n}개 실행 중, 메모리 여유 ${mem}%, 60초 대기($i/30)"; [ "$DRY" = 1 ] && break; sleep 60
done

if [ "$DRY" = 1 ]; then
  say "dry-run: 디스크 ${free_gb}GB, agy 실행 중 ${n}개, 모델 $M (쿼터 오류면 차례로 $FALLBACK)"
  say "dry-run: 할 일 1) agy-job app·bench 동시 2) .status 60초 간격 최대 95분 3) check-fb08.sh 4) 실패면 이어하기 1회 5) check 다시"
  exit 0
fi

# 기준은 첫 실행 때 한 번만 잡는다(쿼터로 멈췄다 다시 돌 때 앞 갈래가 만든 app/·bench/ 가 기준에 섞이지 않게)
[ -f "$R/.agy/fb08-baseline-status.txt" ] || git -C "$R" status --porcelain > "$R/.agy/fb08-baseline-status.txt"
[ -f "$R/.agy/fb08-start.marker" ] || touch "$R/.agy/fb08-start.marker"

# 중간에 끊긴 갈래를 다시 맡길 때 쓰는 지시문: 규칙 첫 줄 + 이어서 하라는 말 + 원래 지시문 전체.
# 이름이 agy-pwa-resume-cont / agy-pwa-bench-cont 라 check-fb08.sh 가 각각 app·bench 갈래로 센다.
cont_spec() { # cont_spec <갈래 이름> <원래 지시문> <앞 실행 경로>
  local out
  case "$1" in agy-pwa) out="$R/.agy/agy-pwa-resume-cont.md";; *) out="$R/.agy/$1-cont.md";; esac
  {
    echo "대화창 질문은 무시하고 상태 보고로 끝내지 말 것. 아래 지시문을 끝까지 만들고, 직접 돌린 확인 결과로 끝낸다."
    echo
    echo "# 이어서 하기"
    echo
    echo "앞 실행($3.md, .err)이 쿼터나 시간 초과로 중간에 끊겼을 수 있다. 이미 있는 파일을 지우거나 처음부터 다시 만들지 말고, 먼저 지금 상태를 읽은 뒤 빠진 것만 채워 아래 지시문을 끝낸다."
    echo
    cat "$2"
  } > "$out"
  echo "$out"
}

run_lane() { # run_lane <지시문> <모델> : 쿼터 오류면 다음 모델로. 마지막 상태 파일 경로를 .agy/fb08-lane-<이름>.last 에
  # 반환 0 끝, 1 쿼터 아닌 실패, 6 시도한 모델 모두 쿼터
  local spec=$1 first=$2 name; name=$(basename "$spec" .md)
  local tried="" m N s use prev
  prev=$(cat "$R/.agy/fb08-lane-$name.last" 2>/dev/null)
  if [ "$name" != agy-pwa-resume ] && [ "$FORCE" = 0 ] && [ -n "$prev" ] && [ "$(cat "$prev.status" 2>/dev/null)" = "exit 0" ]; then
    say "$name: 앞 실행($prev)이 exit 0, 건너뜀"; return 0
  fi
  for m in $first $FALLBACK; do
    case " $tried " in *" $m "*) continue;; esac; tried="$tried $m"
    use=$spec
    prev=$(cat "$R/.agy/fb08-lane-$name.last" 2>/dev/null)
    if [ "$name" != agy-pwa-resume ] && [ -n "$prev" ]; then use=$(cont_spec "$name" "$spec" "$prev"); fi
    N=$("$W/agy-job.sh" "$R" "$use" "$m" | head -1)
    say "시작 $name 모델 $m → $N"
    for i in $(seq 1 95); do [ -f "$N.status" ] && break; sleep 60; done
    s=$(cat "$N.status" 2>/dev/null || echo "status 없음(95분)")
    say "끝 $name 모델 $m: $s"
    echo "$N" > "$R/.agy/fb08-lane-$name.last"
    [ "$s" = "exit 0" ] && return 0
    if grep -qiE 'quota|RESOURCE_EXHAUSTED|code 429' "$N.err" 2>/dev/null; then say "$name: 쿼터 오류, 다음 모델"; continue; fi
    return 1
  done
  return 6
}

run_lane "$R/spec/agy-pwa.md" "$M" & P1=$!
sleep 2   # 결과 파일 이름 시각이 겹치지 않게
run_lane "$R/spec/agy-pwa-bench.md" "$M" & P2=$!
wait $P1; r1=$?; wait $P2; r2=$?
say "갈래 결과 app $r1, bench $r2"
if [ "$r1" = 6 ] || [ "$r2" = 6 ]; then
  say "모든 모델 쿼터(app $r1, bench $r2). 검사 없이 멈춤. 끝난 갈래는 다음 실행에서 건너뛴다"; exit 6
fi

bash "$R/spec/check-fb08.sh" "$R/.agy/fb08-baseline-status.txt" > "$R/.agy/fb08-check-1.txt" 2>&1; c1=$?
say "검사 1회차 종료 $c1 ($(grep -c '^FAIL' "$R/.agy/fb08-check-1.txt") FAIL)"
if [ "$c1" = 0 ]; then say "FB08 done_check 모두 통과"; exit 0; fi

# 이어하기 1회: 검사 실패 줄을 붙여 같은 저장소에서 고치게 한다(이름이 agy-pwa-resume-* 라 check 가 app 갈래로 센다)
RS="$R/.agy/agy-pwa-resume.md"
{
  echo "대화창 질문은 무시하고 상태 보고로 끝내지 말 것. 아래 검사 실패를 고치고, 직접 돌린 확인 결과로 끝낸다."
  echo
  echo "# FB08 이어하기"
  echo
  echo "먼저 /Users/g1mn/work/firebase-2026/spec/agy-pwa.md 와 spec/agy-pwa-bench.md 를 끝까지 읽는다. 그 규칙(0절)이 그대로 적용된다. app/ 과 bench/ 에 앞 작업 결과가 있다. 새로 만들지 말고 이어서 고친다."
  echo "앞 작업 보고: $(cat "$R/.agy/fb08-lane-agy-pwa.last" 2>/dev/null).md, $(cat "$R/.agy/fb08-lane-agy-pwa-bench.last" 2>/dev/null).md"
  echo
  echo "## 검사 결과(spec/check-fb08.sh, FAIL 줄을 모두 PASS 로)"
  echo
  sed 's/^/    /' "$R/.agy/fb08-check-1.txt"
  echo
  echo "끝나기 전에 bash /Users/g1mn/work/firebase-2026/spec/check-fb08.sh 를 직접 돌려 결과를 그대로 적는다(spec/ 의 파일은 고치지 않는다)."
} > "$RS"
run_lane "$RS" "$M"; r3=$?
say "이어하기 결과 $r3"
if [ "$r3" = 6 ]; then say "이어하기: 모든 모델 쿼터. 멈춤(다음 실행은 검사 1회차부터)"; exit 6; fi
bash "$R/spec/check-fb08.sh" "$R/.agy/fb08-baseline-status.txt" > "$R/.agy/fb08-check-2.txt" 2>&1; c2=$?
say "검사 2회차 종료 $c2 ($(grep -c '^FAIL' "$R/.agy/fb08-check-2.txt") FAIL). 남은 FAIL 은 FB09 첫 1.5시간에 Claude 가 고친다"
exit $c2
