#!/usr/bin/env bash
# 맥에서 실행: render.py 최종 경로 연기 시험을 oci-devbase 에서 돈다(FB10). FB14 전에 render.py·scenes.json 을 고쳤으면 다시 돌린다.
#   bash /Users/g1mn/work/firebase-2026/video/template/selftest/remote.sh [장면 id,...]
# 틀 파일을 selftest/work/ 로 복사해 그 폴더만 보낸다(틀의 job.log·out/ 을 덮지 않게). 결과는 selftest/work/job.log·render-partial.json·out/.
# 입력·숫자는 가짜('SMK')라 결과 영상은 검사용이고 쓰지 않는다. 톡핀 쇼츠 공개 창(11/14·11/17 18:30~24:00 KST)에는 remote-job.sh 가 종료 75.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
t=$(cd "$here/.." && pwd)
w="$here/work"
[ -d "$w" ] && rm -r "$w"
mkdir -p "$w/tts"
cp "$t/render.py" "$t/render.sh" "$t/scenes.json" "$here/mk_inputs.py" "$here/run.sh" "$w/"
cp "$t"/tts/L*.wav "$w/tts/" 2>/dev/null || true
exec /Users/g1mn/aidd-log/tools/workers/remote-job.sh fb10-selftest "$w" "bash run.sh ${1:-s01_hook,s05_text_only,s07_bench}"
