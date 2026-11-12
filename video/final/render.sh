#!/usr/bin/env bash
# FB14 최종 렌더(Modal 컨테이너 안에서 modal_video.py render 가 부른다. 서버 oci-devbase 로 보낼 때도 같은 순서).
# 환경: CAPTURE_DIR(녹화), REPO_DIR(summary·사진·소스 일부), APP_DIST(배포 빌드), PWA_DIR(FB10 pwa-check), KOKORO_PY·KOKORO_DIR, CHROME
# 순서: 카드 -> 장면 조각 -> 준비(숫자·결과 줄·내레이션 채움) -> TTS -> 최종 렌더 -> v0(같은 장면, 무음·꾸밈 없음)
#       -> 비교 지표(video-kit extract.py) -> PWA 설치 가능(배포 빌드) -> sha256
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
step() { echo "[render.sh] == $1 $(date -Is)"; }
echo "[render.sh] start $(date -Is) host $(hostname) args: $*"
ffmpeg -hide_banner -version | head -1
"$CHROME" --version
mkdir -p "$here/inputs" "$here/out"
step cards
python3 -I "$here/cards.py" "$REPO_DIR" "$CAPTURE_DIR" "$here/inputs" "$CHROME" || exit 11
step clips
python3 -I "$here/make_clips.py" "$CAPTURE_DIR" "$REPO_DIR" "$here/inputs" || exit 12
step prep
python3 -I "$here/prep.py" "$REPO_DIR" "$here/inputs" || exit 13
step tts
rm -f "$here"/tts/L*.wav
"$KOKORO_PY" -I "$here/tts/synth.py" "$KOKORO_DIR" "$here/tts/lines.filled.json" "$here/tts" || exit 14
for f in "$here"/tts/L*.wav; do echo "[tts] $(basename "$f") $(ffprobe -v error -show_entries format=duration -of default=nw=1:nk=1 "$f")s"; done
step final
python3 -I "$here/render.py" || exit 15
step v0
python3 -I "$here/render.py" --bare || exit 16
cp "$here/inputs/preview.png" "$here/out/preview.png"
step review
mkdir -p "$here/review/in"
cp "$here/out/v0.mp4" "$here/review/in/v0.mp4"
cp "$here/out/final.mp4" "$here/review/in/v1.mp4"
python3 -I /work/review/extract.py "$here/review/in" "$here/review/out" || echo "[render.sh] extract.py rc $?"
rm -r "$here/review/in"
step pwa
P=/tmp/pwa
[ -d "$P" ] && rm -r "$P"; cp -r "$PWA_DIR" "$P"; cp -r "$APP_DIST" "$P/dist"
printf '#!/bin/sh\nexec %s --no-sandbox "$@"\n' "$CHROME" > /tmp/chrome-ns; chmod +x /tmp/chrome-ns
PWA_BROWSER=/tmp/chrome-ns bash "$P/run.sh"; prc=$?
cp "$P/result.json" "$here/out/pwa-result.json" 2>/dev/null
echo "[render.sh] pwa rc $prc"
step sha
sha256sum "$here/out/final.mp4" "$here/out/preview.png" "$here/out/v0.mp4" | tee "$here/out/sha256.txt"
echo "[render.sh] end $(date -Is)"
exit 0
