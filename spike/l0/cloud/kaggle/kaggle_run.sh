#!/usr/bin/env bash
# FB04 ⓐ Kaggle CPU 노트북 회차(A7 승인 뒤, 메인이 토큰을 ~/.kaggle/kaggle.json 권한 600으로 둔 다음).
# 하는 일: 토큰 권한 확인 → kaggle CLI 확인(없으면 pip install --user kaggle) → 묶음 만들기 → 비공개 커널 push
#          → 60초마다 status(최대 90분) → output 받기 → l0-kaggle-*.json을 spike/l0/results/로.
# 토큰 값은 읽지도 찍지도 않는다(사용자명만 kaggle.json에서 읽는다). 인터넷 켜기에 전화 인증이 필요하면 push 또는 실행 로그에 그 오류가 남는다.
# 사용: bash /Users/g1mn/work/firebase-2026/spike/l0/cloud/kaggle/kaggle_run.sh [clone|fresh|fresh-drop|firebase(기본, 제품과 같은 쓰임)]
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
L0="$(cd "$HERE/../.." && pwd)"
MODE="${1:-firebase}"
TOK="$HOME/.kaggle/kaggle.json"
[ -f "$TOK" ] || { echo "토큰 없음: $TOK (A7 승인 뒤 메인이 발급)"; exit 3; }
PERM="$(stat -f '%Lp' "$TOK" 2>/dev/null || stat -c '%a' "$TOK")"
[ "$PERM" = "600" ] || { echo "토큰 권한 $PERM, 600이어야 한다: chmod 600 $TOK"; exit 3; }
if ! command -v kaggle >/dev/null 2>&1; then
  python3 -m pip install --user --quiet kaggle || { echo "pip install --user kaggle 실패(PEP 668이면 'uv tool install kaggle')"; exit 4; }
  export PATH="$HOME/.local/bin:$(python3 -c 'import site,os;print(os.path.join(site.getuserbase(),"bin"))'):$PATH"
fi
USER_NAME="$(python3 -I -c 'import json,os;print(json.load(open(os.path.expanduser("~/.kaggle/kaggle.json")))["username"])')"
SLUG="$USER_NAME/fb04-l0-cloud"
python3 -I "$HERE/build_kaggle.py" --user "$USER_NAME" --session-mode "$MODE"
STAMP="$(date +%Y%m%d-%H%M)"
LOG="$HERE/runs-$STAMP.log"
echo "push $SLUG ($STAMP)" | tee "$LOG"
kaggle kernels push -p "$HERE/build" 2>&1 | tee -a "$LOG"
for i in $(seq 1 90); do
  sleep 60
  S="$(kaggle kernels status "$SLUG" 2>&1 || true)"
  echo "$(date +%H:%M) $S" | tee -a "$LOG"
  case "$S" in *complete*|*COMPLETE*|*error*|*ERROR*|*cancel*|*CANCEL*) break ;; esac
done
OUTDIR="$HERE/out-$STAMP"
mkdir -p "$OUTDIR"
kaggle kernels output "$SLUG" -p "$OUTDIR" 2>&1 | tee -a "$LOG" || true
found=0
for f in "$OUTDIR"/results/l0-kaggle-*.json "$OUTDIR"/l0-kaggle-*.json; do
  [ -f "$f" ] || continue
  cp "$f" "$L0/results/"
  echo "결과: $L0/results/$(basename "$f")" | tee -a "$LOG"
  found=1
done
[ "$found" = 1 ] || echo "l0-kaggle-*.json 없음. $OUTDIR 과 $LOG 확인(kaggle-run.json의 failed_at)" | tee -a "$LOG"
echo "마지막 상태: $(kaggle kernels status "$SLUG" 2>&1 || true)" | tee -a "$LOG"
