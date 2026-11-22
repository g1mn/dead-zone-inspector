"""FB14 카드 그림: 숫자는 bench/summary.json, 코드는 앱 소스 파일, 결과 줄은 녹화 session.json, 사진 출처는 manifest.json 에서만 읽는다.
  python3 -I cards.py <repo 폴더> <녹화 폴더> <출력 폴더(inputs)> <chrome 실행 파일>
HTML 을 만들고 Chrome 헤드리스 --screenshot 으로 PNG 를 찍는다(1920x1080, 미리보기는 1500x1000 = 3:2).
만드는 것: bench-table.png, why-hybrid.png, code-hybrid.png, code-privacy.png, end.png, preview.png, credits.json
"""
import html
import json
import os
import re
import subprocess
import sys

repo, cap, out, chrome = sys.argv[1:5]
# 11-22: 서버 렌더는 out 을 상대 경로 'inputs' 로 넘긴다. 그러면 Chrome 에 file://inputs/... 와 --screenshot=inputs/... 가 넘어가
# 카드가 새로 찍히지 않고, 미리 있던 11-12 PNG 가 그대로 쓰였다(v2·v2b·v2c·첫 v2d 렌더). 절대 경로로 바꾸고 찍기 전에 옛 PNG 를 지운다
repo, cap, out = os.path.abspath(repo), os.path.abspath(cap), os.path.abspath(out)
os.makedirs(os.path.join(out, "cards-html"), exist_ok=True)
S = json.load(open(os.path.join(repo, "bench/summary.json"), encoding="utf-8"))
EN = json.load(open(os.path.join(repo, "app/src/locales/en.json"), encoding="utf-8"))
man = json.load(open(os.path.join(repo, "field/public-cc/manifest.json"), encoding="utf-8"))
MAN = {r["id"]: r for r in (man.get("rows", man) if isinstance(man, dict) else man)}
# 11-22 v2d: 새 35장 묶음(public-cc-2) 사진이 s06 심사용 재생 녹화에 나온다. 출처표가 있으면 같은 표로 합친다
_m2 = os.path.join(repo, "field/public-cc-2/manifest.json")
if os.path.exists(_m2):
    MAN.update({r["id"]: r for r in json.load(open(_m2, encoding="utf-8"))["rows"]})
HERE = os.path.dirname(os.path.abspath(__file__))
BRAND = next((d for d in (os.path.join(repo, "brand"), os.path.join(HERE, "..", "..", "brand")) if os.path.exists(os.path.join(d, "wordmark-dark.svg"))), None)
EM = chr(0x2014)  # em dash 검사용(파일에 글자를 직접 두지 않음)


def dig(path):
    cur = S
    for part in path.split("."):
        cur = cur[int(part)] if isinstance(cur, list) else cur[part]
    return cur


def t(key):
    return EN[key]  # 앱 locales 는 점 들어간 평평한 키


D = "conditions.device_only.test."
n = dig(D + "n")
photos = dig(D + "photos")
reps = len(dig("conditions.device_only.reps"))
kn = lambda k: f"{dig(D + k + '.k')}/{dig(D + k + '.n')}"
pct = lambda k: f"{dig(D + k + '.rate') * 100:.1f}%"
lat = f"{dig(D + 'latency_ms.median') / 1000:.1f} s"
cpu_n = re.search(r"x(\d+)$", dig("inputs.0.machine.cpu")).group(1)
runs = ", ".join(f"{dig(D + f'by_rep.{r}.item_acc.k')}/{dig(D + f'by_rep.{r}.item_acc.n')}" for r in dig("conditions.device_only.reps"))
models = dig("inputs.0.models")
pv = dig("previews.0")

CSS = """
:root{--bg:#0d1117;--panel:#161b22;--line:#30363d;--fg:#e6edf3;--mut:#9da7b3;--acc:#4da3ff;--hi:#ff4d4f;--med:#fa8c16;--ok:#3fb950;--y:#f2cc60}
*{box-sizing:border-box;margin:0;padding:0}
body{width:1920px;height:1080px;background:var(--bg);color:var(--fg);font-family:'Noto Sans',sans-serif;overflow:hidden}
.mono{font-family:'Noto Sans Mono','DejaVu Sans Mono',monospace}
"""


