"""Prepare the district-sorted review list for linking gazette approvals."""

import csv
import json
import re
import tempfile
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from gazette_merge import BASE, W

SOURCE = W / "by_district"
DESTINATION = W / "승인연결_지구별_사업대상.json"
NOTICE_FIELDS = ("content_id", "notice_no", "date")

HOUSING = (
    r"분양전환(?:형)?\s*공공임대|통합공공임대|고령자\s*복지주택|"
    r"지역수요맞춤형|마을정비형|신혼희망(?:타운)?|행복(?:주택)?|"
    r"공공분양|국민임대|영구임대|공공임대"
)
TYPE_PREFIX = re.compile(r"^(?:\(\s*(?:" + HOUSING + r")\s*\)\s*|(?:" + HOUSING + r")\s+)")
TYPE_SUFFIX = re.compile(r"(?:\s*\(\s*(?:" + HOUSING + r")\s*\)|\s+(?:" + HOUSING + r"))$")
DISTRICT_SUFFIX = re.compile(
    r"\s*(?:공공주택지구|공공택지\s*지구|택지개발(?:사업)?지구|"
    r"도시개발(?:사업)?(?:지구|구역)|지구)(?:\s*내)?$"
)
# Confirmed variants from the project name, development area, or address in the
# source table. The group key is only for choosing review candidates.
ALIASES = {
    "구 예산군청": ("(구)예산군청", "[구]예산군청"),
    "거창숙박시설": ("거창숙박시설 정비사업",),
    "경북도청 이전신도시": ("경북도청",),
    "경주용강1단지": ("경주용강1",),
    "공릉 군관사": ("공릉 군관사 위탁개발사업", "군관사(공릉)위탁개발사업"),
    "광주효천": ("광주효천1",),
    "아산탕정": ("아산탕정2",),
    "화성동탄2": ("동탄첨단",),
    "남양주금곡": ("남양주 금곡.양정",),
    "서울독산": ("서울독산13(광명하안13", "서울독산13(광명하안13)", "서울독산 LH13단지"),
    "울산다운": ("울산다운2",),
    "인천석남": ("인천석남 거북이기지", "인천석남 어울림센터"),
    "과천지식정보타운": ("과천지식",),
    "괴산미니복합타운": ("괴산미니복합",),
    "남양주양정역세권": ("양정역세권",),
    "대구 비산동": ("대구비산",),
    "대전대흥": ("대전대흥 행복주택(드림타운)",),
    "서울공릉": ("공릉",),
    "석문국가산업단지": ("석문국가산단", "석문국가산업단지 내"),
    "수원매산": ("수원시 매산동", "수원시 매산동 행정복지센터 복합개발사업"),
    "안산신길2": ("안산신길2 A-1", "안산신길2 A-2"),
    "양양물치강선": ("양양물치 / 강선",),
    "양주옥정": ("양주신도시(옥정)",),
    "양주회천": ("양주신도시(회천)", "양주덕계(양주회천", "양주덕계 (양주회천 택지개발사업지구 내)",
             "양주회정 (양주신도시 옥정·회천)"),
    "인천영종하늘도시": ("영종하늘도시", "인천영종", "인천 영종하늘도시 내", "인천경제자유구역 영종"),
    "장항국가생태산업단지": ("장항국가생태산단", "장항국가생태 산업단지 내"),
    "제주일도이동": ("제주일도2",),
    "진주가좌": ("진주가좌 경상대",),
    "충남도청(내포)신도시": ("충남도청", "충남도청(내포)"),
    "충북혁신": ("충북 진천·음성 혁신도시", "충북 진천·음성 혁신도시개발사업지구"),
    "태안평천3": ("충남권 태안평천3",),
    "평택고덕": ("평택서정(고덕)", "평택고덕국제화", "평택고덕국제화계획", "평택고덕국제화계획지구"),
    "하남교산": ("하남교산 공복",),
    "행정중심복합도시": ("행정중심복합도시 5-1", "행정중심복합도시 5-1생활권"),
    "행정중심복합도시 6-2생활권": ("행정중심복합도시 6-2",),
    "행정중심복합도시 6-3생활권": ("행정중심복합도시 6-3",),
    "홍천북방": ("강원 홍천북방",),
    "화성병점 복합타운": ("화성병점", "화성병점 복합타운 주상"),
}

