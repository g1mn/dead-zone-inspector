"""FB09 라우터 보정용 사진 묶음 만들기(측정 도구, 제품 코드 아님).

field/<dataset>/split.json 의 보정 반(calibration)만 골라 probe.mjs 가 읽는 manifest.json 꼴로 묶는다.
사진은 하드 링크(디스크를 더 쓰지 않음)라 원본과 바이트가 같다. 시험 반은 한 장도 넣지 않는다.

사용(python3 -I, 저장소 밖에서 절대 경로로):
  python3 -I /Users/g1mn/work/firebase-2026/spike/router-cal/make-cal-set.py \
      --dataset-dir /Users/g1mn/work/firebase-2026/field/public-cc \
      --out /Users/g1mn/work/firebase-2026/spike/router-cal/sets/public-cc-cal
  --selftest  가짜 묶음으로 시험 반 섞임 거부·해시 대조를 확인
  FB11 덧붙임(11-12): --split test --allow-test 를 둘 다 줄 때만 시험 반 묶음을 만든다(FB11 기기 기록용, 결과 파일은 test-set.json).
  보정 반 동작은 그대로다.

만드는 것: <out>/manifest.json(probe 꼴: id·file·cat·sha256·label{item,status}·라이선스), <out>/<id>.jpg(하드 링크),
<out>/cal-set.json(보정 반 목록, split test_sha256 재계산, 시험 반 교집합 0, 만든 시각)
"""

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import time

