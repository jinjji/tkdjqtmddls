"""모든 레이어(검증·시범·에이전트·자동)에서 인용 번호가 이제 목록에 있는 범위 밖 행을 연결로 바꾼다(사용자 승인 2026-12-10).

자기 번호를 선행으로 적은 행(2016년 번호의 새 고시 자신)은 번호를 지운다.
"""
import json
import re
import sqlite3
import glob
import sys

import gazette_approval_batches as b
import gazette_approval_autolink as al
from gazette_approval_autolink import block_key
from gazette_approval_batches import WORKFLOW
from gazette_approval_startmonth_recheck import load_groups, recompute
from gazette_pre2017_link import evidence, key_of

LAYERS = ("approval-link", "approval-link-pilot", "approval-link-agent", "approval-link-auto")


def main():
    groups = load_groups()
    dbs = [sqlite3.connect(p) for p in glob.glob(str(WORKFLOW) + "/approval-link*/*.sqlite")]
    total_link = total_self = 0
    for D, g in groups.items():
        files = {}
        for layer in LAYERS:
            p = WORKFLOW / layer / f"{D}.json"
            if p.is_file():
                files[layer] = (p, json.loads(p.read_text(encoding="utf-8")))
        if not files:
            continue
        view = {}
        copies = {}
        for layer in reversed(LAYERS):
            if layer in files:
                for r in files[layer][1]["records"]:
                    k = (r["content_id"], r["target_index"])
                    view[k] = r
                    copies.setdefault(k, []).append(r)
        meta = {(n["content_id"], i): n for n in g["notices"] for i, _ in enumerate(n["targets"])}
        for k, r in view.items():
            n = meta[k]
            r.setdefault("notice_no", n["notice_no"])
            r.setdefault("date", n["date"])
            r.setdefault("event_type", n["targets"][k[1]]["event_type"])
            for c in copies[k]:
                c.setdefault("event_type", r["event_type"])
                c.setdefault("notice_no", n["notice_no"])
                c.setdefault("date", n["date"])
        labels = list({D, *g.get("source_district_labels", [])})
        by_no = {}
        for n in g["notices"]:
            for i, t in enumerate(n["targets"]):
                by_no.setdefault((key_of(n["notice_no"]), block_key(t["block"])), []).append((n, i))
        changed = False
        for k, r in list(view.items()):
            if r["status"] != "범위 밖 선행 고시" or not r.get("cited_notice_no"):
                continue
            ck, own = key_of(r["cited_notice_no"]), key_of(meta[k]["notice_no"])
            updates = None
            if ck == own:
                updates = dict(cited_notice_no=None,
                               review_flag="선행 고시번호 미확인: 본문이 인용한 번호가 이 고시 자신의 번호여서 선행 고시가 아님",
                               reason="변경 전 값이 있어 선행 승인이 있으나 그 번호는 확인하지 못했다.")
                total_self += 1
            else:
                blk = block_key(meta[k]["targets"][k[1]]["block"])
                cands = [(n, i) for (no, bb), v in by_no.items() if no == ck for (n, i) in v if bb == blk or len(n["targets"]) == 1]
                cands = [(n, i) for n, i in cands if n["date"] <= meta[k]["date"] and n["content_id"] != k[0]]
                if cands:
                    pn, pi = cands[0]
                    ownev = evidence(k[0], labels)
                    pe = evidence(pn["content_id"], labels)
                    parent = view.get((pn["content_id"], pi))
                    if ownev and pe and parent and parent.get("project_id"):
                        updates = dict(status="연결", predecessor={"content_id": pn["content_id"], "notice_no": pn["notice_no"],
                                                                 "date": pn["date"], "district": D, "target_index": pi},
                                       evidence=[ownev, pe], project_id=parent["project_id"], prior_cited=r.get("cited_notice_no"), cited_notice_no=None,
                                       candidates=[], followup=None, cycle=None, order=None,
                                       basis="본문이 인용한 선행 고시를 목록에 추가해 연결(사용자 승인)",
                                       reason=f"본문이 인용한 2017년 이전 선행 고시 {pn['notice_no']}를 목록에 추가해 연결한다.")
                        total_link += 1
            if updates:
                for c in copies[k]:
                    c.update(updates)
                changed = True
        for r in sorted(view.values(), key=lambda r: (r["date"], r["content_id"], r["target_index"])):  # 사업 ID는 선행 행을 따른다
            pred = r.get("predecessor")
            if r["status"] == "연결" and pred and pred.get("district") == D:
                parent = view.get((pred["content_id"], pred["target_index"]))
                if parent and parent.get("project_id") and r.get("project_id") != parent["project_id"]:
                    for c in copies[(r["content_id"], r["target_index"])]:
                        c["project_id"] = parent["project_id"]
                    changed = True
        if not changed:
            continue
        for k, r in view.items():  # 연결 행의 회차·차수 다시 계산
            if r["status"] == "연결" and r.get("predecessor"):
                for c in copies[k]:
                    c["cycle"] = c["order"] = None
        recompute(list(view.values()), view)
        for k, r in view.items():
            for c in copies[k]:
                c["cycle"], c["order"] = r.get("cycle"), r.get("order")
        for layer, (p, data) in files.items():
            p.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        res = {"district": D, "notice_count": g["notice_count"], "target_count": g["target_count"],
               "records": sorted(view.values(), key=lambda r: (r["date"], r["content_id"], r["target_index"]))}
        ok = False
        for db in dbs:
            try:
                b.verify(g, res, db)
                ok = True
                break
            except Exception as exc:  # noqa: BLE001
                err = str(exc)[:100]
        print(D, "OK" if ok else f"FAIL {err}")
    print("연결", total_link, "자기번호 정리", total_self)


if __name__ == "__main__":
    main()
