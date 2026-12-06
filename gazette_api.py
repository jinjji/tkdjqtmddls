#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""전자관보 목록 수집기 (Python 3.9+, 외부 패키지 불필요).
공식 명세: https://www.data.go.kr/data/15109157/openapi.do
실행: python gazette_api.py --start 20260101 --end 20261124
연결 테스트: python gazette_api.py --test
인증키: DATA_GO_KR_SERVICE_KEY 환경변수 또는 실행 시 비공개 입력.
API 키가 포함된 URL은 출력하거나 저장하지 않는다.
"""
import argparse
import csv
import getpass
import json
import os
import re
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlencode
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

API_URL = 'https://apis.data.go.kr/1741000/ApiTotalService/getApiTotalList'
FIELDS = ['cntntSeqNo', 'hopePblictDt', 'pblcnInstNm', 'cntntSj',
          'pdfFilePath', 'basisLawNm', 'cmplatSeNm']


def parse_date(value):
    try:
        return datetime.strptime(value.replace('-', '').replace('.', ''), '%Y%m%d').strftime('%Y%m%d')
    except ValueError:
        raise argparse.ArgumentTypeError('날짜는 YYYYMMDD 형식으로 입력하세요.') from None


def request_page(key, start, end, page=1, size=300, agency='국토교통부', search=''):
    params = {'serviceKey': unquote(key.strip()), 'pageNo': page,
              'pageSize': size, 'reqFrom': start, 'reqTo': end, 'type': 1}
    if agency:
        params['pblcnSearch'] = agency
    if search:
        params['search'] = search
    url = os.getenv('GAZETTE_API_URL', API_URL).rstrip('/') + '?' + urlencode(params)
    for attempt in range(4):
        try:
            with urlopen(Request(url, headers={'Accept': 'application/json'}), timeout=60) as res:
                raw = res.read().decode('utf-8-sig')
            break
        except HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == 3:
                raise RuntimeError(f'HTTP {e.code}: 인증키, 활용 승인 또는 API 서버 상태를 확인하세요.') from None
        except (URLError, TimeoutError):
            if attempt == 3:
                raise RuntimeError('API 연결 실패: 네트워크 또는 외부 API 접속 제한을 확인하세요.') from None
        time.sleep(2 ** attempt)
    return parse_response(raw)


def parse_response(raw):
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        # API 게이트웨이가 인증 실패 등을 XML로 반환하는 경우도 처리한다.
        try:
            root = ET.fromstring(raw)
        except ET.ParseError:
            raise RuntimeError('JSON/XML 응답이 아닙니다. API URL과 접속 제한을 확인하세요.') from None
        for node in root.iter():
            node.tag = node.tag.split('}')[-1]
        code = root.findtext('.//resultCode') or root.findtext('.//returnReasonCode')
        if code and code not in ('0', '00', '0000', '200'):
            raise RuntimeError(f'API 오류 코드: {code}')
        total = root.findtext('.//totalCount')
        items = [{c.tag: c.text or '' for c in node} for node in root.findall('.//item')]
        if not items:
            items = [{c.tag: c.text or '' for c in node} for node in root.findall('.//items') if node.find('cntntSj') is not None]
        if total is None:
            raise RuntimeError('XML 응답에 totalCount가 없습니다.')
        return int(total), items
    if not isinstance(data, dict):
        raise RuntimeError('예상하지 못한 JSON 응답 구조입니다.')
    envelope = data.get('response', data)
    if not isinstance(envelope, dict):
        raise RuntimeError('response 구조 오류')
    header = envelope.get('header', {}) or {}
    body = envelope.get('body', envelope)
    if not isinstance(body, dict):
        raise RuntimeError('body 구조 오류')
    for node in (data, envelope, header, body):
        code = node.get('resultCode', node.get('returnReasonCode'))
        if code is not None and str(code) not in ('0', '00', '0000', '200'):
            raise RuntimeError(f'API 오류 코드: {code}')
    if 'totalCount' not in body:
        raise RuntimeError('응답에 totalCount가 없습니다. API 응답 형식을 확인하세요.')
    total = int(body['totalCount'])
    items = body.get('items', [])
    if isinstance(items, dict):
        items = items.get('item', items.get('items', items))
    if isinstance(items, dict):
        items = [items] if items else []
    if items is None or items == '':
        items = []
    if not isinstance(items, list) or not all(isinstance(row, dict) for row in items):
        raise RuntimeError('items 구조 오류')
    return total, items


def collect(key, start, end, size, agency, search):
    rows, seen = [], set()
    expected, page, received = None, 1, 0
    while True:
        total, batch = request_page(key, start, end, page, size, agency, search)
        if expected is None:
            expected = total
        elif total != expected:
            raise RuntimeError(f'수집 중 totalCount 변경: {expected} -> {total}. 다시 실행하세요.')
        received += len(batch)
        added = 0
        for row in batch:
            # 원본의 모든 필드를 유지하고 완전히 동일한 행만 중복 제거한다.
            identity = json.dumps(row, ensure_ascii=False, sort_keys=True)
            if identity not in seen:
                seen.add(identity)
                rows.append(row)
                added += 1
        print(f'페이지 {page}: {received}/{expected}건 (고유 {len(rows)}건)')
        if received >= expected:
            if received != expected:
                raise RuntimeError('수집 건수가 totalCount를 초과했습니다.')
            break
        if not batch or added == 0:
            raise RuntimeError('페이지 반복 또는 응답 누락으로 전체 수집을 완료하지 못했습니다.')
        page += 1
        time.sleep(0.3)
    if len(rows) != expected:
        print(f'주의: API 총건수 {expected}, 중복 제거 후 {len(rows)}건', file=sys.stderr)
    return rows


def is_approval(row):
    title = re.sub(r'\s+', '', str(row.get('cntntSj') or ''))
    # 넓게 후보를 선별한다. 지구·블록 매칭이나 승인차수 산정은 별도 단계다.
    return bool(re.search(r'사업계획.{0,25}(승인|변경|취소|정정)|사업승인|변경승인', title))


def save(rows, path):
    path.mkdir(parents=True, exist_ok=True)
    for name, subset in [('gazette_all', rows), ('gazette_approval_candidates', [r for r in rows if is_approval(r)])]:
        (path / f'{name}.json').write_text(json.dumps(subset, ensure_ascii=False, indent=2), encoding='utf-8')
        fields = list(dict.fromkeys(FIELDS + [k for r in subset for k in r]))
        with (path / f'{name}.csv').open('w', encoding='utf-8-sig', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            for row in subset:
                writer.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v for k, v in row.items()})
        print(f'{name}: {len(subset)}건 (JSON/CSV)')


def main():
    parser = argparse.ArgumentParser(description='전자관보 API 연결 확인 및 목록 수집')
    parser.add_argument('--start', type=parse_date, default=(date.today()-timedelta(days=7)).strftime('%Y%m%d'))
    parser.add_argument('--end', type=parse_date, default=date.today().strftime('%Y%m%d'))
    parser.add_argument('--agency', default='국토교통부', help='전체 기관은 --agency ""')
    parser.add_argument('--search', default='', help='API 제목 검색어 (기본값: 전체 제목)')
    parser.add_argument('--page-size', type=int, default=300)
    parser.add_argument('--output', type=Path, default=Path('gazette_output'))
    parser.add_argument('--test', action='store_true', help='1페이지 10건만 요청하고 응답 확인')
    args = parser.parse_args()
    if args.start > args.end or args.page_size < 1:
        parser.error('조회기간 또는 page-size를 확인하세요.')
    key = os.getenv('DATA_GO_KR_SERVICE_KEY') or getpass.getpass('공공데이터포털 인증키(Decoding): ')
    if not key.strip():
        parser.error('인증키가 필요합니다.')
    try:
        if args.test:
            total, rows = request_page(key, args.start, args.end, 1, 10, args.agency, args.search)
            print(f'API 연결 성공: totalCount={total}, 반환 {len(rows)}건')
            print(json.dumps(rows, ensure_ascii=False, indent=2))
        else:
            rows = collect(key, args.start, args.end, args.page_size, args.agency, args.search)
            save(rows, args.output)
    except (RuntimeError, ValueError, OSError) as e:
        print(f'실패: {e}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
