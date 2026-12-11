"""승인 이력 연결 결과를 웹 화면용 JSON으로 내보낸다.

입력: 지구별 사업 대상 묶음(load_groups), 레이어 병합 결과(merged_records), approval_links_all.csv(집계 대조용),
      사업기간 종료월(workflow/project_end.csv, gazette_project_end.py가 원문에서 읽은 값),
      기존 3기 신도시 화면 자료(src/data/districts.json의 사업기간 종료, project_costs.json의 사업비).
출력: public/data/index.json(시도 요약·지구 목록·검색 색인), public/data/sido/<시도>.json(지구별 블록 이력),
      public/data/ending.json(사업기간 종료가 기준월 이후인 유효 블록, 메인 화면의 '6개월 안 종료' 목록용).
실행: /Users/jinji/Coding/.venv/bin/python -B pipeline/export_web.py
"""
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from gazette_approval_startmonth_recheck import load_groups
from gazette_approval_verified_holds import merged_records
from gazette_merge import W

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "public" / "data"
OVERRIDES = ROOT / "src" / "data" / "web_sido_overrides.json"
OLD_DISTRICTS = ROOT / "src" / "data" / "districts.json"
OLD_COSTS = ROOT / "src" / "data" / "project_costs.json"

SIDO_ORDER = ["서울", "인천", "경기", "부산", "울산", "강원", "충북", "대전", "충남", "전북",
              "광주", "전남", "대구", "경북", "경남", "제주", "세종"]  # 화면 탭 순서(src/lib/history.ts SIDO_GROUPS)와 같게
PREFIX = [("서울", "서울"), ("부산", "부산"), ("대구", "대구"), ("인천", "인천"), ("광주광역", "광주"), ("광주시", "광주"),
          ("대전", "대전"), ("울산", "울산"), ("세종", "세종"), ("경기", "경기"), ("강원", "강원"),
          ("충청북", "충북"), ("충북", "충북"), ("충청남", "충남"), ("충남", "충남"), ("전라북", "전북"), ("전북", "전북"),
          ("전라남", "전남"), ("전남", "전남"), ("경상북", "경북"), ("경북", "경북"), ("경상남", "경남"), ("경남", "경남"),
          ("제주", "제주")]
SIGUNGU = re.compile(r"^\S*?(?:특별시|광역시|특별자치시|특별자치도|도|시)\s*,?\s*([가-힣]+?(?:시|군|구))(?=[\s,]|$)")


def sido_of(loc):
    s = re.sub(r"\s", "", loc or "")
    return next((v for p, v in PREFIX if s.startswith(p)), None)


def sigungu_of(loc, sido):
    if sido == "세종":
        return "세종시"
    m = SIGUNGU.match((loc or "").strip())
    return m.group(1) if m else None


def short_no(no):
    m = re.search(r"제?\s*(\d{4})\s*-\s*(\d+)\s*호", no or "")
    if m:
        return f"제{m.group(1)}-{m.group(2)}호"
    m = re.search(r"제\s*[\d-]+\s*호", no or "")
    return re.sub(r"\s", "", m.group(0)) if m else (no or "").strip()


def num(v):
    if v in (None, ""):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return int(f) if f == int(f) else round(f, 2)


def old_extras():
    """기존 6개 지구 화면의 사업기간 종료와 사업비를 (지구, 고시번호)로 모은다."""
    ends, costs = {}, {}
    if OLD_DISTRICTS.is_file():
        for d in json.loads(OLD_DISTRICTS.read_text(encoding="utf-8"))["districts"]:
            for b in d["blocks"]:
                for r in b["rows"]:
                    if r.get("end"):
                        ends[(d["district"], short_no(r["no"]), b["block"])] = r["end"]
    if OLD_COSTS.is_file():
        for c in json.loads(OLD_COSTS.read_text(encoding="utf-8"))["records"]:
            costs[(c["district"], short_no(c["notice"]), c["block"])] = {"before": c["before"], "after": c["after"], "unit": "천원"}
    return ends, costs


def project_ends():
    """gazette_project_end.py 결과: (content_id, 지구 표기, 블록) → 종료월."""
    out = {}
    p = W / "project_end.csv"
    if p.is_file():
        for r in csv.DictReader(p.open(encoding="utf-8-sig")):
            if r["end"]:
                out[(r["content_id"], r["district_label"], r["block"])] = r["end"]
    return out


def months_between(a, b):
    """'YYYY-MM' a에서 b까지 개월 수."""
    return (int(b[:4]) - int(a[:4])) * 12 + int(b[5:7]) - int(a[5:7])


def bkey(b):
    return re.sub(r"(BL|블록|블럭|-|\s)", "", (b or "").upper())


