#!/usr/bin/env python3
"""강한 모델 실패 경로 규칙(11-20)의 세부를 보정 반 20장만으로 정할 때 쓴 집계. spec/fb-router-fix-1120.md 2절.

python3 -I spike/router-cal/strong-fail-cal.py [저장소 루트]

읽는 것(시험 반 결과 파일은 읽지 않는다. split.json 은 calibration 목록만 쓴다):
  field/public-cc/split.json(calibration), field/public-cc/labels.json(보정 반 id 줄만), app/src/router/thresholds.json,
  bench/records/device-cal-public-cc-20261112-0020.json(기기 a·b), bench/results/fb11-cloud-smoke/cloud_only-calibration-r1-20261116-1534.json(가벼운 모델 5장)
기기 판정 D 는 지시문 a, 위험도는 항목에서(self_check.ts normalize). 승급 여부는 self_check.ts 순서를 그대로 따른다(privacy 는 승급 여부와 무관해 뺌).
"""
import json
import sys

R = sys.argv[1] if len(sys.argv) > 1 else '.'


def load(p):
    with open(R + '/' + p, encoding='utf-8') as f:
        return json.load(f)


cal_ids = [c if isinstance(c, str) else c['id'] for c in load('field/public-cc/split.json')['calibration']]
labels = {r['id']: r for r in load('field/public-cc/labels.json')['rows'] if r['id'] in set(cal_ids)}
th = load('app/src/router/thresholds.json')
risk = th['risk_map']
dev = load('bench/records/device-cal-public-cc-20261112-0020.json')['photos']
cloud = {r['photo_id']: r['pred'] for r in load('bench/results/fb11-cloud-smoke/cloud_only-calibration-r1-20261116-1534.json')['rows']}
assert len(cal_ids) == 20 and set(labels) == set(cal_ids) and set(cloud) <= set(cal_ids)


def norm(v):
    return {'item': v['item'], 'status': v['status'], 'risk': risk[v['item']] if v['status'] == 'problem' else 'none'}


def parse(x):
    if not x or x.get('error'):
        return None
    try:
        return json.loads(x['raw'])
    except ValueError:
        return None


rows = []
for pid in cal_ids:
    lab = labels[pid]
    st = 'problem' if lab['status'] == '문제' else 'ok'
    truth = {'item': lab['item_code'], 'status': st, 'risk': risk[lab['item_code']] if st == 'problem' else 'none'}
    d = norm(parse(dev[pid]['a']))
    b = parse(dev[pid]['b'])
    reasons = []
    if d['risk'] == 'high':
        reasons.append('high_risk')
    if th['items'][d['item']]['escalate']:
        reasons.append('low_item_accuracy')
    if not reasons:
        bn = norm(b) if b else None
        if not bn or bn['item'] != d['item'] or bn['risk'] != d['risk']:
            reasons.append('mismatch')
    c = cloud.get(pid)
    split = c is not None and (c['item'] != d['item'] or c['risk'] != d['risk'])
    rows.append({'id': pid, 'truth': truth, 'D': d, 'escalated': bool(reasons), 'reasons': reasons, 'C': c, 'C_D_split': split})


def group(sub):
    return {'n': len(sub), 'truth_problem': sum(r['truth']['status'] == 'problem' for r in sub),
            'false_alarm': sum(r['truth']['status'] == 'ok' for r in sub),
            'truth_high_problem': sum(r['truth']['status'] == 'problem' and r['truth']['risk'] == 'high' for r in sub),
            'D_item_right': sum(r['truth']['item'] == r['D']['item'] for r in sub), 'ids': [r['id'] for r in sub]}


esc = [r for r in rows if r['escalated']]
out = {
    'photos': len(rows), 'escalated': len(esc), 'stay_on_device': len(rows) - len(esc),
    'device_item_right_all': sum(r['truth']['item'] == r['D']['item'] for r in rows),
    'escalated_D_problem_by_risk': {lv: group([r for r in esc if r['D']['status'] == 'problem' and r['D']['risk'] == lv])
                                    for lv in ('high', 'medium', 'low')},
    'truth_high_problem': [{'id': r['id'], 'D': r['D'], 'escalated': r['escalated']} for r in rows
                           if r['truth']['status'] == 'problem' and r['truth']['risk'] == 'high'],
    'cloud_light_records': {
        'n': len(cloud),
        'item_right': sum(r['C']['item'] == r['truth']['item'] for r in rows if r['C']),
        'status_right': sum(r['C']['status'] == r['truth']['status'] for r in rows if r['C']),
        'C_D_split_escalated': [{'id': r['id'], 'D': r['D'], 'C': r['C'], 'truth': r['truth']} for r in rows
                                if r['C'] and r['C_D_split'] and r['escalated']],
    },
    'strong_model_records': 0,
}
print(json.dumps(out, ensure_ascii=False, indent=1))
