"""2014~2016 API 후보 고시(본문 확보분)와 값을 대조해 `pre2017/preseed.json`을 만든다(보류 행 대상).

각 블록의 첫 보류 행(변경승인·승인취소·경미한 변경)에 대해 후보 중 값이 맞는(세대수+면적 1개 이상 또는 면적 2개 이상) 단일 고시를 찾는다.
"""
import csv
import json
import re
from collections import Counter

import gazette_approval_autolink as al
from gazette_approval_startmonth_recheck import load_groups
from gazette_approval_batches import WORKFLOW as W


def norm(s):
    return re.sub(r"\s|공공주택지구|공공주택|주택지구|지구|택지개발|택지|[()·\-]", "", s)


def main():
    P = W / "pre2017"
    groups = load_groups()
    ns = list(csv.DictReader((P / "pre2014_16_notices.csv").open(encoding="utf-8-sig")))
    inv = list(csv.DictReader((W / "hold_inventory.csv").open(encoding="utf-8-sig")))
    seed = json.loads((P / "preseed.json").read_text(encoding="utf-8"))
    stat = Counter()
    by_d = {}
    for r in inv:
        by_d.setdefault(r["district"], []).append(r)
    for d, rows in by_d.items():
        g = groups[d]
        notices = {n["content_id"]: n for n in g["notices"]}
        n_ = norm(d)
        cs = [x for x in ns if n_ and n_ in norm(re.sub(r"^국토교통부(고시|공고)제\S+호", "", x["cntntSj"])) and al.text_file(x["cntntSeqNo"])]
        first = {}
        for r in sorted(rows, key=lambda r: notices[r["content_id"]]["date"]):
            me = notices[r["content_id"]]["targets"][int(r["target_index"])]
            first.setdefault(al.block_key(me["block"]), (r, me))
        for b, (r, me) in first.items():
            key = f"{r['content_id']}|{r['target_index']}"
            if key in seed:
                continue
            date_row = notices[r["content_id"]]["date"]
            if me["event_type"] not in ("변경승인", "승인취소", "경미한 변경"):
                stat["evt"] += 1
                continue
            vals = [me.get(k) for k in ("units_before", "project_area_before", "site_area_before", "floor_area_before")]
            ok = []
            for n in cs:
                c = n["cntntSeqNo"]
                if n["hopePblictDt"].replace(".", "-") >= date_row:
                    continue
                if "승인취소" in n["cntntSj"] and me["event_type"] != "승인취소":
                    continue
                u = bool(vals[0]) and al.has_number(c, vals[0])
                areas = sum(1 for v in vals[1:] if v and al.has_number(c, v))
                if not ((u and areas >= 1) or areas >= 2):
                    continue
                if me["block"] and al.norm(me["block"]) not in al.norm(n["cntntSj"] + " ".join(al.lines_of(c)[1])):
                    continue
                ok.append(n)
            if ok:
                n = max(ok, key=lambda x: x["hopePblictDt"])
                ref = re.search(r"제(\d{4}-\d+)호", n["cntntSj"])
                seed[key] = {"cand_cid": n["cntntSeqNo"], "ref": ref.group(1), "date": n["hopePblictDt"], "title": n["cntntSj"],
                             "district": d, "block": me["block"]}
                if len(ok) > 1:
                    seed[key]["flag"] = f"후보 {len(ok)}개 중 최근 고시 선택({', '.join(re.search(r'제(\d{4}-\d+)호', x['cntntSj']).group(1) for x in ok)})"
                stat["seed" if len(ok) == 1 else "seed_multi"] += 1
            else:
                stat["nomatch"] += 1
    (P / "preseed.json").write_text(json.dumps(seed, ensure_ascii=False, indent=1), encoding="utf-8")
    print(dict(stat), len(seed))


if __name__ == "__main__":
    main()
