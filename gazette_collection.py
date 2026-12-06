"""Collect real gazette rows and classify public-housing approvals by title."""
import csv
import json
import os
import re
import unicodedata
from collections import Counter
from pathlib import Path

from gazette_api import request_page


def collect_notices(key, start, end, agency='국토교통부', page_size=100):
    if page_size < 1:
        raise ValueError('페이지 크기는 1 이상이어야 합니다.')
    expected, received, page, duplicates = None, 0, 1, 0
    rows = {}
    while True:
        total, batch = request_page(key, start, end, page, page_size, agency)
        if expected is not None and total != expected:
            raise RuntimeError('조회 중 전체 건수가 변경됐습니다.')
        expected = total
        received += len(batch)
        if received > expected or (not batch and received < expected):
            raise RuntimeError('페이지 수집 건수가 API 전체 건수와 일치하지 않습니다.')
        added = 0
        for row in batch:
            identity = str(row.get('cntntSeqNo') or '').strip()
            if not identity:
                raise RuntimeError('콘텐츠 번호가 없는 행이 있습니다.')
            if identity in rows:
                duplicates += 1
                if rows[identity] != row:
                    raise RuntimeError('동일 콘텐츠 번호의 원본 내용이 서로 다릅니다.')
            else:
                rows[identity] = row
                added += 1
        if received == expected:
            return list(rows.values()), {'api_total': expected, 'received': received,
                                         'unique': len(rows), 'duplicates': duplicates, 'pages': page}
        if not added:
            raise RuntimeError('새로운 행 없이 페이지가 반복됐습니다.')
        page += 1


TYPES = ('최초승인', '변경승인', '경미한 변경', '승인취소', '정정고시')


def classify_notice(title):
    normalized = unicodedata.normalize('NFKC', title or '')
    compact = ''.join(ch for ch in normalized if ch.isalnum())
    plan = bool(re.search(r'사업(?:시행)?계획', compact))
    housing = bool(re.search(r'공공주택|공공임대|국민임대|영구임대|행복주택', compact))
    approval = bool(re.search(r'승인|경미한변경|경미한사항변경|정정|취소', compact))
    if re.search(r'입법예고|행정예고|일부개정령|전부개정령', compact):
        return '제외', '법령·기준의 개정 또는 예고'
    if not plan:
        if housing and re.search(r'건설.*승인|사업승인', compact):
            return '검토', '주택 사업승인 표현이 있으나 사업계획 여부가 불명확'
        return '제외', '사업계획 승인 관련 표현 없음'
    if not approval:
        return ('검토', '공공주택 사업계획의 처리 유형이 불명확') if housing else ('제외', '승인 관련 표현 없음')
    if not housing or not re.search(r'사업계획', compact):
        return '검토', '공공주택 건설사업계획인지 제목만으로 확인하기 어려움'
    if '정정' in compact or '오류정정' in compact:
        return '정정고시', '공공주택 사업계획 관련 정정 표현'
    if re.search(r'승인.{0,12}취소|취소.{0,8}승인', compact):
        return '승인취소', '사업계획 승인 취소 표현'
    if re.search(r'경미한.{0,6}변경|변경.{0,6}경미', compact):
        return '경미한 변경', '사업계획의 경미한 변경 표현'
    if re.search(r'사업계획(?:의)?(?:변경승인|승인변경)', compact):
        return '변경승인', '사업계획 변경승인 표현'
    if re.search(r'사업계획(?:의)?승인', compact) and not re.search(r'취소|변경|철회|폐지', compact):
        return '최초승인', '제목에 사업계획 승인 표시, 변경·취소 표현 없음'
    return '검토', '관련 표현이 있으나 승인 유형이 불명확'


def filter_notices(rows):
    filtered, review, excluded = [], [], []
    for row in rows:
        category, reason = classify_notice(row.get('cntntSj'))
        destination = review if category == '검토' else excluded if category == '제외' else filtered
        destination.append({**row, '선별유형': category, '선별사유': reason})
    return filtered, review, excluded


def write_csv(path, rows, fields):
    with path.open('w', encoding='utf-8-sig', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v
                             for k, v in row.items()})


def main():
    key = os.environ.get('DATA_GO_KR_SERVICE_KEY', '').strip()
    if not key:
        raise SystemExit('DATA_GO_KR_SERVICE_KEY가 등록되지 않았습니다.')
    start, end = '20261101', '20261124'
    probes = [(size, *request_page(key, start, end, 1, size)) for size in (10, 100, 300)]
    rows, stats = collect_notices(key, start, end)
    if any(total != stats['api_total'] for _, total, _ in probes):
        raise RuntimeError('페이지 크기 검증과 본 수집의 전체 건수가 다릅니다.')
    filtered, review, excluded = filter_notices(rows)
    folder = Path('.baze-files/outputs')
    folder.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(k for row in rows for k in row))
    (folder / 'gazette_raw.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
    write_csv(folder / 'gazette_raw.csv', rows, fields)
    for filename, batch in [('gazette_filtered.csv', filtered), ('gazette_review.csv', review)]:
        write_csv(folder / filename, batch, [*fields, '선별유형', '선별사유'])
    counts = Counter(row['선별유형'] for row in filtered)
    print(stats, {size: len(batch) for size, _, batch in probes})
    print({kind: counts[kind] for kind in TYPES}, '검토', len(review), '제외', len(excluded))
    for row in filtered + review:
        print(row['선별유형'], row['cntntSj'])


if __name__ == '__main__':
    main()
