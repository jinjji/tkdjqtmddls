"""사업기간 '시작월' 불일치만으로 보류된 행을 연결로 되돌린다(사용자 기준: 시작월은 사업승인 고시일이라 비교하지 않는다).

보류 사유가 시작월뿐인 행은 사람이 골라 `CONVERT`에 넣었다. 종료월·면적·세대수 불일치나 선행 미특정 보류는 건드리지 않는다.
선행이 연결로 확정된 뒤의 '선행 보류' 연쇄 보류도 함께 풀고, 회차·차수를 선행 값에서 다시 계산한다.
"""
import json
import re
import sys
from pathlib import Path

import gazette_approval_accept as accept
from gazette_approval_autolink import block_key
from gazette_approval_batches import GROUPED, WORKFLOW

SKIP = {"서귀포성산", "영덕영해", "창원반계", "오산세교2", "천안신부", "김제대검산"}  # Codex 담당
CHAIN_HOLD = re.compile(r"선행.{0,12}보류|보류.{0,6}상태|보류라|보류이")


def load_groups():
    return {g["district"]: g for g in json.loads((WORKFLOW / GROUPED).read_text(encoding="utf-8"))["districts"]}


def find_pred(group, record):
    """보류 초안이 가리키는 직전 후보를 (고시, target_index)로 찾는다."""
    notices = {n["content_id"]: n for n in group["notices"]}
    by_no = {n["notice_no"].split("제")[-1]: n for n in group["notices"]}
    own = record["content_id"]
    cands = [e["content_id"] for e in record.get("evidence", []) if e["content_id"] != own]
    cands = list(dict.fromkeys(cands))
    notice = notices.get(cands[0]) if len(cands) == 1 else None
    if notice is None:
        for c in record.get("candidates") or []:
            if c.get("content_id") in notices:
                notice = notices[c["content_id"]]
                break
            no = (c.get("notice_no") or "").split("제")[-1]
            if no in by_no:
                notice = by_no[no]
                break
    if notice is None:
        return None
    me = notices[own]["targets"][record["target_index"]]
    targets = notice["targets"]
    if len(targets) == 1:
        index = 0
    else:
        same = [i for i, t in enumerate(targets) if block_key(t["block"]) == block_key(me["block"])]
        if len(same) != 1:
            return None
        index = same[0]
    return {"content_id": notice["content_id"], "notice_no": notice["notice_no"], "date": notice["date"],
            "district": group["district"], "target_index": index}


def convert(record, pred, note):
    record["prior_hold_reason"] = record.get("reason")
    record["prior_hold_followup"] = record.get("followup")
    record.update(status="연결", predecessor=pred, followup=None, candidates=[],
                  basis="사업기간 시작월 불일치 재판정(사용자 기준)",
                  reason=f"{note} 직전 후보 {pred['notice_no']}와 세대·면적·종료월이 일치하고 설명되지 않는 충돌이 없다. "
                         "사업기간 시작월 차이는 '사업승인 고시일' 표기로 설명되는 것으로 본다.")
    record["cycle"] = record["order"] = None


def recompute(drafts, merged_view):
    """연결 행의 회차·차수를 선행 값에서 채운다(선행이 확정돼야 채움)."""
    changed = True
    while changed:
        changed = False
        for r in sorted(drafts, key=lambda r: (r["date"], r["content_id"])):
            if r["status"] != "연결" or not r.get("predecessor") or (r.get("cycle") and r.get("order") is not None):
                continue
            p = merged_view.get((r["predecessor"]["content_id"], r["predecessor"]["target_index"]))
            if not p or p.get("cycle") is None or p.get("order") is None:
                continue
            r["cycle"] = p["cycle"]
            r["order"] = p["order"] + (1 if r["event_type"] in ("변경승인", "승인취소") else 0)
            changed = True


def run(convert_keys):
    groups = load_groups()
    by_district = {}
    for d, c, ti in convert_keys:
        by_district.setdefault(d, set()).add((c, ti))
    report = []
    for d, keys in by_district.items():
        if d in SKIP:
            continue
        path = WORKFLOW / "approval-link-agent-drafts" / f"{d}.json"
        draft = json.loads(path.read_text(encoding="utf-8"))
        group = groups[d]
        meta = {(n["content_id"], i): n for n in group["notices"] for i, _ in enumerate(n["targets"])}
        for r in draft["records"]:
            n = meta[(r["content_id"], r["target_index"])]
            r.setdefault("notice_no", n["notice_no"]); r.setdefault("date", n["date"])
            r["event_type"] = n["targets"][r["target_index"]]["event_type"]
        auto = json.loads((WORKFLOW / "approval-link-auto" / f"{d}.json").read_text(encoding="utf-8"))["records"]
        view = {(r["content_id"], r["target_index"]): r for r in auto}
        view.update({(r["content_id"], r["target_index"]): r for r in draft["records"]})
        done = set()
        for pass_ in range(3):  # 1차: 시작월 보류, 2~3차: 선행이 확정된 연쇄 보류
            for r in draft["records"]:
                key = (r["content_id"], r["target_index"])
                if r["status"] != "연결 보류" or key in done:
                    continue
                primary = key in keys and pass_ == 0
                chain = pass_ > 0 and CHAIN_HOLD.search(r.get("reason") or "")
                if not (primary or chain):
                    continue
                pred = find_pred(group, r)
                if not pred:
                    continue
                parent = view.get((pred["content_id"], pred["target_index"]))
                if chain and not (parent and parent["status"] in ("연결", "이력 시작") and parent.get("order") is not None):
                    continue
                convert(r, pred, "사업기간 시작월 외 충돌이 없다." if primary else "선행 고시가 확정되어 연쇄 보류를 해소한다.")
                done.add(key)
            recompute(draft["records"], view)
        path.write_text(json.dumps(draft, ensure_ascii=False, indent=1), encoding="utf-8")
        try:
            counts = accept.accept(d)
        except Exception as exc:  # noqa: BLE001
            counts = f"FAIL {exc}"
        report.append((d, len(done), counts))
    return report


if __name__ == "__main__":
    keys = [tuple(x) for x in json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))]
    for row in run(keys):
        print(*row)
