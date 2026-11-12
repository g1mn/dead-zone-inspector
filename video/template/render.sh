#!/usr/bin/env bash
# Dead-Zone Inspector 데모 영상 틀 렌더(FB10). 서버에서 돈다:
#   /Users/g1mn/aidd-log/tools/workers/remote-job.sh fb-video-template /Users/g1mn/work/firebase-2026/video/template \
#     'bash tts/run.sh && bash render.sh --placeholder && bash pwa-check/run.sh'
# 최종(FB14)은 inputs/(녹화·이미지·summary.json·results.json)를 채운 뒤 'bash render.sh'.
# 옵션은 render.py 로 그대로 넘긴다(--placeholder, --only s01_hook,...). 렌더 전후 df -h ~ 와 톡핀 llama-server pid 를 로그에 남긴다.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
echo "[render.sh] start $(date -Is) host $(hostname) args: $*"
echo "[render.sh] df before: $(df -h ~ | tail -1)"
echo "[render.sh] llama-server pid before: $(pgrep -x llama-server | tr '\n' ' ')"
ffmpeg -hide_banner -version | head -1
python3 -I "$here/render.py" "$@"; rc=$?
echo "[render.sh] df after: $(df -h ~ | tail -1)"
echo "[render.sh] llama-server pid after: $(pgrep -x llama-server | tr '\n' ' ')"
echo "[render.sh] end $(date -Is) rc $rc"
exit $rc