def main():
    groups = load_groups()
    overrides = json.loads(OVERRIDES.read_text(encoding="utf-8"))
    ends, costs = old_extras()
    pends = project_ends()
    end_diff = []
    used_extra = set()
    index_districts, by_sido = [], defaultdict(dict)
    status_count = Counter()
    texts = {}
    for D, g in groups.items():
        recs = merged_records(D, groups)
        locs = [t.get("location") for n in g["notices"] for t in n["targets"]]
        sc = Counter(s for s in map(sido_of, locs) if s)
        sido = overrides.get(D) or (sc.most_common(1)[0][0] if sc else None)
        if sido not in SIDO_ORDER:
            raise SystemExit(f"시도 미판정: {D} {dict(sc)}")
        gc = Counter(x for x in (sigungu_of(l, sido) for l in locs if sido_of(l) == sido) if x)
        sigungu = gc.most_common(1)[0][0] if gc else ("세종시" if sido == "세종" else None)
        texts[D] = [D] + [l for l in locs if l]

        lines = defaultdict(list)
        for n in g["notices"]:
            for i, t in enumerate(n["targets"]):
                r = recs[(n["content_id"], i)]
                status_count[r["status"]] += 1
                no = short_no(n["notice_no"])
                same = {k for k in list(ends) + list(costs) if k[0] == D and k[1] == no}
                ek2 = next((k for k in same if bkey(k[2]) == bkey(t.get("block"))), None)
                if ek2 is None and len({k[2] for k in same}) == 1 and len(n["targets"]) == 1:
                    ek2 = next(iter(same))
                row = {
                    "date": n["date"], "no": no, "type": t["event_type"], "status": r["status"],
                    "order": r.get("order"), "cycle": r.get("cycle") or 1,
                    "units": num(t.get("units_after")), "before": num(t.get("units_before")),
                    "kind": t.get("housing_types") or None, "url": re.sub(r"&name=.*$", "", n["official_url"]),
                    "name": t.get("project_name") or None,
                }
                if n["date"] < "2017-01-01":
                    row["pre2017"] = True
                if r["status"] == "범위 밖 선행 고시":
                    row["outside"] = r.get("reason") or ""
                if r.get("review_flag"):
                    row["flag"] = r["review_flag"]
                pe = pends.get((n["content_id"], t.get("district_label") or "", t.get("block") or ""))
                if pe:
                    row["end"] = pe
                if ek2:
                    if ek2 in ends:
                        if pe and pe != ends[ek2]:
                            end_diff.append((D, no, t.get("block"), pe, ends[ek2]))
                        row["end"] = ends[ek2]
                    if ek2 in costs:
                        row["cost"] = costs[ek2]
                    used_extra.add(ek2)
                pid = r.get("project_id") or f"{D}|{n['content_id']}|{i}"
                lines[pid].append(row)

        projects = []
        for pid, rows in lines.items():
            rows.sort(key=lambda x: (x["date"], x["no"]))
            blocks = [t.get("block") for n in g["notices"] for i, t in enumerate(n["targets"])
                      if (recs[(n["content_id"], i)].get("project_id") or f"{D}|{n['content_id']}|{i}") == pid and t.get("block")]
            block = Counter(blocks).most_common(1)[0][0] if blocks else None
            last = rows[-1]
            units = next((x["units"] for x in reversed(rows) if x["units"] is not None), None)
            last_cycle = [x for x in rows if x["cycle"] == last["cycle"]]
            end = next((x["end"] for x in reversed(last_cycle) if x.get("end")), None)
            projects.append({"id": pid, "block": block and show_block(block), "label": show_block(block) if block else (rows[0]["name"] or "블록 미기재"),
                             "state": "취소" if last["type"] == "승인취소" else "유효", "units": units, "end": end, "rows": rows})
        projects.sort(key=lambda p: (p["block"] is None, natural(sort_block(p["label"]) if p["block"] else p["label"]), p["rows"][0]["date"]))
        allrows = [x for p in projects for x in p["rows"]]
        dates = sorted(x["date"] for x in allrows)
        summary = {
            "name": D, "sido": sido, "sigungu": sigungu,
            "aliases": sorted(set(g.get("source_district_labels", [])) - {D}),
            "projects": len(projects), "notices": g["notice_count"], "rows": len(allrows),
            "units": sum(p["units"] or 0 for p in projects if p["state"] == "유효"),
            "first": dates[0], "last": dates[-1],
            "cancel": sum(1 for p in projects if p["state"] == "취소"),
            "pre2017": any(x.get("pre2017") for x in allrows),
            "outside": sum(1 for x in allrows if "outside" in x),
            "flags": sum(1 for x in allrows if x.get("flag")),
            "blocks": sorted({p["block"] for p in projects if p["block"]}, key=natural),
            "nos": sorted({x["no"] for x in allrows}),
        }
        index_districts.append(summary)
        by_sido[sido][D] = {"summary": summary, "projects": projects}

    fill_sigungu(index_districts, texts, overrides.get("_sigungu", {}))

    # 사업기간 종료가 자료 기준월 이후인 유효 블록. 화면이 오늘 날짜로 '이번 달~6개월 뒤'를 골라 보여 준다.
    as_of = max(d["last"] for d in index_districts)
    base = as_of[:7]
    ending, have, valid = [], 0, 0
    for s in SIDO_ORDER:
        for D, v in by_sido.get(s, {}).items():
            for p in v["projects"]:
                if p["state"] != "유효":
                    continue
                valid += 1
                if not p["end"]:
                    continue
                have += 1
                if months_between(base, p["end"]) >= 0:
                    lr = p["rows"][-1]
                    ending.append({"sido": s, "district": D, "block": p["block"], "label": p["label"], "end": p["end"],
                                   "units": p["units"],
                                   "last": {"date": lr["date"], "no": lr["no"], "type": lr["type"], "url": lr["url"]}})
    ending.sort(key=lambda e: (e["end"], SIDO_ORDER.index(e["sido"]), natural(e["district"]), natural(e["label"])))

    # 집계 대조
    csv_rows = list(csv.DictReader(open(W / "approval_links_all.csv", encoding="utf-8-sig")))
    assert len(index_districts) == len(groups) == len({r["district"] for r in csv_rows}), "지구 수 불일치"
    assert sum(d["rows"] for d in index_districts) == len(csv_rows), "행 수 불일치"
    assert status_count == Counter(r["status"] for r in csv_rows), (status_count, Counter(r["status"] for r in csv_rows))

    OUT.joinpath("sido").mkdir(parents=True, exist_ok=True)
    sido_summary = []
    for s in SIDO_ORDER:
        ds = by_sido.get(s, {})
        payload = {"sido": s, "districts": {k: v["projects"] for k, v in sorted(ds.items())}}
        (OUT / "sido" / f"{s}.json").write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        sm = [v["summary"] for v in ds.values()]
        sido_summary.append({"sido": s, "districts": len(sm), "projects": sum(x["projects"] for x in sm),
                             "notices": sum(x["notices"] for x in sm), "units": sum(x["units"] for x in sm)})
    index = {
        "asOf": as_of,
        "endCoverage": {"have": have, "valid": valid},
        "totals": {"districts": len(index_districts), "projects": sum(d["projects"] for d in index_districts),
                   "notices": len({r["content_id"] for r in csv_rows}), "rows": len(csv_rows),
                   "status": dict(status_count)},
        "sido": sido_summary,
        "districts": sorted(index_districts, key=lambda d: (SIDO_ORDER.index(d["sido"]), natural(d["name"]))),
    }
    (OUT / "index.json").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (OUT / "ending.json").write_text(json.dumps({"base": base, "blocks": ending}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    unused = sorted((set(ends) | set(costs)) - used_extra)
    print("지구", len(index_districts), "행", len(csv_rows), dict(status_count))
    print("시도별", {x["sido"]: x["districts"] for x in sido_summary})
    print("기존 화면 자료 반영", len(used_extra), "미반영", len(unused), unused[:10])
    print(f"종료월 확보 유효 블록 {have}/{valid}, 기준월 이후 종료 {len(ending)}건, 2026-12~2027-06 {sum(1 for e in ending if "2026-12" <= e["end"] <= "2027-06")}건")
    print("원문 추출 종료월과 기존 값이 다른 행", len(end_diff), end_diff[:10])


def fill_sigungu(districts, texts, manual):
    """공백 없는 위치(경기도화성시…)나 '좌 동'처럼 첫 판정이 안 된 지구는, 같은 시도에서 이미 확인한
    시군구 이름(또는 '시·군·구'를 뺀 두 글자 이상)을 지구명·위치에서 찾아 채운다. 남으면 수동 표를 쓴다."""
    known = defaultdict(set)
    for d in districts:
        if d["sigungu"]:
            known[d["sido"]].add(d["sigungu"])
    for d in districts:
        if d["sigungu"]:
            continue
        if d["name"] in manual:
            d["sigungu"] = manual[d["name"]]
            continue
        hay = [re.sub(r"\s", "", t) for t in texts[d["name"]]]
        best = None
        for name in sorted(known[d["sido"]], key=len, reverse=True):
            stem = name[:-1]
            for i, h in enumerate(hay):
                # 지구명은 '하남미사'처럼 앞머리로만, 위치는 어디서든
                if (h.startswith(stem) if i == 0 else (name in h or (len(stem) >= 2 and stem in h))) and len(stem) >= 2:
                    best = best or name
        d["sigungu"] = best


def sort_block(b):
    return re.sub(r"(?<=[A-Z가-힣])-(?=\d)", "", re.sub(r"(BL|블록|블럭)$", "", b.upper()))


def show_block(b):
    """화면 표시용 블록명: 공백 제거, 블록·블럭 → BL. 원자료 값은 바꾸지 않는다."""
    b = re.sub(r"\s", "", b)
    return re.sub(r"(블록|블럭)$", "BL", b)


def natural(s):
    return [(0, int(t), "") if t.isdecimal() and t.isascii() else (1, 0, t) for t in re.split(r"([0-9]+)", s or "")]


if __name__ == "__main__":
    main()
