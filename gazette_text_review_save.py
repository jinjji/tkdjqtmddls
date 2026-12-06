"""Queue, excerpt and save local gazette text reviews by content ID."""
import argparse
import hashlib
from urllib.parse import urlsplit
import json
import re
import sqlite3
import sys
from uuid import uuid4
from collections import defaultdict
from contextlib import closing
from itertools import islice
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / ".baze-files/outputs/history_2017_2026"
TEXT_DB = OUTPUT / "notice_district_block_text_review.sqlite"
BASE_DB = OUTPUT / "notice_district_block_followup_review.sqlite"
PDF_DB = OUTPUT / "notice_district_block_pdf_review.sqlite"
STRICT_HEADER = re.compile(
    r"^\s*[◉●○]\s*[^\n]{0,100}?(?:고시|공고|훈령|예규)\s*(?:제\s*)?"
    r"\d{1,4}\s*(?:-\s*\d+)?\s*호[^\n]*$",
    re.M,
)
NOTICE_NO = re.compile(r"제\s*(\d{1,4})\s*-\s*(\d+)\s*호|제\s*(\d+)\s*호")
ANNEX = re.compile(r"^\s*[\[〔【<(]?\s*(?:붙임|별첨|별표)(?:\s*\d|\s*[\]〕】>)]|\s*$)")
STATUS = ("1차 완료", "후속 검토")
VERIFIED_BODY_BOUNDS = {
    # Reviewed against the notice title, publication date, and adjacent headings.
    "00000000000000001609824001529000": (24, 51, "◉국토교통부고시제202-1222호"),
    "I0000000000000001697764616638000": (1, 84, "◉공공주택본부고시 제2023-594호"),
    "I0000000000000001740633956404000": (
        1, 49, "○ 국토교통부고시제제2025-97호(공공주택건설 사업계획 승인 및 지형도면 등"
    ),
}


def _notice_key(value):
    match = NOTICE_NO.search(value or "")
    if match:
        return (match.group(1) or "", match.group(2) or match.group(3))
    header_match = re.search(r"(?:고시|공고|훈령|예규)\s*(\d{1,4})\s*-\s*(\d+)\s*호", value or "")
    return header_match.groups() if header_match else None


def readonly(path):
    db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    return db


def source_notice(db, cid):
    row = db.execute("SELECT * FROM notices WHERE content_id = ?", (cid,)).fetchone()
    if row is None:
        raise ValueError(f"등록되지 않은 콘텐츠 ID: {cid}")
    return dict(row)


def queue_db():
    db = readonly(BASE_DB)
    db.execute("ATTACH ? AS pdf", (PDF_DB.as_uri() + "?mode=ro",))
    db.execute("ATTACH ? AS reviewed", (TEXT_DB.as_uri() + "?mode=ro",))
    return db


COVERED = """
WITH baseline AS (
    SELECT DISTINCT t.content_id FROM targets t JOIN business_values v
        ON v.content_id=t.content_id AND v.draft_row=t.draft_row
    WHERE t.status='근거 확인' AND trim(t.district)<>''
        AND v.item='세대수' AND trim(v.value)<>''
), json_targets AS (
    SELECT r.content_id, 'pdf' AS source, t.value AS target
    FROM pdf.reviews r, json_each(r.result_json,'$.targets') t
    UNION ALL
    SELECT r.content_id, 'text' AS source, t.value AS target
    FROM reviewed.text_reviews r, json_each(r.result_json,'$.targets') t
    WHERE r.status='1차 완료'
), covered AS (
    SELECT content_id FROM baseline
    UNION
    SELECT j.content_id FROM json_targets j, json_each(j.target,'$.facts') f
    WHERE trim(json_extract(j.target,'$.district')) NOT IN ('','확인필요')
        AND json_extract(f.value,'$.item')='세대수'
        AND trim(json_extract(f.value,'$.value'))<>''
        AND ((j.source='pdf' AND coalesce(json_extract(f.value,'$.status'),'')<>'확인필요')
          OR (j.source='text' AND json_extract(f.value,'$.status')='확인'))
)
"""
PENDING = """NOT EXISTS (SELECT 1 FROM reviewed.text_reviews r WHERE r.content_id=n.content_id)
    AND NOT EXISTS (SELECT 1 FROM covered c WHERE c.content_id=n.content_id)"""


