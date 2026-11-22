"""영상 v2c: 맨 앞 s00_intro 서비스 소개 장면(tools/guard/RULES.md 6). 표준 라이브러리 + ffmpeg/ffprobe + Chrome 헤드리스.
문구·단계는 v2c/intro.json 에만 둔다. 작업 폴더 사본(final/)에서 render-v2c.sh 가 부른다(원본 scenes.json·tts/lines.json 은 안 바뀐다).

  python3 -I v2c/intro.py scenes            # v2/scenes.json 앞에 s00_intro 를 넣어 scenes.json 으로. s01 숫자 줄·결과 줄 t0 를 0.0 으로(장면 사이 깜빡임 방지)
  python3 -I v2c/intro.py lines             # tts/lines.json 앞에 L0(intro.json chunks 를 이은 글)을 넣는다
  python3 -I v2c/intro.py cards <chrome>    # 흐름도 층 PNG(투명 배경, 1920x1080): inputs/intro/base.png, step<k>-on.png, step<k>-done.png
  python3 -I v2c/intro.py clip              # tts/L0.wav 의 쉼 4곳으로 단계 시각을 재고 inputs/intro-v2c.mp4 + inputs/intro-timing.json

단계 시각: L0 은 한 번에 합성한 소리(목소리·속도는 다른 줄과 같음)라, 구두점 자리 쉼(silencedetect -40dB, 0.15초 이상)의 끝을 다음 덩어리 시작으로 본다.
쉼이 덩어리 수 - 1 개보다 적거나, 글자 수 비례 추정과 1.2초 넘게 어긋나면 멈춘다(종료 2).
장면 길이는 render.py 와 같은 식(말 시작 + 소리 길이 + tail_s 가 dur 보다 길면 그 값 + 0.05)으로 재서, 끝 fade_out_s 동안 덮개를 걷는다.
"""
import html
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # final/
CFG = json.load(open(os.path.join(HERE, "v2c/intro.json"), encoding="utf-8"))
EM = chr(0x2014)  # em dash 검사용(파일에 글자를 직접 두지 않음)
W, H = 1920, 1080


def die(m):
    print(f"[intro] 멈춤: {m}", flush=True)
    sys.exit(2)


def text_l0():
    return " ".join(CFG["narration"]["chunks"])


if EM in json.dumps(CFG, ensure_ascii=False):
    die("intro.json 에 em dash")


