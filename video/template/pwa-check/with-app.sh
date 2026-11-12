#!/usr/bin/env bash
# FB09·FB14 용(맥에서 실행): 앱 빌드 app/dist 를 pwa-check/dist/ 로 복사하고 oci-devbase 에서 PWA 검사만 다시 돈다.
#   bash /Users/g1mn/work/firebase-2026/video/template/pwa-check/with-app.sh
# 결과는 pwa-check/result.json 의 app 칸(installability_error_count, service_worker_registered, offline_reload_ok)과 for_fb09, 실행 기록은 pwa-check/job.log.
# 빌드에 비밀값이 없어야 한다(App Check 디버그 토큰은 vite dev 에서만 읽게 만들었다, FB08 지시문). 복사 전에 토큰 모양 문자열을 한 번 더 막는다.
# 11-12 고침: pwa-check/ 폴더만 별도 서버 작업(PWA_JOB, 기본 fb-pwa-app)으로 보낸다. 틀의 job.log(렌더 전후 df 기록)·out/ 을 덮지 않고 mp4·wav 를 보내지 않는다.
#   APP_DIST=<폴더> 로 app/dist 대신 다른 빌드를 검사한다(시험용).
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
src="${APP_DIST:-$repo/app/dist}"
job="${PWA_JOB:-fb-pwa-app}"
[ -f "$src/index.html" ] || { echo "app/dist 없음: 먼저 /Users/g1mn/aidd-log/tools/workers/heavy.sh npm --prefix $repo/app run build"; exit 3; }
if [ -f "$HOME/.config/firebase-2026/appcheck.env" ]; then
  tok=$(sed -n 's/^[A-Z_]*DEBUG[A-Z_]*=//p' "$HOME/.config/firebase-2026/appcheck.env" | head -1)
  if [ -n "$tok" ] && grep -rqF -- "$tok" "$src"; then echo "dist 에 App Check 디버그 토큰 값이 있다. 멈춤"; exit 4; fi
fi
# 접두사를 쪼개 적는다(이 파일 자체가 키 모양 검사에 걸리지 않게)
pat="s""k-[A-Za-z0-9]{20}|g""hp_[A-Za-z0-9]{20}|BEGIN [A-Z ]*PRIV""ATE KEY"
if grep -rlE "$pat" "$src" >/dev/null 2>&1; then echo "dist 에 키 모양 문자열. 멈춤"; exit 4; fi
mkdir -p "$here/dist"
rsync -a --delete "$src/" "$here/dist/"
# remote-job 의 rsync 는 --delete 가 없어 서버에 옛 dist 파일이 남는다. 먼저 지운다
ssh "${REMOTE_HOST:-oci-devbase}" "rm -r ~/jobs/$job/dist 2>/dev/null; true"
exec /Users/g1mn/aidd-log/tools/workers/remote-job.sh "$job" "$here" 'bash run.sh'