def notice_section(notice):
    path = ROOT / "data" / "pdf_text" / (notice["content_id"] + ".txt")
    try:
        full = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        raise ValueError(f"보유 본문 읽기 실패: {path.name}: {error}") from error
    lines = full.splitlines()
    bounds = VERIFIED_BODY_BOUNDS.get(notice["content_id"])
    if bounds:
        start, stop, header = bounds
        if stop > len(lines) or lines[start - 1].strip() != header:
            raise ValueError(f"확인한 본문 범위가 원문과 일치하지 않습니다: {notice['notice_no']}")
        return path.relative_to(ROOT), len(full), list(enumerate(lines[start - 1:stop], start))
    headings = [i for i, line in enumerate(lines) if STRICT_HEADER.match(line)]
    key = _notice_key(notice["notice_no"])
    agency = re.sub(r"\s+", "", notice["agency"] or "")
    starts = [
        i for i in headings
        if key and _notice_key(lines[i]) == key
        and (not agency or agency in re.sub(r"\s+", "", lines[i]).split("고시", 1)[0])
    ]
    if len(starts) != 1:
        raise ValueError(f"고시 머리글 일치 {len(starts)}건: {notice['notice_no']}")
    start = starts[0]
    stop = next((i for i in headings if i > start), len(lines))
    return path.relative_to(ROOT), len(full), list(enumerate(lines[start:stop], start + 1))


def excerpt(notice, line_range=None):
    path, full_chars, section = notice_section(notice)
    if line_range:
        start, stop = line_range
        if not section[0][0] <= start <= stop <= section[-1][0]:
            raise ValueError("요청 줄이 해당 고시 범위를 벗어납니다")
        selected = [(n, line) for n, line in section if start <= n <= stop]
    elif len(section) <= 45:
        selected = section
    else:
        annex = next((i for i, (_, line) in enumerate(section) if i >= 6 and ANNEX.match(line)), len(section))
        selected = section[:min(annex, 100)]
    return dict(content_id=notice["content_id"], notice_no=notice["notice_no"],
                published_date=notice["published_date"], title=notice["title"],
                body_path=str(path), bounds=[section[0][0], section[-1][0]],
                full_chars=full_chars, excerpt_chars=len("\n".join(s for _, s in selected)),
                lines=selected)


def official_section(source, notice):
    url = urlsplit(source["url"])
    if url.scheme != "https" or url.hostname not in {"gwanbo.go.kr", "www.gwanbo.go.kr"}:
        raise ValueError("대한민국 전자관보 원문 주소가 필요합니다")
    path = (ROOT / source["transcript"]).resolve()
    evidence_dir = OUTPUT / "luna_parallel_737" / "evidence"
    if path.parent != evidence_dir.resolve() or path.name != notice["content_id"] + ".txt":
        raise ValueError("고시 ID와 일치하는 원문 근거 파일이 필요합니다")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != source["sha256"]:
        raise ValueError("원문 근거 파일 체크섬 불일치")
    pages = source["pages"]
    if not pages or any(type(page) is not int or page < 1 for page in pages):
        raise ValueError("확인한 원문 페이지 번호가 필요합니다")
    lines = data.decode("utf-8-sig").splitlines()
    if not lines or _notice_key(lines[0]) != _notice_key(notice["notice_no"]):
        raise ValueError("원문 근거 첫 줄에 해당 고시번호가 필요합니다")
    return path.relative_to(ROOT), len(data), list(enumerate(lines, 1))


def prepare_record(record, notice):
    source = record.get("official_source")
    for key in (("notice_no", "published_date") if source else ("notice_no", "published_date", "body_path")):
        if key in record and record[key] != notice[key]:
            raise ValueError(f"큐 원본과 불일치: {key}")
        record[key] = notice[key]
    status = record["status"]
    if status not in STATUS or (status == STATUS[1] and not record.get("reason", "").strip()):
        raise ValueError("검토 상태와 후속 검토 사유를 확인하세요")
    targets = record["targets"]
    if not isinstance(targets, list) or (status == STATUS[0] and not targets):
        raise ValueError("대상 목록이 필요합니다")
    if source:
        path, _, section = official_section(source, notice)
    elif not targets:
        return record
    else:
        path, _, section = notice_section(notice)
    record["body_path"] = str(path)
    valid_lines = {n for n, line in section if line.strip()}
    for target in targets:
        if status == STATUS[0] and (not target.get("district") or target.get("block_status") not in ("확인", "미기재")):
            raise ValueError("1차 완료에는 확인한 지구와 블록 상태가 필요합니다")
        if target.get("block_status") == "확인" and not target.get("block"):
            raise ValueError("확인한 블록 식별번호가 필요합니다")
        for entry in [target, *target["facts"]]:
            lines = entry.get("lines", [])
            if (not lines and entry.get("status") != "확인필요") or any(type(n) is not int or n not in valid_lines for n in lines):
                raise ValueError("근거 줄이 비었거나 해당 고시 범위를 벗어납니다")
        for fact in target["facts"]:
            value = fact.get("value")
            if fact["status"] not in ("확인", "미기재", "확인필요"):
                raise ValueError("항목 상태를 확인하세요")
            if fact["status"] == "확인":
                if value is None or value == "" or not fact.get("phase"):
                    raise ValueError("확인한 항목에는 값과 기정·변경 구분이 필요합니다")
                if fact["item"] == "세대수" and (type(value) is not int or value < 0):
                    raise ValueError("세대수는 0 이상의 정수로 기록하세요")
            elif value is not None or (fact["status"] == "확인필요" and status == STATUS[0]):
                raise ValueError("미기재·확인필요 값은 null이며 확인필요는 후속 검토입니다")
    return record


