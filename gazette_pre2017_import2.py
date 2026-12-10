"""번호 없는 범위 밖 행의 선행 고시를 본문 표 줄(지구·블록·변경 전 값 일치)로 찾아, 그 고시의 해당 블록 행을 사업 대상에 추가한다.

입력 JSON(인자 1): [[지구, 블록, 범위밖 행 content_id, 선행 content_id, 선행 고시번호키]]
선행 고시가 목록에 없으면 인자 2(본문 디렉터리)·인자 3(dl_list)로 목록·보충 본문에 추가한다.
"""
import csv, json, re, sys
from pathlib import Path
import gazette_pre2017_parse as pp
import gazette_pre2017_rowfix as rf

ROOT = Path(__file__).parent
BASE = ROOT / ".baze-files/outputs/history_2017_2026"
W = BASE / "workflow"
SUP = ROOT / "data/pdf_text_supplement"


def text_of(cid, newdir):
    for p in (SUP / f"{cid}.txt", ROOT / "data/pdf_text" / f"{cid}.txt", Path(newdir) / f"{cid}.txt"):
        if p.exists():
            return p.read_text(encoding="utf-8"), p
    return None, None


def main():
    pairs = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    newdir, dl = sys.argv[2], {x["id"]: x for x in json.loads(Path(sys.argv[3]).read_text(encoding="utf-8"))}
    notices = list(csv.DictReader((BASE / "gazette_notices.csv").open(encoding="utf-8-sig")))
    nf = list(notices[0])
    have = {n["콘텐츠고유번호"]: n for n in notices}
    ex = list(csv.DictReader((W / "extraction_final.csv").open(encoding="utf-8-sig")))
    ef = list(ex[0])
    exists = {(x["content_id"], x["block"], x["district_label"]) for x in ex}
    meta = {}
    for x in ex:
        meta.setdefault(x["content_id"], x)
    by_file, added, new_notices = {}, 0, 0
    for dist, block, rowcid, pcid, key in pairs:
        raw, path = text_of(pcid, newdir)
        if raw is None:
            print("본문 없음", key); continue
        t = pp.squash(raw)
        sec = pp.section(t, key) or t
        # 인용 행의 라벨
        lab = next((x["district_label"] for x in ex if x["content_id"] == rowcid and x["block"] == block
                    and (x["district_label"].replace("지구", "")[:2] in dist or dist[:2] in x["district_label"])), dist)
        h = rf.find_row(sec, block, lab) if block else rf.find_named(sec, lab)
        if not h:
            h = rf.find_row(sec, block, dist) if block else rf.find_named(sec, dist)
        if not h:
            print("줄 없음", dist, block, key); continue
        if pcid not in have:
            x = dl[pcid]
            title = x["title"]
            issuer = re.match(r"(.+?고시)제", title)
            no = f"{issuer.group(1) if issuer else '국토교통부고시'} 제{key}호"
            date = re.search(r"(\d{4})년(\d{1,2})월(\d{1,2})일", sec)
            d8 = x.get("date") or ""
            if date:
                dt = f"{date.group(1)}-{int(date.group(2)):02d}-{int(date.group(3)):02d}"
            else:
                dt = d8
            ev = "승인취소" if "취소" in title else "변경승인" if "변경" in title else "정정고시" if "정정" in title else "최초승인"
            row = {k: "" for k in nf}
            row.update({"콘텐츠고유번호": pcid, "고시일": dt, "고시번호": no, "승인유형": ev,
                        "분류사유": "2017년 이전 선행 고시(본문 검색으로 추가)", "정정대상유형": ev, "발행기관": "국토교통부", "고시매체": "고시",
                        "원문뷰어경로": x["url"].replace("https://www.gwanbo.go.kr", ""), "원본제목": title, "PDF상태": "추출가능",
                        "PDF비고": "2017년 이전 선행 고시를 보충 본문으로 추가"})
            notices.append(row); have[pcid] = row; new_notices += 1
            (SUP / f"{pcid}.txt").write_text(f"[보충 본문] {title} | {dt} (2017년 이전 선행 고시, 목록 추가)\n" + raw, encoding="utf-8")
            meta[pcid] = {"notice_no": no, "date": dt, "event_type": ev}
        if (pcid, block, lab) in exists:
            continue
        m = meta[pcid]
        n = have[pcid]
        pa = {"p": h[0], "s": h[1]}
        r = {"content_id": pcid, "notice_no": m.get("notice_no") or n["고시번호"], "date": m.get("date") or n["고시일"],
             "event_type": m.get("event_type") or n["승인유형"], "district_label": lab, "block": block,
             "project_name": lab, "project_discriminator": "", "location": "", "units_before": "", "units_after": h[2] or "",
             "units_by_type": "", "housing_types": "", "project_area_before": "", "project_area_after": f"{h[0]:g}",
             "site_area_before": "", "site_area_after": f"{h[1]:g}", "floor_area_before": "", "floor_area_after": "",
             "value_source": "pre2017", "label_source": "인용 행의 지구·블록", "needs_followup": "", "followup_reason": "",
             "note": "다블록 고시의 해당 블록 줄을 본문 검색으로 추가(2026-12-10)"}
        ex.append({k: r.get(k, "") for k in ef}); exists.add((pcid, block, lab))
        by_file.setdefault(lab, []).append(r); added += 1
    notices.sort(key=lambda x: (x["고시일"], x["고시번호"]))
    with (BASE / "gazette_notices.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, nf); w.writeheader(); w.writerows(notices)
    with (W / "extraction_final.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, ef); w.writeheader(); w.writerows(ex)
    for lab, rows in by_file.items():
        safe = re.sub(r'[\\/:*?"<>|]', "_", lab).strip()[:80]
        p = W / "by_district" / f"{safe}.json"
        d = json.loads(p.read_text(encoding="utf-8"))
        d["rows"].extend(rows); d["rows"].sort(key=lambda r: (r["date"], r["notice_no"]))
        p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print("추가 행", added, "추가 고시", new_notices)


if __name__ == "__main__":
    main()
