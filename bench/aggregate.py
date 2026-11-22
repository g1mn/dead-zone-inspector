#!/usr/bin/env python3
"""Aggregate /bench result files (schema dzi-bench/1) into one summary.

  python3 -I bench/aggregate.py RESULT.json [...] --out bench/summary.json --md bench/summary.md
          [--split field/public-cc/split.json] [--preview FILE ...] [--readme README.md] [--allow-sample]
  python3 -I bench/aggregate.py --check RESULT.json [...]
  python3 -I bench/aggregate.py --selftest

Standard library only, no network. Every number in the output is computed from the input files.
Repeated runs: files of the same condition are grouped by run number (the "rep" key, else "-r<N>-"
in the file name, else 1). Inside one run a photo may appear once (exit 2 otherwise). Metrics pool all
runs (n = photos x runs) and "by_rep" keeps each run. --preview files are listed apart (not measurements).
Exit codes: 0 ok, 1 selftest failed, 2 bad input, 3 split violation.
"""
import argparse
import hashlib
import json
import math
import os
import re
import statistics
import sys
import tempfile
from datetime import datetime, timezone

SCHEMA = "dzi-bench/1"
OUT_SCHEMA = "dzi-bench-summary/1"
CONDITIONS = ["device_only", "cloud_only", "router", "router_hint"]
ITEMS = ["water_leak", "crack", "passage", "fire_door", "extinguisher_access", "exit_sign", "drain", "extinguisher_gauge"]
STATUS = ["ok", "problem"]
RISK = ["high", "medium", "low", "none"]
RAN_ON = ["device", "cloud", "mixed", "none"]
REASONS = ["device_first", "mismatch", "high_risk", "low_item_accuracy", "privacy_text_only", "no_device_model",
           "offline_queued", "cloud_off", "mode_cloud_only", "mode_device_only", "second_opinion_split", "replay",
           "error_fallback"]
ESCALATE = ["mismatch", "high_risk", "low_item_accuracy", "privacy_text_only"]
TOP_KEYS = ["schema", "sample", "run_id", "started", "condition", "dataset", "machine", "models", "rows"]
ROW_KEYS = ["photo_id", "walk", "truth", "pred", "ran_on", "cloud_calls", "image_bytes_out", "text_bytes_out",
            "latency_ms", "offline_complete", "reasons", "error"]
Z = 1.959964
MARK_START = "<!-- bench:start -->"
MARK_END = "<!-- bench:end -->"


class BadInput(Exception):
    def __init__(self, msg, code=2):
        Exception.__init__(self, msg)
        self.code = code


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def validate(doc, where):
    """Return a list of problems (empty when the file is valid)."""
    errs = []
    if not isinstance(doc, dict):
        return ["%s: top level is not an object" % where]
    for k in TOP_KEYS:
        if k not in doc:
            errs.append("%s: missing key %s" % (where, k))
    if errs:
        return errs
    if doc["schema"] != SCHEMA:
        errs.append("%s: schema %r is not %s" % (where, doc["schema"], SCHEMA))
    if not isinstance(doc["sample"], bool):
        errs.append("%s: sample is not a boolean" % where)
    if doc["condition"] not in CONDITIONS:
        errs.append("%s: unknown condition %r" % (where, doc["condition"]))
    if doc["dataset"] not in ("field", "public-cc", "public-cc-2"):
        errs.append("%s: unknown dataset %r" % (where, doc["dataset"]))
    for k in ("machine", "models"):
        if not isinstance(doc[k], dict):
            errs.append("%s: %s is not an object" % (where, k))
    if not isinstance(doc["rows"], list):
        return errs + ["%s: rows is not a list" % where]
    seen = set()
    for i, r in enumerate(doc["rows"]):
        at = "%s: rows[%d]" % (where, i)
        if not isinstance(r, dict):
            errs.append("%s: not an object" % at)
            continue
        miss = [k for k in ROW_KEYS if k not in r]
        if miss:
            errs.append("%s: missing %s" % (at, ",".join(miss)))
            continue
        if not isinstance(r["photo_id"], str) or not r["photo_id"]:
            errs.append("%s: photo_id" % at)
        elif r["photo_id"] in seen:
            errs.append("%s: duplicate photo_id %s" % (at, r["photo_id"]))
        seen.add(r["photo_id"])
        if not isinstance(r["walk"], bool):
            errs.append("%s: walk is not a boolean" % at)
        t, p = r["truth"], r["pred"]
        if not isinstance(t, dict) or t.get("item") not in ITEMS or t.get("status") not in STATUS or t.get("risk") not in RISK:
            errs.append("%s: truth" % at)
        elif t["status"] == "ok" and t["risk"] != "none":
            errs.append("%s: truth status ok but risk %s" % (at, t["risk"]))
        if not isinstance(p, dict) or p.get("item") not in ITEMS + [None] or p.get("status") not in STATUS + [None] \
                or p.get("risk") not in RISK + [None]:
            errs.append("%s: pred" % at)
        if r["ran_on"] not in RAN_ON:
            errs.append("%s: ran_on %r" % (at, r["ran_on"]))
        for k in ("cloud_calls", "image_bytes_out", "text_bytes_out"):
            if not is_int(r[k]) or r[k] < 0:
                errs.append("%s: %s must be a non-negative integer" % (at, k))
        if r["latency_ms"] is not None and (not isinstance(r["latency_ms"], (int, float)) or isinstance(r["latency_ms"], bool)
                                            or r["latency_ms"] < 0):
            errs.append("%s: latency_ms" % at)
        if not isinstance(r["offline_complete"], bool):
            errs.append("%s: offline_complete is not a boolean" % at)
        if not isinstance(r["reasons"], list) or any(x not in REASONS for x in r["reasons"]):
            errs.append("%s: reasons %r" % (at, r["reasons"]))
        if r["error"] is not None and not isinstance(r["error"], str):
            errs.append("%s: error is not a string or null" % at)
    return errs


REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def rel(path):
    """Path relative to the repository when it is inside it (keeps home folders out of published files)."""
    a = os.path.abspath(path)
    return os.path.relpath(a, REPO) if a.startswith(REPO + os.sep) else path


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError) as e:
        raise BadInput("%s: cannot read JSON (%s)" % (path, e))
    errs = validate(doc, path)
    if errs:
        raise BadInput("\n".join(errs))
    return doc


def rep_of(path, doc):
    if is_int(doc.get("rep")):
        return doc["rep"]
    m = re.search(r"-r(\d+)-", os.path.basename(path))
    return int(m.group(1)) if m else 1


def wilson(k, n):
    if n == 0:
        return None
    p = k / n
    den = 1 + Z * Z / n
    mid = (p + Z * Z / (2 * n)) / den
    half = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / den
    # 11-22: 4자리에서 6자리로. 4자리로 한 번 반올림한 뒤 표에서 %.1f 로 또 반올림하면 74.046% 가 74.1% 로 보였다(이중 반올림)
    return [round(max(0.0, mid - half), 6), round(min(1.0, mid + half), 6)]


def ratio(k, n, ci=False):
    out = {"k": k, "n": n, "rate": round(k / n, 6) if n else None}
    if ci:
        out["ci95"] = wilson(k, n)
    return out


def p90(vals):
    s = sorted(vals)
    return s[max(0, math.ceil(0.9 * len(s)) - 1)]


def metrics(rows):
    n = len(rows)

    def ok(r, key):
        return r["pred"][key] is not None and r["pred"][key] == r["truth"][key]

    item_k = sum(1 for r in rows if ok(r, "item"))
    status_k = sum(1 for r in rows if ok(r, "status"))
    risk_k = sum(1 for r in rows if ok(r, "risk"))
    full_k = sum(1 for r in rows if ok(r, "item") and ok(r, "status") and ok(r, "risk"))
    high = [r for r in rows if r["truth"]["status"] == "problem" and r["truth"]["risk"] == "high"]
    prob = [r for r in rows if r["truth"]["status"] == "problem"]
    good = [r for r in rows if r["truth"]["status"] == "ok"]
    lat = [r["latency_ms"] for r in rows if r["latency_ms"] is not None]
    img = [r["image_bytes_out"] for r in rows]
    ran = {}
    for r in rows:
        ran[r["ran_on"]] = ran.get(r["ran_on"], 0) + 1
    per_item = {}
    for code in ITEMS:
        sub = [r for r in rows if r["truth"]["item"] == code]
        if sub:
            per_item[code] = {"n": len(sub), "item_k": sum(1 for r in sub if ok(r, "item")),
                              "status_k": sum(1 for r in sub if ok(r, "status"))}
    return {
        "n": n,
        "photos": len(set(r["photo_id"] for r in rows)),
        "item_acc": ratio(item_k, n, True),
        "status_acc": ratio(status_k, n, True),
        "risk_acc": ratio(risk_k, n, True),
        "full_match": ratio(full_k, n, True),
        "high_risk_missed": ratio(sum(1 for r in high if r["pred"]["status"] != "problem"), len(high)),
        "problem_as_ok": ratio(sum(1 for r in prob if r["pred"]["status"] == "ok"), len(prob)),
        "false_alarm": ratio(sum(1 for r in good if r["pred"]["status"] == "problem"), len(good)),
        "no_verdict": ratio(sum(1 for r in rows if r["pred"]["item"] is None or r["error"] is not None), n),
        "cloud_calls": {"sum": sum(r["cloud_calls"] for r in rows),
                        "photos_with_call": sum(1 for r in rows if r["cloud_calls"] > 0)},
        "image_bytes_out": {"sum": sum(img), "median_per_photo": statistics.median(img) if img else None},
        "text_bytes_out": {"sum": sum(r["text_bytes_out"] for r in rows)},
        "latency_ms": {"count": len(lat), "median": statistics.median(lat) if lat else None,
                       "p90": p90(lat) if lat else None, "max": max(lat) if lat else None},
        "offline_complete": ratio(sum(1 for r in rows if r["offline_complete"]), n),
        "ran_on": ran,
        "per_item": per_item,
    }