def page(name, body, css="", w=1920, h=1080):
    p = os.path.join(out, "cards-html", f"{name}.html")
    doc = f"<!doctype html><html lang='en'><head><meta charset='utf-8'><style>{CSS}{css}</style></head><body style='width:{w}px;height:{h}px'>{body}</body></html>"
    if EM in doc:
        raise SystemExit(f"em dash: {name}")
    open(p, "w", encoding="utf-8").write(doc)
    png = os.path.join(out, f"{name}.png")
    if os.path.exists(png):
        os.remove(png)
    r = subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                        f"--window-size={w},{h}", f"--screenshot={png}", "file://" + p],
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0 or not os.path.exists(png):
        raise SystemExit(f"chrome screenshot 실패 {name}: {r.stderr[-800:]}")
    print(f"[cards] {name}.png", flush=True)


E = html.escape

# 1) 측정 표(세로 목록, 줄 위치 고정: 첫 줄 y=380, 줄 높이 80 -> scenes.json 상자 좌표와 맞춘다. 위 0~180 은 영상 숫자 줄 자리)
rows = [
    ("Right checklist item", f"{kn('item_acc')} ({pct('item_acc')})"),
    ("Real problem called OK", kn("problem_as_ok")),
    ("High-risk problem missed", kn("high_risk_missed")),
    ("False alarm on fine photos", kn("false_alarm")),
    ("Image bytes sent", f"{dig(D + 'image_bytes_out.sum')}"),
    ("Finished with no network call", kn("offline_complete")),
    ("Median time per photo", f"{lat} ({cpu_n} vCPU, no GPU)"),
]
li = "".join(f"<div class='r' style='top:{380 + 80 * i}px'><span>{E(a)}</span><b class='mono'>{E(b)}</b></div>" for i, (a, b) in enumerate(rows))
page("bench-table", f"""
<div class='h'>On-device only, held-out test split</div>
<div class='s'>{photos} public CC photos x {reps} runs = {n} checks. Gemini Nano in Chrome through Firebase AI Logic (ONLY_ON_DEVICE).</div>
{li}
<div class='f'>Runs: {E(runs)} right item. Labels by one person, small sample: see Limitations in the README.</div>
""", """
.h{position:absolute;left:160px;top:196px;font-size:56px;font-weight:700}
.s{position:absolute;left:160px;top:290px;font-size:30px;color:var(--mut)}
.r{position:absolute;left:160px;width:1600px;height:72px;display:flex;justify-content:space-between;align-items:center;padding:0 36px;
   background:var(--panel);border:1px solid var(--line);border-radius:12px;font-size:36px}
.r b{font-size:40px}
.f{position:absolute;left:160px;top:960px;font-size:28px;color:var(--mut)}
""")

