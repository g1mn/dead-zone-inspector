#!/usr/bin/env bash
# 영어 목소리 시험(FB10): Kokoro af_heart(주)·am_michael(비교), 0.9배속, 3줄. 서버(oci-devbase aarch64)의 ~/venvs/kokoro 를 쓴다.
# Kokoro 가 없거나 안 돌면 종료 3: 다음 순서는 MeloTTS EN(서버 ~/jobs/pps-melo 계열), 그다음 Modal CPU(C08, $1 이하, 사용 기록 필수).
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
PY="${KOKORO_PY:-$HOME/venvs/kokoro/bin/python}"
MD="${KOKORO_DIR:-$HOME/venvs/kokoro/models}"
echo "[tts] start $(date -Is) $(uname -m)"
if [ ! -x "$PY" ] || [ ! -f "$MD/kokoro-v1.0.onnx" ] || [ ! -f "$MD/voices-v1.0.bin" ]; then
  echo "[tts] Kokoro 실행 환경 없음(PY=$PY MD=$MD). MeloTTS EN 또는 Modal CPU 로 넘긴다"; exit 3
fi
rm -f "$here"/L*.wav "$here"/alt/L*.wav
"$PY" -I "$here/synth.py" "$MD" "$here/lines.json" "$here"; rc=$?
if [ $rc -ne 0 ]; then echo "[tts] Kokoro 합성 실패 rc $rc"; exit 3; fi
n=0
for f in "$here"/L*.wav; do
  d=$(ffprobe -v error -show_entries format=duration -of default=nw=1:nk=1 "$f")
  echo "[tts] $(basename "$f") ${d}s"
  awk -v d="$d" 'BEGIN{exit !(d>0)}' && n=$((n+1))
done
echo "[tts] 길이 0 초과 주 목소리 wav: $n"
[ "$n" -eq 3 ] || { echo "[tts] 3개가 아님"; exit 4; }
echo "[tts] end $(date -Is)"
