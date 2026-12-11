"""자동 추출(extraction/)과 수동 정리(extraction_manual/)를 합쳐 고시 2,365건 전체의 사업 대상 표를 만든다.
규칙
  - 수동 정리 JSON이 있는 고시는 수동 결과만 쓴다(자동 값은 쓰지 않는다).
  - 나머지 고시는 자동 추출 값을 쓴다. 지구·블록 표기는 기존 CSV(제목에서 만든 표기)를 그대로 가져오되,
    기존 CSV 행 수와 자동 대상 수가 다르면 '라벨 확인 필요'로 표시한다.
  - 승인취소 등 값이 없는 고시는 기존 CSV의 지구·블록만 가져오고 값은 비워 둔다.
  - 지구명은 통일하지 않는다(원문 표기 그대로 묶는다).
출력(workflow/ 아래)
  extraction_final.csv             사업 대상 행 단위 표
  district_targets.csv             지구(원문 표기)·블록별 행 수와 고시 목록
  by_district/<지구>.json          지구별 자료(행 목록)
  extraction_vs_old_resolution.csv 자동값·기존 CSV와 다른 항목의 채택값과 근거
  extraction_final_report.json     집계
실행: /Users/jinji/Coding/.venv/bin/python -B pipeline/gazette_merge.py
"""
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / ".baze-files/outputs/history_2017_2026"
W = BASE / "workflow"
OLD = W / "history-first-pass/공공주택_고시별_사업정보.csv"

COLS = ["content_id", "notice_no", "date", "event_type", "district_label", "block", "project_name", "project_discriminator",
        "location", "units_before", "units_after", "units_by_type", "project_area_before", "project_area_after",
        "site_area_before", "site_area_after", "floor_area_before", "floor_area_after", "housing_types",
        "value_source", "label_source", "needs_followup", "followup_reason", "note"]


def num(x):
    if x is None or x == "":
        return ""
    return int(x) if isinstance(x, float) and x == int(x) else x


def loc_text(v):
    return v if isinstance(v, str) else (v or {}).get("after") or ""


def by_type_text(items, side):
    out = []
    for it in items or []:
        v = it.get(side)
        if v is not None:
            out.append(f"{it.get('type')} {num(v)}")
    return " / ".join(out)


def manual_rows(notice, m):
    rows = []
    for t in m.get("targets", []):
        u = t.get("units") or {}
        row = {
            "content_id": notice["콘텐츠고유번호"], "notice_no": notice["고시번호"], "date": notice["고시일"],
            "event_type": t.get("event_type") or notice["승인유형"],
            "district_label": t.get("district_label") or "", "block": t.get("block") or "",
            "project_name": t.get("project_name") or "", "project_discriminator": t.get("project_discriminator") or "",
            "location": loc_text(t.get("location")),
            "units_before": num(u.get("before")), "units_after": num(u.get("after")),
            "units_by_type": by_type_text(u.get("by_type"), "after"),
            "housing_types": " / ".join(t.get("housing_types") or []),
            "value_source": "manual", "label_source": "manual",
            "needs_followup": "Y" if t.get("needs_followup") else "",
            "followup_reason": t.get("followup_reason") or "",
            "note": t.get("resolution") or "",
        }
        for key in ("project_area", "site_area", "floor_area"):
            a = t.get(key) or {}
            row[f"{key}_before"], row[f"{key}_after"] = num(a.get("before")), num(a.get("after"))
        rows.append(row)
    return rows


def auto_rows(notice, a, old_rows):
    rows = []
    n_auto = len(a.get("targets", []))
    for i, t in enumerate(a.get("targets", [])):
        sc = t.get("scale") or {}
        after, before = sc.get("after") or {}, sc.get("before") or {}
        same = after.get("units_total") is None and before.get("units_total") is not None and re.search(r"좌\s*동|〃|동\s*일", after.get("raw") or "")
        if same:  # 변경 칸이 '좌동'이면 당초 값이 그대로 변경 후 값
            after = before
        row = {
            "content_id": notice["콘텐츠고유번호"], "notice_no": notice["고시번호"], "date": notice["고시일"],
            "event_type": notice["승인유형"], "district_label": "", "block": ", ".join(t.get("blocks") or []),
            "project_name": t.get("project_name") or "", "project_discriminator": "",
            "location": loc_text(t.get("location")),
            "units_before": num(before.get("units_total")), "units_after": num(after.get("units_total")),
            "units_by_type": " / ".join(f"{p['type']} {p['count']}" for p in after.get("unit_pairs", [])),
            "housing_types": " / ".join(after.get("housing_types") or []),
            "value_source": "auto", "label_source": "", "needs_followup": "", "followup_reason": "", "note": "",
        }
        for key in ("project_area", "site_area", "floor_area"):
            v = t.get(key) or {}
            row[f"{key}_before"], row[f"{key}_after"] = num(v.get("before")), num(v.get("after"))
        if len(old_rows) == n_auto:
            o = old_rows[i]
            row["district_label"], row["block"] = o["지구"], o["블록"] or row["block"]
            row["label_source"] = "old_csv(제목)"
        else:
            row["label_source"] = "라벨 확인 필요"
            row["needs_followup"] = "Y"
            row["followup_reason"] = f"자동 대상 {n_auto}개, 기존 CSV 행 {len(old_rows)}개"
        rows.append(row)
    return rows


