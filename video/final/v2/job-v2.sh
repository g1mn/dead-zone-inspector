#!/usr/bin/env bash
# 영상 v2 후보: 작업 폴더를 맞춰 서버(oci-devbase)로 보내 render-v2.sh 를 돌리고, 결과를 결과 폴더(기본 video/final/out-v2/)로 받는다.
# v1(video/final/out/final.mp4, FB-A6 해시 53dc3c1e)은 건드리지 않는다. 서버 작업 잠금(~/jobs/.one-at-a-time)은 remote-job.sh 가 잡는다.
#   bash video/final/v2/job-v2.sh <작업 폴더(비어 있는 새 폴더)> <aidd-log 경로> [결과 폴더(기본 video/final/out-v2)]
# 11-17: 결과 폴더에 final-v2.mp4 가 이미 있으면 멈춘다(승인 해시에 묶인 판을 덮지 않는다). 다시 렌더는 새 결과 폴더로.
set -euo pipefail
R=$(cd "$(dirname "$0")/../../.." && pwd)
J=${1:?작업 폴더}; A=${2:?aidd-log 경로}
O=${3:-video/final/out-v2}; case "$O" in /*) ;; *) O="$R/$O" ;; esac
[ -e "$J" ] && { echo "작업 폴더가 이미 있다: $J"; exit 2; }
[ -e "$O/final-v2.mp4" ] && { echo "결과가 이미 있다(덮지 않음): $O/final-v2.mp4"; exit 2; }
mkdir -p "$J/final" "$J/repo/bench" "$J/repo/app/src/router" "$J/repo/app/src/inference" "$J/repo/field/public-cc/images"
rsync -a --exclude out/ --exclude 'out-v2*/' --exclude build/ --exclude review/ --exclude '__pycache__/' --exclude 'tts/*.wav' "$R/video/final/" "$J/final/"
cp "$R/bench/summary.json" "$J/repo/bench/"
cp -r "$R/app/src/locales" "$J/repo/app/src/"
cp "$R/app/src/router/self_check.ts" "$J/repo/app/src/router/"
cp "$R/app/src/inference/firebase-hybrid.ts" "$J/repo/app/src/inference/"
cp "$R/field/public-cc/manifest.json" "$J/repo/field/public-cc/"
cp "$R/field/public-cc/images/q-exit-6.jpg" "$J/repo/field/public-cc/images/"
REMOTE_HOST=oci-devbase MEM=${MEM:-4G} "$A/tools/workers/remote-job.sh" "dzi-video-v2-$(date +%m%d-%H%M)" "$J" 'bash final/v2/render-v2.sh'
mkdir -p "$O"
cp "$J/final/out/final.mp4" "$O/final-v2.mp4"
cp "$J/final/out/preview.png" "$O/preview-v2.png" 2>/dev/null || true
cp "$J/job.log" "$O/job-v2.log"  # remote-job.sh 가 작업 폴더 맨 위에 남기는 기록(final/job.log 는 v1 기록)
for f in render.json; do [ -f "$J/final/$f" ] && cp "$J/final/$f" "$O/$f"; done
cp "$J/final/inputs/cover-banner.json" "$J/final/inputs/cloud-clip.json" "$O/" 2>/dev/null || true
shasum -a 256 "$O/final-v2.mp4"
