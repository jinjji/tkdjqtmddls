"""값 차이를 오기로 보는 사용자 기준으로 연결 보류를 연결로 되돌린다.

기준(2026-12-10): 시작월 무시 / 종료월 차이는 세대수·면적이 맞으면 오기 / 면적 차이는 세대수·유형이 맞으면 오기 / 연쇄 보류는 선행 해소 시 함께 해소.
대상: 후보 직전 고시가 하나로 특정되고 세대수가 일치하는 보류. 세대수 충돌·선행 미특정·귀속 불분명·Codex 담당 지구는 건드리지 않는다.
usage: python -B gazette_approval_tolerance_recheck.py [--dry-run] [--only 지구 ...]
"""
import argparse
import json
import re
import shutil
from collections import Counter

import gazette_approval_accept as accept
import gazette_approval_autolink as al
from gazette_approval_batches import WORKFLOW
from gazette_approval_hold_inventory import AREAS, applied_value, base_value, classify
from gazette_approval_startmonth_recheck import CHAIN_HOLD, SKIP, find_pred, load_groups, recompute

ATTRIB = re.compile(r"귀속|혼재|표기|구분")
MAX_RATIO = 10


def decide(group, record):
    """(rule, note) 또는 None."""
    reason = record.get("reason") or ""
    kind, pred, detail = classify(group, record)
    if not pred or ATTRIB.search(reason) or kind not in ("값 일치(종료월·기타 사유)", "면적만 상이"):
        return None
    if kind.startswith("값 일치"):
        return pred, "T", "사업기간 종료월 차이는 오기로 판단한다(세대수·면적 일치)."
    if detail["types"] is False:
        return None
    if detail["types"] is None and not detail["floor_area"]:
        return None  # 유형 정보가 없으면 연면적까지 일치해야 한다
    notices = {n["content_id"]: n for n in group["notices"]}
    me = notices[record["content_id"]]["targets"][record["target_index"]]
    pt = notices[pred["content_id"]]["targets"][pred["target_index"]]
    for key in AREAS:
        a, b = base_value(me, key), applied_value(pt, key)
        if detail[key] is False and a and b and max(a, b) / max(min(a, b), 1e-9) > MAX_RATIO:
            return None
    return pred, "A", "면적 차이는 오기로 판단한다(세대수·주택 유형 일치)."


def convert(record, pred, rule, note):
    record["prior_hold_reason"] = record.get("reason")
    record["prior_hold_followup"] = record.get("followup")
    record.update(status="연결", predecessor=pred, followup=None, candidates=[],
                  basis=f"값 차이 오기 판단(사용자 기준, 규칙 {rule})",
                  reason=f"직전 후보 {pred['notice_no']}와 세대수가 일치하고 {note} 사업기간 시작월 차이는 사업승인 고시일 표기로 본다.")
    record["cycle"] = record["order"] = None


def run(dry_run=False, only=None):
    groups = load_groups()
    totals, report = Counter(), []
    for path in sorted((WORKFLOW / "approval-link-agent-drafts").glob("*.json")):
        d = path.stem
        if d in SKIP or (only and d not in only) or d not in groups:
            continue
        group = groups[d]
        draft = json.loads(path.read_text(encoding="utf-8"))
        before_text = path.read_text(encoding="utf-8")
        meta = {(n["content_id"], i): n for n in group["notices"] for i, _ in enumerate(n["targets"])}
        for r in draft["records"]:
            n = meta[(r["content_id"], r["target_index"])]
            r.setdefault("notice_no", n["notice_no"]); r.setdefault("date", n["date"])
            r["event_type"] = n["targets"][r["target_index"]]["event_type"]
        auto = json.loads((WORKFLOW / "approval-link-auto" / f"{d}.json").read_text(encoding="utf-8"))["records"]
        view = {(r["content_id"], r["target_index"]): r for r in auto}
        view.update({(r["content_id"], r["target_index"]): r for r in draft["records"]})
        done = Counter()
        for pass_ in range(4):  # 1차 T·A 규칙, 이후 연쇄 보류 해소
            for r in draft["records"]:
                if r["status"] != "연결 보류":
                    continue
                if pass_ == 0:
                    hit = decide(group, r)
                    if hit:
                        convert(r, *hit)
                        done[hit[1]] += 1
                elif CHAIN_HOLD.search(r.get("reason") or ""):
                    pred = find_pred(group, r)
                    parent = pred and view.get((pred["content_id"], pred["target_index"]))
                    if parent and parent["status"] in ("연결", "이력 시작") and parent.get("order") is not None:
                        convert(r, pred, "C", "선행 고시가 확정되어 연쇄 보류를 해소한다.")
                        r["basis"] = "연쇄 보류 해소(선행 확정)"
                        done["C"] += 1
            recompute(draft["records"], view)
        if not done:
            continue
        if dry_run:
            report.append((d, dict(done), "dry-run"))
        else:
            shutil.copy(path, WORKFLOW / "pre2017" / f"tol_before_{d}.json") if False else None
            path.write_text(json.dumps(draft, ensure_ascii=False, indent=1), encoding="utf-8")
            try:
                counts = accept.accept(d)
            except Exception as exc:  # noqa: BLE001  검증 실패 지구는 원래대로 되돌린다
                path.write_text(before_text, encoding="utf-8")
                report.append((d, dict(done), f"FAIL {str(exc)[:120]}"))
                continue
            report.append((d, dict(done), counts))
        totals.update(done)
    return totals, report


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", nargs="*")
    args = ap.parse_args()
    totals, report = run(args.dry_run, set(args.only) if args.only else None)
    for row in report:
        print(*row)
    print(dict(totals))
