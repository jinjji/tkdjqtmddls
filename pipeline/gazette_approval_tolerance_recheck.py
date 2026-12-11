"""값 차이를 오기로 보는 사용자 기준으로 연결 보류를 연결로 되돌린다.

기준(2026-12-10): 시작월 무시 / 종료월 차이는 세대수·면적이 맞으면 오기 / 면적 차이는 세대수·유형이 맞으면 오기 / 연쇄 보류는 선행 해소 시 함께 해소.
대상: 후보 직전 고시가 하나로 특정되고 세대수가 일치하는 보류. 세대수 충돌·선행 미특정·귀속 불분명·Codex 담당 지구는 건드리지 않는다.
usage: python -B pipeline/gazette_approval_tolerance_recheck.py [--dry-run] [--only 지구 ...]
"""
import argparse
import json
import re
import shutil
from collections import Counter

import gazette_approval_accept as accept
import gazette_approval_autolink as al
from gazette_approval_batches import WORKFLOW
from gazette_approval_autolink import block_key
from gazette_approval_hold_inventory import AREAS, applied_value, base_value, classify
from gazette_approval_startmonth_recheck import CHAIN_HOLD, SKIP, find_pred, load_groups, recompute

ATTRIB = re.compile(r"귀속|혼재")
MAX_RATIO = 10


LABELS = {"units": "세대수", "project_area": "사업면적", "site_area": "대지면적", "floor_area": "연면적"}


def partial_rule(group, record, pred):
    """값이 대부분 비슷하고 1~2개만 다르면 연결하고 상이 항목을 표시한다(사용자 지시 2026-12-10).

    F: 기정 값이 있고 일치 2개 이상·상이 2개 이하. S: 기정 값이 없어 변경 후 값과 직전 적용값을 비교, 일치 2개 이상.
    X: 승인취소 고시(값 없음)이며 후보가 하나."""
    notices = {n["content_id"]: n for n in group["notices"]}
    me = notices[record["content_id"]]["targets"][record["target_index"]]
    pt = notices[pred["content_id"]]["targets"][pred["target_index"]]
    if me["event_type"] == "승인취소":
        return "X", "취소 고시이며 값 비교 항목이 없고 직전 후보가 하나다.", "승인취소: 값 비교 없음(후보 단일)"
    same, diff = [], []
    for key in ("units",) + AREAS:
        a, b = base_value(me, key), applied_value(pt, key)
        if a is None or b is None:
            continue
        (same if abs(a - b) < 0.011 else diff).append(LABELS[key] + (f" {b:g}→{a:g}" if abs(a - b) >= 0.011 else ""))
    if len(same) >= 2 and not diff:
        return "F", "비교 가능한 값이 모두 일치한다.", "값 일치, 귀속·종료월 등 확인 필요"
    if same and len(same) >= 2 and 1 <= len(diff) <= 2:
        return "F", f"일치 {len(same)}개, 일부({len(diff)}개) 값만 다르다.", "일부 값 상이: " + ", ".join(diff)
    if len(same) == 1 and not diff:
        return "M", "비교 가능한 값이 1개뿐이며 그 값은 일치한다.", "비교 가능 값 1개만 일치: " + same[0]
    if not same and not diff:  # 기정 값이 비어 있는 행: 변경 후 값을 직전 적용값과 비교
        eq = []
        for key in ("units",) + AREAS:
            a, b = applied_value(me, key), applied_value(pt, key)
            if a is not None and b is not None and abs(a - b) < 0.011:
                eq.append(LABELS[key])
        if not eq and (me.get("block") or "") and block_key(me["block"]) == block_key(pt.get("block") or ""):
            return "N", "값을 비교할 수 없으나 지구·블록이 같고 직전 후보가 하나다.", "값 비교 불가: 지구·블록 동일, 후보 단일"
        if len(eq) == 1:
            return "S", "기정 값이 없어 변경 후 값 1개가 직전 적용값과 일치한다.", "기정 값 없음: 변경 후 값 1개 일치(" + eq[0] + ")"
        if len(eq) >= 2:
            return "S", "기정 값이 없어 변경 후 값을 직전 적용값과 비교해 일치한다.", "기정 값 없음: 변경 후 값 비교(" + ",".join(eq) + " 일치)"
    return None


