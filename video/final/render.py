"""Dead-Zone Inspector 데모 영상 틀 렌더(FB10). 표준 라이브러리 + ffmpeg/ffprobe 만 쓴다. 서버(oci-devbase)에서 render.sh 가 부른다.

  python3 -I render.py --placeholder            # 입력 영상 대신 자리표시 화면, 숫자 대신 [키 이름]
  python3 -I render.py                          # 최종: inputs/ 의 녹화·이미지, inputs/summary.json 숫자, inputs/results.json 결과 줄
  python3 -I render.py --placeholder --only s01_hook,s04_router   # 일부 장면만(빠른 시험)

장면마다 ffmpeg 한 번(확대 zoompan, 강조 상자 drawbox, 결과 줄·자막·숫자 줄 drawtext) → concat(복사) →
내레이션(tts/<id>.wav)을 장면 시각에 놓고 loudnorm 2패스(목표 -16 LUFS, TP -1.5) → 합치기 → ffprobe·ebur128 실측 → render.json.
첫 장면이 제목 카드면, 합계가 max_total_s 를 넘으면, 글에 U+2014 가 있으면, 최종에서 숫자 키가 없으면 멈춘다(종료 2).
글 너비는 글꼴 파일(hmtx)로 재서 화면 안에 맞춘다: 크기를 0.8배까지 줄이고, 그래도 넘치면 두 줄. 최종에서 안 들어가거나 글꼴에 없는 글자가 있으면 멈춘다.
"""
import argparse, json, os, re, shutil, struct, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
EM_DASH = "\u2014"
FIT_LOG = []  # \uae00 \ub9de\ucda4 \uae30\ub85d(render.json text_fit)


class Font:
    """TTF \uc758 cmap(\ud615\uc2dd 4\u00b712)\uacfc hmtx \ub9cc \uc77d\uc5b4 \uae00 \ub108\ube44\ub97c \uc7b0\ub2e4(\ucee4\ub2dd \uc81c\uc678, \ud45c\uc900 \ub77c\uc774\ube0c\ub7ec\ub9ac\ub9cc).
    11-11 \uc790\ub9ac\ud45c\uc2dc \ub80c\ub354\uc5d0\uc11c \uc22b\uc790 \uc904\uc774 \ud654\uba74 \uc624\ub978\ucabd \ubc16\uc73c\ub85c \uc798\ub824(1920 \ub108\ube44) \uae00 \ud06c\uae30\ub97c \uc7ac\uc11c \uc904\uc774\uac70\ub098 \ub450 \uc904\ub85c \ub098\ub204\ub824\uace0 \ub123\uc5c8\ub2e4."""

    def __init__(self, path):
        d = open(path, "rb").read()
        base = struct.unpack(">I", d[12:16])[0] if d[:4] == b"ttcf" else 0
        n = struct.unpack(">H", d[base + 4:base + 6])[0]
        t = {}
        for i in range(n):
            tag, _cs, off, ln = struct.unpack(">4sIII", d[base + 12 + 16 * i:base + 28 + 16 * i])
            t[tag.decode("latin1")] = off
        self.upem = struct.unpack(">H", d[t["head"] + 18:t["head"] + 20])[0]
        nhm = struct.unpack(">H", d[t["hhea"] + 34:t["hhea"] + 36])[0]
        self.adv = [struct.unpack(">H", d[t["hmtx"] + 4 * i:t["hmtx"] + 4 * i + 2])[0] for i in range(nhm)]
        self.map = {}
        co = t["cmap"]
        subs = []
        for i in range(struct.unpack(">H", d[co + 2:co + 4])[0]):
            pid, eid, so = struct.unpack(">HHI", d[co + 4 + 8 * i:co + 12 + 8 * i])
            fmt = struct.unpack(">H", d[co + so:co + so + 2])[0]
            if pid in (0, 3):
                subs.append((fmt, co + so))
        f12 = [s for s in subs if s[0] == 12]
        f4 = [s for s in subs if s[0] == 4]
        if f12:
            o = f12[0][1]
            for g in range(struct.unpack(">I", d[o + 12:o + 16])[0]):
                a, b, gid = struct.unpack(">III", d[o + 16 + 12 * g:o + 28 + 12 * g])
                if b - a < 70000:
                    for c in range(a, b + 1):
                        self.map[c] = gid + c - a
        elif f4:
            o = f4[0][1]
            seg = struct.unpack(">H", d[o + 6:o + 8])[0] // 2
            ends = struct.unpack(f">{seg}H", d[o + 14:o + 14 + 2 * seg])
            sp = o + 16 + 2 * seg
            starts = struct.unpack(f">{seg}H", d[sp:sp + 2 * seg])
            deltas = struct.unpack(f">{seg}h", d[sp + 2 * seg:sp + 4 * seg])
            rp = sp + 4 * seg
            ranges = struct.unpack(f">{seg}H", d[rp:rp + 2 * seg])
            for i in range(seg):
                for c in range(starts[i], ends[i] + 1):
                    if c == 0xFFFF:
                        continue
                    if ranges[i] == 0:
                        g = (c + deltas[i]) & 0xFFFF
                    else:
                        a = rp + 2 * i + ranges[i] + 2 * (c - starts[i])
                        g = struct.unpack(">H", d[a:a + 2])[0]
                        g = (g + deltas[i]) & 0xFFFF if g else 0
                    if g:
                        self.map[c] = g
        else:
            raise ValueError(f"cmap \ud615\uc2dd 4\u00b712 \uc5c6\uc74c: {path}")

    def missing(self, text):
        return sorted(set(ch for ch in text if ch not in "\n" and ord(ch) not in self.map))

    def width(self, text, size):
        u = 0
        for ch in text:
            g = self.map.get(ord(ch), 0)
            u += self.adv[min(g, len(self.adv) - 1)]
        return u * size / self.upem


