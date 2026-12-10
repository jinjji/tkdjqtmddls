"""지구명 통일(2026-12-10): 같은 사업의 표기 차이를 합친 지구의 승인 연결을 다시 만든다.

1) gazette_group_districts.ALIASES로 지구를 합친 뒤 2) 합친 지구의 자동 연결을 다시 돌리고
3) 옛 지구별 에이전트·자동 결과를 새 지구로 옮기고 4) 범위 밖 선행으로 남았던 행 중 합친 뒤 같은 블록의
앞선 고시가 생긴 행을 값 비교로 연결(표시)한다.
"""
import json
import sys
from pathlib import Path

import gazette_approval_accept as accept
import gazette_approval_autolink as al
from gazette_approval_batches import GROUPED, WORKFLOW
from gazette_approval_startmonth_recheck import recompute
from gazette_approval_tolerance_recheck import earlier_pred

BACKUP = Path(sys.argv[1])
FAMILIES = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
sig = lambda t: (t["block"], t["project_name"], t["event_type"])


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    old_groups = {g["district"]: g for g in read(BACKUP / "승인연결_지구별_사업대상.json")["districts"]}
    new_groups = {g["district"]: g for g in read(WORKFLOW / GROUPED)["districts"]}
    al.run(WORKFLOW, only=set(FAMILIES))
    for C, olds in FAMILIES.items():
        g = new_groups[C]
        labels = list({C, *g.get("source_district_labels", [])})
        new_key = {(n["content_id"], sig(t)): (n["content_id"], i) for n in g["notices"] for i, t in enumerate(n["targets"])}
        meta = {(n["content_id"], i): n for n in g["notices"] for i, _ in enumerate(n["targets"])}
        auto = read(WORKFLOW / "approval-link-auto" / f"{C}.json")["records"]
        auto_keys = {(r["content_id"], r["target_index"]) for r in auto}
        carried = {}
        for od in olds:
            og = old_groups[od]
            old_sig = {(n["content_id"], i): (n["content_id"], sig(t)) for n in og["notices"] for i, t in enumerate(n["targets"])}
            recs = {}
            for layer in ("approval-link-auto", "approval-link-agent"):
                p = BACKUP / layer / f"{od}.json"
                if not p.exists():
                    continue
                for r in read(p)["records"]:
                    recs[(r["content_id"], r["target_index"])] = r
            for k, r in recs.items():
                nk = new_key[old_sig[k]]
                if nk in auto_keys:
                    continue
                r = json.loads(json.dumps(r))
                r["content_id"], r["target_index"] = nk
                pred = r.get("predecessor")
                if pred:
                    pk = new_key[old_sig[(pred["content_id"], pred["target_index"])]]
                    pred.update(content_id=pk[0], target_index=pk[1], district=C)
                if r.get("project_id"):
                    r["project_id"] = C + "|" + r["project_id"].split("|", 1)[-1]
                carried[nk] = r
        recs = list(carried.values())
        for r in recs:
            n = meta[(r["content_id"], r["target_index"])]
            r.update(notice_no=n["notice_no"], date=n["date"], event_type=n["targets"][r["target_index"]]["event_type"])
        converted = []
        has_block = any((t.get("block") or "").strip() for n in g["notices"] for t in n["targets"])
        for r in recs:
            if r["status"] != "범위 밖 선행 고시" or r["event_type"] in ("최초승인", "승인취소"):
                continue
            hit = earlier_pred(g, r)
            if not hit:
                continue
            pred, rule, note, flag = hit
            own = [e for e in r.get("evidence", []) if e.get("content_id") == r["content_id"] and e.get("source_type") == "compiled_text"]
            own = own or [x for x in [al.evidence_for(r["content_id"], labels, [])] if x]
            pe = al.evidence_for(pred["content_id"], labels, [])
            if not (own and pe):
                continue
            r.update(status="연결", predecessor=pred, evidence=own + [pe], cited_notice_no=None, cycle=None, order=None,
                     review_flag="지구명 통일 후 연결: " + flag,
                     basis="지구명 통일 후 같은 블록의 앞선 고시와 값 비교",
                     reason=f"지구명 표기가 달라 분리돼 있던 같은 사업의 앞선 고시 {pred['notice_no']}와 연결한다. {note}")
            converted.append((r["notice_no"], r["block"], pred["notice_no"], flag))
        for r in recs:
            if r["status"] == "연결":
                r["cycle"] = r["order"] = None
        view = {(r["content_id"], r["target_index"]): r for r in auto + recs}
        recompute(recs, view)
        dp = WORKFLOW / "approval-link-agent-drafts" / f"{C}.json"
        dp.write_text(json.dumps({"district": C, "records": recs}, ensure_ascii=False, indent=1), encoding="utf-8")
        try:
            res = accept.accept(C)
        except Exception as exc:  # noqa: BLE001
            res = f"FAIL {str(exc)[:200]}"
        print(C, "auto", len(auto), "이월", len(recs), "연결로 전환", len(converted), res)
        for c in converted:
            print("   ", *c)


if __name__ == "__main__":
    main()
