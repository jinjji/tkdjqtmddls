"""검증 레이어(approval-link, approval-link-pilot)에 남은 보류를 같은 기준으로 연결하고 표시한다(사용자 지시 2026-12-10).

후보가 있는 보류만 대상. 결과는 해당 검증 JSON에 직접 반영하고, 지구 전체(검증>에이전트>자동)를 verify()로 다시 확인한다.
"""
import json
import sqlite3
import sys
from collections import Counter

import gazette_approval_autolink as al
import gazette_approval_tolerance_recheck as tol
from gazette_approval_batches import GROUPED, WORKFLOW, verify
from gazette_approval_startmonth_recheck import find_pred, load_groups

LAYERS = ("approval-link", "approval-link-pilot", "approval-link-agent", "approval-link-auto")
OUTSIDE = {
    ("계룡대실", "2017-792호"): (None, "선행 승인 미확인: 당초 7BL(626세대·32,544㎡)에서 4BL로 바뀐 변경승인이며 7BL 승인 고시를 찾지 못함"),
    ("강릉유천", "2017-604호"): ("2015-695", "2015-695호(2015-09-24, A-1BL 변경승인)와 세대수 1,054·사업면적 34,874.8㎡ 일치"),
    ("강릉유천", "2017-744호"): ("2015-694", "2015-694호(2015-09-24, B-2BL 변경승인)와 세대수 922·사업면적 57,111.3㎡ 일치"),
    ("강릉유천", "2018-263호"): ("2015-713", "2015-713호(2015-10-02, A-2BL 변경승인)와 세대수 1,144·사업면적 58,272.2㎡ 일치"),("남양주장현5", "2017-75호"): ("2015-721", "2015-721호 최초승인과 세대수·면적 일치, 층수(11~22층 vs 10~21층)만 상이")}


# 구조화 값이 사슬로 이어지는 검증 보류: (지구, 고시 번호 끝) -> None(이력 시작) 또는 선행 고시 번호 끝
CHAINS = {
    ("강화신문", "2017-865호"): (None, "최초승인, 같은 지구 단일 사업"),
    ("강화신문", "2018-512호"): ("2017-865호", "사업면적 9,900 일치, 변경 후 9,959"),
    ("강화신문", "2021-914호"): ("2018-512호", "사업면적 9,959·연면적 6,363.18 일치"),
    ("강화신문", "2022-385호"): ("2021-914호", "세대수 130·사업면적 9,894.1 일치"),
    ("강화신문", "2024-289호"): ("2022-385호", "세대수 130·사업면적 9,894.1 일치"),
}


def latest_candidate(group, record):
    notices = {n["content_id"]: n for n in group["notices"]}
    best = None
    for c in record.get("candidates") or []:
        o = notices.get(c.get("content_id"))
        if o and (best is None or o["date"] > best["date"]):
            best = o
    if not best:
        return None
    me = notices[record["content_id"]]["targets"][record["target_index"]]
    idx = [i for i, t in enumerate(best["targets"]) if al.block_key(t["block"]) == al.block_key(me["block"])]
    index = idx[0] if idx else (0 if len(best["targets"]) == 1 else None)
    if index is None:
        return None
    return {"content_id": best["content_id"], "notice_no": best["notice_no"], "date": best["date"],
            "district": group["district"], "target_index": index}


def merged_records(district, groups):
    view = {}
    for layer in reversed(LAYERS):
        path = WORKFLOW / layer / f"{district}.json"
        if path.is_file():
            for r in json.loads(path.read_text(encoding="utf-8")).get("records", []):
                view[(r["content_id"], r["target_index"])] = r
    return view


