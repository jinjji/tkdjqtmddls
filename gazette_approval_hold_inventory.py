"""연결 보류 행을 값 비교로 재분류한다(읽기 전용, workflow/hold_inventory.csv 생성).

보류 레코드의 직전 후보(find_pred)와 구조화 값(세대수·사업/대지/연면적·주택유형)을 비교한다.
분류: 선행 미특정 / 연쇄 보류 / 세대수 충돌 / 값 일치(종료월·기타 사유) / 면적만 상이 / 기타.
"""
import csv
import glob
import json
import re
import sys

import gazette_approval_autolink as al
from gazette_approval_batches import GROUPED, WORKFLOW
from gazette_approval_startmonth_recheck import CHAIN_HOLD, SKIP, find_pred, load_groups

AREAS = ("project_area", "site_area", "floor_area")


def base_value(t, key):
    before, after = al.num(t.get(f"{key}_before")), al.num(t.get(f"{key}_after"))
    return before if before is not None else (after if t["event_type"] != "변경승인" else None)


def applied_value(t, key):
    after, before = al.num(t.get(f"{key}_after")), al.num(t.get(f"{key}_before"))
    return after if after is not None else before


def classify(group, record):
    reason = record.get("reason") or ""
    if CHAIN_HOLD.search(reason):
        return "연쇄 보류", None, {}
    pred = find_pred(group, record)
    if not pred:
        return "선행 미특정", None, {}
    notices = {n["content_id"]: n for n in group["notices"]}
    me = notices[record["content_id"]]["targets"][record["target_index"]]
    pt = notices[pred["content_id"]]["targets"][pred["target_index"]]
    detail = {}
    for key in ("units",) + AREAS:
        a, b = base_value(me, key), applied_value(pt, key)
        detail[key] = None if a is None or b is None else abs(a - b) < 0.011
    types_me, types_p = (me.get("housing_types") or "").strip(), (pt.get("housing_types") or "").strip()
    detail["types"] = None if not types_me or not types_p else types_me == types_p
    if detail["units"] is False:
        return "세대수 충돌", pred, detail
    area_vals = [detail[k] for k in AREAS if detail[k] is not None]
    if detail["units"] and area_vals and all(area_vals):
        return "값 일치(종료월·기타 사유)", pred, detail
    if detail["units"] and area_vals and not all(area_vals):
        return "면적만 상이", pred, detail
    return "기타(비교 가능 값 부족)", pred, detail


def main():
    groups = load_groups()
    rows = []
    for path in sorted(glob.glob(str(WORKFLOW / "approval-link-agent" / "*.json"))):
        data = json.loads(open(path, encoding="utf-8").read())
        group = groups[data["district"]]
        for r in data["records"]:
            if r["status"] != "연결 보류":
                continue
            kind, pred, detail = classify(group, r)
            reason = r.get("reason") or ""
            rows.append({"district": data["district"], "content_id": r["content_id"], "target_index": r["target_index"],
                         "notice_no": r["notice_no"], "event_type": r["event_type"], "block": r["block"],
                         "kind": kind, "codex_owned": data["district"] in SKIP,
                         "pred_notice": pred["notice_no"] if pred else "",
                         "units": detail.get("units"), "project_area": detail.get("project_area"),
                         "site_area": detail.get("site_area"), "floor_area": detail.get("floor_area"),
                         "types": detail.get("types"),
                         "mentions_end_month": bool(re.search("종료", reason)),
                         "mentions_area": bool(re.search("면적", reason)), "reason": reason[:160]})
    out = WORKFLOW / "hold_inventory.csv"
    with out.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    from collections import Counter
    print(len(rows), dict(Counter(r["kind"] for r in rows)))
    return rows


if __name__ == "__main__":
    main()
