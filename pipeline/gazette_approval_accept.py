"""Combine rule-based (auto) records with agent drafts, run the shared verifier, and save.

usage: pipeline/gazette_approval_accept.py <district> [<district> ...]
Saves workflow/approval-link-agent/<district>.json only when verification passes.
"""
import json
import sqlite3
import sys

import gazette_approval_autolink as autolink
from gazette_approval_batches import GROUPED, WORKFLOW, verify


def squash(text):
    return "".join(text.split())


def repair_evidence(item):
    """에이전트 발췌를 파일의 실제 줄로 다시 맞춘다(공백·줄 위치 오차 보정). 못 찾는 발췌는 버린다."""
    lines = open(item["source_path"], encoding="utf-8").read().splitlines()
    found = []
    for excerpt in item.get("excerpts", []):
        key = squash(excerpt)
        hit = next((n for n, line in enumerate(lines, 1) if key and key in squash(line)), None)
        if hit:
            found.append((hit, lines[hit - 1]))
    if not found:
        return False
    item["excerpts"] = [text for _, text in found]
    item["lines"] = [min(n for n, _ in found), max(n for n, _ in found)]
    return True


def accept(district):
    group = next(g for g in json.loads((WORKFLOW / GROUPED).read_text(encoding="utf-8"))["districts"]
                 if g["district"] == district)
    auto = json.loads((WORKFLOW / "approval-link-auto" / f"{district}.json").read_text(encoding="utf-8"))
    draft_path = WORKFLOW / "approval-link-agent-drafts" / f"{district}.json"
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    meta = {(n["content_id"], i): n for n in group["notices"] for i, _ in enumerate(n["targets"])}
    records = {(r["content_id"], r["target_index"]): r for r in auto["records"]}
    for r in draft["records"]:
        key = (r["content_id"], r["target_index"])
        if key in records:
            raise ValueError(f"{district}: 자동 확정 행을 에이전트가 덮어씀 {key}")
        for ev in r.get("evidence", []):
            if ev.get("source_type") == "compiled_text" and not repair_evidence(ev):
                raise ValueError(f"{district}: 재현되는 발췌가 없음 {key} {ev['content_id']}")
        pred = r.get("predecessor")
        if r["status"] == "연결" and pred and pred["content_id"] not in {e["content_id"] for e in r.get("evidence", [])}:
            labels = list({district, *group.get("source_district_labels", [])})
            extra = autolink.evidence_for(pred["content_id"], labels, [])
            if extra:  # 선행 고시 쪽 증빙이 빠졌으면 지구명 줄로 보충
                r.setdefault("evidence", []).append(extra)
        n = meta[key]
        target = n["targets"][key[1]]
        r.update({"district": district, "notice_no": n["notice_no"], "date": n["date"],
                  "official_url": n["official_url"], "event_type": target["event_type"],
                  "district_label": target["district_label"], "block": target["block"],
                  "project_name": target["project_name"]})
        if r["status"] == "연결":
            r.setdefault("project_id", f"{district}|{target['block'] or target['location'][:20]}")
        records[key] = r
    ordered = sorted(records.values(), key=lambda r: (r["date"], r["content_id"], r["target_index"]))
    for r in ordered:  # 연결 행은 선행 행의 사업 ID를 그대로 이어받는다
        pred = r.get("predecessor")
        if r["status"] == "연결" and pred and pred.get("district") == district:
            parent = records.get((pred["content_id"], pred["target_index"]))
            if parent and parent.get("project_id"):
                r["project_id"] = parent["project_id"]
        elif r["status"] in ("이력 시작", "연결 보류") and not r.get("project_id"):
            r["project_id"] = f"{district}|{r['block'] or r['content_id'][-8:]}"
    result = {"district": district, "notice_count": group["notice_count"],
              "target_count": group["target_count"],
              "records": sorted(records.values(), key=lambda r: (r["date"], r["content_id"], r["target_index"]))}
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE official_pages (content_id, viewer_page, notice_no, date, official_url, text)")
    counts = verify(group, result, db)
    out = WORKFLOW / "approval-link-agent"
    out.mkdir(exist_ok=True)
    (out / f"{district}.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    return dict(counts)


if __name__ == "__main__":
    for name in sys.argv[1:]:
        try:
            print(name, "OK", accept(name))
        except Exception as exc:  # noqa: BLE001 - report every district's failure reason
            print(name, "FAIL", exc)
