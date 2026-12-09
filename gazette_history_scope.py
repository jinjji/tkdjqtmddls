"""Track the fixed 2,253 previously processed notices separately from all notices."""
from collections import Counter
from contextlib import closing
import csv
import json
import sqlite3

from gazette_text_review_save import COVERED, PENDING, OUTPUT, queue_db


def run():
    destination = OUTPUT / "workflow" / "history-first-pass"
    manifest = destination / "processed-2253.jsonl"
    if manifest.exists():
        notices = [json.loads(line) for line in manifest.read_text().splitlines()]
    else:
        with closing(queue_db()) as db:
            notices = [dict(row) for row in db.execute(
                COVERED + "SELECT n.* FROM notices n WHERE NOT (" + PENDING
                + ") ORDER BY published_date, content_id"
            )]
        if len(notices) != 2253:
            raise ValueError(f"기존 처리 완료 목록이 2,253건과 다릅니다: {len(notices)}")
        manifest.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in notices))
    ids = {row["content_id"] for row in notices}
    if len(notices) != 2253 or len(ids) != 2253:
        raise ValueError("고정 목록의 건수 또는 고시 ID 중복 오류")
    with closing(sqlite3.connect(destination / "history.sqlite")) as db, db:
        rows = [json.loads(payload) for payload, in db.execute("""
            SELECT coalesce(f.record_json, h.record_json)
            FROM history h LEFT JOIN followup f USING (occurrence_id)
        """)]
        selected = [row for row in rows if row["content_id"] in ids]
        by_notice = {}
        for row in selected:
            by_notice.setdefault(row["content_id"], []).append(row)
        if set(by_notice) != ids:
            raise ValueError("목표 고시별 판정 누락")
        completed = sum(all(row["status"] in {"연결", "이력 시작", "범위 밖"} for row in group)
                        for group in by_notice.values())
        summary = {
            "target_notices": len(ids), "occurrences": len(selected),
            "matched_work_notices": len(by_notice),
            "resolved_notices": completed, "unresolved_notices": len(ids) - completed,
            "officially_reviewed_notices": sum(all(row["evidence"] for row in group)
                                               for group in by_notice.values()),
            "results": dict(Counter(row["status"] for row in selected)),
            "unresolved_rows_with_candidates": sum(bool(row.get("candidates")) for row in selected
                                                   if row["status"] in {"연결 보류", "처리 오류"}),
            "hold_reasons": dict(Counter(row["reason"] for row in selected if row["status"] == "연결 보류")),
        }
        db.execute("CREATE TABLE IF NOT EXISTS processed_scope (content_id TEXT PRIMARY KEY, record_json TEXT NOT NULL)")
        db.execute("DELETE FROM processed_scope")
        db.executemany("INSERT INTO processed_scope VALUES (?, ?)",
                       ((row["content_id"], json.dumps(row, ensure_ascii=False)) for row in notices))
        db.execute("DROP VIEW IF EXISTS processed_history")
        db.execute("CREATE VIEW processed_history AS SELECT h.* FROM history h JOIN processed_scope s "
                   "ON json_extract(h.record_json,'$.content_id')=s.content_id")
        db.execute("DROP VIEW IF EXISTS processed_followup")
        db.execute("CREATE VIEW processed_followup AS SELECT h.* FROM followup h JOIN processed_scope s "
                   "ON json_extract(h.record_json,'$.content_id')=s.content_id")
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("연결 DB 무결성 검사 실패")
    (destination / "processed-2253-summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    fields = ["content_id", "notice_no", "published_date", "district", "block", "event_type",
              "status", "match_assessment", "reason", "occurrence_id", "predecessor_id", "prior_notice_no", "official_url",
              "candidate_notice_nos", "candidate_count", "next_source"]
    with (destination / "processed-2253-history.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows({**row, "candidate_notice_nos": " / ".join(sorted({
            candidate["notice_no"] for candidate in row.get("candidates", []) if candidate.get("notice_no")
        })), "candidate_count": len(row.get("candidates", []))} for row in selected)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    run()
