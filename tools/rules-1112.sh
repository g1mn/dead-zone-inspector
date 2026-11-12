#!/bin/bash
# FB05 (1) KST 11/12 02:00 뒤 규정 확인을 한 번에: 재수집(recheck.sh) → 직전 재수집과 글자 비교
# (참가자 수·'N hours ago'처럼 매번 바뀌는 줄은 뺀다) → 칸별 원문 줄(rules-fields.py).
# 사용: bash tools/rules-1112.sh            재수집하고 비교
#       bash tools/rules-1112.sh --no-fetch 네트워크 없이 가장 최근 두 재수집만 비교(시험용)
# 종료 코드: 0 규정 공개(칸별 줄 출력), 3 여전히 미공개. 미공개면 11/12 14:00, 11/13 02:00에 다시.
D="$(cd "$(dirname "$0")/.." && pwd)"
latest() { ls -d "$D"/raw/recheck-*/ | sort | tail -"$1" | head -1; }
if [ "$1" = "--no-fetch" ]; then
  PREV=$(latest 2); NEW=$(latest 1)
else
  PREV=$(latest 1); bash "$D/tools/recheck.sh" >/dev/null; NEW=$(latest 1)
fi
[ "$PREV" = "$NEW" ] && echo "직전 재수집과 같은 분이라 비교 생략: $NEW"
keep() { grep -vE 'Participants \(|^ ?[0-9,]+ ?$|(minutes?|hours?|days?) ago' "$1"; }
changed=0
for f in "$NEW"*.txt; do
  n=$(basename "$f")
  [ -f "$PREV$n" ] || { echo "새 페이지: $n"; changed=1; continue; }
  if ! diff -q <(keep "$PREV$n") <(keep "$f") >/dev/null; then
    echo "== 바뀐 페이지: $n"; diff <(keep "$PREV$n") <(keep "$f") | head -60; changed=1
  fi
done
[ $changed = 0 ] && echo "직전 재수집과 달라진 글자 없음(참가자 수·시각 줄 제외)"
python3 -I "$D/tools/rules-fields.py" "$NEW"; rc=$?
echo "저장: $NEW (직전 $PREV)"
exit $rc