# 2) 왜 하이브리드: 흐름 그림(상자 위치 고정)
light, strong = models["cloud_light"], models["cloud_strong"]
page("why-hybrid", f"""
<div class='h'>Why hybrid</div>
<div class='b' style='left:80px;top:380px;width:250px'>Photo<small>taken where there is no signal</small></div>
<div class='b dev' style='left:400px;top:340px;width:400px'>On-device check<small>Gemini Nano in Chrome<br>Firebase AI Logic, ONLY_ON_DEVICE</small></div>
<div class='b' style='left:870px;top:330px;width:420px'>Router<small>high risk? item weak on device?<br>two device answers differ?</small></div>
<div class='b ok' style='left:1370px;top:150px;width:470px'>Settled on device<small>the photo never leaves the laptop</small></div>
<div class='b q' style='left:1370px;top:420px;width:470px'>Queue<small>waits offline until there is signal</small></div>
<div class='b cl' style='left:1370px;top:640px;width:470px'>Cloud check<small>{E(light)}, ONLY_IN_CLOUD, App Check<br>split answer: {E(strong)} decides</small></div>
<div class='b pv' style='left:870px;top:640px;width:420px'>Person or plate in frame?<small>send the device's text, not the photo</small></div>
<svg width='1920' height='1080' style='position:absolute;left:0;top:0'>
<defs><marker id='a' viewBox='0 0 10 10' refX='9' refY='5' markerWidth='8' markerHeight='8' orient='auto'><path d='M0,0L10,5L0,10z' fill='#9da7b3'/></marker></defs>
<g stroke='#9da7b3' stroke-width='4' fill='none' marker-end='url(#a)'>
<path d='M330,440 L396,440'/><path d='M800,440 L866,440'/><path d='M1290,400 C1330,400 1330,230 1366,230'/>
<path d='M1290,470 L1366,490'/><path d='M1480,566 C1480,610 1080,590 1080,636'/><path d='M1290,750 L1366,750'/></g></svg>
""", """
.h{position:absolute;left:80px;top:60px;font-size:64px;font-weight:700}
.b{position:absolute;padding:24px 28px;border:3px solid var(--line);border-radius:16px;background:var(--panel);font-size:38px;font-weight:700;line-height:1.2}
.b small{display:block;margin-top:10px;font-size:26px;font-weight:400;color:var(--mut);line-height:1.35}
.dev{border-color:var(--acc)}.ok{border-color:var(--ok)}.q{border-color:var(--med)}.cl{border-color:var(--acc)}.pv{border-color:var(--y)}
.f{position:absolute;left:80px;top:950px;font-size:32px;color:var(--mut)}
""")


# 3) 코드 카드: 실제 소스 줄(주석 줄과 한글 끝 주석은 뺀다)
def code_lines(rel, a, b):
    src = open(os.path.join(repo, rel), encoding="utf-8").read().split("\n")[a - 1:b]
    keep = []
    for ln in src:
        if ln.strip().startswith("//"):
            continue
        ln = re.sub(r"\s*//.*[^\x00-\x7f].*$", "", ln)
        keep.append(ln)
    ind = min((len(x) - len(x.lstrip())) for x in keep if x.strip())
    return [x[ind:] for x in keep]


def code_html(lines, marks):
    o = []
    for ln in lines:
        cls = " class='mk'" if any(m in ln for m in marks) else ""
        o.append(f"<div{cls}>{E(ln) or '&nbsp;'}</div>")
    return "".join(o)


ccss = """
.h{position:absolute;left:80px;top:48px;font-size:52px;font-weight:700}
.p{position:absolute;left:80px;top:122px;font-size:26px;color:var(--mut)}
.c{position:absolute;top:190px;padding:24px 28px;background:#0a0d12;border:1px solid var(--line);border-radius:14px;font-size:24px;line-height:1.42;white-space:pre-wrap}
.c div{padding:0 8px;border-radius:6px}.mk{background:rgba(242,204,96,.22);color:#fff}
.lab{position:absolute;top:160px;font-size:24px;color:var(--acc);font-weight:700}
"""
# 11-17: 줄 번호 고정(64~77, 80~97)은 기기 시간 제한 커밋(c12fcef)으로 밀려서 함수 이름으로 찾는다(본문 첫 줄 ~ 닫는 '  }' 줄)
hy = open(os.path.join(repo, "app/src/inference/firebase-hybrid.ts"), encoding="utf-8").read().split("\n")


def method_span(sig):
    a = next(i for i, x in enumerate(hy) if sig in x) + 1
    b = next(i for i in range(a, len(hy)) if hy[i - 1] == "  }")
    return a, b


