"""gazette_extract.py 결과를 표(CSV)로 내보내고 기존 사업정보 CSV와 대조한다.
실행: /Users/jinji/Coding/.venv/bin/python -B gazette_extract_report.py
"""
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

W = Path(__file__).parent / ".baze-files/outputs/history_2017_2026/workflow"
EX = W / "extraction"
OLD = W / "history-first-pass/공공주택_고시별_사업정보.csv"


def num(x):
    try:
        return float(str(x).replace(",", ""))
    except Exception:
        return None


def pair(t, key):
    f = t.get(key) or {}
    return f.get("before"), f.get("after")


def main():
    allrecs = json.loads((EX / "_all.json").read_text(encoding="utf-8"))
    old = defaultdict(list)
    for r in csv.DictReader(OLD.open(encoding="utf-8-sig")):
        old[r["콘텐츠 ID"]].append(r)
    cols = ["content_id", "notice_no", "date", "type", "status", "project_name", "blocks", "units_before", "units_after", "units_method",
            "housing_types", "buildings", "project_area_before", "project_area_after", "site_area_before", "site_area_after",
            "floor_area_before", "floor_area_after", "evidence_lines", "reasons"]
    rows, diffs, fill = [], [], Counter()
    for a in allrecs:
        t = (a["targets"] or [{}])[0]
        sc = t.get("scale") or {}
        ua, ub = sc.get("after") or {}, sc.get("before") or {}
        units_after = ua.get("units_total")
        units_before = ub.get("units_total")
        if units_after is None and sc.get("after_same_as_before"):
            units_after = units_before
        pa, pb = pair(t, "project_area"), pair(t, "site_area")
        fa = pair(t, "floor_area")
        ev = sorted({l for k in ("project_area", "site_area", "floor_area") for l in (t.get(k) or {}).get("lines", [])} | set(sc.get("lines", [])))
        rows.append({"content_id": a["content_id"], "notice_no": a["notice_no"], "date": a["date"], "type": a["type"], "status": a["status"],
                     "project_name": t.get("project_name"), "blocks": "|".join(t.get("blocks") or []),
                     "units_before": units_before, "units_after": units_after, "units_method": ua.get("units_total_method"),
                     "housing_types": "|".join(ua.get("housing_types") or ub.get("housing_types") or []), "buildings": ua.get("buildings"),
                     "project_area_before": pa[0], "project_area_after": pa[1], "site_area_before": pb[0], "site_area_after": pb[1],
                     "floor_area_before": fa[0], "floor_area_after": fa[1], "evidence_lines": " ".join(map(str, ev)), "reasons": "; ".join(a["reasons"])})
        # 기존 CSV 대조 (고시당 사업 행이 하나인 경우만)
        o = old.get(a["content_id"], [])
        if len(o) == 1 and a["status"] in ("ok", "partial"):
            r = o[0]
            for name, new, col in (("units", units_after, "세대수"), ("project_area", pa[1], "사업면적(㎡)"), ("site_area", pb[1], "대지면적(㎡)"), ("floor_area", fa[1], "연면적(㎡)")):
                oldv = num(r[col])
                if oldv is None and new is not None:
                    fill[name + " 새로 채움"] += 1
                elif oldv is not None and new is not None:
                    if abs(oldv - new) < 0.01:
                        fill[name + " 일치"] += 1
                    else:
                        fill[name + " 불일치"] += 1
                        diffs.append({"notice_no": a["notice_no"], "field": name, "new": new, "old": oldv, "content_id": a["content_id"]})
                elif oldv is not None and new is None:
                    fill[name + " 기존만 값"] += 1
    with (W / "extraction_targets.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows)
    with (W / "extraction_vs_old_diffs.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, ["notice_no", "field", "new", "old", "content_id"]); w.writeheader(); w.writerows(diffs)
    st = Counter(a["status"] for a in allrecs)
    print(json.dumps({"status": st, "대조": dict(sorted(fill.items()))}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
