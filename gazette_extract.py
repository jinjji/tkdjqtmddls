"""고시 본문 텍스트 → 고시별 JSON.

입력: gazette_notices.csv(고시 2,365건) + data/pdf_text(+ data/pdf_text_supplement)
출력: workflow/extraction/<콘텐츠ID>.json 과 _all.json, _report.json
값마다 근거 줄 번호와 원문 줄을 남긴다. 해석하지 못한 항목은 비우고 status 에 사유를 적는다.
실행: /Users/jinji/Coding/.venv/bin/python -B gazette_extract.py [--limit N]
"""
import argparse
import csv
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).parent
NOTICES = ROOT / ".baze-files/outputs/history_2017_2026/gazette_notices.csv"
TEXT_DIRS = [ROOT / "data/pdf_text_supplement", ROOT / "data/pdf_text"]
OUT = ROOT / ".baze-files/outputs/history_2017_2026/workflow/extraction"

HDR = re.compile(r"^[ \t]*[◉●]\s*(\S*?고시)\s*제\s*[\d ]*-\s*(\d+)\s*호|^[ \t]*[◉●]\s*(\S*?고시)\s*제\s*(\d+)\s*호", re.M)
ROW_LABELS = {
    "location": r"대\s*지\s*위\s*치",
    "project_area": r"사\s*업\s*면\s*적",
    "site_area": r"대\s*지\s*면\s*적",
    "floor_area": r"연\s*면\s*적",
    "scale": r"(?:사\s*업\s*)?규\s*모",
    "structure": r"구\s*조",
    "cost": r"사\s*업\s*비",
    "period": r"사\s*업\s*기\s*간",
}
AREA_KEYS = ("project_area", "site_area", "floor_area")
ROW_RE = re.compile(r"^\s*(?:[가-하]\s*\.\s*)?(" + "|".join(f"(?P<{k}>{v})" for k, v in ROW_LABELS.items()) + r")(?:\s*\([^)]*\))?(?=\s|$|:)")
TYPE_RE = r"(신혼희망타운|신혼희망|공공분양|행복주택|국민임대|영구임대|통합공공임대|공공임대|분양전환|공공지원민간임대|민간임대|일반분양|나눔형|선택형|이익공유형|공공주택)"
NUM = r"\d[\d,]*(?:\.\d+)?"


def norm(s):
    return unicodedata.normalize("NFKC", s)


def read_text(toc_id):
    for d in TEXT_DIRS:
        p = d / f"{toc_id}.txt"
        if p.exists():
            return norm(p.read_text(encoding="utf-8")), str(p.relative_to(ROOT))
    return None, None


def sections(text):
    """머리글(◉…고시 제…호) 기준으로 나눔. (머리글 번호, 시작줄, 끝줄) 목록. 줄 번호는 0부터."""
    lines = text.splitlines()
    marks = []
    for m in HDR.finditer(text):
        line_no = text.count("\n", 0, m.start())
        issuer = m.group(1) or m.group(3)
        no = m.group(2) or m.group(4)
        marks.append((line_no, issuer, no))
    secs = []
    if not marks or marks[0][0] > 0:
        secs.append((None, None, 0, marks[0][0] if marks else len(lines)))
    for i, (ln, issuer, no) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(lines)
        secs.append((issuer, no, ln, end))
    return lines, secs


def to_float(s):
    try:
        return float(s.replace(",", ""))
    except Exception:
        return None


def parse_value(cell):
    """셀 문자열 → (값, 종류). 좌동·변경없음·'-'는 종류로 구분한다."""
    c = cell.strip()
    if not c:
        return None, "empty"
    if re.fullmatch(r"좌\s*동|동\s*일|변경\s*없음", c):
        return None, "same"
    if re.fullmatch(r"[-–—ㅡ]+", c):
        return None, "dash"
    m = re.search(NUM, c)
    return (to_float(m.group(0)) if m else None), "value"