dev = code_lines("app/src/inference/firebase-hybrid.ts", *method_span("private deviceModel("))
cld = code_lines("app/src/inference/firebase-hybrid.ts", *method_span("private cloudModel("))
page("code-hybrid", f"""
<div class='h'>One SDK, two places to run</div>
<div class='p mono'>app/src/inference/firebase-hybrid.ts (Firebase AI Logic, firebase/ai)</div>
<div class='lab' style='left:90px'>On the device</div><div class='c mono' style='left:80px;top:196px;width:860px;font-size:21px'>{code_html(dev, ['ONLY_ON_DEVICE', 'responseConstraint'])}</div>
<div class='lab' style='left:990px'>In the cloud</div><div class='c mono' style='left:980px;top:196px;width:860px;font-size:21px'>{code_html(cld, ['ONLY_IN_CLOUD', 'model: name'])}</div>
""", ccss)
src = open(os.path.join(repo, "app/src/router/self_check.ts"), encoding="utf-8").read().split("\n")
a = next(i for i, x in enumerate(src) if "async function escalate(" in x) + 1
b = next(i for i in range(a, len(src)) if src[i - 1].startswith("  }"))
prv = code_lines("app/src/router/self_check.ts", a, b)
page("code-privacy", f"""
<div class='h'>Privacy check before anything leaves</div>
<div class='p mono'>app/src/router/self_check.ts, escalate() (comments omitted)</div>
<div class='c mono' style='left:80px;top:168px;width:1760px;font-size:19px;line-height:1.4'>{code_html(prv, ['privacy', 'text_only', 'textOnly ?'])}</div>
""", ccss)

# 4) 녹화 결과(미리보기·results.json 용)
sess = json.load(open(os.path.join(cap, "session.json"), encoding="utf-8"))
res = {}
for e in sess:
    r = e.get("result") or {}
    f = r.get("final") or {}
    pid = (e.get("photo") or {}).get("id") or r.get("photoId")
    res[pid] = {
        "item": t(f"item.{f['item']}") if f else None, "status": t(f"status.{f['status']}") if f else None,
        "risk": t(f"risk.{f['risk']}") if f else None, "risk_key": f.get("risk"), "ran": t(f"ranOn.{r.get('finalFrom', 'none')}"),
        "pending": r.get("pending"), "pending_text": t("badge.provisional") if r.get("pending") not in (None, "none") else t("pending.none"),
        "reasons": list(dict.fromkeys(t(f"reason.{x}") for s in r.get("steps", []) for x in ([s.get("reason")] + (s.get("reasons") or [])) if x)),
        "steps": [{"target": s.get("target"), "prompt": s.get("prompt"), "reason": s.get("reason"), "ranOn": s.get("ranOn"), "latencyMs": s.get("latencyMs"),
                   "bytesOutImage": s.get("bytesOutImage")} for s in r.get("steps", [])],
        "note": f.get("note"),
    }