def rep_brief(rows):
    m = metrics(rows)
    keep = ["n", "item_acc", "status_acc", "high_risk_missed", "problem_as_ok", "cloud_calls", "image_bytes_out",
            "latency_ms", "offline_complete"]
    out = {k: m[k] for k in keep}
    for k in ("item_acc", "status_acc"):
        out[k] = {"k": m[k]["k"], "n": m[k]["n"], "rate": m[k]["rate"]}
    return out


def preview_of(path, doc):
    rows = doc["rows"]
    stay = [r for r in rows if not any(x in ESCALATE for x in r["reasons"])]
    reasons = {}
    for r in rows:
        for x in r["reasons"]:
            if x in ESCALATE:
                reasons[x] = reasons.get(x, 0) + 1
    high_stay = [r for r in stay if r["truth"]["status"] == "problem" and r["truth"]["risk"] == "high"]
    return {
        "path": rel(path), "sha256": sha256(path), "run_id": doc["run_id"], "started": doc["started"],
        "condition": doc["condition"], "dataset": doc["dataset"], "machine": doc["machine"], "models": doc["models"],
        "note": "Routing preview, not a measurement: recorded on-device answers, cloud switched off. Shows where the "
                "router sends each photo; accuracy of cloud answers is not in it.",
        "photos": len(rows),
        "stay_on_device": ratio(len(stay), len(rows)),
        "stay_on_device_item_right": ratio(sum(1 for r in stay if r["pred"]["item"] == r["truth"]["item"]), len(stay)),
        "stay_on_device_true_high_risk_problem": len(high_stay),
        "escalate": ratio(len(rows) - len(stay), len(rows)),
        "escalate_reasons": reasons,
    }


def check_split(cond, rows, split):
    cal, test, walk = set(split.get("calibration", [])), set(split.get("test", [])), set(split.get("walk", []))
    bad = []
    for r in rows:
        pid = r["photo_id"]
        if pid in cal:
            bad.append("%s: %s is in the calibration split" % (cond, pid))
        elif r["walk"] and pid not in walk:
            bad.append("%s: %s has walk true but is not in the walk split" % (cond, pid))
        elif not r["walk"] and pid not in test:
            bad.append("%s: %s has walk false but is not in the test split" % (cond, pid))
    return bad


