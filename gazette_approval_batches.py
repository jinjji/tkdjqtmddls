"""Resume and check the three-district approval review batches."""
import argparse
from collections import Counter
from itertools import batched
import json
from pathlib import Path
import sqlite3
from contextlib import closing
from unicodedata import normalize

WORKFLOW = Path(".baze-files/outputs/history_2017_2026/workflow")
GROUPED = "승인연결_지구별_사업대상.json"
STATUSES = {"이력 시작", "연결", "범위 밖 선행 고시", "연결 보류"}
PAGE_SCHEMA = """CREATE TABLE IF NOT EXISTS official_pages (
    content_id TEXT NOT NULL, viewer_page INTEGER NOT NULL, notice_no TEXT NOT NULL,
    date TEXT NOT NULL, official_url TEXT NOT NULL, text TEXT NOT NULL,
    PRIMARY KEY (content_id, viewer_page))"""
TEXT_DIRS = (Path("data/pdf_text"), Path("data/pdf_text_supplement"),
             WORKFLOW / "notice_text")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def verify_text_evidence(item, root):
    """Reproduce a text citation from an allowed, repository-local corpus file."""
    source = Path(item["source_path"])
    if source.is_absolute():
        raise ValueError("텍스트 근거 경로는 저장소 기준 상대 경로여야 합니다")
    resolved = (root / source).resolve()
    allowed = [(root / directory).resolve() for directory in TEXT_DIRS]
    if (not any(resolved.parent == directory for directory in allowed)
            or resolved.stem != item["content_id"] or resolved.suffix != ".txt"
            or not resolved.is_file()):
        raise ValueError(f"허용되지 않거나 없는 텍스트 근거 {source}")
    lines = resolved.read_text(encoding="utf-8").splitlines()
    span = item.get("lines")
    excerpts = item.get("excerpts", [])
    if (not isinstance(span, list) or len(span) != 2 or span[0] < 1
            or span[1] < span[0] or span[1] > len(lines) or not excerpts):
        raise ValueError(f"텍스트 근거의 줄 범위 또는 발췌 오류 {source}")
    cited = "\n".join(lines[span[0] - 1:span[1]])
    if any(not excerpt.strip() or excerpt not in cited for excerpt in excerpts):
        raise ValueError(f"텍스트 발췌를 재현할 수 없습니다 {source}")


def verify(group, result, db):
    district = group["district"]
    expected = {
        (notice["content_id"], index): notice
        for notice in group["notices"]
        for index, _ in enumerate(notice["targets"])
    }
    records = result["records"]
    by_target = {(row["content_id"], row["target_index"]): row for row in records}
    if (result["district"] != district or result["notice_count"] != group["notice_count"]
            or result["target_count"] != group["target_count"]
            or len(records) != len(expected) or by_target.keys() != expected.keys()):
        raise ValueError(f"{district}: 사업 대상 목록과 결과가 일치하지 않습니다.")

    for row in records:
        key = (row["content_id"], row["target_index"])
        notice = expected[key]
        status = row["status"]
        if (row["district"] != district or status not in STATUSES or not row["reason"].strip()
                or any(row[field] != notice[field] for field in ("notice_no", "date", "official_url"))):
            raise ValueError(f"{district}: 고시 정보 또는 판정 오류 {key}")
        predecessor = row.get("predecessor")
        evidence = row.get("evidence", [])
        sources = {item["content_id"] for item in evidence}
        if status == "연결":
            if (not predecessor or not row.get("project_id")
                    or predecessor["date"] > row["date"]
                    or (predecessor["date"] == row["date"] and not row.get("same_day_order_reason"))
                    or predecessor["content_id"] == row["content_id"]
                    or {row["content_id"], predecessor["content_id"]} - sources):
                raise ValueError(f"{district}: 선행 고시의 순서 또는 근거 오류 {key}")
            parent_key = (predecessor["content_id"], predecessor["target_index"])
            other = expected.get(parent_key)
            if predecessor["district"] == district and (
                other is None or other["notice_no"] != predecessor["notice_no"]
                or other["date"] != predecessor["date"]
                or by_target[parent_key].get("project_id") != row["project_id"]
            ):
                raise ValueError(f"{district}: 선행 사업 대상 정보 오류 {key}")
        elif predecessor is not None:
            raise ValueError(f"{district}: 선행 고시는 연결 판정에만 기록합니다 {key}")

        if status == "연결 보류":
            if not row.get("followup"):
                raise ValueError(f"{district}: 보류의 후속 확인 항목이 필요합니다 {key}")
        elif row["content_id"] not in sources:
            raise ValueError(f"{district}: 해당 고시 원문 근거가 필요합니다 {key}")

        for item in evidence:
            if item.get("source_type") == "compiled_text":
                try:
                    verify_text_evidence(item, Path.cwd())
                except (KeyError, TypeError, ValueError) as exc:
                    raise ValueError(f"{district}: 텍스트 근거 오류 {key}: {exc}") from exc
                continue
            if not item.get("viewer_pages") or not item.get("location") or not any(item["excerpts"].values()):
                raise ValueError(f"{district}: 원문 페이지와 발췌가 필요합니다 {key}")
            for page in item["viewer_pages"]:
                stored = db.execute(
                    "SELECT text, date FROM official_pages WHERE content_id=? AND viewer_page=?",
                    (item["content_id"], page),
                ).fetchone()
                excerpts = item["excerpts"].get(str(page), [])
                if not stored or any(
                    "".join(excerpt.split()) not in "".join(stored[0].split()) for excerpt in excerpts
                ):
                    raise ValueError(f"{district}: 원문 증빙을 재현할 수 없습니다 {key}")
                if ((item["content_id"] == row["content_id"] and stored[1] != row["date"])
                        or (predecessor and item["content_id"] == predecessor["content_id"]
                            and stored[1] != predecessor["date"])):
                    raise ValueError(f"{district}: 원문 증빙과 게재일 불일치 {key}")
    return Counter(row["status"] for row in records)