FONTS = {}


def font(path):
    if path not in FONTS:
        FONTS[path] = Font(path)
    return FONTS[path]


def wrap(fnt, text, size, max_w):
    words, lines, cur = text.split(" "), [], ""
    for w in words:
        nxt = (cur + " " + w) if cur else w
        if cur and fnt.width(nxt, size) > max_w:
            lines.append(cur)
            cur = w
        else:
            cur = nxt
    if cur:
        lines.append(cur)
    return lines


def fit(fontfile, text, size, max_w, where, placeholder, min_size=None, max_lines=2, margin=0.04):
    """\ud55c \uc904\ub85c \ub4e4\uc5b4\uac00\uba74 \uadf8\ub300\ub85c, \uc544\ub2c8\uba74 \ud06c\uae30\ub97c 0.8\ubc30\uae4c\uc9c0 \uc904\uc774\uace0, \uadf8\ub798\ub3c4 \ub118\uce58\uba74 max_lines \uc904\uae4c\uc9c0 \ub098\ub208\ub2e4.
    \ucd5c\uc885 \ub80c\ub354\uc5d0\uc11c \uc548 \ub4e4\uc5b4\uac00\uba74 \uba48\ucd98\ub2e4(\uc798\ub9b0 \uae00 \uae08\uc9c0). \uc790\ub9ac\ud45c\uc2dc\ub294 [\ud0a4 \uc774\ub984] \uc774 \uae38\uc5b4 \uacbd\uace0\ub9cc \ud558\uace0 \uac00\uc7a5 \uc791\uc740 \ud06c\uae30\ub85c \uadf8\ub9b0\ub2e4."""
    fnt = font(fontfile)
    miss = fnt.missing(text)
    if miss:
        die(f"\uae00\uaf34\uc5d0 \uc5c6\ub294 \uae00\uc790 {miss}: {where}")
    lim = max_w * (1 - margin)
    min_size = min_size or int(size * 0.7)
    s = size
    while s >= max(min_size, int(size * 0.8)):
        if fnt.width(text, s) <= lim:
            FIT_LOG.append({"where": where, "size": s, "lines": 1, "width": round(fnt.width(text, s)), "max": max_w})
            return s, [text]
        s -= 2
    s = size
    while s >= min_size:
        ls = wrap(fnt, text, s, lim)
        if len(ls) <= max_lines and all(fnt.width(x, s) <= lim for x in ls):
            FIT_LOG.append({"where": where, "size": s, "lines": len(ls), "width": round(max(fnt.width(x, s) for x in ls)), "max": max_w})
            return s, ls
        s -= 2
    if not placeholder:
        die(f"\uae00\uc774 {max_w}px \uc548\uc5d0 {max_lines}\uc904\ub85c \uc548 \ub4e4\uc5b4\uac10: {where}: {text}")
    ls = wrap(fnt, text, min_size, lim)
    FIT_LOG.append({"where": where, "size": min_size, "lines": len(ls), "width": round(max(fnt.width(x, min_size) for x in ls)),
                    "max": max_w, "warn": "\uc790\ub9ac\ud45c\uc2dc \uc774\ub984\uc774 \uae38\uc5b4 \ub118\uce68"})
    print(f"[render] \uacbd\uace0(\uc790\ub9ac\ud45c\uc2dc): {where} \uac00 {max_w}px\u00b7{max_lines}\uc904\uc744 \ub118\uc74c", flush=True)
    return min_size, ls


