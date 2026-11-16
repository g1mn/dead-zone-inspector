#!/usr/bin/env bash
# 영상 v2 후보 렌더(서버 oci-devbase, remote-job.sh 가 이 폴더 구조로 보낸 작업 폴더 안 final/ 에서 실행).
# 작업 폴더: final/(video/final 사본, v1 out/ 제외) + repo/(summary·locales·소스 일부·사진 출처표). 모델 호출 0, 비밀값 0.
# 순서: s06 조각(make_cloud_clip) -> 알림 줄 덮기(cover_banner) -> v2 scenes.json 적용 -> 카드 -> 준비(숫자·내레이션) -> TTS -> 최종 렌더 -> sha256
# 환경: CHROME(기본 /snap/bin/chromium), KOKORO_PY(기본 ~/venvs/kokoro/bin/python), KOKORO_DIR(기본 ~/venvs/kokoro/models)
set -uo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)   # final/
repo=$(cd "$here/../repo" && pwd)
CHROME=${CHROME:-/snap/bin/chromium}
KOKORO_PY=${KOKORO_PY:-$HOME/venvs/kokoro/bin/python}
KOKORO_DIR=${KOKORO_DIR:-$HOME/venvs/kokoro/models}
step() { echo "[render-v2] == $1 $(date -Is)"; }
echo "[render-v2] start $(date -Is) host $(hostname)"
ffmpeg -hide_banner -version | head -1
"$CHROME" --version
cd "$here" || exit 10
step cloud-clip
python3 -I v2/make_cloud_clip.py capture/v2-judge inputs --pad 14.0 || exit 11
step cover-banner
python3 -I v2/cover_banner.py inputs inputs || exit 12
step scenes
cp v2/scenes.json scenes.json
step cards
python3 -I cards.py "$repo" capture/r3 inputs "$CHROME" || exit 13
step prep
python3 -I prep.py "$repo" inputs || exit 14
step tts
rm -f tts/L*.wav
"$KOKORO_PY" -I tts/synth.py "$KOKORO_DIR" tts/lines.filled.json tts || exit 15
for f in tts/L*.wav; do echo "[tts] $(basename "$f") $(ffprobe -v error -show_entries format=duration -of default=nw=1:nk=1 "$f")s"; done
step final
python3 -I render.py || exit 16
step sha
sha256sum out/final.mp4 out/preview.png 2>/dev/null | tee out/sha256.txt
ls -la out/
echo "[render-v2] end $(date -Is)"
exit 0
