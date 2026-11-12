"""render.py 최종 경로 연기 시험용 가짜 입력(FB10, 서버에서 selftest/run.sh 가 부른다). 값은 전부 'SMK' 라서 실제 숫자로 오인될 일이 없다.
  python3 -I mk_inputs.py
inputs/onsite.mp4·privacy.mp4(1280x720 testsrc2, 30초, 스케일 경로), inputs/bench-table.png(1600x900, 그림 입력 경로),
inputs/summary-good.json(scenes.json numbers 키 경로 전부 'SMK'), summary-missing.json(키 하나 빠짐),
inputs/results-good.json, results-emdash.json(em dash), results-hangul.json(글꼴에 없는 글자).
"""
import json, os, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
I = os.path.join(HERE, "inputs")
os.makedirs(I, exist_ok=True)
cfg = json.load(open(os.path.join(HERE, "scenes.json"), encoding="utf-8"))


def ff(*a):
    subprocess.run(["ffmpeg", "-hide_banner", "-y", "-v", "error", *a], check=True)


for name in ("onsite.mp4", "privacy.mp4"):
    ff("-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=30", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
       os.path.join(I, name))
ff("-f", "lavfi", "-i", "testsrc2=s=1600x900:r=1:d=1", "-frames:v", "1", os.path.join(I, "bench-table.png"))


def put(d, path, v):
    cur = d
    parts = path.split(".")
    for p in parts[:-1]:
        cur = cur.setdefault(p, {})
    cur[parts[-1]] = v


good = {"_note": "FB10 smoke test only, not a measurement"}
for k, path in cfg["numbers"].items():
    put(good, path, "SMK")
json.dump(good, open(os.path.join(I, "summary-good.json"), "w"), indent=1)
miss = json.loads(json.dumps(good))
del miss["conditions"]["router"]["walk"]["n"]
json.dump(miss, open(os.path.join(I, "summary-missing.json"), "w"), indent=1)

res = {"item_1": "SMK item", "risk_1": "SMK", "location_1": "SMK", "network_1": "SMK",
       "item_5": "SMK item", "img_bytes_5": "SMK", "text_bytes_5": "SMK"}
json.dump(res, open(os.path.join(I, "results-good.json"), "w"), indent=1)
json.dump(dict(res, item_1="SMK " + chr(0x2014) + " item"), open(os.path.join(I, "results-emdash.json"), "w"), indent=1)
json.dump(dict(res, item_1="SMK 항목"), open(os.path.join(I, "results-hangul.json"), "w"), indent=1)
print("[smoke] inputs:", sorted(os.listdir(I)), flush=True)