def cmd_scenes():
    sc = json.load(open(os.path.join(HERE, "v2/scenes.json"), encoding="utf-8"))
    if sc["scenes"][0]["id"] != "s01_hook":
        die("v2/scenes.json 첫 장면이 s01_hook 이 아님")
    s01 = sc["scenes"][0]
    intro = {
        "id": CFG["scene_id"],
        "dur": CFG["scene_dur"],
        "source": {"file": "inputs/intro-v2c.mp4", "in": 0.0,
                   "what": "Service intro: first frame of the live run behind a dark panel, README flow in 5 steps that appear with the narration (v2c/intro.py)"},
        # 숫자 줄·결과 줄·고지는 s01 과 같은 글·키. 장면 끝까지 두어 s01 로 그대로 이어진다
        "result": {**s01["result"], "t0": 0.3, "t1": 30.0},
        "number": {**s01["number"], "t0": 0.3, "t1": 30.0},
        "tags": [{**s01["tags"][0], "t0": 0.0, "t1": 30.0}],
        "say": [{"id": CFG["narration"]["id"], "at": CFG["say_at"]}],
    }
    s01["result"]["t0"] = 0.0
    s01["number"]["t0"] = 0.0
    sc["scenes"].insert(0, intro)
    sc["title"] = "Dead-Zone Inspector demo (v2c candidate, 11-18)"
    sc["note"] = ("v2c 후보(11-18) = v2b(v2/scenes.json) 앞에 s00_intro 서비스 소개(RULES 6, v2c/intro.json·intro.py). "
                  "s01 숫자 줄·결과 줄 t0 를 0.3 -> 0.0(s00 에서 이어지는 띠가 장면 사이에 꺼지지 않게). 나머지 장면은 v2/scenes.json 그대로. "
                  "v2 메모: " + sc.get("note", ""))
    json.dump(sc, open(os.path.join(HERE, "scenes.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"[intro] scenes.json: 장면 {len(sc['scenes'])}개(첫 장면 {intro['id']}), s01 t0 0.0", flush=True)


def cmd_lines():
    p = os.path.join(HERE, "tts/lines.json")
    L = json.load(open(p, encoding="utf-8"))
    nid = CFG["narration"]["id"]
    if any(x["id"] == nid for x in L["lines"]):
        die(f"tts/lines.json 에 {nid} 가 이미 있음")
    L["lines"].insert(0, {"id": nid, "scene": CFG["scene_id"], "text": text_l0()})
    L["note"] = "v2c: L0(서비스 소개, v2c/intro.json) + " + L.get("note", "")
    json.dump(L, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"[intro] lines: {nid}: {text_l0()}", flush=True)


# 흐름도 좌표(1920x1080). 위 0~180 은 숫자 줄, 아래 858 부터는 고지·결과 줄 자리
PANEL = (64, 196, 1792, 616)
X0, BOX_Y, BOX_H, GAP = 104, 392, 348, 42
WIDTHS = {1: 288, 2: 288, 3: 288, 4: 288, 5: 392}  # 클라우드 칸은 덧붙은 표가 둘이라 넓게
LANE_SPLIT = 4  # 1~4 기기, 5 클라우드


def box_x(n):
    return X0 + sum(WIDTHS[i] for i in range(1, n)) + (n - 1) * GAP


CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:transparent;width:1920px;height:1080px;overflow:hidden}
body{font-family:'Noto Sans',sans-serif;color:#e6edf3}
.mono{font-family:'Noto Sans Mono','DejaVu Sans Mono',monospace}
.panel{position:absolute;border-radius:24px;background:rgba(13,17,23,0.93);border:2px solid #30363d}
.nm{position:absolute;font-size:46px;font-weight:700;letter-spacing:-0.5px;white-space:nowrap}
.nm i{display:inline-block;width:14px;height:40px;margin-right:18px;vertical-align:-5px;border-radius:3px;background:#4da3ff}
.tg{position:absolute;font-size:30px;color:#9da7b3;white-space:nowrap}
.lane{position:absolute;font-size:22px;font-weight:700;letter-spacing:2.5px;text-transform:uppercase;color:#9da7b3;white-space:nowrap}
.split{position:absolute;width:0;border-left:3px dashed #3d444d}
.b{position:absolute;display:flex;flex-direction:column;gap:12px;padding:24px;border-radius:18px;border:3px solid #3d444d;background:#161b22;overflow:hidden}
.b.on{border-color:#4da3ff;background:#0f2238;box-shadow:0 0 0 7px rgba(77,163,255,0.22)}
.n{flex:none;width:42px;height:42px;border-radius:21px;border:3px solid #9da7b3;font-size:22px;font-weight:700;display:flex;align-items:center;justify-content:center}
.on .n{background:#4da3ff;border-color:#4da3ff;color:#0d1117}
.t{font-size:34px;font-weight:700;line-height:1.15}
.s{font-size:25px;line-height:1.32;color:#b6c0cb}
.cs{margin-top:auto;display:flex;flex-direction:column;align-items:flex-start;gap:8px}
.c{font-size:21px;font-weight:700;padding:3px 12px;border-radius:8px;border:2px solid #3d444d;color:#c9d1d9;white-space:nowrap}
.c.ok{border-color:#3fb950;color:#56d364;background:#0d1117}
.c.med{border-color:#fa8c16;color:#ffa940}
.c.mono{font-weight:400;font-size:20px;color:#79c0ff;border-color:#1f6feb}
.al{position:absolute;font-size:21px;font-weight:700;color:#9da7b3;text-align:center}
.br{position:absolute;text-align:center}
"""

SVG = ("<svg width='%d' height='%d' style='position:absolute;left:0;top:0'>"
       "<defs><marker id='a' viewBox='0 0 10 10' refX='8' refY='5' markerWidth='5' markerHeight='5' orient='auto'>"
       "<path d='M0,0L10,5L0,10z' fill='#9da7b3'/></marker></defs>%s</svg>")


def arrow_svg(n):
    """칸 n 으로 들어오는 화살표(n-1 오른쪽 끝 -> n 왼쪽 끝)."""
    x0, x1, y = box_x(n - 1) + WIDTHS[n - 1] + 4, box_x(n) - 6, BOX_Y + 92
    return SVG % (W, H, f"<path d='M{x0},{y} L{x1},{y}' stroke='#9da7b3' stroke-width='5' fill='none' marker-end='url(#a)'/>")


def step_html(st, on):
    E = html.escape
    chips = "".join(f"<span class='c {E(k)}'>{E(v)}</span>" for k, v in st["chips"])
    n = st["n"]
    x, w = box_x(n), WIDTHS[n]
    body = (f"<div class='b{' on' if on else ''}' style='left:{x}px;top:{BOX_Y}px;width:{w}px;height:{BOX_H}px'>"
            f"<div class='n'>{n}</div><div class='t'>{E(st['title'])}</div><div class='s'>{E(st['sub'])}</div>"
            + (f"<div class='cs'>{chips}</div>" if chips else "") + "</div>")
    if n > 1:
        body += arrow_svg(n)
        lab = CFG.get("arrow_labels", {}).get(str(n))
        if lab:
            body += f"<div class='al' style='left:{x - GAP - 10}px;top:{BOX_Y + 44}px;width:{GAP + 20}px'>{E(lab)}</div>"
    if st.get("branch"):
        # 칸 아래로 갈라지는 길(README 그림의 'no -> Checklist row final, offline')
        cx, y0 = x + w // 2, BOX_Y + BOX_H
        body += SVG % (W, H, f"<path d='M{cx},{y0 + 2} L{cx},{y0 + 18}' stroke='#3fb950' stroke-width='4' fill='none'/>")
        body += f"<div class='br' style='left:{cx - 200}px;top:{y0 + 18}px;width:400px'><span class='c ok'>{E(st['branch'])}</span></div>"
    return body


def brand_dir():
    """브랜드 키트(11-20, mark-1b) 폴더: 서버 작업 폴더는 final/../repo/brand, 저장소에서 바로 돌리면 video/final/../../brand"""
    for d in (os.path.join(HERE, "..", "repo", "brand"), os.path.join(HERE, "..", "..", "brand")):
        if os.path.exists(os.path.join(d, "wordmark-dark.svg")):
            return os.path.abspath(d)
    return None


def brand_head(hd):
    """11-22 v2d: 제목 줄을 브랜드 마크 + 워드마크(글자 윤곽선 SVG)로. 키트가 없으면 예전 글자 제목"""
    bd = brand_dir()
    if not bd:
        return f"<div class='nm' style='left:{X0}px;top:226px'><i></i>{html.escape(hd['name'])}</div>"
    mk, wm = "file://" + os.path.join(bd, "mark-512.png"), "file://" + os.path.join(bd, "wordmark-dark.svg")
    return (f"<img alt='' src='{mk}' style='position:absolute;left:{X0 - 6}px;top:212px;width:66px;height:66px'>"
            f"<img alt='{html.escape(hd['name'])}' src='{wm}' style='position:absolute;left:{X0 + 70}px;top:218px;height:54px'>")


def base_html():
    E = html.escape
    x, y, w, h = PANEL
    hd = CFG["header"]
    lx2 = box_x(LANE_SPLIT + 1)
    split_x = box_x(LANE_SPLIT + 1) - GAP // 2 - 1
    return (f"<div class='panel' style='left:{x}px;top:{y}px;width:{w}px;height:{h}px'></div>"
            + brand_head(hd) +
            f"<div class='tg' style='left:{X0}px;top:294px'>{E(hd['tagline'])}</div>"
            f"<div class='lane' style='left:{X0}px;top:350px'>{E(CFG['lanes'][0])}</div>"
            f"<div class='lane' style='left:{lx2}px;top:350px'>{E(CFG['lanes'][1])}</div>"
            f"<div class='split' style='left:{split_x}px;top:344px;height:{BOX_Y + BOX_H + 12 - 344}px'></div>")


def shot(chrome, name, body, outdir):
    hp = os.path.join(outdir, f"{name}.html")
    doc = f"<!doctype html><html lang='en'><head><meta charset='utf-8'><style>{CSS}</style></head><body>{body}</body></html>"
    if EM in doc:
        die(f"em dash: {name}")
    open(hp, "w", encoding="utf-8").write(doc)
    png = os.path.join(outdir, f"{name}.png")
    if os.path.exists(png):
        os.remove(png)  # 11-22: 옛 그림이 남아 '찍힘'으로 보이지 않게
    r = subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                        "--default-background-color=00000000", f"--window-size={W},{H}", f"--screenshot={png}", "file://" + hp],
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0 or not os.path.exists(png):
        die(f"chrome screenshot 실패 {name}: {r.stderr[-800:]}")
    print(f"[intro] {name}.png", flush=True)


def cmd_cards(chrome):
    outdir = os.path.join(HERE, "inputs/intro")
    os.makedirs(outdir, exist_ok=True)
    shot(chrome, "base", base_html(), outdir)
    for st in CFG["steps"]:
        shot(chrome, f"step{st['n']}-on", step_html(st, True), outdir)
        shot(chrome, f"step{st['n']}-done", step_html(st, False), outdir)


def probe_dur(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", p], capture_output=True, text=True)
    return float(r.stdout.strip())


def cmd_clip():
    scenes = json.load(open(os.path.join(HERE, "scenes.json"), encoding="utf-8"))
    nar = scenes["narration"]
    fps = scenes["fps"]
    nid = CFG["narration"]["id"]
    wav = os.path.join(HERE, nar["dir"], f"{nid}.wav")
    if not os.path.exists(wav):
        die(f"{wav} 없음(tts 단계 먼저)")
    total = probe_dur(wav)
    chunks = CFG["narration"]["chunks"]
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", wav, "-af", "silencedetect=noise=-40dB:d=0.15", "-f", "null", "-"],
                       capture_output=True, text=True)
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    sil = [(a, b) for a, b in zip(st, en) if a > 0.2 and b < total - 0.05]
    need = len(chunks) - 1
    if len(sil) < need:
        die(f"L0 쉼 {len(sil)}곳 < {need}: {sil}")
    sil = sorted(sorted(sil, key=lambda s: s[1] - s[0], reverse=True)[:need])
    onset = en[0] if st and st[0] < 0.01 and en and en[0] < 1.0 else 0.0  # 맨 앞 무음(있으면)
    # 글자 수 비례 추정과 대조
    cum, est = 0, []
    nchar = sum(len(c) for c in chunks)
    for c in chunks[:-1]:
        cum += len(c)
        est.append(onset + (total - onset) * cum / nchar)
    starts = [onset] + [b for _, b in sil]
    for k, (got, e) in enumerate(zip(starts[1:], est), start=2):
        if abs(got - e) > 1.2:
            die(f"덩어리 {k} 시작 {got:.2f}s 가 추정 {e:.2f}s 와 1.2초 넘게 다름")
    at = CFG["say_at"]
    dur = float(CFG["scene_dur"])
    need_s = at + total + nar["tail_s"]
    if need_s > dur:
        dur = round(need_s + 0.05, 2)  # render.py 와 같은 식
    T = [round(max(0.0, at + s - CFG["lead_s"]), 3) for s in starts]
    D = round(dur + 0.5, 2)
    E = round(dur - CFG["fade_out_s"], 3)
    fi, fo = CFG["fade_in_s"], CFG["fade_out_s"]
    idir = os.path.join(HERE, "inputs/intro")
    bg = os.path.join(idir, "bg.png")
    hook = os.path.join(HERE, "inputs/hook-v2.mp4")
    subprocess.run(["ffmpeg", "-hide_banner", "-y", "-v", "error", "-i", hook, "-frames:v", "1", bg], check=True)
    steps = CFG["steps"]
    args = ["ffmpeg", "-hide_banner", "-y", "-v", "error",
            "-loop", "1", "-framerate", str(fps), "-t", str(D), "-i", bg,
            "-f", "lavfi", "-i", f"color=c=black@{CFG['dim']}:s={W}x{H}:r={fps}:d={D},format=rgba",
            "-loop", "1", "-framerate", str(fps), "-t", str(D), "-i", os.path.join(idir, "base.png")]
    for s in steps:
        for v in ("on", "done"):
            args += ["-loop", "1", "-framerate", str(fps), "-t", str(D), "-i", os.path.join(idir, f"step{s['n']}-{v}.png")]
    fout = f"fade=t=out:st={E}:d={fo}:alpha=1"
    fc = [f"[0:v]scale={W}:{H},setsar=1,format=rgba[bg]",
          f"[1:v]format=rgba,{fout}[dim]", "[bg][dim]overlay=format=auto[v0]",
          f"[2:v]format=rgba,{fout}[base]", "[v0][base]overlay=format=auto[v1]"]
    cur, idx = "v1", 3
    for k, s in enumerate(steps):
        t_on = T[k]
        t_next = T[k + 1] if k + 1 < len(steps) else None
        fc.append(f"[{idx}:v]format=rgba,fade=t=in:st={t_on}:d={fi}:alpha=1,{fout}[on{k}]")
        en = f"gte(t,{t_on})*lt(t,{t_next})" if t_next is not None else f"gte(t,{t_on})"
        fc.append(f"[{cur}][on{k}]overlay=format=auto:enable='{en}'[x{k}a]")
        cur = f"x{k}a"
        if t_next is not None:
            fc.append(f"[{idx + 1}:v]format=rgba,{fout}[dn{k}]")
            fc.append(f"[{cur}][dn{k}]overlay=format=auto:enable='gte(t,{t_next})'[x{k}b]")
            cur = f"x{k}b"
        idx += 2
    fc.append(f"[{cur}]format=yuv420p[out]")
    dst = os.path.join(HERE, "inputs/intro-v2c.mp4")
    args += ["-filter_complex", ";".join(fc), "-map", "[out]", "-t", str(D), "-r", str(fps),
             "-c:v", "libx264", "-preset", "medium", "-crf", "14", "-pix_fmt", "yuv420p", "-an", dst]
    p = subprocess.run(args, capture_output=True, text=True)
    if p.returncode != 0:
        die(f"ffmpeg 실패: {p.stderr[-1500:]}")
    res = {
        "schema": "dzi-video-intro-timing/1",
        "L0_wav_s": round(total, 3),
        "L0_text": text_l0(),
        "silences": [{"start": round(a, 3), "end": round(b, 3)} for a, b in sil],
        "chunk_starts_in_wav_s": [round(x, 3) for x in starts],
        "char_estimate_s": [round(x, 3) for x in est],
        "scene_dur_s": dur,
        "say_at_s": at,
        "steps": [{"n": s["n"], "title": s["title"], "chunk": chunks[k], "on_scene_s": T[k]} for k, s in enumerate(steps)],
        "fade_out_from_s": E,
        "clip_s": probe_dur(dst),
        "clip": "inputs/intro-v2c.mp4",
    }
    json.dump(res, open(os.path.join(HERE, "inputs/intro-timing.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"[intro] intro-v2c.mp4 {res['clip_s']:.2f}s, 장면 {dur}s, 단계 시각 {T}, 쉼 {res['silences']}", flush=True)


if __name__ == "__main__":
    c = sys.argv[1] if len(sys.argv) > 1 else ""
    if c == "scenes":
        cmd_scenes()
    elif c == "lines":
        cmd_lines()
    elif c == "cards":
        cmd_cards(sys.argv[2])
    elif c == "clip":
        cmd_clip()
    else:
        die("사용법: intro.py scenes|lines|cards <chrome>|clip")
