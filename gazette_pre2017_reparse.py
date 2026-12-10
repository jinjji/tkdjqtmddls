"""추가한 2017년 이전 고시 행의 세대수를 고친 파서로 다시 읽어 extraction_final.csv·by_district에 반영한다."""
import csv
import json
import re
from pathlib import Path

import gazette_pre2017_parse as pp

ROOT = Path(__file__).parent
W = ROOT / ".baze-files/outputs/history_2017_2026/workflow"


def text(cid):
    p = ROOT / "data/pdf_text_supplement" / f"{cid}.txt"
    return p.read_text(encoding="utf-8")


def units(cid, no, event):
    p = pp.parse(text(cid), re.search(r"(\d{4}-\d+)", no).group(1))
    if not p:
        return "", ""
    t = p.get("unit_totals") or []
    if event == "최초승인" or len(t) < 2:
        return "", (t[-1] if t else "")
    return t[0], t[1]


def fill(r):
    """비어 있는 값만 채운다(면적·위치·사업명·유형)."""
    p = pp.parse(text(r["content_id"]), re.search(r"(\d{4}-\d+)", r["notice_no"]).group(1))
    if not p:
        return 0
    n = 0
    for k, v in (("project_area", p["project_area"]), ("site_area", p["site_area"]), ("floor_area", p["floor_area"])):
        if v and v[1] and not r[k + "_after"]:
            r[k + "_after"] = v[1]
            if v[0] and v[0] != v[1]:
                r[k + "_before"] = v[0]
            n += 1
    if p["location"] and not r["location"]:
        r["location"] = p["location"]
        n += 1
    if p["types"] and not r["housing_types"]:
        r["housing_types"] = ",".join(p["types"])
        n += 1
    return n


def main():
    rows = list(csv.DictReader((W / "extraction_final.csv").open(encoding="utf-8-sig")))
    fields = list(rows[0])
    changed = 0
    for r in rows:
        if r["value_source"] != "pre2017":
            continue
        changed += fill(r)
        ub, ua = units(r["content_id"], r["notice_no"], r["event_type"])
        if (str(r["units_before"]), str(r["units_after"])) != (str(ub), str(ua)):
            r["units_before"], r["units_after"] = ub, ua
            changed += 1
    with (W / "extraction_final.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fields)
        w.writeheader()
        w.writerows(rows)
    key = {(r["content_id"], r["block"], r["district_label"]): r for r in rows if r["value_source"] == "pre2017"}
    for path in (W / "by_district").glob("*.json"):
        d = json.loads(path.read_text(encoding="utf-8"))
        ch = False
        for r in d["rows"]:
            if r.get("value_source") == "pre2017":
                n = key.get((r["content_id"], r["block"], r["district_label"]))
                if n:
                    for k in ("units_before", "units_after", "project_area_before", "project_area_after", "site_area_before",
                              "site_area_after", "floor_area_before", "floor_area_after", "location", "housing_types"):
                        if str(r.get(k, "")) != str(n[k]):
                            r[k] = n[k]
                            ch = True
        if ch:
            path.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print("세대수 갱신", changed)


if __name__ == "__main__":
    main()