def parse_scale(text):
    """사업규모 문장에서 세대수·유형을 읽는다. 합계 우선순위: '총 N세대' > 유형 없이 쓴 N세대 > 유형별 합."""
    t = re.sub(r"\s+", " ", text)
    pairs, used = [], []
    for m in re.finditer(r"([가-힣][가-힣0-9년·,/ ]{0,12}?)\s*[:\s]\s*(" + NUM + r")\s*(세대|호)(?![가-힣])", t):
        word = re.sub(r"^(?:및|또는|각|총|\(|\))\s*", "", m.group(1)).strip(" ,(")
        if re.search(r"개\s*동|층|지상|지하", word) or not word:
            continue
        pairs.append({"type": word, "count": int(m.group(2).replace(",", "")), "unit": m.group(3), "raw": m.group(0).strip()})
        used.append((m.start(), m.end()))
    bare = []
    for m in re.finditer(r"(" + NUM + r")\s*(세대|호)(?![가-힣])", t):
        if not any(s_ <= m.start(2 - 1) < e_ for s_, e_ in used):
            bare.append({"count": int(m.group(1).replace(",", "")), "unit": m.group(2), "raw": m.group(0)})
    total, method = None, None
    mt = re.search(r"총\s*(" + NUM + r")\s*(세대|호)", t)
    if mt:
        total, method = int(mt.group(1).replace(",", "")), "총"
    elif bare:
        total, method = bare[0]["count"], "bare"
    elif pairs:
        top = [p_ for p_ in pairs if "신혼희망" in p_["type"]]
        rest = sum(p_["count"] for p_ in pairs if "신혼희망" not in p_["type"])
        if top and rest == top[0]["count"]:
            total, method = top[0]["count"], "신혼희망타운(하위 유형 합과 일치)"
        else:
            total, method = sum(p_["count"] for p_ in pairs), "sum_typed"
    bld = re.search(r"(\d+)\s*개\s*동", t)
    types = []
    for p_ in pairs:
        if p_["type"] not in types:
            types.append(p_["type"])
    for m in re.finditer(TYPE_RE, t):
        if m.group(1) not in types and not any(m.group(1) in x for x in types):
            types.append(m.group(1))
    return {"units_total": total, "units_total_method": method, "unit_pairs": pairs, "unit_bare": bare,
            "housing_types": types, "buildings": int(bld.group(1)) if bld else None, "raw": t.strip()}


BLOCK_RE = re.compile(r"(?<![A-Za-z0-9])((?:[A-Za-z]{1,3}\s*-?\s*)?\d{1,3}(?:\s*-\s*\d+)?)\s*(?:BL|bl|블록|블럭|B/L)")


def blocks_in(text):
    out = []
    for m in BLOCK_RE.finditer(text):
        b = re.sub(r"\s+", "", m.group(1)).upper()
        if b not in out:
            out.append(b)
    return out


def table_columns(header_line):
    """표 머리줄에서 열 이름과 중심 위치. 글자 사이 공백이 넓어도 찾는다."""
    cols = []
    for kind, pat in (("label", r"구\s*분"), ("before", r"기\s*정|당\s*초|사\s*업\s*시\s*행\s*전"), ("value", r"내\s*용"), ("after", r"변\s*경|사\s*업\s*시\s*행\s*후"), ("note", r"비\s*고")):
        m = re.search(pat, header_line)
        if m:
            cols.append((kind, (m.start() + m.end()) / 2))
    return sorted(cols, key=lambda c: c[1])


def parse_table(lines, start, end):
    """lines[start:end] 안에서 구분/기정/변경 표를 찾아 행별 셀을 돌려줌.
    면적 행은 한 줄이므로 그 뒤의 줄은 다음 행(세로 가운데 정렬된 사업규모 등)의 앞줄로 본다."""
    hdr = next((i for i in range(start, end) if re.search(r"구\s*분", lines[i]) and re.search(r"(기\s*정|당\s*초|내\s*용|시\s*행\s*전)", lines[i])
                and (re.search(r"변\s*경|시\s*행\s*후", lines[i]) or re.search(r"내\s*용", lines[i]))), None)
    if hdr is None:
        return None
    cols = table_columns(lines[hdr])
    if len(cols) < 2:
        return None
    rows, cur, pending, single = {}, None, [], False

    bounds = [(cols[k][1] + cols[k + 1][1]) / 2 for k in range(len(cols) - 1)]

    def pieces(text, start):
        """한 줄 조각이 열 경계를 넘으면 경계에 가장 가까운 공백에서 나눈다."""
        end_ = start + len(text)
        for b in bounds:
            if start + 3 < b < end_ - 3:
                gaps = [m.start() for m in re.finditer(r" ", text)]
                if gaps:
                    g = min(gaps, key=lambda x: abs(start + x - b))
                    left, right = text[:g], text[g + 1:]
                    return pieces(left, start) + pieces(right, start + g + 1)
        return [(text, start)]

    def add(row, i, body_start=0):
        row["lines"].append(i)
        for t in re.finditer(r"\S+(?: \S+)*", lines[i]):
            if t.end() <= body_start:
                continue
            for txt, st in pieces(t.group(0), t.start()):
                c = st + len(txt) / 2
                kind = min(cols, key=lambda k: abs(k[1] - c))[0]
                if kind != "label":
                    row["cells"].setdefault(kind, []).append(txt)

    for i in range(hdr + 1, end):
        ln = lines[i]
        if re.match(r"^\s*[4-9]\s*\.\s*(사\s*업\s*비|사\s*업\s*기\s*간|기\s*타|다른|수용)", ln):
            break
        m = ROW_RE.match(ln)
        if m:
            key = next(k for k in ROW_LABELS if m.group(k))
            cur = rows.setdefault(key, {"lines": [], "cells": {}})
            for pi in pending:
                add(cur, pi)
            pending = []
            add(cur, i, m.end())
            single = key in AREA_KEYS and bool(re.search(r"\d", " ".join(sum(cur["cells"].values(), []))))
        elif cur is None or single:
            if ln.strip():
                pending.append(i)
        else:
            add(cur, i)
    for r in rows.values():
        r["cells"] = {k: " ".join(v) for k, v in r["cells"].items()}
    return {"header_line": hdr, "columns": [c[0] for c in cols], "rows": rows}


