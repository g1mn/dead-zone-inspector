"""FB14 심사 하네스(video-kit review/judge.py agy 모드)용 transcript.json 을 대본에서 만든다.
Meta 받아쓰기(credit-llm)는 11-10부터 막혀 있어, 내레이션 문장(tts/lines.filled.json)과 렌더 실측 시각(render.json narration)을 그대로 쓴다.
  python3 -I make_transcript.py <final 폴더>
쓰는 것: review/out/v1/transcript.json(내레이션 11줄), review/out/v0/transcript.json(무음이라 빈 것)
"""
import json
import os
import sys

d = sys.argv[1]
lines = {x["id"]: x["text"] for x in json.load(open(os.path.join(d, "tts/lines.filled.json"), encoding="utf-8"))["lines"]}
rj = json.load(open(os.path.join(d, "render.json"), encoding="utf-8"))
turns = []
for n in rj["narration"]:
    if n.get("missing"):
        continue
    turns.append({"startMs": int(round(n["start"] * 1000)), "endMs": int(round((n["start"] + n["dur"]) * 1000)), "transcript": lines[n["id"]]})
src = "script: tts/lines.filled.json (TTS input text), timing: render.json narration (ffprobe of each wav). Not a speech-to-text result."
for vid, t in (("v1", turns), ("v0", [])):
    od = os.path.join(d, "review/out", vid)
    if not os.path.isdir(od):
        continue
    json.dump({"transcript": " ".join(x["transcript"] for x in t), "turns": t, "note": src if t else "v0 has no audio"},
              open(os.path.join(od, "transcript.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"[transcript] {vid}: {len(t)} turns")
