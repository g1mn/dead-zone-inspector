#!/usr/bin/env python3
"""Check that every number in a submission text comes from the bench summary, never typed by hand.

  python3 -I submission/check-numbers.py bench/summary.json submission/description-en.md [more files ...]
          [--cc2 bench/summary-cc2.json]

Each line may carry notes: [[k: key, key, ...]] (keys in bench/summary.json) and [[src: ...]] (a product file or a
public source). Key rules are the same as video/final/render.py dig(): dotted paths with list indexes, and the prefixes
'len:' (length of a list), '/1000:1:' (divide by 1000, one decimal), 'xcount:' (the number after 'x' in 'unknown x4').
Keys that start with 'cc2.' are read from bench/summary-cc2.json (the 35-photo set measured on 2026-11-20), the rest
from bench/summary.json (the 36-photo set). Script lines in scenes.json style use {name} placeholders and are not read.

A number in the line text (notes, code spans, URLs, file names and month dates removed) must equal one of the values
of its [[k: ...]] keys. Result per line:
  ok      every number matched a key value
  manual  some numbers did not match, but the line also has a [[src: ...]] note: print them for a check by hand
  FAIL    a key is missing, or a number matched nothing on a line with only [[k: ...]] notes
  nonote  the line has numbers and no note at all (printed, not a failure)
Exit 1 if any FAIL. Standard library only. Rewritten 2026-11-22 (the 11-12 scratch copy was lost) with the cc2 prefix.
"""
import json
import os
import re
import sys

MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"


def dig(d, path):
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
        return len(cur) if isinstance(cur, (list, dict)) else None
    if fn == "/1000:1:":
        return f"{cur / 1000:.1f}" if isinstance(cur, (int, float)) else None
    if fn == "xcount:":
        m = re.search(r"x(\d+)\b", str(cur))
        return m.group(1) if m else None
    return cur


def norm(v):
    s = str(v).replace(",", "")
    try:
        f = float(s)
    except ValueError:
        return None
    return f"{f:g}" if "." in s else str(int(f))


def numbers(text):
    t = re.sub(r"`[^`]*`", " ", text)
    t = re.sub(r"SHA-256|sha256", " ", t)
    # 대본의 장면 시각·확대 배율(0.5-16.6 s, at 0.5 s, 1.45x, · 14 s ·)은 숫자 키가 아니다
    t = re.sub(r"\b\d+(\.\d+)?-\d+(\.\d+)? s\b", " ", t)
    t = re.sub(r"\bat \d+(\.\d+)? s\b", " ", t)
    t = re.sub(r"\b\d+(\.\d+)?x\b", " ", t)
    t = re.sub(r"https?://\S+", " ", t)
    t = re.sub(r"\b[\w./-]+\.(json|md|ts|py|mjs|jpg|png|mp4|html)\b", " ", t)
    t = re.sub(r"\b(%s) \d{1,2}(, \d{4})?" % MONTHS, " ", t)
    t = re.sub(r"\b\d{1,2}:\d{2}\s*(AM|PM)?\b", " ", t)
    t = re.sub(r"\b[a-z]+-\d[\w.-]*", " ", t)  # model names like gemini-3.5-flash, photo ids like pc2-28-1
    t = re.sub(r"\bf23c860\b|\b[0-9a-f]{7,40}\b", " ", t)
    out = []
    for m in re.finditer(r"(?<![\w.])\d[\d,]*(?:\.\d+)?", t):
        out.append(norm(m.group(0).rstrip(",")))
    return [x for x in out if x is not None]


def main(argv):
    args = list(argv)
    cc2_path = None
    if "--cc2" in args:
        i = args.index("--cc2")
        cc2_path = args[i + 1]
        del args[i:i + 2]
    if len(args) < 2:
        print(__doc__)
        return 2
    summ = json.load(open(args[0], encoding="utf-8"))
    if cc2_path is None:
        guess = os.path.join(os.path.dirname(os.path.abspath(args[0])), "summary-cc2.json")
        cc2_path = guess if os.path.exists(guess) else None
    cc2 = json.load(open(cc2_path, encoding="utf-8")) if cc2_path else None
    fails = 0
    counts = {"ok": 0, "manual": 0, "FAIL": 0, "nonote": 0}
    checked = 0
    for path in args[1:]:
        for no, line in enumerate(open(path, encoding="utf-8").read().split("\n"), 1):
            if line.lstrip().startswith("<!--") or line.startswith("|"):
                continue
            keys = [k.strip() for m in re.finditer(r"\[\[k:([^\]]*)\]\]", line) for k in m.group(1).split(",") if k.strip() and k.strip() != "..."]
            has_src = "[[src:" in line
            text = re.sub(r"\[\[(k|src):[^\]]*\]\]", " ", line)
            nums = numbers(text)
            if not keys and not has_src:
                if nums and not line.startswith("#"):
                    counts["nonote"] += 1
                    print(f"nonote {path}:{no}: {nums}")
                continue
            vals, missing = set(), []
            for k in keys:
                pre = next((p for p in ("len:", "/1000:1:", "xcount:") if k.startswith(p)), "")
                rest = k[len(pre):]
                src, key = (cc2, pre + rest[4:]) if rest.startswith("cc2.") else (summ, k)
                if src is None:
                    missing.append(k + " (no summary-cc2.json)")
                    continue
                v = dig(src, key)
                if v is None or isinstance(v, (dict, list)):
                    missing.append(k)
                    continue
                if isinstance(v, str) and norm(v) is None:
                    vals.update(norm(x) for x in re.findall(r"\d+(?:\.\d+)?", v))  # 'unknown x4' 같은 글 값
                else:
                    vals.add(norm(v))
            bad = [n for n in nums if n not in vals]
            checked += len(nums)
            if missing or (bad and not has_src):
                counts["FAIL"] += 1
                fails += 1
                print(f"FAIL   {path}:{no}: missing keys {missing} unmatched {bad}")
            elif bad:
                counts["manual"] += 1
                print(f"manual {path}:{no}: check by hand against the [[src]] note: {bad}")
            else:
                counts["ok"] += 1
    print(f"check-numbers: numbers {checked}, lines ok {counts['ok']}, manual {counts['manual']}, nonote {counts['nonote']}, FAIL {counts['FAIL']}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
