#!/usr/bin/env bash
# 영상 v2d 후보 렌더(서버 oci-devbase, 11-22). v2c/render-v2c.sh 와 같은 순서이고 다른 점은 s06 녹화 폴더뿐이다:
# capture/v2d-judge(새 35장 심사용 재생, pc2-26-1·pc2-15-1). 숫자 줄은 prep.py 가 summary-cc2.json 을 cc2 칸으로 넣어 채우고,
# 제목 줄·끝 카드는 브랜드 키트(repo/brand, 11-20 mark-1b)를 쓴다(v2c/intro.py brand_head, cards.py end). 모델 호출 0, 비밀값 0.
#   -> 카드 -> 소개 흐름도 층(intro.py cards) -> 준비(숫자·내레이션) -> TTS -> 소개 조각(intro.py clip: L0 쉼 자리로 단계 시각) -> 최종 렌더 -> sha256
set -uo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)   # final/
repo=$(cd "$here/../repo" && pwd)
CHROME=${CHROME:-/snap/bin/chromium}
KOKORO_PY=${KOKORO_PY:-$HOME/venvs/kokoro/bin/python}
KOKORO_DIR=${KOKORO_DIR:-$HOME/venvs/kokoro/models}
step() { echo "[render-v2d] == $1 $(date -Is)"; }
echo "[render-v2d] start $(date -Is) host $(hostname)"
ffmpeg -hide_banner -version | head -1
"$CHROME" --version
cd "$here" || exit 10
step cloud-clip
python3 -I v2/make_cloud_clip.py capture/v2d-judge inputs --pad 14.0 || exit 11
step cover-banner
python3 -I v2/cover_banner.py inputs inputs || exit 12
step scenes
python3 -I v2c/intro.py scenes || exit 17
step lines
python3 -I v2c/intro.py lines || exit 18
step cards
python3 -I cards.py "$repo" capture/r3 inputs "$CHROME" || exit 13
step intro-cards
python3 -I v2c/intro.py cards "$CHROME" || exit 19
step prep
python3 -I prep.py "$repo" inputs || exit 14
step tts
rm -f tts/L*.wav
"$KOKORO_PY" -I tts/synth.py "$KOKORO_DIR" tts/lines.filled.json tts || exit 15
for f in tts/L*.wav; do echo "[tts] $(basename "$f") $(ffprobe -v error -show_entries format=duration -of default=nw=1:nk=1 "$f")s"; done
step intro-clip
python3 -I v2c/intro.py clip || exit 20
step final
python3 -I render.py || exit 16
step sha
sha256sum out/final.mp4 out/preview.png 2>/dev/null | tee out/sha256.txt
ls -la out/
echo "[render-v2d] end $(date -Is)"
exit 0