def name_key(label):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", label)).casefold()


ALIAS_INDEX = {
    name_key(variant): base
    for base, variants in ALIASES.items()
    for variant in (base, *variants)
}


def district_name(label):
    name = " ".join(unicodedata.normalize("NFKC", label).split())
    if base := ALIAS_INDEX.get(name_key(name)):
        return base
    while True:
        candidate = TYPE_PREFIX.sub("", name).strip()
        candidate = TYPE_SUFFIX.sub("", candidate).strip()
        candidate = re.sub(r"\s+공공주택사업$", "", candidate)
        candidate = re.sub(r"\s+공공주택$", "", candidate)
        candidate = DISTRICT_SUFFIX.sub("", candidate).strip()
        candidate = re.sub(r"(?<=[가-힣])\((\d+)\)$", r"\1", candidate)
        if len(name_key(candidate)) < 2 or candidate.endswith((" 및", " 또는")):
            return name
        if base := ALIAS_INDEX.get(name_key(candidate)):
            return base
        if candidate == name:
            return name
        name = candidate


def group_rows(rows, urls):
    groups = defaultdict(list)
    names = defaultdict(Counter)
    for row in rows:
        label = row["district_label"]
        if not label.strip():
            raise ValueError(f"지구명이 비어 있는 행: {row['content_id']}")
        name = district_name(label)
        key = name_key(name)
        groups[key].append(row)
        names[key][name] += 1

    for key in sorted(groups, key=lambda key: (len(groups[key]) == 1, key)):
        members = groups[key]
        canonical = min(names[key], key=lambda name: (-names[key][name], name))
        notices = {}
        for row in sorted(
            members, key=lambda row: (row["date"], row["notice_no"], row["content_id"], row["block"])
        ):
            cid = row["content_id"]
            if cid not in notices:
                notices[cid] = {
                    **{field: row[field] for field in NOTICE_FIELDS},
                    "official_url": urls[cid],
                    "targets": [],
                }
            notices[cid]["targets"].append({
                field: value for field, value in row.items() if field not in NOTICE_FIELDS
            })
        yield {
            "district": canonical,
            "source_district_labels": sorted({row["district_label"] for row in members}),
            "notice_count": len(notices),
            "target_count": len(members),
            "notices": list(notices.values()),
        }


def load_rows():
    report = json.loads((W / "extraction_final_report.json").read_text(encoding="utf-8"))
    rows = [
        row
        for path in sorted(SOURCE.glob("*.json"))
        for row in json.loads(path.read_text(encoding="utf-8"))["rows"]
    ]
    if len(rows) != report["rows"] or len({row["content_id"] for row in rows}) != report["notices"]:
        raise ValueError("지구별 JSON과 병합 집계의 행 수 또는 고시 수가 일치하지 않습니다.")
    return rows


def main():
    rows = load_rows()
    with (BASE / "gazette_notices.csv").open(encoding="utf-8-sig", newline="") as stream:
        urls = {
            row["콘텐츠고유번호"]: "https://www.gwanbo.go.kr" + row["원문뷰어경로"]
            for row in csv.DictReader(stream)
            if row["원문뷰어경로"].startswith("/ezpdf/")
        }

    groups = list(group_rows(rows, urls))
    single = sum(group["target_count"] == 1 for group in groups)
    summary = {
        "notice_count": len({row["content_id"] for row in rows}),
        "target_count": len(rows),
        "district_count": len(groups),
        "multi_target_district_count": len(groups) - single,
        "single_target_district_count": single,
    }
    stream = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=W, delete=False)
    temporary_path = Path(stream.name)
    try:
        with stream:
            json.dump({"summary": summary, "districts": groups}, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        temporary_path.replace(DESTINATION)
    finally:
        temporary_path.unlink(missing_ok=True)

    print(
        f"고시 {summary['notice_count']:,}건, 대상 {len(rows):,}행, "
        f"지구 {len(groups):,}개 (복수 행 {len(groups) - single:,}개, 단일 행 {single:,}개)"
    )


if __name__ == "__main__":
    main()