def parse_single(lines, start, end):
    """ㅇ 항목 : 값 형식."""
    rows = {}
    pat = {k: re.compile(r"^\s*(?:[ㅇ○◦•\-·ᄋ]|[가-하]\s*\.)?\s*" + v + r"(?:\s*\([^)]*\))?\s*:\s*(.*)$") for k, v in ROW_LABELS.items()}
    i = start
    while i < end:
        ln = lines[i]
        if re.match(r"^\s*[4-9]\s*\.\s*(사\s*업\s*비|사\s*업\s*기\s*간|기\s*타)", ln):
            break
        for k, p in pat.items():
            m = p.match(ln)
            if m:
                val, idx = m.group(1), [i]
                j = i + 1
                if k in ("location", "scale"):
                    while j < end and lines[j].strip() and not re.match(r"^\s*(?:[ㅇ○◦•\-·ᄋ]|[가-하]\s*\.|[1-9]\s*\.)", lines[j]):
                        val += " " + lines[j].strip(); idx.append(j); j += 1
                rows[k] = {"lines": idx, "cells": {"value": val.strip()}}
                break
        i += 1
    return rows


def cell_info(rows, key, mode):
    r = rows.get(key)
    if not r:
        return None
    cells = r["cells"]
    return {"before": cells.get("before"), "after": cells.get("after", cells.get("value")), "note": cells.get("note"), "lines": r["lines"]}


def num_field(info):
    if not info:
        return None
    bv, bk = parse_value(info["before"] or "")
    av, ak = parse_value(info["after"] or "")
    if ak == "same":
        av = bv
    if info["before"] is None and info["after"] is None:
        return None
    return {"before": bv, "after": av, "after_kind": ak, "before_raw": info["before"], "after_raw": info["after"], "note": info["note"], "lines": [l + 1 for l in info["lines"]]}