def old_label_rows(notice, old_rows, reason):
    rows = []
    for o in old_rows:
        rows.append({
            "content_id": notice["콘텐츠고유번호"], "notice_no": notice["고시번호"], "date": notice["고시일"],
            "event_type": notice["승인유형"], "district_label": o["지구"], "block": o["블록"],
            "project_name": o["사업명"], "project_discriminator": "", "location": "",
            "units_before": "", "units_after": "", "units_by_type": "", "project_area_before": "", "project_area_after": "",
            "site_area_before": "", "site_area_after": "", "floor_area_before": "", "floor_area_after": "",
            "housing_types": "", "value_source": "none", "label_source": "old_csv(제목)",
            "needs_followup": "", "followup_reason": "", "note": reason})
    return rows


def main():
    notices = list(csv.DictReader((BASE / "gazette_notices.csv").open(encoding="utf-8-sig")))
    auto = {a["content_id"]: a for a in json.loads((W / "extraction/_all.json").read_text(encoding="utf-8"))}
    manual = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in (W / "extraction_manual").glob("*.json")
              if not p.name.startswith("_")}
    old = defaultdict(list)
    for r in csv.DictReader(OLD.open(encoding="utf-8-sig")):
        old[r["콘텐츠 ID"]].append(r)

    rows, source_count, resolution = [], Counter(), []
    for n in notices:
        cid = n["콘텐츠고유번호"]
        if cid in manual:
            r = manual_rows(n, manual[cid])
            source_count["manual"] += 1
            for t in manual[cid].get("targets", []):
                if t.get("resolution"):
                    resolution.append({"content_id": cid, "notice_no": n["고시번호"], "district_label": t.get("district_label"),
                                       "block": t.get("block"), "resolution": t["resolution"],
                                       "old_csv_rows": len(old.get(cid, []))})
        elif cid in auto and auto[cid]["targets"]:
            r = auto_rows(n, auto[cid], old.get(cid, []))
            source_count["auto"] += 1
        else:
            r = old_label_rows(n, old.get(cid, []), "값이 없는 고시(승인취소 등): 지구·블록만 기존 CSV에서 가져옴")
            source_count["labels_only"] += 1
        rows.append(r)
    flat = [x for r in rows for x in r]
    with (W / "extraction_final.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(flat)

    # 지구별(원문 표기 그대로)
    groups = defaultdict(list)
    for x in flat:
        groups[x["district_label"] or "(지구 표기 없음)"].append(x)
    bd = W / "by_district"
    bd.mkdir(exist_ok=True)
    for p in bd.glob("*.json"):
        p.unlink()
    with (W / "district_targets.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["district_label", "rows", "notices", "blocks"])
        for label in sorted(groups):
            g = groups[label]
            w.writerow([label, len(g), len({x["content_id"] for x in g}), " | ".join(sorted({x["block"] for x in g if x["block"]}))])
            safe = re.sub(r'[\\/:*?"<>|]', "_", label).strip()[:80]
            (bd / f"{safe}.json").write_text(json.dumps({"district_label": label, "rows": g}, ensure_ascii=False, indent=1), encoding="utf-8")

    with (W / "extraction_vs_old_resolution.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["content_id", "notice_no", "district_label", "block", "resolution", "old_csv_rows"])
        w.writeheader()
        w.writerows(resolution)

    old_total = sum(len(v) for v in old.values())
    diff = []
    cnt = Counter(x["content_id"] for x in flat)
    for cid, o in old.items():
        if cnt.get(cid, 0) != len(o):
            diff.append((cid, len(o), cnt.get(cid, 0)))
    report = {
        "notices": len(notices), "rows": len(flat), "old_csv_rows": old_total, "notice_source": dict(source_count),
        "districts_by_label": len(groups), "rows_needing_followup": sum(1 for x in flat if x["needs_followup"]),
        "notices_row_count_differs_from_old_csv": len(diff), "row_count_diff_examples": diff[:15],
        "rows_missing_units_after": sum(1 for x in flat if x["units_after"] == "" and x["value_source"] != "none"),
        "rows_missing_project_area_after": sum(1 for x in flat if x["project_area_after"] == "" and x["value_source"] != "none"),
    }
    (W / "extraction_final_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