def aggregate(paths, split_path=None, allow_sample=False, preview_paths=()):
    files, groups = [], {}
    for p in paths:
        doc = load(p)
        if doc["sample"] and not allow_sample:
            raise BadInput("%s: sample file (use --allow-sample to include it)" % p)
        rep = rep_of(p, doc)
        files.append({"path": rel(p), "sha256": sha256(p), "run_id": doc["run_id"], "started": doc["started"],
                      "condition": doc["condition"], "dataset": doc["dataset"], "rep": rep, "rows": len(doc["rows"]),
                      "machine": doc["machine"], "models": doc["models"], "sample": doc["sample"]})
        g = groups.setdefault(doc["condition"], {}).setdefault(rep, {})
        for r in doc["rows"]:
            if r["photo_id"] in g:
                raise BadInput("%s: photo_id %s already in %s run %d" % (p, r["photo_id"], doc["condition"], rep))
            g[r["photo_id"]] = r
    split = None
    if split_path:
        try:
            with open(split_path, "r", encoding="utf-8") as f:
                split = json.load(f)
        except (OSError, ValueError) as e:
            raise BadInput("%s: cannot read split (%s)" % (split_path, e))
    warnings = []
    machines = sorted(set(json.dumps(f["machine"], sort_keys=True) for f in files))
    if len(machines) > 1:
        warnings.append("input files come from %d different machines: %s" % (len(machines), " | ".join(machines)))
    conds = {}
    viol = []
    for cond in CONDITIONS:
        if cond not in groups:
            continue
        reps = groups[cond]
        allrows = [r for rep in sorted(reps) for r in reps[rep].values()]
        if split is not None:
            viol += check_split(cond, allrows, split)
        c = {"reps": sorted(reps)}
        for set_name, walk in (("test", False), ("walk", True)):
            rows = [r for r in allrows if r["walk"] == walk]
            if not rows:
                c[set_name] = None
                continue
            m = metrics(rows)
            m["by_rep"] = {}
            for rep in sorted(reps):
                sub = [r for r in reps[rep].values() if r["walk"] == walk]
                if sub:
                    m["by_rep"][str(rep)] = rep_brief(sub)
            c[set_name] = m
        if split is not None:
            want = set(split.get("test", []))
            missing = {}
            for rep in sorted(reps):
                gone = sorted(want - set(reps[rep]))
                if gone:
                    missing[str(rep)] = gone
            c["missing_test_ids"] = {"count": sum(len(v) for v in missing.values()), "by_rep": missing}
        conds[cond] = c
    if viol:
        raise BadInput("\n".join(viol), 3)
    # A condition that does not cover the whole test split (a run stopped by a quota, 11-16) is compared with the
    # others on the same photos only: "same_photos" holds every condition's numbers on exactly those photo ids.
    for cond, c in conds.items():
        if not (c.get("missing_test_ids") or {}).get("count"):
            continue
        ids = set(r["photo_id"] for rep in groups[cond].values() for r in rep.values() if not r["walk"])
        same = {}
        for other in CONDITIONS:
            if other not in groups:
                continue
            rows = [r for rep in sorted(groups[other]) for r in groups[other][rep].values()
                    if not r["walk"] and r["photo_id"] in ids]
            if rows:
                b = rep_brief(rows)
                b["false_alarm"] = metrics(rows)["false_alarm"]
                b["runs"] = len(groups[other])
                same[other] = b
        c["same_photos"] = {"photos": len(ids), "by_condition": same}
    previews = []
    for p in preview_paths:
        doc = load(p)
        previews.append(preview_of(p, doc))
    return {
        "schema": OUT_SCHEMA,
        "made": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "inputs": [{k: v for k, v in f.items()} for f in files],
        "split": {"path": rel(split_path), "test_sha256": split.get("test_sha256") if split else None,
                  "test": len(split.get("test", [])) if split else None,
                  "walk": len(split.get("walk", [])) if split else None} if split_path else None,
        "conditions": conds,
        "not_measured": [c for c in ["device_only", "cloud_only", "router"] if c not in conds],
        "previews": previews,
        "warnings": warnings,
        "ci_note": "Wilson 95% intervals treat every judgment as independent. Repeated runs reuse the same photos, "
                   "so the real uncertainty is wider than the pooled interval.",
    }


def pct(r):
    if not r or not r["n"]:
        return "n/a"
    return "%d/%d (%.1f%%)" % (r["k"], r["n"], 100.0 * r["k"] / r["n"])


def frac(r):
    if not r or not r["n"]:
        return "n/a"
    return "%d/%d" % (r["k"], r["n"])


def cpu_text(cpu):
    """'unknown x4' (container hides the CPU model) reads as '4 vCPU (CPU model not reported)'."""
    m = re.match(r"unknown x(\d+)$", str(cpu))
    return "%s vCPU (CPU model not reported)" % m.group(1) if m else cpu