def add_saved_metadata(record, previous):
    metadata = {key: previous[key] for key in ("notice_no", "published_date", "body_path") if key in previous}
    return {**metadata, **record}


def save(db, record):
    cid = record["content_id"]
    db.execute("""CREATE TABLE IF NOT EXISTS text_reviews (
        content_id TEXT PRIMARY KEY, status TEXT NOT NULL,
        result_json TEXT NOT NULL CHECK(json_valid(result_json)))""")
    db.execute("INSERT OR IGNORE INTO text_reviews VALUES (?, ?, ?)",
               (cid, record["status"], json.dumps(record, ensure_ascii=False)))
    saved = db.execute("SELECT status, result_json FROM text_reviews WHERE content_id = ?", (cid,)).fetchone()
    if saved is None or saved[0] != record["status"] or json.loads(saved[1]) != record:
        raise ValueError(f"기존 저장값과 충돌하거나 재조회 실패: {cid}")


def review_sections(db):
    targets = defaultdict(list)
    for row in db.execute("SELECT * FROM targets ORDER BY draft_row"):
        targets[row["content_id"]].append(dict(row))
    notices = db.execute(COVERED + """
        SELECT n.*, r.status AS review_status, c.content_id IS NOT NULL AS covered
        FROM notices n
        LEFT JOIN reviewed.text_reviews r USING(content_id)
        LEFT JOIN covered c USING(content_id)
        ORDER BY n.published_date, n.content_id
    """)
    for row in notices:
        notice = dict(row)
        evidence = targets[row["content_id"]]
        if row["review_status"] == "후속 검토":
            section, reason = "후속 검토", "DB에 후속 검토 상태로 저장됨"
        elif row["review_status"] or row["covered"]:
            section, reason = "기존 검토", "본문 검토 저장 또는 기존 지구명·세대수 확보"
        else:
            section, reason = priority_section(notice, evidence)
        yield dict(notice, section=section, section_reason=reason, target_evidence=evidence)


def priority_section(notice, evidence):
    try:
        _, _, lines = notice_section(notice)
    except ValueError as error:
        return "후속 검토", str(error)
    body = "\n".join(line for _, line in lines)
    if len(evidence) > 1 or re.search(r"등\s*\d+\s*(?:건|개|지구|블록|블럭)", notice["title"]) or re.search(
        r"사업\s*명칭\s+소재지", body
    ):
        return "후속 검토", "복수 대상 또는 사업별 표의 귀속 확인 필요"
    if len(evidence) == 1:
        target = evidence[0]
        match = re.match(r"^(\d+)행\s+(.+)", target["evidence"] or "")
        if (target["status"] == "근거 확인" and target["source"] == "본문 사업명·위치"
                and target["district"] and target["block"] and match
                and dict(lines).get(int(match[1]), "").strip() == match[2].strip()):
            return "Luna 우선", "단일 등록 대상의 지구·블록 본문 근거 줄 대조"
    return "후속 검토", "단일 대상의 지구·블록 본문 근거 추가 확인 필요"


def emit(value):
    print(json.dumps(value, ensure_ascii=False))


