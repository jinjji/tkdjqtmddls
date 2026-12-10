"""번호를 아는 범위 밖 선행 고시(2006~2016)를 고시 목록·사업 대상에 추가한다(사용자 승인 2026-12-10).

입력: pre2017/targets.json(2014~2016 API 목록 일치), found.json(고급검색 결과), 내려받은 본문(new/<tocId>.txt)
출력: gazette_notices.csv·extraction_final.csv·by_district/*.json 에 행 추가, data/pdf_text_supplement/<tocId>.txt
"""
import csv
import json
import re
import sys
from pathlib import Path

import gazette_pre2017_parse as pp

ROOT = Path(__file__).parent
BASE = ROOT / ".baze-files/outputs/history_2017_2026"
W = BASE / "workflow"
SCR = Path(sys.argv[1])  # scratchpad/pdf
SUP = ROOT / "data/pdf_text_supplement"
KEEP = {i["key"] for i in json.loads((SCR / "dl_list2.json").read_text(encoding="utf-8"))}


def seg_units(scale):
    segs = [s for s in re.split(r"(?<=복리시설)|(?<=복리시설감)|(?<=시설)", scale) if re.search(r"\d(세대|호)", s)]
    out = []
    for s in segs:
        v = [int(x.replace(",", "")) for x in re.findall(r"(\d{1,3}(?:,\d{3})*)(?:세대|호)", s)]
        if v:
            out.append(sum(v))
    return out


def event_of(title):
    if "취소" in title:
        return "승인취소"
    if "변경" in title:
        return "변경승인"
    if "정정" in title:
        return "정정고시"
    return "최초승인"