def render_md(s, listed_in="summary.json"):
    head =["Condition", "Set", "Photos", "Item accuracy", "95% CI", "Status accuracy", "High-risk missed",
            "Problem called OK", "False alarm", "Cloud calls", "Image bytes out", "Median latency (ms)",
            "Offline complete"]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for cond, c in s["conditions"].items():
        for set_name in ("test", "walk"):
            m = c.get(set_name)
            if not m:
                continue
            ci = m["item_acc"]["ci95"]
            reps = len(c["reps"])
            photos = "%d x %d runs" % (m["photos"], reps) if reps > 1 else str(m["photos"])
            med = m["latency_ms"]["median"]
            lines.append("| " + " | ".join([
                cond, set_name, photos, pct(m["item_acc"]),
                "%.1f-%.1f%%" % (100 * ci[0], 100 * ci[1]) if ci else "n/a",
                pct(m["status_acc"]), frac(m["high_risk_missed"]), frac(m["problem_as_ok"]), frac(m["false_alarm"]),
                str(m["cloud_calls"]["sum"]), str(m["image_bytes_out"]["sum"]),
                ("%d" % round(med)) if med is not None else "n/a", pct(m["offline_complete"])]) + " |")
    for cond in s["not_measured"]:
        lines.append("| " + " | ".join([cond, "test", "not measured yet"] + [""] * (len(head) - 3)) + " |")
    out = lines + [""]
    for cond, c in s["conditions"].items():
        m = c.get("test")
        if m and len(m["by_rep"]) > 1:
            out.append("Runs, %s test, item accuracy: %s." % (
                cond, ", ".join("run %s %s" % (k, frac(v["item_acc"])) for k, v in m["by_rep"].items())))
    for p in s["previews"]:
        out.append("Routing preview (%s, cloud off, recorded on-device answers, not a measurement): %s photos stayed "
                   "on the device, %s of those had the right item, %d true high-risk problems stayed on the device "
                   "without a cloud check. Escalation reasons (a photo can have several): %s." % (
                       p["condition"], frac(p["stay_on_device"]), frac(p["stay_on_device_item_right"]),
                       p["stay_on_device_true_high_risk_problem"],
                       ", ".join("%s %d" % (k, v) for k, v in sorted(p["escalate_reasons"].items())) or "none"))
    # 11-22: 같은 기계·모델 줄은 하나로 합치고, 그 줄을 쓴 조건을 모두 붙인다(전에는 첫 조건 이름만 붙었다)
    seen = {}
    for f in s["inputs"]:
        key = (json.dumps(f["machine"], sort_keys=True), json.dumps(f["models"], sort_keys=True))
        conds = seen.setdefault(key, [f, []])[1]
        if f["condition"] not in conds:
            conds.append(f["condition"])
    for f, conds in seen.values():
        mc, md = f["machine"], f["models"]
        out.append("Machine (%s): %s, %s GB RAM, %s, %s. Models: on-device %s, cloud %s / %s." % (
            ", ".join(conds), cpu_text(mc.get("cpu")), mc.get("ram_gb"), mc.get("os"), mc.get("chrome"),
            md.get("device"), md.get("cloud_light"), md.get("cloud_strong")))
    for cond, c in s["conditions"].items():
        sp = c.get("same_photos")
        if not sp:
            continue
        miss = c["missing_test_ids"]
        parts = []
        for other, b in sp["by_condition"].items():
            parts.append("%s%s item %s, status %s, high-risk missed %s, problem called OK %s, false alarm %s, "
                         "cloud calls %d, image bytes out %d" % (
                             other, " (%d runs)" % b["runs"] if b["runs"] > 1 else "", frac(b["item_acc"]),
                             frac(b["status_acc"]), frac(b["high_risk_missed"]), frac(b["problem_as_ok"]),
                             frac(b["false_alarm"]), b["cloud_calls"]["sum"], b["image_bytes_out"]["sum"]))
        out.append("Partial: %s covers %d of %d test photos (%d not run yet). On the same %d photos: %s." % (
            cond, sp["photos"], sp["photos"] + miss["count"], miss["count"], sp["photos"], "; ".join(parts)))
    out.append("All numbers are computed from the input files listed in %s." % listed_in)
    return "\n".join(out) + "\n"


def put_readme(path, block, mark="bench"):
    """README 의 <!-- MARK:start --> ... <!-- MARK:end --> 사이를 바꾼다. 11-22: 표가 둘(새 35장 bench-cc2, 옛 36장 bench)이라 이름을 받는다."""
    start, end = "<!-- %s:start -->" % mark, "<!-- %s:end -->" % mark
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    a, b = text.find(start), text.find(end)
    if a < 0 or b < a:
        raise BadInput("%s: markers %s ... %s not found" % (path, start, end))
    new = text[:a + len(start)] + "\n" + block + text[b:]
    if new != text:
        with open(path, "w", encoding="utf-8") as f:
            f.write(new)


