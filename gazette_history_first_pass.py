"""Reconcile project candidates and publish a separate first-pass history database."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import re
import sqlite3
from time import perf_counter

from gazette_text_review_save import OUTPUT, ROOT, notice_section, official_section, queue_db
from gazette_workflow import check_review, identity, load_inventory, normalize, notice_key, occurrence_rows

LINK, START, OUTSIDE, HOLD, ERROR = "연결", "이력 시작", "범위 밖", "연결 보류", "처리 오류"
READ_ERRORS = (OSError, ValueError, KeyError, TypeError, AttributeError, sqlite3.Error)
REFERENCE = re.compile(r"제\s*\d{4}\s*-\s*\d+\s*호")
CORRECTION_REFERENCE = re.compile(r"제\s*\d+(?:\s*-\s*\d+)?\s*호")
QUANTITIES = {"세대수", "사업면적", "대지면적", "연면적"}
PILOT_DISTRICTS = ("남양주왕숙", "인천계양", "울산다운2")


def read_legacy(db):
    candidates, reviews, errors = defaultdict(list), defaultdict(list), defaultdict(list)
    values = defaultdict(list)
    for row in db.execute("SELECT * FROM business_values ORDER BY value_id"):
        values[row["content_id"], row["draft_row"]].append(dict(row))
    for row in db.execute("SELECT * FROM targets ORDER BY draft_row"):
        candidates[row["content_id"]].append(dict(
            row, stored_values=values[row["content_id"], row["draft_row"]],
        ))
    for table in ("text_reviews", "supplemental_project_reviews"):
        for cid, payload in db.execute(f"SELECT content_id, result_json FROM reviewed.{table} ORDER BY content_id"):
            try:
                record = json.loads(payload)
                if record["content_id"] != cid:
                    raise ValueError("콘텐츠 ID 불일치")
                targets = record.get("targets", [record] if record.get("project") else [])
                reviews[cid].append({
                    "source": table, "path": record.get("body_path"),
                    "status": record.get("status") or record.get("review_progress"),
                    "targets": [{
                        "district": row.get("district") or row.get("project"),
                        "block": row.get("block"), "project_discriminator": row.get("project_discriminator"),
                        "lines": row.get("lines") or row.get("project_lines"),
                        "facts": row.get("facts", []),
                        "block_status": row.get("block_status"),
                        "prior_notice_no": row.get("prior_notice_no"),
                        "prior_notice_lines": row.get("prior_notice_lines", []),
                    } for row in targets],
                })
            except READ_ERRORS as error:
                errors[cid].append(f"{table}: {error}")
    return candidates, reviews, errors


def target_key(row):
    key = identity(row)
    return key if key[0] not in {"", "확인필요", "미기재"} else None


def compare(drafts, targets):
    old = Counter(map(target_key, drafts))
    new = Counter(map(target_key, targets))
    return {
        "draft_only": list((old - new).elements()),
        "review_only": list((new - old).elements()),
        "matches": {draft["draft_row"]: [
            index for index, target in enumerate(targets, 1)
            if target_key(draft) is not None and target_key(draft) == target_key(target)
        ] for draft in drafts},
    }


def collect(inventory, review_dir, drafts, legacy, read_errors, timings=None):
    occurrences, audit = [], []
    for cid, notice in inventory.items():
        started = perf_counter()
        candidates = drafts.get(cid, [])
        errors = list(read_errors.get(cid, []))
        review, transcript, pending_review = None, {}, None
        path = review_dir / f"{cid}.json"
        if path.exists():
            try:
                record = check_review(json.loads(path.read_text(encoding="utf-8")), notice)
                if record["status"] != "검토 대기":
                    _, _, lines = official_section(record["official_source"], notice)
                    transcript = dict(lines)
                    review = dict(record, official_url=notice["official_url"])
                else:
                    pending_review = {"reason": record["reason"], "official_source": record.get("official_source")}
            except READ_ERRORS as error:
                errors.append(f"공식 원문 검토 자료 읽기 실패: {error}")
        lead_lines = transcript
        lead_source = review["official_source"]["transcript"] if review else None
        lead_issue = None
        body = ROOT / "data" / "pdf_text" / f"{cid}.txt"
        if review is None and body.is_file():
            try:
                source_path, _, lines = notice_section(notice)
                lead_source, lead_lines = str(source_path), dict(lines)
            except ValueError as error:
                lead_issue = str(error)
                if isinstance(error.__cause__, (OSError, UnicodeError)):
                    errors.append(lead_issue)
        references = {}
        for number, line in lead_lines.items():
            for match in REFERENCE.finditer(line):
                key = notice_key(match.group())
                if key != notice_key(notice["notice_no"]):
                    references.setdefault(match.group(), []).append({
                        "line": number, "text": line.strip(),
                        "source": ("검토자 후보 메모" if line.strip().startswith("원문 대조 후보:")
                                   else "저장된 본문"),
                    })
        for source in legacy.get(cid, []):
            for target in source["targets"]:
                prior = target["prior_notice_no"]
                if prior and notice_key(prior) != notice_key(notice["notice_no"]):
                    references.setdefault(prior, []).append({
                        "source": source["source"], "path": source["path"],
                        "lines": target["prior_notice_lines"],
                    })
        legacy_comparisons = [
            {**source, "comparison": compare(candidates, source["targets"])}
            for source in legacy.get(cid, []) if "targets" in source
        ]
        if review is None:
            rows = [{
                **draft,
                "occurrence_id": f"{cid}:draft:{draft['draft_row']}",
                "event_type": notice["category"],
            } for draft in candidates]
        else:
            rows = list(occurrence_rows([review]))
        official_comparison = compare(candidates, rows) if review is not None else None
        differences = []
        for source in legacy_comparisons:
            delta = source["comparison"]
            if delta["draft_only"] or delta["review_only"]:
                differences.append(f"{source['source']} 대상 식별값 또는 수 차이")
        if official_comparison and (official_comparison["draft_only"] or official_comparison["review_only"]):
            differences.append("공식 원문과 기존 후보의 대상 식별값 또는 수 차이")
        if not candidates:
            differences.append("기존 후보 없음")
        audit.append({
            "content_id": cid, "notice_no": notice["notice_no"], "official_url": notice["official_url"],
            "draft_candidates": candidates, "legacy_comparisons": legacy_comparisons,
            "official_comparison": official_comparison, "differences": differences, "errors": errors,
            "official_target_count": len(rows) if review is not None else None,
            "official_source": review["official_source"] if review else None,
            "pending_review": pending_review,
            "reference_source": lead_source, "reference_issue": lead_issue,
        })
        if not rows and review is None:
            errors.append("기존 사업 대상 행 없음")
            rows = [{"occurrence_id": f"{cid}:missing", "event_type": notice["category"]}]
        for row in rows:
            evidence, legacy_targets = None, []
            for source in legacy_comparisons:
                matched = source["comparison"]["matches"].get(row.get("draft_row"), [])
                legacy_targets.extend({
                    "source": source["source"], "path": source["path"],
                    "exact_match": index in matched, **target,
                } for index, target in enumerate(source["targets"], 1))
            if review is not None:
                prior_lines = row.get("prior_notice_lines", [])
                try:
                    if not isinstance(prior_lines, list) or any(type(n) is not int or n not in transcript for n in prior_lines):
                        raise ValueError("선행 고시 근거 줄이 해당 고시 범위를 벗어납니다")
                    comparison = row.get("identity_comparison")
                    if comparison is not None:
                        if (not comparison.get("predecessor_content_id") or not comparison.get("reason")
                                or not comparison.get("lines")
                                or any(type(n) is not int or n not in transcript for n in comparison["lines"])
                                or not set(comparison.get("equivalent_items", [])) <= {"사업명", "사업위치"}):
                            raise ValueError("사업 식별값 수동 대조의 선행 고시·사유·근거 줄 오류")
                    evidence = {
                        **row["official_source"], "target_lines": row["lines"],
                        "prior_notice_lines": prior_lines,
                        "prior_excerpts": [transcript[number] for number in prior_lines],
                    }
                except READ_ERRORS as error:
                    row = dict(row, evidence_error=str(error))
            occurrences.append({
                "district": None, "block": None, "project_discriminator": None, **row,
                **{key: notice[key] for key in ("content_id", "notice_no", "published_date", "official_url")},
                "evidence": evidence, "possible_references": references, "reference_source": lead_source,
                "legacy_targets": legacy_targets,
                "pending_review": pending_review,
                **({"history_followup": {
                    "note": pending_review["reason"],
                    "next_source": "검토 대기 JSON의 공식 원문·근거 파일 및 해당 항목의 정정고시·승인자료",
                }} if pending_review else {}),
                "errors": [*errors, *([row["evidence_error"]] if "evidence_error" in row else [])],
            })
        if timings is not None:
            timings[cid] = perf_counter() - started
    counts = Counter(row["occurrence_id"] for row in occurrences)
    serial = Counter()
    for row in occurrences:
        oid = row["occurrence_id"]
        if counts[oid] > 1:
            serial[oid] += 1
            row["occurrence_id"] = f"{oid}:collision:{serial[oid]}"
            row["errors"].append(f"사업 대상 ID 충돌: {oid}")
    return occurrences, audit


def fact_values(row, items):
    return {normalize(str(fact["value"])) for fact in row.get("facts", [])
            if fact["item"] in items and fact["status"] == "확인"}


def comparable_project_names(values, block):
    pattern = rf"(?:공공주택지구|택지개발사업지구)내(?={re.escape(normalize(block))})"
    return {re.sub(pattern, "", value.replace("블록", "bl")) for value in values}


def quantities(row, *, before):
    values = defaultdict(set)
    for fact in row.get("facts", []):
        item, phase = fact["item"], fact.get("phase", "")
        if item not in QUANTITIES or fact["status"] != "확인":
            continue
        if before and phase not in {"기정", "당초", "변경 전", "기정·변경 동일"}:
            continue
        if not before and phase in {"기정", "당초", "변경 전", "정정 전"}:
            continue
        try:
            value = Decimal(str(fact["value"]).replace(",", ""))
        except InvalidOperation:
            continue
        if value.is_finite():
            values[item, fact.get("unit"), fact.get("housing_type")].add(value)
    return values


def compare_quantities(current, parent):
    before, previous = quantities(current, before=True), quantities(parent, before=False)
    return [{
        "item": item, "unit": unit, "housing_type": housing_type,
        "before": sorted(map(str, before[key])), "previous": sorted(map(str, previous[key])),
        "match": before[key] == previous[key] if len(before[key]) == len(previous[key]) == 1 else None,
    } for key in sorted(before.keys() & previous.keys(), key=str)
        for item, unit, housing_type in (key,)]


def candidate_facts(row):
    if row.get("evidence"):
        return row
    facts = [
        dict(fact, status=fact.get("status", "확인"))
        for target in row.get("legacy_targets", []) if target["exact_match"]
        for fact in target["facts"]
    ]
    facts.extend(dict(fact, status="확인") for fact in row.get("stored_values", [])
                 if fact["scope"] == "대상" and fact["status"] == "본문텍스트 근거")
    return dict(row, facts=facts)


def position_keys(row):
    block = normalize(row.get("block"))
    if block in {"", "확인필요", "미기재"}:
        return set()
    positions = fact_values(row, {"사업위치", "위치"})
    positions.update(normalize(fact["value"]) for fact in row.get("stored_values", [])
                     if fact["item"] in {"사업위치", "위치"} and fact["scope"] == "대상" and fact["value"])
    for source in row.get("legacy_targets", []):
        if source["exact_match"]:
            positions.update(normalize(str(fact["value"])) for fact in source["facts"]
                             if fact["item"] in {"사업위치", "위치"} and fact.get("value")
                             and fact.get("status", "확인") == "확인")
    return {(block, position) for position in positions if position}


def decide(row, notices, candidates):
    if row["errors"]:
        return ERROR, " / ".join(row["errors"]), None
    evidence = row["evidence"]
    if not evidence:
        if row.get("pending_review"):
            return HOLD, "원문 검토 후속 확인 필요", None
        return HOLD, "공식 원문 및 사업 대상 귀속 미확인", None
    hold_reason = row.get("history_followup", {}).get("hold_reason")
    if hold_reason:
        return HOLD, hold_reason, None
    prior = notice_key(row.get("prior_notice_no"))
    if row["event_type"] == "최초승인" and not prior:
        return START, "공식 원문 검토에서 최초승인 확인", None
    if not row["block"]:
        return HOLD, "블록 미기재", None
    if not prior:
        return HOLD, "사업별 선행 고시번호 미확인", None
    bare_correction = row["event_type"] == "정정고시" and not prior[0]
    pattern = CORRECTION_REFERENCE if bare_correction else REFERENCE
    citation_keys = {notice_key(match.group()) for line in evidence["prior_excerpts"]
                     for match in pattern.finditer(re.sub(r"관보\s*제\s*\d+\s*호", "", line))}
    if prior == notice_key(row.get("notice_no")) or citation_keys != {prior}:
        return HOLD, "사업별 선행 고시번호 원문 근거 줄 미확인 또는 복수 인용", None
    if row["event_type"] == "최초승인":
        return HOLD, "최초승인과 선행 고시번호가 함께 기록됨", None
    if not notices:
        prior_date = row.get("prior_published_date")
        if row.get("prior_outside_scope") is True and row.get("prior_scope_reason") and prior_date:
            earlier = date.fromisoformat(prior_date)
            if earlier < date(2017, 1, 1) and earlier < date.fromisoformat(row["published_date"]):
                return OUTSIDE, row["prior_scope_reason"], None
        return HOLD, "선행 고시 게재일 및 범위 확인 필요", None
    if len(notices) != 1:
        return HOLD, "선행 고시번호에 해당하는 고시 복수", None
    if bare_correction:
        cited_date = row.get("prior_published_date")
        citation_dates = {
            date(int(year), int(month), int(day)).isoformat()
            for line in evidence["prior_excerpts"]
            for year, month, day in re.findall(r"(\d{4})\s*[.-]\s*(\d{1,2})\s*[.-]\s*(\d{1,2})", line)
        }
        if cited_date != notices[0]["published_date"] or citation_dates != {cited_date}:
            return HOLD, "연도 없는 정정 대상의 게재일 원문 근거 미확인", None
    if notices[0]["published_date"] == row["published_date"]:
        return HOLD, "같은 날 게재로 순서 불명확", None
    if notices[0]["published_date"] > row["published_date"]:
        return HOLD, "인용 고시 게재일이 앞서지 않음", None
    if row.get("prior_published_date") and row["prior_published_date"] != notices[0]["published_date"]:
        return HOLD, "원문 인용 게재일과 선행 고시 게재일 불일치", None
    if not candidates or any(not other["evidence"] or other["errors"] for other in candidates):
        return HOLD, "선행 고시의 공식 원문 및 사업 대상 귀속 미확인", None
    matching = [other for other in candidates if identity(other) == identity(row)]
    if len(matching) != 1:
        return HOLD, "선행 사업 후보 복수" if matching else "지구·블록 또는 사업 식별값 불일치", None
    parent = matching[0]
    if any(item["match"] is False for item in compare_quantities(row, parent)):
        return HOLD, "기정 세대수 또는 면적과 선행 고시 값 불일치", None
    if row["event_type"] == "재승인" and parent["event_type"] != "승인취소":
        return HOLD, "선행 사업이 승인취소가 아님", None
    for items in ({"사업명"}, {"사업위치", "위치"}):
        current, previous = fact_values(row, items), fact_values(parent, items)
        if items == {"사업명"}:
            current = comparable_project_names(current, row["block"])
            previous = comparable_project_names(previous, row["block"])
            counts = fact_values(row, {"세대수"}) & fact_values(parent, {"세대수"})
            if len(counts) == 1:
                count = counts.pop()
                suffix = rf"(?<=[가-힣]){re.escape(count)}(?:호|세대)(?=\)$)"
                current = {re.sub(suffix, "", name) for name in current}
                previous = {re.sub(suffix, "", name) for name in previous}
            # A blank supply-type suffix on one notice does not contradict the other.
            if any(longer.startswith(shorter + "(") and longer.endswith(")")
                   for a in current for b in previous for shorter, longer in ((a, b), (b, a))):
                continue
        else:
            # Some notices state the block position without the enclosing street address.
            block_position = normalize(f'{row["district"]} 공공주택지구 내 {row["block"]}')
            suffix = rf"내(?={re.escape(normalize(row['block']))}$)"
            current = {re.sub(suffix, "", value.replace("블록", "bl")) for value in current}
            previous = {re.sub(suffix, "", value.replace("블록", "bl")) for value in previous}
            block_position = re.sub(suffix, "", block_position)
            if any(shorter == block_position and block_position in longer
                   for a in current for b in previous for shorter, longer in ((a, b), (b, a))):
                continue
        if current and previous and current.isdisjoint(previous):
            comparison = row.get("identity_comparison", {})
            item = "사업명" if items == {"사업명"} else "사업위치"
            if (comparison.get("predecessor_content_id")
                    and comparison["predecessor_content_id"] == parent.get("content_id")
                    and item in comparison.get("equivalent_items", [])
                    and comparison.get("reason") and comparison.get("lines")):
                continue
            return HOLD, "사업명 또는 사업위치 충돌", None
    return LINK, "원문 선행 고시번호와 사업 식별값 일치", parent["occurrence_id"]


def adjudicate(occurrences, inventory, timings=None):
    by_number, by_notice, by_identity = defaultdict(list), defaultdict(list), defaultdict(list)
    by_position = defaultdict(list)
    for notice in inventory.values():
        by_number[notice_key(notice["notice_no"])].append(notice)
    for row in occurrences:
        by_notice[row["content_id"]].append(row)
        for key in position_keys(row):
            by_position[key].append(row)
        if target_key(row) is not None and normalize(row.get("block")) not in {"", "확인필요", "미기재"}:
            by_identity[identity(row)].append(row)
    for row in occurrences:
        started = perf_counter()
        prior = notice_key(row.get("prior_notice_no"))
        notices = by_number.get(prior, []) if prior else []
        candidates = [other for notice in notices for other in by_notice[notice["content_id"]]]
        try:
            status, reason, parent = decide(row, notices, candidates)
        except READ_ERRORS as error:
            status, reason, parent = ERROR, f"판정 자료 읽기 실패: {error}", None
        followup_note = row.get("history_followup", {})
        possible_numbers = {notice_key(ref) for ref in row["possible_references"]}
        possible_numbers.update(notice_key(ref) for ref in followup_note.get("candidate_notice_nos", []))
        possible_notices = {notice["content_id"]: notice
                            for key in possible_numbers for notice in by_number.get(key, [])}
        possible_notices.update((notice["content_id"], notice) for notice in notices)
        cited_ids = set(possible_notices)
        alias_ids = set()
        if status in {HOLD, ERROR}:
            for other in by_identity.get(identity(row), []):
                if other["content_id"] != row["content_id"] and other["published_date"] <= row["published_date"]:
                    possible_notices.setdefault(other["content_id"], inventory[other["content_id"]])
            for key in position_keys(row):
                for other in by_position[key]:
                    if (other["content_id"] != row["content_id"]
                            and other["published_date"] <= row["published_date"]
                            and normalize(other["district"]) != normalize(row["district"])):
                        alias_ids.add(other["content_id"])
                        possible_notices.setdefault(other["content_id"], inventory[other["content_id"]])
        candidate_rows = []
        for cid in sorted(possible_notices):
            for other in by_notice[cid]:
                same_identity = target_key(row) is not None and identity(other) == identity(row)
                same_position = cid in alias_ids and bool(position_keys(row) & position_keys(other))
                candidate_rows.append({
                    **{key: other.get(key) for key in (
                        "occurrence_id", "content_id", "notice_no", "district", "block", "event_type",
                        "published_date", "official_url",
                    )},
                    "basis": ("저장 인용 또는 수동 검토 후보" if cid in cited_ids
                              else "다른 지구명·같은 위치와 블록" if same_position
                              else "같은 후보 고시의 별도 사업" if cid in alias_ids and not same_identity
                              else "동일 식별값·앞선 또는 같은 날 게재(연결 미확정)"),
                    "identity_match": same_identity,
                    "position_match": same_position,
                    "officially_reviewed": bool(other.get("evidence")),
                    "quantity_comparison": compare_quantities(candidate_facts(row), candidate_facts(other)),
                    "quantity_sources": [
                        "공식 원문 검토" if item.get("evidence") else "기존 DB 값"
                        for item in (row, other)
                    ],
                })
        same_project = any(
            (other["identity_match"] or other["position_match"])
            and other["published_date"] <= row["published_date"] for other in candidate_rows
        )
        result = {
            **{key: row.get(key) for key in (
                "occurrence_id", "content_id", "notice_no", "published_date", "official_url", "district",
                "block", "event_type", "evidence", "prior_notice_no", "prior_published_date",
                "possible_references", "reference_source", "legacy_targets",
                "identity_comparison",
                "pending_review",
            )},
            "status": status, "reason": reason, "predecessor_id": parent,
            "match_assessment": ("연결 가능" if status == LINK else status if status in {START, OUTSIDE, ERROR}
                                 else "동일 사업 후보" if same_project else "매칭 불가"),
            **({"review_note": followup_note["note"], "next_source": followup_note["next_source"]}
               if followup_note and status == HOLD else {}),
            "candidates": candidate_rows,
            "candidate_sources": [possible_notices[cid]["official_url"] for cid in sorted(possible_notices)],
        }
        if timings is not None:
            timings[row["content_id"]] += perf_counter() - started
        yield result


def verify(occurrences, history):
    expected = Counter(row["occurrence_id"] for row in occurrences)
    actual = Counter(row["occurrence_id"] for row in history)
    if expected != actual or any(count != 1 for count in actual.values()):
        raise ValueError("사업 대상별 판정이 하나씩 필요합니다")
    by_id = {row["occurrence_id"]: row for row in history}
    for row in history:
        parent_id = row["predecessor_id"]
        if row["status"] == LINK:
            parent = by_id.get(parent_id)
            if (not parent or not parent["published_date"] < row["published_date"]
                    or not row.get("evidence") or not parent.get("evidence")):
                raise ValueError(f"선행 링크 무결성 오류: {row['occurrence_id']}")
        elif parent_id:
            raise ValueError(f"연결 외 판정에 선행 링크 존재: {row['occurrence_id']}")
    # Every edge strictly decreases the publication date, ruling out cycles.


def save_batches(db, inventory, priority_ids, timings):
    db.create_function("district_key", 1, normalize, deterministic=True)
    db.execute("""CREATE TABLE IF NOT EXISTS notice_assignment (
        content_id TEXT PRIMARY KEY, bucket TEXT NOT NULL, priority INTEGER NOT NULL,
        batch TEXT NOT NULL, seconds REAL NOT NULL)""")
    db.execute("DELETE FROM notice_assignment")
    db.execute("""CREATE TEMP TABLE notice_input (
        content_id TEXT PRIMARY KEY, priority INTEGER, seconds REAL)""")
    db.executemany("INSERT INTO notice_input VALUES (?, ?, ?)",
                   ((cid, cid in priority_ids, timings[cid]) for cid in inventory))
    db.execute("""CREATE TEMP TABLE district_membership AS
        SELECT DISTINCT json_extract(record_json, '$.content_id') AS content_id,
            district_key(json_extract(record_json, '$.district')) AS district
        FROM occurrences""")
    db.execute("""INSERT INTO notice_assignment
        WITH district_size AS (
            SELECT district, count(DISTINCT content_id) AS notices
            FROM district_membership WHERE district NOT IN ('', '확인필요', '미기재') GROUP BY district
        ), classified AS (
            SELECT n.content_id, n.priority, n.seconds,
                CASE WHEN max(d.district IN ('', '확인필요', '미기재'))
                          OR max(json_extract(r.record_json, '$.pending_review') IS NOT NULL)
                          OR count(d.district) = 0 THEN '지구 미확인·귀속 불명'
                     WHEN max(s.notices) > 1 THEN '복수 고시 지구'
                     ELSE '단일 고시 지구' END AS bucket,
                min(CASE WHEN d.district IN (?, ?, ?)
                    THEN d.district END) AS pilot,
                min(CASE WHEN s.notices > 1 THEN d.district END) AS shared_district
            FROM notice_input n JOIN notice_reconciliation r USING (content_id)
            LEFT JOIN district_membership d USING (content_id)
            LEFT JOIN district_size s USING (district)
            GROUP BY n.content_id
        )
        SELECT content_id, bucket, priority,
            CASE WHEN pilot IS NOT NULL THEN '시범 / ' || pilot
                 WHEN bucket = '복수 고시 지구' THEN shared_district
                 ELSE bucket END, seconds
        FROM classified""", PILOT_DISTRICTS)
    if db.execute("SELECT count(*) FROM notice_assignment").fetchone()[0] != len(inventory):
        raise ValueError("고시 지구 배정 누락")
    db.execute("""CREATE TABLE IF NOT EXISTS batch_checkpoint (
        priority INTEGER, batch TEXT, notices INTEGER, rows INTEGER,
        linked INTEGER, started INTEGER, outside INTEGER, held INTEGER, errors INTEGER,
        review_notices INTEGER, candidate_holds INTEGER, seconds_per_notice REAL,
        PRIMARY KEY(priority, batch))""")
    db.execute("DELETE FROM batch_checkpoint")
    db.execute("""INSERT INTO batch_checkpoint
        WITH per_notice AS (
            SELECT json_extract(record_json, '$.content_id') AS content_id, count(*) AS rows,
                sum(json_extract(record_json, '$.status') = '연결') AS linked,
                sum(json_extract(record_json, '$.status') = '이력 시작') AS started,
                sum(json_extract(record_json, '$.status') = '범위 밖') AS outside,
                sum(json_extract(record_json, '$.status') = '연결 보류') AS held,
                sum(json_extract(record_json, '$.status') = '처리 오류') AS errors,
                sum(json_extract(record_json, '$.status') = '연결 보류'
                    AND json_array_length(record_json, '$.candidates') > 0) AS candidate_holds
            FROM history GROUP BY 1
        )
        SELECT a.priority, a.batch, count(*), coalesce(sum(h.rows), 0),
            coalesce(sum(h.linked), 0), coalesce(sum(h.started), 0), coalesce(sum(h.outside), 0),
            coalesce(sum(h.held), 0), coalesce(sum(h.errors), 0),
            sum(coalesce(h.held + h.errors, 0) > 0), coalesce(sum(h.candidate_holds), 0), avg(a.seconds)
        FROM notice_assignment a LEFT JOIN per_notice h USING(content_id)
        GROUP BY a.priority, a.batch""")
    missing = db.execute("""SELECT count(*) FROM occurrences o LEFT JOIN history h USING (occurrence_id)
        LEFT JOIN notice_assignment a ON a.content_id = json_extract(o.record_json, '$.content_id')
        WHERE h.occurrence_id IS NULL OR a.content_id IS NULL""").fetchone()[0]
    if missing:
        raise ValueError(f"사업 대상 배정 또는 판정 누락: {missing}")
    return dict(db.execute("SELECT bucket, count(*) FROM notice_assignment GROUP BY bucket"))


def next_review_source(row):
    if row.get("next_source"):
        return row["next_source"]
    if row["status"] == ERROR:
        return "공식 원문 검토 파일·근거 파일 및 사업 대상 ID"
    if not row["evidence"]:
        return "현행 고시 전자관보 본문·부속 표에서 대상, 항목 귀속 및 선행번호 확인"
    if row["reason"] == "원문 인용 게재일과 선행 고시 게재일 불일치":
        return "양쪽 관보 게재면과 인용일 정정 고시"
    if row["match_assessment"] == "동일 사업 후보":
        return "후보 관보의 해당 사업 행 및 사업별 변경 승인 문서의 선행번호·기정값"
    return "현행 관보 부속 표 및 사업별 승인 문서의 선행번호"


def run(workspace):
    inventory = load_inventory()
    destination = workspace / "history-first-pass"
    manifest = destination / "processed-2253.jsonl"
    priority_ids = set()
    if manifest.exists():
        ids = [json.loads(line)["content_id"] for line in manifest.read_text(encoding="utf-8").splitlines()]
        priority_ids = set(ids)
        if len(ids) != 2253 or len(priority_ids) != 2253 or not priority_ids <= inventory.keys():
            raise ValueError("우선 처리 고정 목록에 누락 또는 중복이 있습니다")
    inventory = dict(sorted(inventory.items(), key=lambda item: item[0] not in priority_ids))
    timings = {}
    with closing(queue_db()) as source:
        drafts, legacy, errors = read_legacy(source)
    occurrences, audit = collect(inventory, workspace / "reviews", drafts, legacy, errors, timings)
    history = list(adjudicate(occurrences, inventory, timings))
    verify(occurrences, history)
    followup = [{**row, "next_source": next_review_source(row)}
                for row in history if row["status"] in {HOLD, ERROR}]
    baseline = 2744
    counts = Counter(row["status"] for row in history)
    summary = {
        "notices": len(inventory), "baseline": baseline, "draft_rows": sum(map(len, drafts.values())),
        "draft_unconfirmed": sum(row["status"] == "확인필요" for rows in drafts.values() for row in rows),
        "occurrences": len(occurrences), "difference_from_baseline": len(occurrences) - baseline,
        "officially_reviewed_notices": sum(row["official_target_count"] is not None for row in audit),
        "officially_reviewed_rows": sum(row["evidence"] is not None for row in occurrences),
        "notices_with_differences": sum(bool(row["differences"]) for row in audit),
        "source_ids_outside_inventory": sorted((drafts.keys() | legacy.keys() | errors.keys()) - inventory.keys()),
        "review_files_outside_inventory": sorted(path.stem for path in (workspace / "reviews").glob("*.json")
                                                 if path.stem not in inventory),
        "results": {status: counts[status] for status in (LINK, START, OUTSIDE, HOLD, ERROR)},
        "followup_reasons": {status: dict(Counter(row["reason"] for row in followup if row["status"] == status))
                             for status in (HOLD, ERROR)},
    }
    destination.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(destination / "history.sqlite")) as db, db:
        db.execute("BEGIN IMMEDIATE")
        for table, key, rows in (
            ("notice_reconciliation", "content_id", audit),
            ("occurrences", "occurrence_id", occurrences),
            ("history", "occurrence_id", history),
            ("followup", "occurrence_id", followup),
        ):
            db.execute(f"CREATE TABLE IF NOT EXISTS {table} ({key} TEXT PRIMARY KEY NOT NULL, "
                       "record_json TEXT NOT NULL CHECK(json_valid(record_json)))")
            db.execute(f"DELETE FROM {table}")
            db.executemany(f"INSERT INTO {table} VALUES (?, ?)", (
                (row[key], json.dumps(row, ensure_ascii=False)) for row in rows
            ))
        db.execute("""CREATE VIEW IF NOT EXISTS followup_reasons AS
            SELECT json_extract(record_json, '$.status') AS status,
                   json_extract(record_json, '$.reason') AS reason, count(*) AS count
            FROM followup GROUP BY 1, 2""")
        summary["district_assignment"] = save_batches(db, inventory, priority_ids, timings)
        summary["matched_work_notices"] = sum(summary["district_assignment"].values())
        db.execute("""CREATE VIEW IF NOT EXISTS history_review_queue AS
            SELECT f.occurrence_id, a.content_id, a.priority, a.bucket, a.batch,
                json_extract(f.record_json, '$.official_url') AS official_url,
                json_extract(f.record_json, '$.next_source') AS next_source, f.record_json
            FROM followup f JOIN notice_assignment a
                ON a.content_id = json_extract(f.record_json, '$.content_id')
            ORDER BY a.priority DESC,
                json_extract(f.record_json, '$.evidence') IS NOT NULL,
                json_extract(f.record_json, '$.match_assessment') = '동일 사업 후보' DESC,
                json_extract(f.record_json, '$.published_date'), f.occurrence_id""")
        db.execute("""CREATE TABLE IF NOT EXISTS summary
            (name TEXT PRIMARY KEY NOT NULL, record_json TEXT NOT NULL CHECK(json_valid(record_json)))""")
        db.execute("INSERT OR REPLACE INTO summary VALUES (?, ?)",
                   ("first_pass", json.dumps({"name": "first_pass", **summary}, ensure_ascii=False)))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=OUTPUT / "workflow")
    print(json.dumps(run(parser.parse_args().workspace), ensure_ascii=False, indent=2))