def main():
    groups = load_groups()
    report = Counter()
    for layer in LAYERS[:2]:
        for path in sorted((WORKFLOW / layer).glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            d = data["district"]
            group = groups[d]
            notices = {n["content_id"]: n for n in group["notices"]}
            before = path.read_text(encoding="utf-8")
            changed = 0
            for r in data["records"]:
                if r["status"] != "연결 보류":
                    continue
                n = notices[r["content_id"]]
                r["event_type"] = n["targets"][r["target_index"]]["event_type"]
                key = (d, n["notice_no"].split("제")[-1].strip())
                if key in OUTSIDE:
                    cited, flag = OUTSIDE[key]
                    r.update(prior_hold_reason=r.get("reason"), status="범위 밖 선행 고시", predecessor=None, followup=None,
                             cited_notice_no=cited, cycle=1, order=1, review_flag=flag, candidates=[],
                             basis="건별 판단(값이 대부분 비슷하면 연결·표시, 사용자 지시)",
                             reason=(f"후보 고시 {cited}호가 기준 기간(2017-01-01) 이전이며 값이 일치한다. {flag}" if cited else f"기준 기간 이전 승인으로 보이나 고시번호는 확인하지 못했다. {flag}"))
                    r.setdefault("project_id", f"{d}|{r['block'] or r['content_id'][-8:]}")
                    if any(e.get("source_type") != "compiled_text" for e in r.get("evidence", [])):
                        own = al.evidence_for(r["content_id"], list({d, *group.get("source_district_labels", [])}), [])
                        if own:
                            r["evidence"] = [own]
                    changed += 1
                    continue
                ckey = (d, n["notice_no"].split("제")[-1].strip())
                if ckey in CHAINS:
                    pred_no, note = CHAINS[ckey]
                    labels = list({d, *group.get("source_district_labels", [])})
                    own = al.evidence_for(r["content_id"], labels, [])
                    flag = "본문 텍스트 재확인 필요: 구조화 값 사슬로 연결(" + note + ")"
                    r.update(prior_hold_reason=r.get("reason"), followup=None, candidates=[], review_flag=flag,
                             basis="건별 판단(값이 대부분 비슷하면 연결·표시, 사용자 지시)")
                    if own:
                        r["evidence"] = [own]
                    if not r.get("project_id"):
                        r["project_id"] = f"{d}|{r['block'] or '1BL'}"
                    if pred_no is None:
                        r.update(status="이력 시작", predecessor=None, cycle=1, order=0, reason=f"같은 지구의 첫 승인이다. {note}")
                    else:
                        pn = next(x for x in group["notices"] if x["notice_no"].endswith(pred_no))
                        r.update(status="연결", predecessor={"content_id": pn["content_id"], "notice_no": pn["notice_no"],
                                 "date": pn["date"], "district": d, "target_index": 0}, cycle=None, order=None,
                                 reason=f"직전 {pn['notice_no']}와 값이 이어진다. {note}")
                        pe = al.evidence_for(pn["content_id"], labels, [])
                        if pe:
                            r["evidence"].append(pe)
                    changed += 1
                    continue
                hit = tol.decide(group, r)
                if not hit and r.get("candidates"):
                    pred = latest_candidate(group, r)
                    if pred:
                        hit = (pred, "V", "후보 고시 중 최근 고시와 연결한다.", "검증 보류를 값 근사로 연결(건별 확인 필요)")
                if not hit:
                    continue
                tol.convert(r, *hit)
                pred = hit[0]
                labels = list({d, *group.get("source_district_labels", [])})
                extra = al.evidence_for(pred["content_id"], labels, [])
                if extra:
                    r.setdefault("evidence", []).append(extra)
                changed += 1
            if not changed:
                continue
            # 사업 ID 이어받기와 회차·차수 채우기
            view = merged_records(d, groups)
            view.update({(r["content_id"], r["target_index"]): r for r in data["records"]})
            for r in data["records"]:
                p = r.get("predecessor")
                if r["status"] == "연결" and p and p.get("district") == d:
                    parent = view.get((p["content_id"], p["target_index"]))
                    if parent and parent.get("project_id"):
                        r["project_id"] = parent["project_id"]
                elif r["status"] == "연결" and not r.get("project_id"):
                    r["project_id"] = f"{d}|{r['block'] or r['content_id'][-8:]}"
            from gazette_approval_startmonth_recheck import recompute
            recompute(data["records"], view)
            path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
            result = {"district": d, "notice_count": group["notice_count"], "target_count": group["target_count"],
                      "records": sorted(merged_records(d, groups).values(), key=lambda r: (r["date"], r["content_id"], r["target_index"]))}
            dbp = WORKFLOW / "approval-link" / "official_review.sqlite"
            if dbp.is_file():
                db = sqlite3.connect(dbp)
            else:
                db = sqlite3.connect(":memory:")
                db.execute("CREATE TABLE official_pages (content_id, viewer_page, notice_no, date, official_url, text)")
            try:
                verify(group, result, db)
                report["ok"] += changed
                print(d, "OK", changed)
            except Exception as exc:  # noqa: BLE001
                path.write_text(before, encoding="utf-8")
                print("FAIL", d, str(exc)[:140])
    print(dict(report))


if __name__ == "__main__":
    main()