def write(path, text):
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def main(argv):
    ap = argparse.ArgumentParser(description="Aggregate dzi-bench/1 result files.")
    ap.add_argument("files", nargs="*")
    ap.add_argument("--out")
    ap.add_argument("--md")
    ap.add_argument("--split")
    ap.add_argument("--preview", action="append", default=[])
    ap.add_argument("--readme")
    ap.add_argument("--readme-mark", default="bench", help="README block name: <!-- NAME:start --> ... <!-- NAME:end -->")
    ap.add_argument("--allow-sample", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if not a.files:
        ap.print_usage(sys.stderr)
        return 2
    try:
        if a.check:
            for p in a.files:
                load(p)
            print("check ok (%d files)" % len(a.files))
            return 0
        if not a.out:
            raise BadInput("--out is required")
        s = aggregate(a.files, a.split, a.allow_sample, a.preview)
        md = render_md(s, os.path.basename(a.out))
        write(a.out, json.dumps(s, indent=1, ensure_ascii=False) + "\n")
        if a.md:
            write(a.md, md)
        if a.readme:
            put_readme(a.readme, md, a.readme_mark)
        print("wrote %s (%s)" % (a.out, ", ".join("%s %d runs" % (k, len(v["reps"])) for k, v in s["conditions"].items())))
        return 0
    except BadInput as e:
        sys.stderr.write(str(e) + "\n")
        return e.code


# ---------------------------------------------------------------- selftest

def _row(pid, item, status, risk, p_item, p_status, p_risk, walk=False, ran_on="device", calls=0, img=0, txt=0,
         lat=1000, off=True, reasons=None, error=None):
    return {"photo_id": pid, "walk": walk, "truth": {"item": item, "status": status, "risk": risk},
            "pred": {"item": p_item, "status": p_status, "risk": p_risk}, "ran_on": ran_on, "cloud_calls": calls,
            "image_bytes_out": img, "text_bytes_out": txt, "latency_ms": lat, "offline_complete": off,
            "reasons": reasons or ["device_first"], "error": error}


def _doc(cond, rows, sample=False):
    return {"schema": SCHEMA, "sample": sample, "run_id": "t", "started": "2026-01-01T00:00:00Z", "condition": cond,
            "dataset": "public-cc", "machine": {"cpu": "x", "ram_gb": 8, "os": "y", "chrome": "z"},
            "models": {"device": "d", "cloud_light": "l", "cloud_strong": "s"}, "rows": rows}


def _fixture():
    dev = [
        _row("a", "crack", "problem", "medium", "crack", "problem", "medium", lat=1000),
        _row("b", "fire_door", "problem", "high", "fire_door", "ok", "none", lat=3000),
        _row("c", "passage", "ok", "none", "fire_door", "problem", "high", lat=2000),
        _row("d", "exit_sign", "problem", "high", None, None, None, lat=None, off=False, error="device_failed"),
        _row("e", "drain", "ok", "none", "drain", "ok", "none", lat=4000),
        _row("w1", "crack", "problem", "medium", "crack", "problem", "medium", walk=True, lat=500),
    ]
    cloud = [
        _row("a", "crack", "problem", "medium", "crack", "problem", "medium", ran_on="cloud", calls=1, img=100, txt=10,
             off=False, reasons=["mode_cloud_only"]),
        _row("b", "fire_door", "problem", "high", "fire_door", "problem", "high", ran_on="cloud", calls=1, img=300,
             txt=10, off=False, reasons=["mode_cloud_only"]),
        _row("c", "passage", "ok", "none", "passage", "ok", "none", ran_on="cloud", calls=1, img=200, txt=10, off=False,
             reasons=["mode_cloud_only"]),
        _row("d", "exit_sign", "problem", "high", "exit_sign", "problem", "high", ran_on="cloud", calls=2, img=400,
             txt=10, off=False, reasons=["mode_cloud_only"], error="first_try_429"),
    ]
    router = [
        _row("a", "crack", "problem", "medium", "crack", "problem", "medium"),
        _row("b", "fire_door", "problem", "high", "fire_door", "problem", "high", ran_on="mixed", calls=1, txt=50,
             off=False, reasons=["device_first", "high_risk"]),
        _row("c", "passage", "ok", "none", "passage", "ok", "none", ran_on="mixed", calls=2, img=700, off=False,
             reasons=["device_first", "mismatch", "second_opinion_split"]),
        _row("e", "drain", "ok", "none", "drain", "problem", "medium", reasons=["device_first"]),
        _row("w1", "crack", "problem", "medium", "crack", "problem", "medium", walk=True),
        _row("w2", "water_leak", "problem", "low", "water_leak", "problem", "low", walk=True, ran_on="mixed", calls=1,
             img=0, txt=40, off=False, reasons=["device_first", "privacy_text_only"]),
    ]
    split = {"calibration": ["k1", "k2"], "test": ["a", "b", "c", "d", "e"], "walk": ["w1", "w2"]}
    return dev, cloud, router, split


def selftest():
    fails, count = [], [0]

    def eq(name, got, want):
        count[0] += 1
        if got != want:
            fails.append("%s: got %r want %r" % (name, got, want))

    dev, cloud, router, split = _fixture()
    tmp = tempfile.mkdtemp(prefix="agg-selftest-")
    try:
        def put(name, obj):
            p = os.path.join(tmp, name)
            with open(p, "w", encoding="utf-8") as f:
                json.dump(obj, f)
            return p

        pd = put("device_only-test-r1-x.json", _doc("device_only", dev))
        pc = put("cloud_only-test-r1-x.json", _doc("cloud_only", cloud))
        pr = put("router-test-r1-x.json", _doc("router", router))
        ps = put("split.json", split)
        s = aggregate([pd, pc, pr], ps)
        d, c, r = s["conditions"]["device_only"], s["conditions"]["cloud_only"], s["conditions"]["router"]
        # hand counts, device_only test (a b c d e): item right a b e -> 3/5; status right a e -> 2/5
        eq("dev item", (d["test"]["item_acc"]["k"], d["test"]["item_acc"]["n"]), (3, 5))
        eq("dev status", d["test"]["status_acc"]["k"], 2)
        eq("dev risk", d["test"]["risk_acc"]["k"], 2)
        eq("dev full", d["test"]["full_match"]["k"], 2)
        eq("dev high missed", (d["test"]["high_risk_missed"]["k"], d["test"]["high_risk_missed"]["n"]), (2, 2))
        eq("dev problem as ok", (d["test"]["problem_as_ok"]["k"], d["test"]["problem_as_ok"]["n"]), (1, 3))
        eq("dev false alarm", (d["test"]["false_alarm"]["k"], d["test"]["false_alarm"]["n"]), (1, 2))
        eq("dev no verdict", d["test"]["no_verdict"]["k"], 1)
        eq("dev latency median", d["test"]["latency_ms"]["median"], 2500.0)
        eq("dev latency p90", d["test"]["latency_ms"]["p90"], 4000)
        eq("dev latency count", d["test"]["latency_ms"]["count"], 4)
        eq("dev offline", (d["test"]["offline_complete"]["k"], d["test"]["offline_complete"]["n"]), (4, 5))
        eq("dev walk n", d["walk"]["n"], 1)
        eq("dev ran_on", d["test"]["ran_on"], {"device": 5})
        eq("dev per_item crack", d["test"]["per_item"]["crack"], {"n": 1, "item_k": 1, "status_k": 1})
        # Wilson 3/5 by hand: p=0.6, z^2=3.841459; den=1+z^2/5=1.768292; mid=(0.6+0.384146)/den=0.556552;
        # half=1.959964*sqrt(0.048+0.038415)/den=0.325827 -> [0.2307, 0.8824]
        eq("wilson 3/5", d["test"]["item_acc"]["ci95"], [0.230724, 0.882379])
        eq("cloud item", c["test"]["item_acc"]["k"], 4)
        eq("cloud calls", (c["test"]["cloud_calls"]["sum"], c["test"]["cloud_calls"]["photos_with_call"]), (5, 4))
        eq("cloud img", (c["test"]["image_bytes_out"]["sum"], c["test"]["image_bytes_out"]["median_per_photo"]), (1000, 250.0))
        eq("cloud no verdict (error row)", c["test"]["no_verdict"]["k"], 1)
        eq("cloud walk", c["walk"], None)
        eq("router missing test ids", r["missing_test_ids"]["count"], 1)
        eq("router walk calls", r["walk"]["cloud_calls"]["sum"], 1)
        eq("router walk text bytes", r["walk"]["text_bytes_out"]["sum"], 40)
        eq("router false alarm", (r["test"]["false_alarm"]["k"], r["test"]["false_alarm"]["n"]), (1, 2))
        eq("not measured", s["not_measured"], [])
        # same photos (router misses d): device on a b c e -> item 3/4, false alarm c of c e -> 1/2; cloud has a b c
        sp = r["same_photos"]
        eq("same photos n", sp["photos"], 4)
        eq("same dev item", (sp["by_condition"]["device_only"]["item_acc"]["k"], sp["by_condition"]["device_only"]["item_acc"]["n"]), (3, 4))
        eq("same dev false alarm", (sp["by_condition"]["device_only"]["false_alarm"]["k"], sp["by_condition"]["device_only"]["false_alarm"]["n"]), (1, 2))
        eq("same cloud item", (sp["by_condition"]["cloud_only"]["item_acc"]["k"], sp["by_condition"]["cloud_only"]["item_acc"]["n"]), (3, 3))
        eq("same router item n", sp["by_condition"]["router"]["item_acc"]["n"], 4)
        eq("same md line", "Partial: router covers 4 of 5 test photos (1 not run yet)" in render_md(s), True)
        # repeated runs pool and keep by_rep
        pd2 = put("device_only-test-r2-x.json", _doc("device_only", dev[:3]))
        s2 = aggregate([pd, pd2], ps)
        d2 = s2["conditions"]["device_only"]
        eq("reps", d2["reps"], [1, 2])
        eq("pooled item", (d2["test"]["item_acc"]["k"], d2["test"]["item_acc"]["n"]), (5, 8))
        eq("by_rep 2 item", (d2["test"]["by_rep"]["2"]["item_acc"]["k"], d2["test"]["by_rep"]["2"]["item_acc"]["n"]), (2, 3))
        eq("not measured 2", s2["not_measured"], ["cloud_only", "router"])
        # preview block
        s3 = aggregate([pd], ps, preview_paths=[pr])
        pv = s3["previews"][0]
        eq("preview stay", (pv["stay_on_device"]["k"], pv["stay_on_device"]["n"]), (3, 6))
        eq("preview stay right", pv["stay_on_device_item_right"]["k"], 3)
        eq("preview reasons", pv["escalate_reasons"], {"high_risk": 1, "mismatch": 1, "privacy_text_only": 1})
        # rejections
        def code_of(fn):
            try:
                fn()
            except BadInput as e:
                return e.code
            return 0
        bad_enum = put("bad1.json", _doc("device_only", [dict(dev[0], ran_on="phone")]))
        eq("reject enum", code_of(lambda: aggregate([bad_enum])), 2)
        bad_truth = dict(dev[0])
        bad_truth["truth"] = {"item": "crack", "status": "ok", "risk": "high"}
        eq("reject truth ok risk high", code_of(lambda: aggregate([put("bad2.json", _doc("device_only", [bad_truth]))])), 2)
        eq("reject duplicate", code_of(lambda: aggregate([put("bad3.json", _doc("device_only", [dev[0], dev[0]]))])), 2)
        eq("reject same run overlap", code_of(lambda: aggregate([pd, put("device_only-test-r1-y.json", _doc("device_only", dev[:1]))])), 2)
        cal = dict(dev[0], photo_id="k1")
        eq("reject calibration id", code_of(lambda: aggregate([put("bad4.json", _doc("device_only", [cal]))], ps)), 3)
        samp = put("sample.json", _doc("device_only", dev[:2], sample=True))
        eq("reject sample", code_of(lambda: aggregate([samp])), 2)
        eq("allow sample", code_of(lambda: aggregate([samp], allow_sample=True)), 0)
        # full command path
        out, mdp, readme = os.path.join(tmp, "o", "s.json"), os.path.join(tmp, "o", "s.md"), os.path.join(tmp, "R.md")
        with open(readme, "w", encoding="utf-8") as f:
            f.write("# t\n%s\nold\n%s\ntail\n" % (MARK_START, MARK_END))
        eq("main exit", main([pd, pc, pr, "--out", out, "--md", mdp, "--split", ps, "--readme", readme]), 0)
        with open(out, encoding="utf-8") as f:
            eq("json loads", json.load(f)["schema"], OUT_SCHEMA)
        with open(mdp, encoding="utf-8") as f:
            md = f.read()
        eq("md em dash", md.count("\u2014"), 0)
        eq("md row", "| device_only | test | 5 | 3/5 (60.0%) | 23.1-88.2% |" in md, True)
        eq("cpu text", (cpu_text("unknown x4"), cpu_text("Apple M3 x8")), ("4 vCPU (CPU model not reported)", "Apple M3 x8"))
        with open(readme, encoding="utf-8") as f:
            rd = f.read()
        eq("readme block", rd.count(MARK_START) == 1 and "old" not in rd and md in rd and rd.endswith("tail\n"), True)
        eq("main check", main(["--check", pd]), 0)
        eq("main bad", main([bad_enum, "--out", out]), 2)
    finally:
        for root, dirs, files in os.walk(tmp, topdown=False):
            for n in files:
                os.remove(os.path.join(root, n))
            for n in dirs:
                os.rmdir(os.path.join(root, n))
        os.rmdir(tmp)
    if fails:
        print("selftest FAILED (%d of %d checks)" % (len(fails), count[0]))
        for x in fails:
            print("  " + x)
        return 1
    print("selftest ok (%d checks)" % count[0])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