def die(msg, code=2):
    print(f"[render] 멈춤: {msg}", flush=True)
    sys.exit(code)


def run(cmd, quiet=True):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode != 0:
        print(p.stderr[-3000:], flush=True)
        die(f"명령 실패({p.returncode}): {' '.join(cmd[:6])} ...")
    return p


def probe_dur(path):
    p = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", path])
    return float(p.stdout.strip())


def dig(d, path):
    """키 경로. FB14: 목록 번호(previews.0.x)와 변환 앞머리 'len:'(목록 길이), '/1000:1:'(1000으로 나눠 소수 1자리),
    'xcount:'('unknown x4' 끝 숫자)를 받는다. 숫자를 손으로 적지 않게 하려는 것."""
    fn = None
    for pre in ("len:", "/1000:1:", "xcount:"):
        if path.startswith(pre):
            fn, path = pre, path[len(pre):]
    cur = d
    for part in path.split("."):
        if isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        elif isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    if fn == "len:":
        return len(cur) if isinstance(cur, list) else None
    if fn == "/1000:1:":
        return f"{cur / 1000:.1f}" if isinstance(cur, (int, float)) else None
    if fn == "xcount:":
        m = re.search(r"x(\d+)\b", str(cur))
        return m.group(1) if m else None
    return cur


def fill(text, values, placeholder):
    def rep(m):
        k = m.group(1)
        if placeholder:
            return f"[{k}]"
        if k not in values or values[k] is None:
            die(f"값 없음: {{{k}}} (inputs/summary.json numbers 키 또는 inputs/results.json)")
        return str(values[k])
    return re.sub(r"\{([a-zA-Z0-9_]+)\}", rep, text)


def piecewise(keys, attr, start):
    """확대 키프레임을 smoothstep 으로 잇는 ffmpeg 식. T 는 장면 안 초."""
    vals = [start] + [k[attr] for k in keys]
    expr = f"{vals[-1]}"
    for i in reversed(range(len(keys))):
        k = keys[i]
        a, b = vals[i], vals[i + 1]
        span = max(1e-3, k["t1"] - k["t0"])
        p = f"clip((T-{k['t0']})/{span},0,1)"
        e = f"({p})*({p})*(3-2*({p}))"
        expr = f"if(lt(T,{k['t0']}),{a},if(lt(T,{k['t1']}),{a}+({b}-{a})*{e},{expr}))"
    return expr


def txtfile(build, name, text, enc_check=True):
    if enc_check and EM_DASH in text:
        die(f"em dash 포함: {name}")
    p = os.path.join(build, "txt", name)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    return p


def color(cfg, key):
    return cfg["colors"].get(key, key)