json.dump(res, open(os.path.join(out, "capture-results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
hk = res.get("q-exit-6") or {}

# 5) 사진 출처(영상에 나온 사진 전부)
shown = ["q-exit-6", "q2-crack-5", "q2-leak-2", "drain-5", "q-passage-1", "q-garage-4", "q-garage-5", "q2-leak-5", "q-door-4"]
# s06 녹화(capture/v2d-judge)에서 화면에 한 번이라도 보인 줄(지나간 줄 포함, capture-judge.mjs 의 end.seen)
_jm = os.path.join(HERE, "capture/v2d-judge/marks.json")
if os.path.exists(_jm):
    _seen = next((m.get("seen") for m in json.load(open(_jm, encoding="utf-8")) if m["name"] == "end"), None) or []
    shown += sorted(x for x in _seen if x not in shown)
cred = [{"id": i, "title": MAN[i]["title"], "author": MAN[i]["author"], "license": MAN[i]["license_raw"], "source": MAN[i]["source_url"]} for i in shown]
json.dump(cred, open(os.path.join(out, "credits.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
cl = "".join(f"<div>{E(c['title'])} by {E(c['author'])}, {E(c['license'])}, Wikimedia Commons</div>" for c in cred)
# 11-22 v2d: 끝 카드에 브랜드 키트(11-20, mark-1b: 마크 + 글자 윤곽선 워드마크 + 태그라인 + 호박색 띠). 사진 출처가 늘어 두 단으로
if BRAND:
    tag = open(os.path.join(BRAND, "tagline.txt"), encoding="utf-8").read().strip()
    head = (f"<img class='mk' alt='' src='file://{os.path.join(BRAND, 'mark-512.png')}'>"
            f"<img class='wm' alt='Dead-Zone Inspector' src='file://{os.path.join(BRAND, 'wordmark-dark.svg')}'>"
            f"<div class='tg'>{E(tag)}</div>")
else:
    head = "<div class='h'>Dead-Zone Inspector</div>"
page("end", f"""
{head}
<div class='s'>Built with Firebase AI Logic: Gemini Nano on the device, Gemini in the cloud</div>
<div class='l'>Live app and source code: links in the description</div>
<div class='cr'><b>Photos (adapted: resized, cropped, overlays)</b><div class='cols'>{cl}</div></div>
<div class='ai'>Logo art: AI-generated image (FLUX.1 schnell)</div>
<div class='bar'></div>
""", """
body{background:#0f1417}
.h{position:absolute;left:120px;top:110px;font-size:96px;font-weight:700}
.mk{position:absolute;left:104px;top:84px;width:150px;height:150px}
.wm{position:absolute;left:276px;top:104px;height:112px}
.tg{position:absolute;left:120px;top:250px;font-size:38px;color:#e8eef1}
.s{position:absolute;left:120px;top:322px;font-size:32px;color:var(--mut)}
.l{position:absolute;left:120px;top:376px;font-size:34px;color:#ffd166;font-weight:700}
.cr{position:absolute;left:120px;top:470px;width:1680px;font-size:18px;line-height:1.45;color:var(--mut)}
.cr b{display:block;font-size:22px;color:var(--fg);margin-bottom:8px}
.cols{column-count:2;column-gap:56px}
.cols div{break-inside:avoid}
.ai{position:absolute;right:48px;bottom:34px;font-size:22px;color:var(--mut)}
.bar{position:absolute;left:0;bottom:0;width:1920px;height:14px;background:#ffd166}
""")

# 6) 미리보기 3:2(1500x1000): 왼쪽 실제 사진, 오른쪽 녹화에서 나온 실제 결과
ph = "file://" + os.path.join(repo, "field/public-cc/images/q-exit-6.jpg")
risk_col = {"high": "#ff4d4f", "medium": "#fa8c16", "low": "#fadb14"}.get(hk.get("risk_key"), "#8c8c8c")
page("preview", f"""
<div class='ph' style="background-image:url('{ph}')"></div>
<div class='rt'>
<div class='tag'>No signal</div>
<div class='it'>{E(hk.get('item') or '')}</div>
<div class='rw'><span class='st'>{E(hk.get('status') or '')}</span><span class='rk' style='background:{risk_col}'>{E(hk.get('risk') or '')} risk</span></div>
<div class='rn'>{E(hk.get('ran') or '')}</div>
<div class='qq'>{E('Offline, queued for a cloud check' if 'Offline, queued' in (hk.get('reasons') or []) else '')}</div>
<div class='nm'>Dead-Zone Inspector</div>
</div>
""", """
body{background:#0d1117}
.ph{position:absolute;left:0;top:0;width:960px;height:1000px;background-size:cover;background-position:center}
.rt{position:absolute;left:960px;top:0;width:540px;height:1000px;padding:64px 44px;background:#0d1117}
.tag{display:inline-block;padding:10px 22px;border-radius:40px;background:#30363d;font-size:34px;font-weight:700;color:#f2cc60}
.it{margin-top:48px;font-size:54px;font-weight:700;line-height:1.12}
.rw{margin-top:40px;display:flex;flex-wrap:wrap;gap:16px 20px;align-items:center}
.st{font-size:50px;font-weight:700}
.rk{padding:6px 18px;border-radius:12px;font-size:38px;white-space:nowrap;font-weight:700;color:#0d1117}
.rn{margin-top:36px;font-size:46px;font-weight:700;color:#4da3ff}
.qq{margin-top:14px;font-size:32px;font-weight:700;color:#fa8c16;line-height:1.2}
.nm{position:absolute;left:44px;bottom:56px;font-size:36px;font-weight:700;color:#9da7b3}
""", 1500, 1000)
print("[cards] done", flush=True)