def main():
    T = json.loads((SCR / "targets.json").read_text(encoding="utf-8"))
    F = json.loads((SCR / "found.json").read_text(encoding="utf-8"))
    groups = json.loads((W / "승인연결_지구별_사업대상.json").read_text(encoding="utf-8"))["districts"]
    tmeta = {}
    for g in groups:
        for n in g["notices"]:
            for i, t in enumerate(n["targets"]):
                tmeta[(g["district"], n["notice_no"], t["block"], t["event_type"])] = t
    cites = {}
    items = {}
    for x in T["todo"]:
        items[x["key"]] = {"id": x["id"], "title": x["title"], "date": x["date"], "path": x["path"], "cites": x["cites"]}
    for s in T["search"]:
        f = F.get(s["key"]) or []
        if not f:
            continue
        pick = f[0]
        m = re.search(r"contentId=(\d+)&tocId=(\d+)", pick["url"])
        d = pick["date"]
        items[s["key"]] = {"id": m.group(2), "title": pick["title"], "date": f"{d[:4]}-{d[4:6]}-{d[6:]}", "path": pick["url"], "cites": s["cites"]}
    notices = list(csv.DictReader((BASE / "gazette_notices.csv").open(encoding="utf-8-sig")))
    nfields = list(notices[0])
    have_ids = {n["콘텐츠고유번호"] for n in notices}
    ex_rows = list(csv.DictReader((W / "extraction_final.csv").open(encoding="utf-8-sig")))
    efields = list(ex_rows[0])
    report = []
    added = 0
    by_file = {}
    for key, it in sorted(items.items()):
        text_p = SCR / "new" / f"{it['id']}.txt"
        title = it["title"]
        if key not in KEEP:
            report.append((key, "제외: 사업계획 승인 고시가 아님", title[:60]))
            continue
        if not text_p.exists():
            report.append((key, "본문 없음", title[:60]))
            continue
        text = text_p.read_text(encoding="utf-8")
        p = pp.parse(text, key)
        if not p:
            report.append((key, "추가(값 없음: 본문에서 머리글을 찾지 못함)", title[:60]))
            p = {"project_name": None, "location": None, "project_area": None, "site_area": None, "floor_area": None,
                 "scale_raw": "", "types": []}
        issuer = re.match(r"(.+?고시)제", title)
        no = f"{issuer.group(1) if issuer else '국토교통부고시'} 제{key}호"
        event = event_of(title)
        # 인용한 행들(지구·블록)
        for cdist, cblock, cnotice, _ in it["cites"]:
            pass
        targets = {}
        for cdist, cblock, cnotice, _ in it["cites"]:
            targets.setdefault((cdist, cblock), None)
        if it["id"] not in have_ids:
            row = {k: "" for k in nfields}
            row.update({"콘텐츠고유번호": it["id"], "고시일": it["date"], "고시번호": no, "승인유형": event,
                        "분류사유": "2017년 이전 선행 고시(사용자 승인 추가)", "정정대상유형": event, "발행기관": "국토교통부",
                        "고시매체": "고시", "원문뷰어경로": it["path"].replace("https://www.gwanbo.go.kr", ""), "원본제목": title,
                        "PDF상태": "추출가능", "PDF비고": "2017년 이전 선행 고시를 보충 본문으로 추가"})
            notices.append(row)
            have_ids.add(it["id"])
        (SUP / f"{it['id']}.txt").write_text(f"[보충 본문] {title} | {it['date']} (2017년 이전 선행 고시, 목록 추가)\n" + text, encoding="utf-8")
        us = seg_units(p["scale_raw"])
        for (cdist, cblock) in targets:
            # 지구 라벨: 인용 행의 라벨을 그대로 사용
            label = next((t["district_label"] for k, t in tmeta.items() if k[0] == cdist and (t["block"] == cblock)), cdist)
            pa, sa, fa = p["project_area"], p["site_area"], p["floor_area"]
            if event == "최초승인" or len(us) < 2:
                ub, ua = "", (us[-1] if us else "")
            else:
                ub, ua = us[0], us[1]
            r = {"content_id": it["id"], "notice_no": no, "date": it["date"], "event_type": event, "district_label": label,
                 "block": cblock, "project_name": p["project_name"] or title, "project_discriminator": "", "location": p["location"] or "",
                 "units_before": ub, "units_after": ua, "units_by_type": "", "housing_types": ",".join(p["types"]),
                 "project_area_before": (pa[0] if pa and pa[0] != pa[1] else "") if pa and pa[0] else "", "project_area_after": pa[1] if pa and pa[1] else "",
                 "site_area_before": (sa[0] if sa and sa[0] != sa[1] else "") if sa and sa[0] else "", "site_area_after": sa[1] if sa and sa[1] else "",
                 "floor_area_before": (fa[0] if fa and fa[0] != fa[1] else "") if fa and fa[0] else "", "floor_area_after": fa[1] if fa and fa[1] else "",
                 "value_source": "pre2017", "label_source": "인용 행의 지구·블록", "needs_followup": "", "followup_reason": "",
                 "note": "2017년 이전 선행 고시를 목록에 추가(2026-12-10)"}
            ex_rows.append({k: r.get(k, "") for k in efields})
            by_file.setdefault(label, []).append(r)
            added += 1
        report.append((key, "추가", title[:60]))
    notices.sort(key=lambda x: (x["고시일"], x["고시번호"]))
    with (BASE / "gazette_notices.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, nfields)
        w.writeheader()
        w.writerows(notices)
    with (W / "extraction_final.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, efields)
        w.writeheader()
        w.writerows(ex_rows)
    for label, rows in by_file.items():
        safe = re.sub(r'[\\/:*?"<>|]', "_", label).strip()[:80]
        p = W / "by_district" / f"{safe}.json"
        d = json.loads(p.read_text(encoding="utf-8"))
        d["rows"].extend(rows)
        d["rows"].sort(key=lambda r: (r["date"], r["notice_no"]))
        p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    rp = W / "extraction_final_report.json"
    rep = json.loads(rp.read_text(encoding="utf-8"))
    nn = len({r["content_id"] for rs in by_file.values() for r in rs})
    rep["notices"] += nn
    rep["rows"] += added
    rep["notice_source"]["manual"] += nn
    rp.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    (SCR / "import_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(added, nn, len(report))
    import collections
    print(collections.Counter(r[1] for r in report))


if __name__ == "__main__":
    main()