def draw_lines(chain, build, name, fontfile, size, lines, x, centers, col, en=""):
    """줄마다 drawtext 하나(11-11: textfile 안 줄바꿈이 ffmpeg 8 에서 줄 끝 네모 글자로 보여 줄을 나눠 그린다).
    x 는 정수 또는 ffmpeg 식, centers 는 줄마다 세로 중심(px). y_align=font 로 줄 높이를 고정하고 대문자 중심을 맞춘다."""
    for i, (ln, cy) in enumerate(zip(lines, centers)):
        tf = txtfile(build, f"{name}_{i}.txt", ln)
        y = int(round(cy - 0.70 * size))
        tail = f":{en}" if en else ""
        chain.append(f"drawtext=fontfile={fontfile}:textfile={tf}:expansion=none:fontsize={size}:fontcolor={col}:x={x}:y={y}:y_align=font{tail}")


def scene_filter(cfg, sc, dur, build, values, placeholder, src_is_lavfi, bare=False):
    W, H = cfg["size"]
    fps = cfg["fps"]
    fb, fr = cfg["font_bold"], cfg["font_regular"]
    sid = sc["id"]
    chain = []
    if bare:
        # FB14 v0: 같은 장면 원본만(확대·상자·글·소리 없음). 비교 기준
        chain.append(f"scale={W}:{H}:force_original_aspect_ratio=decrease:flags=lanczos,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps={fps}")
        chain.append("format=yuv420p")
        return ",".join(chain)
    if src_is_lavfi:
        # 자리표시: 격자 + 확대 목표 표시 + 무엇이 들어갈지(확대 전 원본 위에 그려 확대가 보이게)
        chain.append("drawgrid=w=120:h=120:t=1:c=white@0.07")
        for z in sc.get("zoom", []):
            cx, cy = int(z["cx"] * W), int(z["cy"] * H)
            chain.append(f"drawbox=x={cx - 90}:y={cy - 60}:w=180:h=120:color=white@0.35:t=4")
        s, body = fit(fb, sc["source"]["what"], 40, W - 320, f"{sid}.what", True, max_lines=3)
        lines = ["PLACEHOLDER"] + body + ["source: " + sc["source"]["file"]]
        lh = int(s * 1.35)
        top = H / 2 - 80 - lh * len(lines) / 2
        draw_lines(chain, build, f"{sid}_what", fb, s, lines, "(w-tw)/2", [top + lh * (i + 0.5) for i in range(len(lines))], "white@0.55")
    else:
        chain.append(f"scale={W}:{H}:force_original_aspect_ratio=decrease:flags=lanczos,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps={fps}")
    zk = sc.get("zoom", [])
    if zk:
        ss = int(cfg.get("zoom_supersample", 1))
        T = f"(in/{fps})"
        z = piecewise(zk, "z", 1.0).replace("T", T)
        cx = piecewise(zk, "cx", 0.5).replace("T", T)
        cy = piecewise(zk, "cy", 0.5).replace("T", T)
        if ss > 1:
            chain.append(f"scale={W * ss}:{H * ss}:flags=bicubic")
        chain.append(
            f"zoompan=z='{z}':x='max(0,min(iw-iw/zoom,({cx})*iw-iw/zoom/2))':y='max(0,min(ih-ih/zoom,({cy})*ih-ih/zoom/2))'"
            f":d=1:s={W}x{H}:fps={fps}")
    if src_is_lavfi:
        # 시각 표시는 확대 뒤에(화면 기준 오른쪽 아래, 아래 막대 위)
        tc = txtfile(build, f"{sid}_tc.txt", sid + "  %{pts:hms}")
        chain.append(f"drawtext=fontfile={fr}:textfile={tc}:fontsize=26:fontcolor=white@0.45:x=w-tw-40:y=h-210")
    # 강조 상자: 좌표는 확대 뒤 화면 기준(0~1)
    for i, b in enumerate(sc.get("boxes", [])):
        x, y, w, h = int(b["x"] * W), int(b["y"] * H), int(b["w"] * W), int(b["h"] * H)
        en = f"enable='between(t,{b['t0']},{b['t1']})'"
        col = color(cfg, b.get("color", "accent"))
        chain.append(f"drawbox=x={x}:y={y}:w={w}:h={h}:color={col}@1.0:t=8:{en}")
        if b.get("label"):
            s, ls = fit(fb, fill(b["label"], values, placeholder), 34, W - x - 64, f"{sid}.box{i}", placeholder, min_size=24, max_lines=1)
            lf = txtfile(build, f"{sid}_box{i}.txt", ls[0])
            chain.append(f"drawtext=fontfile={fb}:textfile={lf}:expansion=none:fontsize={s}:fontcolor=white:box=1:boxcolor={col}@0.95:boxborderw=12:x={x}:y={max(0, y - 62)}:{en}")
    # 아래 막대: 결과 줄(위험도 색 막대 + 굵은 글) 또는 자막. 두 줄까지, 넘치면 막대가 높아진다
    for kind in ("result", "caption"):
        r = sc.get(kind)
        if not r:
            continue
        en = f"enable='between(t,{r['t0']},{r['t1']})'"
        tx = 104 if kind == "result" else 64
        size = 46 if kind == "result" else 42
        f = fb if kind == "result" else fr
        s, ls = fit(f, fill(r["text"], values, placeholder), size, W - tx - 64, f"{sid}.{kind}", placeholder)
        lh = int(s * 1.3)
        bar_h = max(132, lh * len(ls) + 56)
        top = H - bar_h
        chain.append(f"drawbox=x=0:y={top}:w={W}:h={bar_h}:color={cfg['colors']['bar']}:t=fill:{en}")
        if kind == "result":
            col = color(cfg, r.get("risk", "accent"))
            chain.append(f"drawbox=x=64:y={top + (bar_h - 56) // 2}:w=18:h=56:color={col}@1.0:t=fill:{en}")
        block = lh * len(ls)
        y0 = top + (bar_h - block) / 2
        draw_lines(chain, build, f"{sid}_{kind}", f, s, ls, tx, [y0 + lh * (i + 0.5) for i in range(len(ls))], "white", en)
    # 숫자 한 줄(위쪽 파란 띠). 길면 줄이고, 그래도 넘치면 두 줄
    n = sc.get("number")
    if n:
        en = f"enable='between(t,{n['t0']},{n['t1']})'"
        pad = 18
        s, ls = fit(fb, fill(n["text"], values, placeholder), 40, W - 128 - 2 * pad, f"{sid}.number", placeholder)
        lh = int(s * 1.3)
        wmax = int(max(font(fb).width(x, s) for x in ls)) + 2 * pad + 4
        top = 56 - pad
        chain.append(f"drawbox=x={64 - pad}:y={top}:w={wmax}:h={lh * len(ls) + 2 * pad}:color={cfg['colors']['numbar']}:t=fill:{en}")
        draw_lines(chain, build, f"{sid}_number", fb, s, ls, 64, [top + pad + lh * (i + 0.5) for i in range(len(ls))], "white", en)
    # FB14 표시(tags): 녹화 출처·대기 잘림 같은 작은 고지. pos tr(오른쪽 위) 또는 br(오른쪽 아래, 아래 막대 위)
    for i, tg in enumerate(sc.get("tags", [])):
        en = f"enable='between(t,{tg['t0']},{tg['t1']})'"
        s, ls = fit(fr, fill(tg["text"], values, placeholder), tg.get("size", 30), W - 128, f"{sid}.tag{i}", placeholder, min_size=22, max_lines=1)
        lf = txtfile(build, f"{sid}_tag{i}.txt", ls[0])
        y = 44 if tg.get("pos", "br") == "tr" else H - 150 - 2 * s
        chain.append(f"drawtext=fontfile={fr}:textfile={lf}:expansion=none:fontsize={s}:fontcolor=white:box=1:boxcolor=0x0B0F14@0.78:boxborderw=12"
                     f":x=w-tw-52:y={y}:{en}")
    chain.append("format=yuv420p")
    return ",".join(chain)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--placeholder", action="store_true")
    ap.add_argument("--scenes", default=os.path.join(HERE, "scenes.json"))
    ap.add_argument("--only", default="")
    ap.add_argument("--bare", action="store_true", help="FB14 v0: 같은 장면·길이, 확대·상자·글·내레이션 없음(무음)")
    a = ap.parse_args()
    t_start = time.time()
    cfg = json.load(open(a.scenes, encoding="utf-8"))
    W, H = cfg["size"]
    fps = cfg["fps"]
    mode = "placeholder" if a.placeholder else "bare" if a.bare else "final"
    out_dir = os.path.join(HERE, "out")
    build = os.path.join(HERE, "build")
    if os.path.isdir(build):
        shutil.rmtree(build)
    os.makedirs(os.path.join(build, "txt"))
    os.makedirs(os.path.join(build, "seg"))
    os.makedirs(out_dir, exist_ok=True)
    for fnt in (cfg["font_bold"], cfg["font_regular"]):
        if not os.path.exists(fnt):
            die(f"글꼴 없음: {fnt}")

    raw = json.dumps(cfg, ensure_ascii=False)
    if EM_DASH in raw:
        die("scenes.json 에 em dash")
    scenes = cfg["scenes"]
    ids = [s["id"] for s in scenes]
    if len(set(ids)) != len(ids):
        die("장면 id 중복")
    first = scenes[0]
    if first.get("kind") == "card" or not first.get("result") or not first.get("number"):
        die("첫 장면은 결과 줄과 숫자 줄이 있는 실제 장면이어야 한다(제목 카드 금지)")
    if first["result"]["t0"] > 0.5 or first["number"]["t0"] > 0.5:
        die("첫 장면 결과 줄·숫자 줄은 0.5초 안에 떠야 한다")

    values = {}
    if not a.placeholder:
        nf = os.path.join(HERE, cfg["numbers_from"])
        if not os.path.exists(nf):
            die(f"숫자 파일 없음: {cfg['numbers_from']}")
        summ = json.load(open(nf, encoding="utf-8"))
        for k, path in cfg["numbers"].items():
            v = dig(summ, path)
            if v is None:
                die(f"숫자 키 경로 없음: {k} = {path}")
            values[k] = v
        rf = os.path.join(HERE, cfg["results_from"])
        if os.path.exists(rf):
            values.update(json.load(open(rf, encoding="utf-8")))

    # 내레이션 줄 길이로 장면 길이 맞춤
    nar = cfg["narration"]
    lines = []
    plan = []
    t = 0.0
    sel = set(x for x in a.only.split(",") if x)
    for sc in scenes:
        if sel and sc["id"] not in sel:
            continue
        dur = float(sc["dur"])
        need = 0.0
        for s in sc.get("say", []):
            wav = os.path.join(HERE, nar["dir"], f"{s['id']}.wav")
            if os.path.exists(wav):
                d = probe_dur(wav)
                at = float(s.get("at", nar["lead_s"]))
                lines.append({"id": s["id"], "scene": sc["id"], "start": round(t + at, 3), "dur": round(d, 3), "wav": wav})
                need = max(need, at + d + nar["tail_s"])
            else:
                lines.append({"id": s["id"], "scene": sc["id"], "missing": True})
        if need > dur:
            print(f"[render] {sc['id']}: 내레이션 때문에 {dur}s -> {need:.2f}s", flush=True)
            dur = round(need + 0.05, 2)
        plan.append({"id": sc["id"], "start": round(t, 3), "dur": dur})
        t += dur
    total = round(t, 3)
    if mode == "final" and any(ln.get("missing") for ln in lines):
        die("내레이션 wav 없음: " + ",".join(ln["id"] for ln in lines if ln.get("missing")))
    if total > cfg["max_total_s"]:
        die(f"합계 {total}s > {cfg['max_total_s']}s")
    print(f"[render] 모드 {mode}, 장면 {len(plan)}개, 합계 {total}s", flush=True)

    crf = str(cfg["crf_placeholder"] if a.placeholder else cfg["crf_final"])
    preset = "veryfast" if a.placeholder else "medium"
    seg_paths = []
    seg_times = []
    for p in plan:
        sc = next(s for s in scenes if s["id"] == p["id"])
        dur = p["dur"]
        src = sc["source"]
        seg = os.path.join(build, "seg", f"{p['id']}.mp4")
        if a.placeholder:
            inp = ["-f", "lavfi", "-i", f"color=c=0x16202C:s={W}x{H}:r={fps}:d={dur}"]
            lavfi = True
        else:
            f = os.path.join(HERE, src["file"])
            if not os.path.exists(f):
                die(f"입력 없음: {src['file']} ({sc['id']})")
            if f.lower().endswith((".png", ".jpg", ".jpeg")):
                inp = ["-loop", "1", "-framerate", str(fps), "-t", str(dur), "-i", f]
            else:
                inp = ["-ss", str(src.get("in", 0)), "-t", str(dur), "-i", f]
            lavfi = False
        vf = scene_filter(cfg, sc, dur, build, values, a.placeholder, lavfi, bare=a.bare)
        script = os.path.join(build, f"{p['id']}.vf")
        with open(script, "w") as fh:
            fh.write(vf)
        t0 = time.time()
        tail = ["-t", str(dur), "-r", str(fps), "-c:v", "libx264", "-preset", preset, "-crf", crf, "-pix_fmt", "yuv420p", "-g", str(fps * 2),
                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-an", seg]
        # FB14: ffmpeg 판마다 필터 파일 옵션이 달라(-/vf 는 7.x 뒤, -filter_script 는 옛 판) 앞의 것이 안 되면 뒤의 것으로
        p1 = subprocess.run(["ffmpeg", "-hide_banner", "-y", "-v", "error", *inp, "-/vf", script, *tail], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if p1.returncode != 0:
            print(f"[render] -/vf 실패, -filter_script:v 로 다시: {p1.stderr[-300:]}", flush=True)
            run(["ffmpeg", "-hide_banner", "-y", "-v", "error", *inp, "-filter_script:v", script, *tail])
        el = round(time.time() - t0, 1)
        seg_times.append({"id": p["id"], "dur": dur, "wall_s": el, "zoom": bool(sc.get("zoom"))})
        print(f"[render] {p['id']} {dur}s 렌더 {el}s", flush=True)
        seg_paths.append(seg)

    lst = os.path.join(build, "concat.txt")
    with open(lst, "w") as fh:
        for s in seg_paths:
            fh.write(f"file '{s}'\n")
    video = os.path.join(build, "video.mp4")
    run(["ffmpeg", "-hide_banner", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", video])

    # 내레이션: 장면 시각에 놓고 섞은 뒤 loudnorm 2패스(linear)
    audio = os.path.join(build, "narration.wav")
    have = [] if a.bare else [ln for ln in lines if not ln.get("missing")]
    loud = None
    if have:
        args = ["ffmpeg", "-hide_banner", "-y", "-v", "error"]
        parts = []
        for i, ln in enumerate(have):
            args += ["-i", ln["wav"]]
            ms = int(round(ln["start"] * 1000))
            parts.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=mono,adelay={ms}|{ms}[a{i}]")
        mix = "".join(f"[a{i}]" for i in range(len(have)))
        fc = ";".join(parts) + f";{mix}amix=inputs={len(have)}:normalize=0:dropout_transition=0,apad,atrim=0:{total}[mixed]"
        pre = os.path.join(build, "narration_pre.wav")
        run(args + ["-filter_complex", fc, "-map", "[mixed]", "-ar", "48000", "-ac", "1", pre])
        I, TP = nar["loudness_lufs"], nar["true_peak_db"]
        p1 = subprocess.run(["ffmpeg", "-hide_banner", "-i", pre, "-af", f"loudnorm=I={I}:TP={TP}:LRA=11:print_format=json", "-f", "null", "-"],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p1.stderr, re.S)
        if not m:
            die("loudnorm 1패스 결과를 못 읽음")
        ms_ = json.loads(m.group(0))
        loud = {"pass1": ms_}
        run(["ffmpeg", "-hide_banner", "-y", "-v", "error", "-i", pre, "-af",
             f"loudnorm=I={I}:TP={TP}:LRA=11:measured_I={ms_['input_i']}:measured_TP={ms_['input_tp']}:measured_LRA={ms_['input_lra']}"
             f":measured_thresh={ms_['input_thresh']}:offset={ms_['target_offset']}:linear=true,aresample=48000",
             "-ar", "48000", "-ac", "2", audio])
    else:
        run(["ffmpeg", "-hide_banner", "-y", "-v", "error", "-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo", "-t", str(total), audio])

    name = "placeholder.mp4" if a.placeholder else "v0.mp4" if a.bare else "final.mp4"
    if sel:
        name = name.replace(".mp4", "-partial.mp4")
    out = os.path.join(out_dir, name)
    run(["ffmpeg", "-hide_banner", "-y", "-v", "error", "-i", video, "-i", audio, "-map", "0:v", "-map", "1:a",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", out])

    # 실측
    pr = json.loads(run(["ffprobe", "-v", "error", "-show_entries",
                         "stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels:format=duration,size,bit_rate",
                         "-of", "json", out]).stdout)
    eb = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", out, "-map", "0:a", "-af", "ebur128=peak=true:framelog=verbose", "-f", "null", "-"],
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True).stderr
    summ_i = re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", eb)
    summ_tp = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", eb)
    integ = summ_i[-1] if summ_i else None
    # 프레임 검사용: 0.5·3.5·6.5·9.5초 낱장 + 5초 간격 시트(확인 뒤 지운다)
    chk = os.path.join(out_dir, "check-v0" if a.bare else "check")
    os.makedirs(chk, exist_ok=True)
    for s in (0.5, 3.5, 6.5, 9.5):
        run(["ffmpeg", "-hide_banner", "-y", "-v", "error", "-ss", str(s), "-i", out, "-frames:v", "1", "-q:v", "4",
             "-vf", "scale=960:-2", os.path.join(chk, f"frame-{s:04.1f}.jpg")])
    run(["ffmpeg", "-hide_banner", "-y", "-v", "error", "-i", out, "-vf", "fps=1/5,scale=384:-2,tile=6x6:padding=4:color=black",
         "-frames:v", "1", "-q:v", "5", os.path.join(chk, "sheet-5s.jpg")])
    res = {
        "schema": "dzi-video-render/1",
        "mode": mode,
        "only": sorted(sel) if sel else None,
        "rendered_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "host": os.uname().nodename,
        "out": os.path.relpath(out, HERE),
        "planned_total_s": total,
        "scenes": plan,
        "segment_render": seg_times,
        "narration": [{k: v for k, v in ln.items() if k != "wav"} for ln in lines],
        "loudnorm": loud,
        "measured": {
            "ffprobe": pr,
            "ebur128_integrated_lufs": integ,
            "ebur128_true_peak_dbfs": summ_tp[-1] if summ_tp else None,
        },
        "wall_s": round(time.time() - t_start, 1),
        "encoder": {"preset": preset, "crf": int(crf), "zoom_supersample": cfg.get("zoom_supersample", 1)},
        "check_frames": sorted(os.listdir(chk)),
        "text_fit": FIT_LOG,
        "text_fit_warnings": sum(1 for x in FIT_LOG if x.get("warn")),
    }
    with open(os.path.join(HERE, ("render-v0.json" if a.bare else "render.json") if not sel else "render-partial.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    v = next((s for s in pr["streams"] if s["codec_type"] == "video"), {})
    print(f"[render] 완료 {name}: {float(pr['format']['duration']):.2f}s {v.get('width')}x{v.get('height')} {v.get('r_frame_rate')} "
          f"{int(pr['format']['size']) / 1e6:.2f}MB, 통합 음량 {integ} LUFS, 걸린 시간 {res['wall_s']}s", flush=True)
    shutil.rmtree(build)


if __name__ == "__main__":
    main()