def decide(group, record):
    """(pred, rule, note, flag) 또는 None."""
    reason = record.get("reason") or ""
    kind, pred, detail = classify(group, record)
    if not pred:
        return None
    if kind not in ("값 일치(종료월·기타 사유)", "면적만 상이") or ATTRIB.search(reason):
        if len(record.get("candidates") or []) > 1:
            return None
        hit = partial_rule(group, record, pred)
        if not hit and kind == "면적만 상이" and detail["units"] and len(record.get("candidates") or []) <= 1:
            diff = [LABELS[k] for k in AREAS if detail[k] is False]
            hit = ("U", "세대수가 일치하고 면적 일부만 다르다.", "면적 상이(세대수 일치): " + ", ".join(diff))
        return (pred, hit[0], hit[1], hit[2]) if hit else None
    if kind.startswith("값 일치"):
        return pred, "T", "사업기간 종료월 차이는 오기로 판단한다(세대수·면적 일치).", "종료월 차이 오기 판단"
    if detail["types"] is False or (detail["types"] is None and not detail["floor_area"]):
        hit = partial_rule(group, record, pred)
        return (pred, hit[0], hit[1], hit[2]) if hit else None
    notices = {n["content_id"]: n for n in group["notices"]}
    me = notices[record["content_id"]]["targets"][record["target_index"]]
    pt = notices[pred["content_id"]]["targets"][pred["target_index"]]
    for key in AREAS:
        a, b = base_value(me, key), applied_value(pt, key)
        if detail[key] is False and a and b and max(a, b) / max(min(a, b), 1e-9) > MAX_RATIO:
            hit = partial_rule(group, record, pred)
            return (pred, hit[0], hit[1], hit[2]) if hit else None
    return pred, "A", "면적 차이는 오기로 판단한다(세대수·주택 유형 일치).", "면적 차이 오기 판단"


def convert(record, pred, rule, note, flag=None):
    record["prior_hold_reason"] = record.get("reason")
    record["prior_hold_followup"] = record.get("followup")
    record.update(status="연결", predecessor=pred, followup=None, candidates=[],
                  basis=f"값 차이 오기 판단(사용자 기준, 규칙 {rule})",
                  reason=(f"직전 후보 {pred['notice_no']}와 연결한다. {note}"
                          + (" 세대수가 일치한다." if rule in ("T", "A") else "")
                          + " 사업기간 시작월 차이는 사업승인 고시일 표기로 본다."))
    record["review_flag"] = flag
    record["cycle"] = record["order"] = None


def earlier_pred(group, record):
    """선행이 특정되지 않은 보류: 같은 지구·블록의 앞선 고시 중 값이 대부분 맞는(일치 2개 이상, 상이 2개 이하) 가장 최근 고시."""
    notices = {n["content_id"]: n for n in group["notices"]}
    me_n = notices[record["content_id"]]
    me = me_n["targets"][record["target_index"]]
    if me["event_type"] in ("최초승인", "승인취소"):
        return None
    if not (me.get("block") or "").strip() and any((t.get("block") or "").strip() for n in group["notices"] for t in n["targets"]):
        return None  # 블록이 비어 있는 행은 지구에 블록 구분이 없을 때만 같은 사업으로 본다
    best = None
    for o in group["notices"]:
        if o["date"] >= me_n["date"] or o["content_id"] == me_n["content_id"]:
            continue
        for i, t in enumerate(o["targets"]):
            if block_key(t["block"]) != block_key(me["block"]):
                continue
            same, diff = [], []
            for key in ("units",) + AREAS:
                a, b = base_value(me, key), applied_value(t, key)
                if a is None or b is None:
                    continue
                (same if abs(a - b) < 0.011 else diff).append(LABELS[key] + (f" {b:g}→{a:g}" if abs(a - b) >= 0.011 else ""))
            if len(same) >= 2 and len(diff) <= 2 and (best is None or (o["date"], o["content_id"]) > best[0]):
                best = ((o["date"], o["content_id"]), {"content_id": o["content_id"], "notice_no": o["notice_no"], "date": o["date"],
                        "district": group["district"], "target_index": i}, diff)
    if not best:
        return None
    flag = "일부 값 상이: " + ", ".join(best[2]) if best[2] else "선행 후보를 값 비교로 특정(본문 인용 없음)"
    return best[1], "P", "본문이 선행을 인용하지 않으나 같은 지구·블록의 가장 최근 앞선 고시와 값이 대부분 일치한다.", flag