def ingest(workflow, district, directory):
    bulk = workflow / "approval-link"
    result = read(bulk / f"{district}.json")
    group = next(g for g in read(workflow / GROUPED)["districts"] if g["district"] == district)
    requested = {}
    for row in result["records"]:
        for item in row.get("evidence", []):
            if item.get("source_type") != "compiled_text":
                requested.setdefault(item["content_id"], set()).update(item["viewer_pages"])
    pages = []
    for cid, page_numbers in requested.items():
        source = read(directory / f"{cid}.json")
        notice = source["notice"]
        if notice["content_id"] != cid or not notice["official_url"].startswith("https://www.gwanbo.go.kr/"):
            raise ValueError(f"공식 원문 출처 오류 {cid}")
        for page in sorted(page_numbers):
            if not 1 <= page <= len(source["pages"]):
                raise ValueError(f"공식 원문 페이지 범위 오류 {cid} {page}")
            pages.append((cid, page, notice["notice_no"], notice["date"], notice["official_url"],
                          source["pages"][page - 1]))
    with closing(sqlite3.connect(bulk / "official_review.sqlite")) as db, db:
        db.execute(PAGE_SCHEMA)
        db.executemany("INSERT OR REPLACE INTO official_pages VALUES (?, ?, ?, ?, ?, ?)", pages)
        verify(group, result, db)


def report(workflow, site):
    bulk = workflow / "approval-link"
    excluded = {district["district"] for district in read(site)["districts"]}
    excluded.update(p.stem for p in (workflow / "approval-link-pilot").glob("*.json"))
    groups = [g for g in read(workflow / GROUPED)["districts"] if g["district"] not in excluded]
    groups.sort(key=lambda g: (g["notice_count"] == 1, normalize("NFC", g["district"])))
    batches = list(batched(groups, 3))
    counts = Counter()
    completed = []
    batches_done = 0
    next_batch = None
    db_path = (bulk / "official_review.sqlite").resolve()

    for number, batch in enumerate(batches, 1):
        pending = []
        for group in batch:
            district = group["district"]
            result = bulk / f"{district}.json"
            if not result.is_file():
                pending.append(district)
                continue
            if next_batch or pending:
                raise ValueError(f"가이드 반영 순서에 앞선 결과가 있습니다. {district}")
            with closing(sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True)) as db:
                counts.update(verify(group, read(result), db))
            completed.append(group)
        if pending:
            if next_batch is None:
                next_batch = {
                    "batch": number,
                    "districts": [group["district"] for group in batch],
                    "pending": pending,
                    "notice_count": len({n["content_id"] for g in batch for n in g["notices"]}),
                    "target_count": sum(g["target_count"] for g in batch),
                }
        else:
            batches_done += 1

    return {
        "districts_done": len(completed),
        "districts_total": len(groups),
        "notices_done": len({n["content_id"] for g in completed for n in g["notices"]}),
        "target_rows_done": sum(counts.values()),
        "target_rows_total": sum(g["target_count"] for g in groups),
        "decisions": dict(counts),
        "batches_done": batches_done,
        "batches_total": len(batches),
        "next_batch": next_batch,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workflow", type=Path, default=WORKFLOW)
    parser.add_argument("--site", type=Path, default=Path("src/data/districts.json"))
    parser.add_argument("--ingest", nargs=2, metavar=("DISTRICT", "EVIDENCE_DIR"))
    args = parser.parse_args()
    if args.ingest:
        district, directory = args.ingest
        ingest(args.workflow, district, Path(directory))
    print(json.dumps(report(args.workflow, args.site), ensure_ascii=False, indent=2))