def extract_notice(n, text, source):
    no_digits = re.search(r"-\s*(\d+)\s*호|제\s*(\d+)\s*호", n["고시번호"]) or re.search(r"제\s*\d{4}\s*-\s*(\d+)", n["원본제목"]) or re.search(r"제\s*(\d+)\s*호", n["원본제목"])
    no = next((g for g in no_digits.groups() if g), "") if no_digits else ""
    rec = {"content_id": n["콘텐츠고유번호"], "notice_no": n["고시번호"], "date": n["고시일"], "type": n["승인유형"], "title": n["원본제목"],
           "text_source": source, "status": None, "reasons": [], "targets": []}
    if text is None:
        rec["status"] = "no_text"
        return rec
    lines, secs = sections(text)
    own = [s for s in secs if s[1] == no and (s[0] is None or "국토교통부" in s[0])]
    if own:
        s, e = own[0][2], own[0][3]
        rec["section"] = "header"
    elif secs and secs[0][1] is None and not own:
        s, e = secs[0][2], secs[0][3]
        rec["section"] = "headless_prefix"
        rec["reasons"].append("머리글을 찾지 못해 파일 앞부분을 사용")
    else:
        rec["status"] = "section_not_found"
        return rec
    sec = lines[s:e]
    rec["section_lines"] = [s + 1, e]
    body = "\n".join(sec)
    names = [i for i, l in enumerate(sec) if re.match(r"^\s*1\s*\.\s*사\s*업\s*명", l)]
    name_text = ""
    if names:
        k = names[0]
        name_text = re.sub(r"^\s*1\s*\.\s*사\s*업\s*명\s*:?\s*", "", sec[k]).strip()
        j = k + 1
        while j < len(sec) and sec[j].strip() and not re.match(r"^\s*2\s*\.", sec[j]):
            name_text += " " + sec[j].strip(); j += 1
    typ = n["승인유형"]
    if len(names) > 1:
        rec["status"] = "multi_target_review"
        rec["reasons"].append(f"본문에 사업명이 {len(names)}개: 복수 사업은 대상별 확인 필요")
        rec["targets"] = []
        return rec
    t = {"project_name": name_text or None, "blocks": blocks_in(name_text + " " + n["원본제목"]),
         "name_line": (s + names[0] + 1) if names else None}
    if typ in ("승인취소",):
        loc = next((l for l in sec if re.search(r"사업시행지역\s*위치", l)), None)
        t["location"] = re.sub(r".*위치\s*:?\s*", "", loc).strip() if loc else None
        rec["targets"].append(t)
        rec["status"] = "no_values_expected"
        return rec
    ov = next((i for i, l in enumerate(sec) if re.match(r"^\s*3\s*\.\s*사\s*업\s*개\s*요", l)), 0)
    table = parse_table(lines, s + ov, e)
    mode = "table"
    rows = table["rows"] if table else {}
    if not table or not rows:
        rows = parse_single(lines, s + ov, e)
        mode = "single"
    rec["mode"] = mode if rows else None
    if not rows:
        rec["status"] = "overview_not_parsed"
        rec["reasons"].append("3. 사업개요 표/항목을 읽지 못함")
        rec["targets"].append(t)
        return rec
    loc = cell_info(rows, "location", mode)
    t["location"] = {"before": loc["before"], "after": loc["after"], "lines": [l + 1 for l in loc["lines"]]} if loc else None
    for key in ("project_area", "site_area", "floor_area"):
        t[key] = num_field(cell_info(rows, key, mode))
    sc = cell_info(rows, "scale", mode)
    if sc:
        t["scale"] = {"lines": [l + 1 for l in sc["lines"]], "note": sc["note"]}
        t["scale"]["after"] = parse_scale(sc["after"] or "") if sc["after"] else None
        t["scale"]["before"] = parse_scale(sc["before"]) if sc["before"] else None
        if t["scale"]["after"] and not t["scale"]["after"]["units_total"] and sc["after"] and re.fullmatch(r"좌\s*동", sc["after"].strip()) and t["scale"]["before"]:
            t["scale"]["after_same_as_before"] = True
    if not sc:
        hint = [l.strip() for l in sec if re.search(r"규\s*모", l) and re.search(r"\d\s*(세대|호)", l)]
        if hint:
            t["scale_hint"] = {"lines": [s + i + 1 for i, l in enumerate(sec) if l.strip() in hint], "raw": hint[:3]}
    t["table_columns"] = table["columns"] if table else None
    rec["targets"].append(t)
    miss = [k for k in ("site_area", "floor_area", "scale") if not t.get(k)]
    rec["status"] = "ok" if not miss else "partial"
    if miss:
        rec["reasons"].append("읽지 못한 항목: " + ", ".join(miss))
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    notices = list(csv.DictReader(NOTICES.open(encoding="utf-8-sig")))
    if a.limit:
        notices = notices[: a.limit]
    allrecs, stat = [], {}
    for n in notices:
        m = re.search(r"tocId=([A-Za-z]?\d+)", n["원문뷰어경로"])
        text, src = read_text(m.group(1)) if m else (None, None)
        rec = extract_notice(n, text, src)
        (OUT / f"{n['콘텐츠고유번호']}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        allrecs.append(rec)
        stat[rec["status"]] = stat.get(rec["status"], 0) + 1
    (OUT / "_all.json").write_text(json.dumps(allrecs, ensure_ascii=False), encoding="utf-8")
    (OUT / "_report.json").write_text(json.dumps({"notices": len(allrecs), "status": stat}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"notices": len(allrecs), "status": stat}, ensure_ascii=False))


if __name__ == "__main__":
    main()
