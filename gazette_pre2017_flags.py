"""추가한 2017년 이전 선행 고시와 인용 번호로 연결한 행에 값 비교 결과를 review_flag로 단다."""
import csv
import glob
import json
import collections
from pathlib import Path

W = Path(".baze-files/outputs/history_2017_2026/workflow/")


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def close(a, b):
    return a is not None and b is not None and abs(a - b) < 0.011 * max(1, abs(a) / 1000)


def main():
    ex = list(csv.DictReader((W / "extraction_final.csv").open(encoding="utf-8-sig")))
    pre = {x["content_id"] for x in ex if x["value_source"] == "pre2017"}
    idx = {(x["content_id"], x["block"]): x for x in ex}
    rows = list(csv.DictReader((W / "approval_links_all.csv").open(encoding="utf-8-sig")))
    flags, cat = {}, collections.Counter()
    for r in rows:
        if r["status"] != "연결" or r["predecessor_content_id"] not in pre:
            continue
        me, pr = idx.get((r["content_id"], r["block"])), idx.get((r["predecessor_content_id"], r["block"]))
        if not me or not pr:
            continue
        ua, ub = f(pr["units_after"]), f(me["units_before"])
        areas = [(f(me[k + "_before"] or me[k + "_after"]), f(pr[k + "_after"])) for k in ("project_area", "site_area", "floor_area")]
        am = sum(1 for a, b in areas if close(a, b))
        ak = sum(1 for a, b in areas if a is not None and b is not None)
        if ua is not None and ub is not None and close(ua, ub):
            cat["일치"] += 1
            msg = None
        elif ua is None or ub is None:
            if am >= 2:
                cat["면적 일치(세대수 비교 불가)"] += 1
                msg = "인용 번호로 연결, 면적 일치(세대수 비교 불가)"
            else:
                cat["비교 불가"] += 1
                msg = "인용 번호로 연결, 선행 고시 값 비교 불가"
        elif am >= 2:
            cat["면적 일치·세대수 상이"] += 1
            msg = f"인용 번호로 연결, 면적 일치·세대수 표기 차이(변경 전 {ub:g} / 선행 {ua:g}; 증축분·유형 합산 가능성)"
        else:
            cat["값 상이"] += 1
            msg = f"인용 번호로 연결했으나 값 상이: 세대수 변경 전 {ub:g} / 선행 {ua:g}, 면적 일치 {am}/{ak}"
        flags[(r["district"], r["content_id"], int(r["target_index"]))] = msg
    n = 0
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
            if k in flags:
                old = r.get("review_flag") or ""
                parts = [x for x in old.split(" | ") if x and not x.startswith("인용 번호로 연결")]
                if flags[k]:
                    parts.append(flags[k])
                new = " | ".join(parts) or None
                if new != (old or None):
                    r["review_flag"] = new
                    ch = True
                    n += 1
        if ch:
            json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(dict(cat), "갱신", n)


if __name__ == "__main__":
    main()
