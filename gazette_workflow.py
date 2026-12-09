"""Versioned gazette workflow. Existing review databases are read-only inputs."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import csv
import hashlib
import json
from pathlib import Path
import re
import unicodedata

from gazette_text_review_save import (
    OUTPUT, _notice_key, prepare_record, queue_db, review_sections, official_section,
)

VERSION = "2017-2026-v1"
KINDS = {"최초승인", "변경승인", "경미한 변경", "승인취소", "재승인", "정정고시"}
REQUIRED_FACTS = {"사업명", "사업위치", "세대수", "사업면적", "대지면적", "연면적"}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def json_lines(rows):
    return "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows)


def publish(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    staged = path.with_suffix(".tmp")
    staged.write_text(content, encoding="utf-8")
    staged.replace(path)


def load_inventory():
    with (OUTPUT / "gazette_notices.csv").open(encoding="utf-8-sig", newline="") as handle:
        notices = list(csv.DictReader(handle))
    with closing(queue_db()) as db:
        sections = {r["content_id"]: r for r in review_sections(db)}
    inventory = {}
    for row in notices:
        cid = row["콘텐츠고유번호"]
        notice = sections[cid]
        if cid in inventory or notice["published_date"] != row["고시일"] or notice["notice_no"] != row["고시번호"]:
            raise ValueError(f"고시 목록 ID 중복 또는 게재일 불일치: {cid}")
        if not "2017-01-01" <= notice["published_date"] <= "2026-11-30":
            raise ValueError(f"기준 기간 밖 고시: {cid}")
        viewer_path = row["원문뷰어경로"]
        if not viewer_path.startswith("/ezpdf/"):
            raise ValueError(f"전자관보 뷰어 경로 오류: {cid}")
        inventory[cid] = {
            **{key: notice[key] for key in (
                "content_id", "notice_no", "published_date", "title", "agency",
                "category", "body_path",
            )},
            "version": VERSION,
            "official_url": "https://www.gwanbo.go.kr" + viewer_path,
            "selection_reason": row["분류사유"],
            "legacy_review": notice["section"],
            "legacy_reason": notice["section_reason"] if notice["body_status"] != "본문 없음" else "보유 본문 파일 없음",
        }
    if len(inventory) != 2365 or inventory.keys() != sections.keys():
        raise ValueError("기준 목록과 기존 고시 DB가 일치하지 않습니다")
    return inventory


def normalize(value):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", value or "")).casefold()


def notice_key(value):
    key = _notice_key(value)
    if key:
        return tuple(str(int(part)) if part else "" for part in key)
    match = re.fullmatch(r"(?:제\s*)?(\d{4})\s*-\s*(\d+)(?:\s*호)?", (value or "").strip())
    return tuple(str(int(part)) for part in match.groups()) if match else None


def inventory_content(inventory):
    return json_lines(
        {key: value for key, value in notice.items() if not key.startswith("legacy_")}
        for notice in inventory.values()
    )


def check_review(record, notice):
    cid = notice["content_id"]
    if record["content_id"] != cid:
        raise ValueError(f"고시 검토 ID 불일치: {cid}")
    status = record["status"]
    if status == "검토 대기":
        if not record.get("reason", "").strip():
            raise ValueError(f"대기 사유 필요: {cid}")
        return record
    if status not in {"1차 완료", "대상 없음"} or not record.get("official_source"):
        raise ValueError(f"완료 상태와 공식 원문 근거 필요: {cid}")
    if record.get("scope_checked") is not True:
        raise ValueError(f"본문과 관련 부속 자료의 범위 확인 필요: {cid}")
    targets = record["targets"]
    if not isinstance(targets, list) or type(record.get("target_count")) is not int or record["target_count"] != len(targets):
        raise ValueError(f"원문에서 집계한 대상 수와 기록 불일치: {cid}")
    if status == "대상 없음":
        if targets or not record.get("reason", "").strip():
            raise ValueError(f"대상 없음의 원문 판정 사유 필요: {cid}")
        _, _, lines = official_section(record["official_source"], notice)
        if not record.get("lines") or not set(record["lines"]) <= {n for n, s in lines if s.strip()}:
            raise ValueError(f"대상 없음 판정의 근거 줄 필요: {cid}")
        return record
    record = prepare_record(record, notice)
    seen = set()
    for target in record["targets"]:
        block = normalize(target.get("block"))
        district = normalize(target["district"])
        if district in {"", "확인필요", "미기재"} or block in {"확인필요", "미기재"}:
            raise ValueError(f"확인되지 않은 지구·블록: {cid}")
        if block and target["block_status"] == "미기재":
            raise ValueError(f"블록 미기재 상태와 값이 충돌합니다: {cid}")
        kind = target["event_type"]
        if kind not in KINDS:
            raise ValueError(f"지원하지 않는 승인 유형: {kind}")
        prior = target.get("prior_notice_no")
        if prior and not notice_key(prior):
            raise ValueError(f"선행 고시번호 형식 오류: {cid}")
        key = district, block, normalize(target.get("project_discriminator"))
        if key in seen:
            raise ValueError(f"같은 고시의 사업 대상 중복: {cid}")
        if key[2] and not target.get("project_discriminator_reason", "").strip():
            raise ValueError(f"별도 사업 식별 근거 필요: {cid}")
        seen.add(key)
        facts = target["facts"]
        if not REQUIRED_FACTS <= {fact["item"] for fact in [*facts, *record.get("common_facts", [])]}:
            raise ValueError(f"필수 검토 항목의 값 또는 미기재 판정 필요: {cid}")
        check_fact_units(facts, cid)
    check_common_facts(record, notice)
    return record


def check_common_facts(record, notice):
    if record.get("common_facts"):
        # Reuse the original evidence and fact checks, with no change to target rows.
        placeholder = dict(record["targets"][0], facts=record["common_facts"])
        prepare_record(dict(record, targets=[placeholder]), notice)
        check_fact_units(record["common_facts"], notice["content_id"])


def check_fact_units(facts, cid):
    for fact in facts:
        if fact["status"] == "확인" and fact["item"] in REQUIRED_FACTS - {"사업명", "사업위치"} and not fact.get("unit"):
            raise ValueError(f"세대수와 면적에 원문 단위 필요: {cid}")


def review_rows(inventory, review_dir):
    unknown = {p.stem for p in review_dir.glob("*.json")} - inventory.keys()
    if unknown:
        raise ValueError(f"기준 목록 밖 검토 기록: {', '.join(sorted(unknown))}")
    order = sorted(
        inventory,
        key=lambda cid: (inventory[cid]["legacy_review"] != "후속 검토",
                         inventory[cid]["published_date"], cid),
    )
    for cid in order:
        notice = inventory[cid]
        path = review_dir / f"{cid}.json"
        review = check_review(read_json(path), notice) if path.is_file() else {
            "status": "검토 대기",
            "reason": "기존 후속 검토 우선 확인" if notice["legacy_review"] == "후속 검토" else "기존 자료를 공식 원문과 대조 필요",
        }
        yield {
            **review, "content_id": cid, "notice_no": notice["notice_no"],
            "published_date": notice["published_date"], "official_url": notice["official_url"],
            "legacy_review": notice["legacy_review"], "legacy_reason": notice.get("legacy_reason"),
        }


def require_complete(reviews):
    waiting = sum(row["status"] == "검토 대기" for row in reviews)
    if waiting:
        raise ValueError(f"2단계 검토 대기 {waiting:,}건. 취합 확정과 이력 연결은 검토 종료 후 가능합니다.")


def occurrence_rows(reviews):
    for review in reviews:
        for target in review.get("targets", []):
            key = json.dumps(identity(target), ensure_ascii=False).encode("utf-8")
            target_id = hashlib.sha256(key).hexdigest()[:24]
            record = {
                **target,
                "occurrence_id": f'{review["content_id"]}:{target_id}',
                **{key: review[key] for key in ("content_id", "notice_no", "published_date", "official_url", "official_source")},
            }
            yield record


def identity(row):
    return tuple(normalize(row.get(key)) for key in ("district", "block", "project_discriminator"))


def approval_rows(occurrences, inventory, decisions):
    by_id = {row["occurrence_id"]: row for row in occurrences}
    by_notice = defaultdict(list)
    known_notices = {notice_key(row["notice_no"]) for row in inventory.values()}
    unknown = decisions.keys() - by_id.keys()
    if unknown:
        raise ValueError(f"대상이 없는 연결 판정: {', '.join(sorted(unknown))}")
    for row in occurrences:
        by_notice[notice_key(row["notice_no"])].append(row)
    for row in sorted(occurrences, key=lambda entry: (entry["published_date"], entry["occurrence_id"])):
        oid = row["occurrence_id"]
        prior = notice_key(row.get("prior_notice_no"))
        eligible = [
            candidate for candidate in by_notice.get(prior, [])
            if identity(candidate) == identity(row)
            and candidate["block_status"] == "확인" and row["block_status"] == "확인"
            and candidate["published_date"] < row["published_date"]
            and (candidate["event_type"] != "정정고시" or row["event_type"] == "정정고시")
            and row["event_type"] != "최초승인"
            and (row["event_type"] != "재승인" or candidate["event_type"] == "승인취소")
        ]
        predecessor = None
        if oid in decisions:
            decision = decisions[oid]
            reason = decision["reason"]
            predecessor = decision.get("predecessor_id")
            if not reason.strip():
                raise ValueError(f"연결 판정 근거 필요: {oid}")
            if predecessor:
                parent = by_id.get(predecessor)
                if (not parent or parent["published_date"] >= row["published_date"]
                        or (row["event_type"] == "재승인" and parent["event_type"] != "승인취소")):
                    raise ValueError(f"선행 사업 기록 또는 순서 오류: {oid}")
            status = "연결" if predecessor else "연결 보류"
        elif prior and len(eligible) == 1:
            predecessor = eligible[0]["occurrence_id"]
            status, reason = "연결", "원문 선행 고시번호와 지구·블록 일치"
        elif row.get("prior_outside_scope") is True and prior and prior not in known_notices:
            status, reason = "범위 밖 선행 고시", row.get("prior_scope_reason", "").strip()
            if not reason:
                raise ValueError(f"범위 밖 선행 고시 근거 필요: {oid}")
        elif row["event_type"] == "최초승인" and not prior:
            status, reason = "이력 시작", "원문에서 최초승인으로 확인"
        else:
            status, reason = "연결 보류", "선행 사업을 확인할 근거가 부족하거나 후보가 복수입니다"
        yield {
            **{key: row[key] for key in ("occurrence_id", "content_id", "notice_no", "published_date", "official_url",
                                         "district", "block", "event_type")},
            "prior_notice_no": row.get("prior_notice_no"),
            "predecessor_id": predecessor, "status": status, "reason": reason,
        }


def run(command, workspace):
    inventory = load_inventory()
    if command == "inventory":
        publish(workspace / "01-notices.jsonl", inventory_content(inventory))
        return {"version": VERSION, "notices": len(inventory)}
    if command != "status":
        snapshot = workspace / "01-notices.jsonl"
        if not snapshot.is_file() or snapshot.read_text(encoding="utf-8") != inventory_content(inventory):
            raise ValueError("먼저 inventory 명령으로 기준 고시 목록을 생성하세요.")
    reviews = list(review_rows(inventory, workspace / "reviews"))
    status = {
        "version": VERSION, "notices": len(inventory),
        "review_status": dict(Counter(row["status"] for row in reviews)),
        "legacy_priority": sum(row["legacy_review"] == "후속 검토" for row in reviews),
    }
    if command == "status":
        return status
    if command == "review":
        publish(workspace / "02-reviews.jsonl", json_lines(reviews))
        return status
    require_complete(reviews)
    review_table = workspace / "02-reviews.jsonl"
    if not review_table.is_file() or review_table.read_text(encoding="utf-8") != json_lines(reviews):
        raise ValueError("최신 원문 검토표가 필요합니다. review 명령을 다시 실행하세요.")
    occurrences = list(occurrence_rows(reviews))
    counts = Counter(row["content_id"] for row in occurrences)
    if any(counts[row["content_id"]] != row["target_count"] for row in reviews):
        raise ValueError("고시별 원문 대상 수와 취합표 행 수가 일치하지 않습니다")
    occurrence_table = workspace / "03-occurrences.jsonl"
    content = json_lines(occurrences)
    status["occurrences"] = len(occurrences)
    if command == "collect":
        publish(occurrence_table, content)
        return status
    if not occurrence_table.is_file() or occurrence_table.read_text(encoding="utf-8") != content:
        raise ValueError("최신 사업 대상 취합표가 필요합니다. collect 명령을 실행하세요.")
    decisions_path = workspace / "links.json"
    decisions = read_json(decisions_path) if decisions_path.is_file() else {}
    history = list(approval_rows(occurrences, inventory, decisions))
    publish(workspace / "04-history.jsonl", json_lines(history))
    status["history_status"] = dict(Counter(row["status"] for row in history))
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["status", "inventory", "review", "collect", "link"])
    parser.add_argument("--workspace", type=Path, default=OUTPUT / "workflow")
    args = parser.parse_args()
    try:
        result = run(args.command, args.workspace)
    except (KeyError, TypeError, ValueError, OSError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