ITEM_CODES = ["water_leak", "crack", "passage", "fire_door", "extinguisher_access", "exit_sign", "drain", "extinguisher_gauge"]
STATUS = {"문제": "problem", "정상": "ok"}


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def build(dataset_dir, out, split_name="calibration", allow_test=False):
    if split_name not in ("calibration", "test"):
        raise SystemExit(f"--split calibration|test: {split_name}")
    if split_name == "test" and not allow_test:
        raise SystemExit("시험 반 묶음은 봉인: FB11 에서만 --allow-test 와 같이")
    split = load(os.path.join(dataset_dir, "split.json"))
    labels = {r["id"]: r for r in load(os.path.join(dataset_dir, "labels.json"))["rows"]}
    man = {r["id"]: r for r in load(os.path.join(dataset_dir, "manifest.json"))["rows"]}
    cal, test = list(split["calibration"]), list(split["test"])
    pick = cal if split_name == "calibration" else test
    test_hash = hashlib.sha256("\n".join(sorted(test)).encode()).hexdigest()
    if test_hash != split.get("test_sha256"):
        raise SystemExit("시험 반 목록이 split.json test_sha256 과 다르다. 멈춤")
    overlap = sorted(set(cal) & set(test))
    if overlap:
        raise SystemExit(f"보정 반과 시험 반이 겹친다: {overlap}. 멈춤")
    os.makedirs(out, exist_ok=True)
    rows = []
    for pid in pick:
        lab, m = labels[pid], man[pid]
        if lab["item_code"] not in ITEM_CODES or lab["status"] not in STATUS:
            raise SystemExit(f"라벨 값이 이상하다: {pid}")
        src = os.path.join(dataset_dir, m["file"])
        sha = sha256_file(src)
        if sha != m["sha256"]:
            raise SystemExit(f"sha256 다름: {pid}")
        dst = os.path.join(out, pid + ".jpg")
        if os.path.exists(dst):
            os.remove(dst)
        try:
            os.link(src, dst)
            how = "hardlink"
        except OSError:
            shutil.copyfile(src, dst)
            how = "copy"
        rows.append({
            "id": pid, "file": pid + ".jpg", "cat": lab["item_code"], "sha256": sha, "link": how,
            "label": {"item": lab["item_code"], "status": STATUS[lab["status"]], "ko": lab["item"],
                      "by": lab.get("label_source"), "privacy": lab.get("privacy", [])},
            "license": m.get("license"), "license_raw": m.get("license_raw"), "author": m.get("author"),
            "source_url": m.get("source_url"),
        })
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
    rec = {
        "made_by": "spike/router-cal/make-cal-set.py (FB09)" if split_name == "calibration" else "spike/router-cal/make-cal-set.py --split test --allow-test (FB11)",
        "made_at": time.strftime("%Y-%m-%d %H:%M:%S KST", time.localtime()),
        "dataset": split.get("dataset"), "dataset_dir": dataset_dir, "split_seed": split.get("seed"),
        "split_generated": split.get("generated"), "test_sha256_recomputed": test_hash, "test_sha256_ok": True,
        split_name: pick, "n": len(pick), "overlap_with_test": 0,
        "sealed_note": ("시험 반 사진은 이 묶음에 없다. 라우터 임계는 이 묶음 결과로만 정한다" if split_name == "calibration"
                        else "FB11 시험 반 묶음. 기기 기록(측정)에만 쓴다. 이 결과로 임계·지시문을 고치지 않는다(고치면 FB11 을 다시 잰다)"),
    }
    if split_name == "test":
        rec["overlap_with_test"] = None
        rec["overlap_with_calibration"] = len(overlap)
    with open(os.path.join(out, "cal-set.json" if split_name == "calibration" else "test-set.json"), "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    return rec


def selftest():
    d = tempfile.mkdtemp(prefix="calset-")
    try:
        ds = os.path.join(d, "ds")
        os.makedirs(os.path.join(ds, "images"))
        rows_m, rows_l = [], []
        for i, (item, st) in enumerate([("crack", "문제"), ("drain", "정상"), ("passage", "문제")]):
            pid = f"p{i}"
            p = os.path.join(ds, "images", pid + ".jpg")
            with open(p, "wb") as f:
                f.write(b"\xff\xd8fake" + bytes([i]))
            rows_m.append({"id": pid, "file": f"images/{pid}.jpg", "sha256": sha256_file(p)})
            rows_l.append({"id": pid, "item": "x", "item_code": item, "status": st})
        test = ["p2"]
        spl = {"dataset": "fake", "seed": 1, "calibration": ["p0", "p1"], "test": test,
               "test_sha256": hashlib.sha256("\n".join(sorted(test)).encode()).hexdigest()}
        for name, obj in (("manifest.json", {"rows": rows_m}), ("labels.json", {"rows": rows_l}), ("split.json", spl)):
            with open(os.path.join(ds, name), "w") as f:
                json.dump(obj, f)
        rec = build(ds, os.path.join(d, "out"))
        man = load(os.path.join(d, "out", "manifest.json"))
        assert rec["n"] == 2 and [r["id"] for r in man] == ["p0", "p1"], "보정 반만"
        assert man[1]["label"] == {**man[1]["label"], "item": "drain", "status": "ok"}, "상태 변환"
        assert all(r["sha256"] == sha256_file(os.path.join(d, "out", r["file"])) for r in man), "해시"
        # 시험 반이 섞이면 거부
        spl["calibration"] = ["p0", "p2"]
        with open(os.path.join(ds, "split.json"), "w") as f:
            json.dump(spl, f)
        try:
            build(ds, os.path.join(d, "out2"))
            raise AssertionError("겹침을 못 잡음")
        except SystemExit as e:
            assert "겹친다" in str(e)
        # 시험 반 목록이 바뀌면 거부
        spl["calibration"], spl["test"] = ["p0"], ["p1", "p2"]
        with open(os.path.join(ds, "split.json"), "w") as f:
            json.dump(spl, f)
        try:
            build(ds, os.path.join(d, "out3"))
            raise AssertionError("해시 변경을 못 잡음")
        except SystemExit as e:
            assert "test_sha256" in str(e)
        print("selftest 통과(보정 반만, 상태 변환, 해시, 겹침 거부, 시험 반 해시 거부)")
    finally:
        shutil.rmtree(d)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset-dir")
    ap.add_argument("--out")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--split", default="calibration")
    ap.add_argument("--allow-test", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    if not a.dataset_dir or not a.out:
        ap.error("--dataset-dir 와 --out 이 필요하다")
    rec = build(os.path.abspath(a.dataset_dir), os.path.abspath(a.out), a.split, a.allow_test)
    print(json.dumps({"out": a.out, "split": a.split, "n": rec["n"], "overlap_with_test": rec["overlap_with_test"],
                      "overlap_with_calibration": rec.get("overlap_with_calibration")}, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
