"""Merge PDF-extracted facts and change-cost comparisons into the web data."""
import csv
import json
import sys
from pathlib import Path

HISTORY = Path('.baze-files/outputs/pdf_extract')


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def cost_records(name):
    base = HISTORY / name
    notices = read_csv(base / 'pdf_notices.csv')
    change_notices = {
        (n['블록명'], n['고시일'], n['고시번호']): n
        for n in notices if n['승인유형'] in ('변경승인', '경미한 변경')
    }
    facts = {}
    for fact in read_csv(base / 'pdf_facts.csv'):
        if fact['시점'] not in ('기정', '변경'):
            continue
        key = (fact['블록명'], fact['고시일'], fact['고시번호'])
        facts.setdefault(key, {})[fact['시점']] = fact

    result = []
    for key, pair in facts.items():
        notice = change_notices.get(key)
        before = pair.get('기정', {}).get('사업비', '')
        after = pair.get('변경', {}).get('사업비', '')
        if not notice or not before or not after:
            continue
        before, after = round(float(before)), round(float(after))
        result.append({
            'id': f'{name}|{key[0]}|{key[1]}|{key[2]}',
            'district': name,
            'block': key[0],
            'date': key[1],
            'approvalType': notice['승인유형'],
            'notice': key[2],
            'before': before,
            'after': after,
            'delta': after - before,
            'review': '추출 판정 오류 포함 · 원문 확인 필요' if notice['판정'] == '오류' else 'PDF 글자층 추출 · 원문 대조 전',
        })
    return result


D = json.loads(Path('src/data/districts.json').read_text(encoding='utf-8'))
all_costs = json.loads(Path('src/data/project_costs.json').read_text(encoding='utf-8')) if Path('src/data/project_costs.json').exists() else {'unit': '천원', 'records': []}
for name in sys.argv[1:]:
    base = HISTORY / name
    facts = {(f['블록명'], f['고시번호'].replace('국토교통부고시 ', '')): f for f in read_csv(base / 'pdf_facts.csv') if f['시점'] != '기정'}
    bad = {}
    for check in read_csv(base / 'pdf_checks.csv'):
        if check['결과'] == '오류':
            key = (check['블록명'], check['고시번호'].replace('국토교통부고시 ', ''))
            bad.setdefault(key, []).append(check['항목'])
    for district in D['districts']:
        if district['district'] != name:
            continue
        for block in district['blocks']:
            for row in block['rows']:
                key = (block['block'], row['no'])
                fact = facts.get(key)
                if fact:
                    row['end'] = fact['종료년월'] or None
                    row['units'] = int(float(fact['세대수'])) if fact['세대수'] else None
                    row['kind'] = fact['유형'] or None
                if key in bad:
                    row['err'] = '기정 불일치: ' + ', '.join(bad[key])
    all_costs['records'] = [r for r in all_costs['records'] if r['district'] != name]
    all_costs['records'].extend(cost_records(name))

all_costs['records'].sort(key=lambda r: (r['district'], r['date'], r['block'], r['notice']))
Path('src/data/districts.json').write_text(json.dumps(D, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
Path('src/data/project_costs.json').write_text(json.dumps(all_costs, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
