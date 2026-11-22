#!/usr/bin/env bash
# 영상 v2 후보: 작업 폴더를 맞춰 서버(oci-devbase)로 보내 render-v2.sh 를 돌리고, 결과를 결과 폴더(기본 video/final/out-v2/)로 받는다.
# v1(video/final/out/final.mp4, FB-A6 해시 53dc3c1e)은 건드리지 않는다. 서버 작업 잠금(~/jobs/.one-at-a-time)은 remote-job.sh 가 잡는다.
#   bash video/final/v2/job-v2.sh <작업 폴더(비어 있는 새 폴더)> <aidd-log 경로> [결과 폴더(기본 video/final/out-v2)]
# 11-17: 결과 폴더에 final-v2.mp4 가 이미 있으면 멈춘다(승인 해시에 묶인 판을 덮지 않는다). 다시 렌더는 새 결과 폴더로.
# 11-18 v2c: RENDER_SCRIPT=final/v2c/render-v2c.sh 로 맨 앞 서비스 소개(s00_intro)를 넣은 판을 같은 방식으로 만든다(결과 폴더 video/final/out-v2c).
#   그 판은 렌더에 쓴 scenes.json·내레이션 줄(lines.filled.json)·소개 단계 시각(intro-timing.json)도 결과 폴더에 남긴다.
# 11-22 v2d: RENDER_SCRIPT=final/v2d/render-v2d.sh, 결과 폴더 video/final/out-v2d. 새 35장 집계(bench/summary-cc2.json),
#   그 사진 출처표(field/public-cc-2/manifest.json), 브랜드 키트(brand/)도 작업 폴더 repo/ 에 넣는다(있을 때만).
set -euo pipefail
R=$(cd "$(dirname "$0")/../../.." && pwd)
J=${1:?작업 폴더}; A=${2:?aidd-log 경로}
O=${3:-video/final/out-v2}; case "$O" in /*) ;; *) O="$R/$O" ;; esac
[ -e "$J" ] && { echo "작업 폴더가 이미 있다: $J"; exit 2; }
[ -e "$O/final-v2.mp4" ] && { echo "결과가 이미 있다(덮지 않음): $O/final-v2.mp4"; exit 2; }
mkdir -p "$J/final" "$J/repo/bench" "$J/repo/app/src/router" "$J/repo/app/src/inference" "$J/repo/field/public-cc/images"
rsync -a --exclude out/ --exclude 'out-v2*/' --exclude build/ --exclude review/ --exclude '__pycache__/' --exclude 'tts/*.wav' "$R/video/final/" "$J/final/"
cp "$R/bench/summary.json" "$J/repo/bench/"
[ -f "$R/bench/summary-cc2.json" ] && cp "$R/bench/summary-cc2.json" "$J/repo/bench/"
[ -f "$R/field/public-cc-2/manifest.json" ] && { mkdir -p "$J/repo/field/public-cc-2"; cp "$R/field/public-cc-2/manifest.json" "$J/repo/field/public-cc-2/"; }
[ -d "$R/brand" ] && { mkdir -p "$J/repo/brand"; cp "$R/brand/mark-512.png" "$R/brand/wordmark-dark.svg" "$R/brand/tagline.txt" "$J/repo/brand/"; }
cp -r "$R/app/src/locales" "$J/repo/app/src/"
cp "$R/app/src/router/self_check.ts" "$J/repo/app/src/router/"
cp "$R/app/src/inference/firebase-hybrid.ts" "$J/repo/app/src/inference/"
cp "$R/field/public-cc/manifest.json" "$J/repo/field/public-cc/"
cp "$R/field/public-cc/images/q-exit-6.jpg" "$J/repo/field/public-cc/images/"
RS=${RENDER_SCRIPT:-final/v2/render-v2.sh}
REMOTE_HOST=oci-devbase MEM=${MEM:-4G} "$A/tools/workers/remote-job.sh" "dzi-video-v2-$(date +%m%d-%H%M)" "$J" "bash $RS"
mkdir -p "$O"
cp "$J/final/out/final.mp4" "$O/final-v2.mp4"
cp "$J/final/out/preview.png" "$O/preview-v2.png" 2>/dev/null || true
cp "$J/job.log" "$O/job-v2.log"  # remote-job.sh 가 작업 폴더 맨 위에 남기는 기록(final/job.log 는 v1 기록)
for f in render.json; do [ -f "$J/final/$f" ] && cp "$J/final/$f" "$O/$f"; done
cp "$J/final/inputs/cover-banner.json" "$J/final/inputs/cloud-clip.json" "$O/" 2>/dev/null || true
if [ "$RS" != final/v2/render-v2.sh ]; then
  cp "$J/final/scenes.json" "$J/final/tts/lines.filled.json" "$O/" 2>/dev/null || true
  cp "$J/final/tts/result.json" "$O/tts-result.json" 2>/dev/null || true
  cp "$J/final/inputs/intro-timing.json" "$O/" 2>/dev/null || true
fi
shasum -a 256 "$O/final-v2.mp4"
