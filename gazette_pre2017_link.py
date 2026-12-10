"""목록에 추가한 2017년 이전 선행 고시를 지구별 연결에 반영한다(사용자 승인 2026-12-10)."""
import csv
import json
import re
import sys
from pathlib import Path

import gazette_approval_accept as accept
import gazette_approval_autolink as al
from gazette_approval_autolink import block_key
from gazette_approval_batches import GROUPED, WORKFLOW
from gazette_approval_startmonth_recheck import load_groups, recompute


def evidence(cid, labels):
    ev = al.evidence_for(cid, labels, [])
    if ev:
        return ev
    short = [re.sub(r"^(서울|부산|인천|대구|대전|광주|울산)", "", l) for l in labels] + labels
    path, lines = al.lines_of(cid)
    if not path:
        return None
    keys = [al.norm(x) for x in short if len(al.norm(x)) >= 2]
    title = al.find_line(cid, lambda line: any(k in al.norm(line) for k in keys))
    if not title:
        title = al.find_line(cid, lambda line: bool(re.search(r"고시\s*제\s*\d{4}\s*-\s*\d+\s*호", line)))
    if not title:
        return None
    item = {"content_id": cid, "source_type": "compiled_text", "source_path": str(path), "lines": [title[0], title[0]],
            "excerpts": [title[1][:110]]}
    try:
        al.verify_text_evidence(item, Path.cwd())
    except (ValueError, KeyError):
        return None
    return item


def read(p):
    return json.loads(p.read_text(encoding="utf-8"))


def key_of(no):
    m = re.search(r"(\d{4}-\d+)", no or "")
    return m.group(1) if m else None


def main():
    groups = load_groups()
    new_ids = {r["content_id"] for r in csv.DictReader((WORKFLOW / "extraction_final.csv").open(encoding="utf-8-sig"))
               if r["value_source"] == "pre2017"}
    affected = sorted({d for d, g in groups.items() if any(n["content_id"] in new_ids for n in g["notices"])})
    if len(sys.argv) > 1:
        affected = [d for d in affected if d in sys.argv[1:]]
    print("대상 지구", len(affected))
    old_agent = {d: {(r["content_id"], r["target_index"]): r for r in read(WORKFLOW / "approval-link-agent" / f"{d}.json")["records"]}
                 if (WORKFLOW / "approval-link-agent" / f"{d}.json").exists() else {} for d in affected}
    old_auto_keys = {d: {(r["content_id"], r["target_index"]) for r in read(WORKFLOW / "approval-link-auto" / f"{d}.json")["records"]} for d in affected}
    al.run(WORKFLOW, only=set(affected))
    summary = {}
    for D in affected:
        g = groups[D]
        labels = list({D, *g.get("source_district_labels", [])})
        meta = {(n["content_id"], i): n for n in g["notices"] for i, _ in enumerate(n["targets"])}
        auto = read(WORKFLOW / "approval-link-auto" / f"{D}.json")["records"]
        auto_keys = {(r["content_id"], r["target_index"]) for r in auto}
        by_no = {}
        for n in g["notices"]:
            for i, t in enumerate(n["targets"]):
                by_no.setdefault((key_of(n["notice_no"]), block_key(t["block"])), []).append((n, i))
        recs = {}
        # 옛 에이전트 결과 이월(새 자동 결과에 없는 키만)
        for k, r in old_agent[D].items():
            if k not in auto_keys:
                recs[k] = json.loads(json.dumps(r))
        # 새 고시의 미해결 행
        for k, n in meta.items():
            if k in auto_keys or k in recs:
                continue
            t = n["targets"][k[1]]
            ev = evidence(k[0], labels)
            r = {"content_id": k[0], "target_index": k[1], "notice_no": n["notice_no"], "date": n["date"], "event_type": t["event_type"],
                 "block": t["block"], "evidence": [ev] if ev else [], "candidates": [], "predecessor": None, "followup": None,
                 "project_id": f"{D}|{t['block'] or k[0][-8:]}"}
            if t["event_type"] == "최초승인":
                r.update(status="이력 시작", cycle=1, order=0, basis="2017년 이전 선행 고시(목록 추가)", reason="최초승인 고시로 사업 이력의 시작이다.")
            else:
                r.update(status="범위 밖 선행 고시", cycle=1, order=1, cited_notice_no=None, basis="2017년 이전 선행 고시(목록 추가)",
                         review_flag="선행 고시번호 미확인: 2017년 이전 변경 고시이며 본문이 선행 고시를 인용하지 않음",
                         reason="변경 전 값이 있는 변경승인이나 목록에 앞선 같은 블록 고시가 없다.")
            recs[k] = r
        # 번호를 알던 범위 밖 행 → 인용 번호 고시와 연결
        linked = 0
        for k, r in recs.items():
            if r["status"] != "범위 밖 선행 고시" or not r.get("cited_notice_no"):
                continue
            ck = key_of(r["cited_notice_no"])
            blk = block_key(meta[k]["targets"][k[1]]["block"])
            cands = [(n, i) for (no, b), v in by_no.items() if no == ck for (n, i) in v if b == blk or len(n["targets"]) == 1]
            cands = [(n, i) for n, i in cands if n["date"] <= meta[k]["date"] and n["content_id"] != k[0]]
            if not cands:
                continue
            pn, pi = cands[0]
            own = [e for e in r.get("evidence", []) if e.get("content_id") == k[0] and e.get("source_type") == "compiled_text"]
            own = own or [x for x in [evidence(k[0], labels)] if x]
            pe = evidence(pn["content_id"], labels)
            if not (own and pe):
                continue
            r.update(status="연결", predecessor={"content_id": pn["content_id"], "notice_no": pn["notice_no"], "date": pn["date"],
                                               "district": D, "target_index": pi},
                     evidence=own + [pe], cycle=None, order=None, prior_cited=r.get("cited_notice_no"), cited_notice_no=None,
                     basis="본문이 인용한 선행 고시를 목록에 추가해 연결(사용자 승인)",
                     reason=f"본문이 인용한 2017년 이전 선행 고시 {pn['notice_no']}를 목록에 추가해 연결한다.",
                     review_flag=(r.get("review_flag") or "") or None)
            linked += 1
        for r in recs.values():
            if r["status"] == "연결":
                r["cycle"] = r["order"] = None
        view = {(r["content_id"], r["target_index"]): r for r in auto + list(recs.values())}
        recompute(list(recs.values()), view)
        (WORKFLOW / "approval-link-agent-drafts" / f"{D}.json").write_text(
            json.dumps({"district": D, "records": list(recs.values())}, ensure_ascii=False, indent=1), encoding="utf-8")
        try:
            res = accept.accept(D)
        except Exception as exc:  # noqa: BLE001
            res = f"FAIL {str(exc)[:160]}"
        summary[D] = (linked, res)
        print(D, linked, res)
    return summary


if __name__ == "__main__":
    main()
