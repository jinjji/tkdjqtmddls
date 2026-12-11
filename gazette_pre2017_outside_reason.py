"""번호 없는 범위 밖 선행 고시 행에 2005~2016 본문 검색 결과를 사유로 덧붙인다(사용자 결정 2026-12-11: 현재 결과로 마감).

입력: workflow/pre2017/body_search_2005_2016.csv (행별 본문 검색 후보 수와 내려받아 대조한 수)
모든 레이어 JSON의 같은 (지구, content_id, target_index) 기록에 적는다. 다시 실행해도 결과가 같다.
"""
import csv
import glob
import json
import re
from collections import Counter

from gazette_merge import W

MARK = "본문 검색(2005~2016 사업계획 고시 2,342건):"
SCOPE = "pre2017/body_search_2005_2016.csv"


def key(s):
    m = re.search(r"\d{4}-\d+", s or "")
    return m.group(0) if m else s


def sentence(hit, row):
    if hit is None:
        return f"{MARK} 이번에 추가한 다블록 선행 고시 행이라 그보다 앞선 선행은 검색하지 않음. 범위 밖으로 마감."
    n, d = int(hit["hits"]), int(hit["downloaded"])
    if n == 0:
        why = "해당 지구·블록이 나온 고시를 찾지 못함"
    elif n > 12 or d == 0:
        why = f"후보 {n}건으로 많아 원문 값 대조는 하지 않음"
    elif d < n:
        why = f"후보 {n}건 중 {d}건을 내려받아 대조했으나 변경 전 값과 일치하는 블록 줄 없음"
    else:
        why = f"후보 {n}건을 모두 내려받아 대조했으나 변경 전 값과 일치하는 블록 줄 없음"
    return f"{MARK} {why}. 범위 밖으로 마감({SCOPE})."


def main():
    hits = {(r["district"], r["block"], r["notice_key"]): r
            for r in csv.DictReader(open(W / SCOPE, encoding="utf-8-sig"))}
    rows = [r for r in csv.DictReader(open(W / "approval_links_all.csv", encoding="utf-8-sig"))
            if r["status"] == "범위 밖 선행 고시" and not r["cited_notice_no"]]
    want, cat = {}, Counter()
    for r in rows:
        h = hits.get((r["district"], r["block"], key(r["notice_no"])))
        s = sentence(h, r)
        cat["추가 행" if h is None else ("결과 없음" if int(h["hits"]) == 0 else "대조/후보")] += 1
        want[(r["district"], r["content_id"], int(r["target_index"]))] = s
    n = 0
    seen = set()
    for p in glob.glob(str(W) + "/approval-link*/*.json"):
        if "/approval-link-cards/" in p or "/approval-link-batches/" in p:
            continue
        try:
            d = json.load(open(p, encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(d, dict) or "records" not in d:
            continue
        ch = False
        for r in d["records"]:
            k = (d["district"], r["content_id"], r["target_index"])
            if k not in want or r.get("status") != "범위 밖 선행 고시":
                continue
            seen.add(k)
            old = r.get("reason") or ""
            base = old.split(" " + MARK)[0].split(MARK)[0].rstrip()
            new = (base + " " + want[k]).strip()
            if new != old:
                r["reason"] = new
                ch = True
                n += 1
        if ch:
            json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    missing = set(want) - seen
    print({k: v for k, v in cat.items() if v}, "대상", len(want), "갱신", n, "레이어에 없음", len(missing))
    if missing:
        raise SystemExit(sorted(missing)[:5])


if __name__ == "__main__":
    main()