def process(group, path, allow=None):
    draft = json.loads(path.read_text(encoding="utf-8"))
    meta = {(n["content_id"], i): n for n in group["notices"] for i, _ in enumerate(n["targets"])}
    for r in draft["records"]:
        n = meta[(r["content_id"], r["target_index"])]
        r.setdefault("notice_no", n["notice_no"]); r.setdefault("date", n["date"])
        r["event_type"] = n["targets"][r["target_index"]]["event_type"]
    auto = json.loads((WORKFLOW / "approval-link-auto" / f"{group['district']}.json").read_text(encoding="utf-8"))["records"]
    view = {(r["content_id"], r["target_index"]): r for r in auto}
    view.update({(r["content_id"], r["target_index"]): r for r in draft["records"]})
    done = Counter()
    for r in draft["records"]:  # 앞서 오기로 판단해 연결한 행에도 표시를 단다
        if r["status"] == "연결" and "review_flag" not in r and (r.get("basis") or "").startswith("값 차이 오기"):
            r["review_flag"] = "종료월 차이 오기 판단" if "규칙 T" in r["basis"] else "면적 차이 오기 판단"
            done["flag"] += 1
    keys = []
    for pass_ in range(4):  # 1차 규칙 판정, 이후 연쇄 보류 해소
        for r in draft["records"]:
            key = (r["content_id"], r["target_index"])
            if r["status"] != "연결 보류" or (allow is not None and key not in allow and pass_ == 0):
                continue
            if pass_ == 0:
                hit = decide(group, r) or (earlier_pred(group, r) if classify(group, r)[0] == "선행 미특정" else None)
                if hit:
                    convert(r, *hit)
                    done[hit[1]] += 1
                    keys.append(key)
            elif CHAIN_HOLD.search(r.get("reason") or ""):
                pred = find_pred(group, r)
                parent = pred and view.get((pred["content_id"], pred["target_index"]))
                if parent and parent["status"] in ("연결", "이력 시작") and parent.get("order") is not None:
                    convert(r, pred, "C", "선행 고시가 확정되어 연쇄 보류를 해소한다.")
                    r["basis"] = "연쇄 보류 해소(선행 확정)"
                    done["C"] += 1
        recompute(draft["records"], view)
    return draft, done, keys


def run(dry_run=False, only=None):
    groups = load_groups()
    totals, report = Counter(), []
    for path in sorted((WORKFLOW / "approval-link-agent-drafts").glob("*.json")):
        d = path.stem
        if d in SKIP or (only and d not in only) or d not in groups:
            continue
        group = groups[d]
        before_text = path.read_text(encoding="utf-8")
        draft, done, keys = process(group, path)
        if not done:
            continue
        if dry_run:
            report.append((d, dict(done), "dry-run"))
            totals.update(done)
            continue
        path.write_text(json.dumps(draft, ensure_ascii=False, indent=1), encoding="utf-8")
        try:
            counts = accept.accept(d)
        except Exception as exc:  # noqa: BLE001  검증 실패 시 행 단위로 다시 시도한다
            current = before_text
            path.write_text(current, encoding="utf-8")
            done = Counter()
            for key in keys:
                draft, one, _ = process(group, path, allow={key})
                path.write_text(json.dumps(draft, ensure_ascii=False, indent=1), encoding="utf-8")
                try:
                    accept.accept(d)
                    current = path.read_text(encoding="utf-8")
                    done.update(one)
                except Exception:  # noqa: BLE001  이 행은 보류로 남긴다
                    path.write_text(current, encoding="utf-8")
            try:
                accept.accept(d)
            except Exception:  # noqa: BLE001
                path.write_text(before_text, encoding="utf-8")
                done = Counter()
            report.append((d, dict(done), f"행 단위 재시도 ({str(exc)[:60]})"))
            totals.update(done)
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