def batch_report(db, batch_id):
    header = db.execute("SELECT goal,state FROM review_batches WHERE id=?", (batch_id,)).fetchone()
    if header is None:
        raise ValueError(f"존재하지 않는 묶음: {batch_id}")
    items = [dict(row) for row in db.execute("""
        SELECT i.content_id,
               CASE WHEN i.state IN ('1차 완료','후속 검토')
                    AND r.status IS NOT i.state THEN '저장 오류'
                    ELSE i.state END AS state, i.reason
        FROM review_batch_items i LEFT JOIN text_reviews r USING(content_id)
        WHERE i.batch_id=? ORDER BY i.rowid
    """, (batch_id,))]
    completed = sum(item["state"] == "1차 완료" for item in items)
    return dict(batch_id=batch_id, goal=header["goal"], state=header["state"],
                completed=completed, remaining=max(0, header["goal"]-completed),
                followup=sum(item["state"] == "후속 검토" for item in items),
                errors=sum(item["state"] == "저장 오류" for item in items), items=items)


def batch(args):
    with closing(sqlite3.connect(TEXT_DB)) as db, closing(queue_db()) as source:
        db.row_factory = sqlite3.Row
        if args.action == "report":
            emit(batch_report(db, args.batch_id))
            return
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS review_batches (
                id TEXT PRIMARY KEY, goal INTEGER NOT NULL, state TEXT NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS review_batch_items (
                batch_id TEXT NOT NULL, content_id TEXT NOT NULL, state TEXT NOT NULL,
                reason TEXT, PRIMARY KEY(batch_id, content_id))""")
            if args.action == "start":
                if args.count < 1:
                    raise ValueError("--count는 1 이상이어야 합니다")
                active = db.execute(
                    "SELECT id,goal FROM review_batches WHERE state='진행 중'"
                ).fetchone()
                if active and active["goal"] != args.count:
                    raise ValueError(f"진행 중인 묶음: {active['id']} (목표 {active['goal']}건)")
                batch_id = active["id"] if active else uuid4().hex
                if not active:
                    db.execute("INSERT INTO review_batches VALUES (?, ?, '진행 중')", (batch_id, args.count))
                result = batch_report(db, batch_id)
            else:
                result = batch_step(db, source, args)
        emit(result)


def batch_step(db, source, args):
    batch_id = args.batch_id
    report = batch_report(db, batch_id)
    current = next((i for i in report["items"] if i["state"] == "진행 중"), None)
    if args.action == "next":
        if report["state"] != "진행 중":
            return report
        if current is None:
            tried = {i["content_id"] for i in report["items"]}
            notice = next((r for r in review_sections(source)
                           if r["section"] == "Luna 우선" and r["content_id"] not in tried), None)
            if notice is None:
                db.execute("UPDATE review_batches SET state='대기열 소진' WHERE id=?", (batch_id,))
                return batch_report(db, batch_id)
            current = {"content_id": notice["content_id"]}
            db.execute("INSERT INTO review_batch_items VALUES (?, ?, '진행 중', NULL)",
                       (batch_id, current["content_id"]))
        notice = source_notice(source, current["content_id"])
        try:
            work = excerpt(notice)
        except ValueError as error:
            work = dict(content_id=current["content_id"], notice_no=notice["notice_no"], excerpt_error=str(error))
        return dict(batch_id=batch_id, **work)
    cid = args.content_id
    item = next((i for i in report["items"] if i["content_id"] == cid), None)
    if item is None or item["state"] not in ("진행 중", "1차 완료", "후속 검토"):
        raise ValueError(f"{cid}: 묶음에 제출할 수 없는 고시")
    if args.action == "skip":
        if item != current or not args.reason.strip():
            raise ValueError(f"{cid}: 진행 중인 고시와 오류 사유가 필요합니다")
        state, reason = "저장 오류", args.reason.strip()
    else:
        try:
            record = json.loads(args.result_file.read_text(encoding="utf-8-sig"))
            if not isinstance(record, dict) or record.get("content_id") != cid:
                raise ValueError("결과 JSON의 content_id가 요청한 고시와 일치해야 합니다")
            notice = source_notice(source, cid)
            saved = db.execute("SELECT result_json FROM text_reviews WHERE content_id=?", (cid,)).fetchone()
            if saved:
                old = json.loads(saved[0])
                record = add_saved_metadata(record, old)
                if record != old:
                    raise ValueError("기존 저장값과 충돌합니다")
            else:
                record = prepare_record(record, notice)
            save(db, record)
            state, reason = record["status"], record.get("reason")
        except (OSError, ValueError, KeyError, TypeError, AttributeError, sqlite3.Error) as error:
            raise ValueError(f"{cid}: 결과 파일을 확인하세요 ({error})") from error
    db.execute("UPDATE review_batch_items SET state=?,reason=? WHERE batch_id=? AND content_id=?",
               (state, reason, batch_id, cid))
    report = batch_report(db, batch_id)
    if report["remaining"] == 0:
        db.execute("UPDATE review_batches SET state='목표 달성' WHERE id=?", (batch_id,))
        report["state"] = "목표 달성"
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command")
    next_cmd = commands.add_parser("next")
    next_cmd.add_argument("--limit", type=int, default=9)
    next_cmd.add_argument("--priority", action="store_true", help="Luna 우선 검토 고시만 조회")
    commands.add_parser("sections", help="전체 고시를 처리 우선순위별로 분류")
    excerpt_cmd = commands.add_parser("excerpt")
    excerpt_cmd.add_argument("content_id")
    excerpt_cmd.add_argument("--lines", nargs=2, type=int, metavar=("START", "END"))
    save_cmd = commands.add_parser("save")
    save_cmd.add_argument("result_file", nargs="?", type=Path, help="고시 한 건의 결과 JSON 파일")
    commands.add_parser("status")
    check_cmd = commands.add_parser("check")
    check_cmd.add_argument("ids", nargs="+")
    batch_parser = commands.add_parser("batch")
    actions = batch_parser.add_subparsers(dest="action", required=True)
    actions.add_parser("start").add_argument("--count", type=int, required=True)
    for action in ("next", "report", "submit", "skip"):
        sub = actions.add_parser(action)
        sub.add_argument("batch_id")
        if action in ("submit", "skip"):
            sub.add_argument("content_id")
        if action == "submit":
            sub.add_argument("result_file", type=Path)
        if action == "skip":
            sub.add_argument("--reason", required=True)
    args = parser.parse_args()
    if args.command == "batch":
        batch(args)
        return

    if args.command in (None, "save"):
        result_file = getattr(args, "result_file", None)
        if result_file is None and sys.stdin.isatty():
            parser.error("저장할 JSON 파일을 지정하세요. 예: save 결과.json")
        payload = result_file.read_text(encoding="utf-8-sig") if result_file else sys.stdin.read()
        if not payload.strip():
            parser.error("저장할 JSON 입력이 비어 있습니다. 예: save 결과.json")
        record = json.loads(payload)
        if not isinstance(record, dict):
            parser.error("고시 한 건의 결과를 JSON 객체로 입력하세요.")
        with closing(readonly(BASE_DB)) as db:
            notice = source_notice(db, record["content_id"])
        with closing(sqlite3.connect(TEXT_DB)) as db:
            has_table = db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='text_reviews'"
            ).fetchone()
            existing = None
            if has_table:
                existing = db.execute(
                    "SELECT result_json FROM text_reviews WHERE content_id=?", (record["content_id"],)
                ).fetchone()
            if existing:
                previous = json.loads(existing[0])
                record = add_saved_metadata(record, previous)
            else:
                record = prepare_record(record, notice)
            with db:
                save(db, record)
        print(record["content_id"], record["status"], "저장 검증 완료", sep="\t")
    elif args.command == "excerpt":
        with closing(readonly(BASE_DB)) as db:
            emit(excerpt(source_notice(db, args.content_id), args.lines))
    elif args.command == "check":
        with closing(readonly(TEXT_DB)) as db:
            for cid in args.ids:
                row = db.execute("SELECT result_json FROM text_reviews WHERE content_id=?", (cid,)).fetchone()
                emit(json.loads(row[0]) if row else dict(content_id=cid, status="미저장"))
    else:
        with closing(queue_db()) as db:
            if args.command == "sections":
                for row in review_sections(db):
                    emit(row)
            elif args.command == "next":
                if args.limit < 1:
                    parser.error("--limit은 1 이상이어야 합니다")
                if args.priority:
                    rows = islice((
                        row for row in review_sections(db)
                        if row["section"] == "Luna 우선" and not row["covered"]
                    ), args.limit)
                else:
                    rows = db.execute(COVERED + "SELECT n.* FROM notices n WHERE " + PENDING +
                                      " ORDER BY published_date, content_id LIMIT ?", (args.limit,))
                for row in rows:
                    emit(dict(row))
            else:
                row = db.execute(COVERED + """SELECT count(*) AS total,
                    sum(EXISTS(SELECT 1 FROM covered c WHERE c.content_id=n.content_id)) AS covered,
                    sum(""" + PENDING + """) AS pending FROM notices n""").fetchone()
                report = dict(row)
                report["text_reviews"] = dict(db.execute("SELECT status,count(*) FROM reviewed.text_reviews GROUP BY status"))
                report["priority_pending"] = sum(row["section"] == "Luna 우선" for row in review_sections(db))
                emit(report)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
        sys.exit(str(error))
