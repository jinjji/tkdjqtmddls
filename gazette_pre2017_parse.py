"""2017년 이전 사업계획 승인 고시(뷰어에서 뽑은 공백 없는 본문)에서 사업 개요 값을 읽는다."""
import re
import unicodedata

DEC = r"\d{1,3}(?:,\d{3})*\.\d{1,2}|\d+\.\d{1,2}|\d{1,3}(?:,\d{3})+|\d+"


def squash(text):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text))


def section(text, key):
    """◉…제{key}호 머리글부터 다음 ◉ 머리글까지."""
    t = squash(text)
    m = re.search(r"◉[^◉]{0,12}?고시제" + re.escape(key) + r"호", t)
    if not m:
        return None
    n = re.search(r"◉[^◉]{0,12}?(?:고시|공고)제\d{4}-\d+호", t[m.end():])
    return t[m.start(): m.end() + n.start()] if n else t[m.start():]


def nums(s):
    return [float(x.replace(",", "")) for x in re.findall(DEC, s)]


def _cell(sec, label, stop):
    m = re.search(label + r"(?:\(㎡\))?[:：]?", sec)
    if not m:
        return None
    rest = sec[m.end():]
    e = re.search(stop, rest)
    return rest[: e.start()] if e else rest[:200]


def area(sec, label, stop):
    cell = _cell(sec, label, stop)
    if cell is None:
        return None, None, None
    same = bool(re.search(r"좌동|동일", cell))
    ns = [x for x in re.findall(r"\d{1,3}(?:,\d{3})*\.\d{2}|\d+\.\d{2}", cell)]
    vals = [float(x.replace(",", "")) for x in ns]
    if not vals:
        return None, None, None
    if len(vals) >= 3 and re.search(r"[증감]\d", cell):
        return vals[0], vals[1], cell[:60]
    if len(vals) >= 2 and not same:
        return vals[0], vals[1], cell[:60]
    return vals[0], vals[0], cell[:60]


def parse(text, key):
    sec = section(text, key)
    if not sec:
        return None
    out = {"section_len": len(sec)}
    nm = re.search(r"1\.사업명[:：]?(.{3,80}?)2\.사업", sec)
    out["project_name"] = nm.group(1) if nm else None
    loc_stop = r"[나다라마바]\.|사업면적|대지면적"
    lm = re.search(r"대지위치[:：]?(.{3,120}?)(?:나\.|사업면적)", sec)
    out["location"] = lm.group(1) if lm else None
    out["project_area"] = area(sec, r"사업면적", r"대지면적|다\.")
    out["site_area"] = area(sec, r"대지면적", r"연면적|라\.")
    out["floor_area"] = area(sec, r"연면적", r"사업규모|규모|마\.")
    sm = re.search(r"(?:사업)?규모[:：]?(.{0,160}?)(?:바\.|구조|4\.사업비)", sec)
    scale = sm.group(1) if sm else ""
    out["scale_raw"] = scale[:120]
    u = [int(x.replace(",", "")) for x in re.findall(r"(\d{1,3}(?:,\d{3})*)(?:세대|호)", scale)]
    types = re.findall(r"(국민임대|영구임대|행복주택|공공임대|공공분양|분양전환|신혼희망타운|보금자리주택|일반분양)", scale)
    out["units"] = u
    out["types"] = list(dict.fromkeys(types))
    return out
