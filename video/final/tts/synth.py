"""Kokoro 영어 내레이션 합성(FB10). 서버 ~/venvs/kokoro 의 python 으로 -I 실행.
  <kokoro python> -I synth.py <모델 폴더> <lines.json> <출력 폴더>
주 목소리는 <출력>/<id>.wav, 비교 목소리는 <출력>/alt/<id>.wav. 결과 길이·합성 시간은 <출력>/result.json.
"""
import json, os, sys, time
import soundfile as sf
from kokoro_onnx import Kokoro
import kokoro_onnx

mdir, lines_path, out = sys.argv[1], sys.argv[2], sys.argv[3]
cfg = json.load(open(lines_path, encoding="utf-8"))
t0 = time.time()
k = Kokoro(os.path.join(mdir, "kokoro-v1.0.onnx"), os.path.join(mdir, "voices-v1.0.bin"))
load_s = round(time.time() - t0, 2)
os.makedirs(os.path.join(out, "alt"), exist_ok=True)
rows = []
for voice, sub in [(v, d) for v, d in ((cfg["voice"], ""), (cfg.get("alt_voice"), "alt")) if v]:  # FB14: alt_voice 가 비면 주 목소리만
    for ln in cfg["lines"]:
        t = time.time()
        s, sr = k.create(ln["text"], voice=voice, speed=cfg["speed"], lang=cfg["lang"])
        p = os.path.join(out, sub, f"{ln['id']}.wav")
        sf.write(p, s, sr)
        row = {"id": ln["id"], "voice": voice, "file": os.path.relpath(p, out), "sr": sr,
               "audio_s": round(len(s) / sr, 3), "synth_s": round(time.time() - t, 2), "chars": len(ln["text"])}
        rows.append(row)
        print(f"[tts] {row['file']} {voice} {row['audio_s']}s audio, {row['synth_s']}s synth", flush=True)
res = {
    "schema": "dzi-tts-result/1",
    "made_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    "host": os.uname().nodename,
    "machine": os.uname().machine,
    "engine": f"kokoro-onnx {getattr(kokoro_onnx, '__version__', 'unknown')}, model kokoro-v1.0.onnx",
    "speed": cfg["speed"],
    "lang": cfg["lang"],
    "model_load_s": load_s,
    "rows": rows,
}
with open(os.path.join(out, "result.json"), "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
