"""여러 사업이 한 표에 나온 2017년 이전 고시에서, 블록별 줄을 찾아 값을 다시 읽는다."""
import csv, json, re, sys, glob
from pathlib import Path
import gazette_pre2017_parse as pp

ROOT = Path(__file__).parent
W = ROOT / ".baze-files/outputs/history_2017_2026/workflow"
NUM = r"\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?"


def split2(s):
    raw = s
    for i in range(1, len(raw)):
        a, b = raw[:i], raw[i:]
        g = r"\d{1,3}(?:,\d{3})+|\d+"
        if re.fullmatch(g, a) and re.fullmatch(g, b) and "," in raw and not re.search(r",\d{2}(?!\d)", raw):
            return float(a.replace(",", "")), float(b.replace(",", ""))
    s = re.sub(r",(\d{2})(?!\d)", r".\1", s)
    s = s.replace(",", "")
    m = re.fullmatch(r"(\d+\.\d{2})(\d+\.\d{2})", s)
    if m:
        return float(m.group(1)), float(m.group(2))
    m = re.fullmatch(r"(\d+)(\d+)", s)
    if m and len(s) % 2 == 0 and s[: len(s) // 2] == s[len(s) // 2 :]:
        return float(s[: len(s) // 2]), float(s[len(s) // 2 :])
    return None


def blockpat(block):
    b = block.replace("BL", "").replace("블록", "")
    parts = re.split(r"[-]", b)
    return "-?".join(re.escape(p) for p in parts) + r"(?:BL|블록|블럭|(?!\d))"


def find_named(sec, label):
    name = label.replace(" ", "").replace("지구", "")
    for m in re.finditer(re.escape(name), sec):
        tail = sec[m.end(): m.end() + 200]
        mm = re.search(r"일원([\d,\.]+?)(?=아파트)", tail) or re.search(r"번지일원([\d,\.]+?)(?=아파트)", tail)
        if not mm:
            continue
        ar = split2(mm.group(1))
        if ar:
            rest = tail[mm.end():]
            end = re.search(r"및부대", rest)
            v = [int(x.replace(",", "")) for x in re.findall(r"(\d+(?:,\d{3})*)(?:세대|호)", rest[: end.start() if end else 100])]
            return ar[0], ar[1], (sum(v) if v else None)
    return None


def find_row(sec, block, label):
    if not block:
        return find_named(sec, label)
    """(사업면적, 대지면적, 세대수) 또는 None. 블록명 뒤에 면적 두 칸이 이어지는 줄을 찾는다."""
    core = label.replace(" ", "").replace("지구", "")[:3]
    for m in re.finditer(r"(?:내|사업지구|지구)" + blockpat(block), sec):
        if core and core not in sec[max(0, m.start() - 130): m.start()]:
            continue
        tail = sec[m.end(): m.end() + 260]
        mm = re.match(r"((?:" + NUM + r"){1,2}?)(?=아파트|연립|다세대|단독)", tail)
        mm = re.match(r"([\d,\.]+?)(?=아파트|연립|다세대|단독|오피스텔)", tail)
        if not mm:
            continue
        ar = split2(mm.group(1))
        if not ar:
            continue
        rest = tail[mm.end():]
        end = re.search(r"및부대|'\d\d\.|‘\d\d\.", rest)
        scale = rest[: end.start()] if end else rest[:120]
        v = [int(x.replace(",", "")) for x in re.findall(r"(\d+(?:,\d{3})*)(?:세대|호)", scale)]
        return ar[0], ar[1], (sum(v) if v else None)
    return None


def main(apply=False):
    rows = list(csv.DictReader((W / "extraction_final.csv").open(encoding="utf-8-sig")))
    fn = list(rows[0])
    res = {}
    for r in rows:
        if r["value_source"] != "pre2017":
            continue
        t = pp.squash((ROOT / "data/pdf_text_supplement" / f"{r['content_id']}.txt").read_text(encoding="utf-8"))
        k = re.search(r"\d{4}-\d+", r["notice_no"]).group(0)
        sec = pp.section(t, k) or ""
        if "사업명칭" not in sec and "사업규모사업시행" not in sec and "사업규모사업시행기간" not in sec:
            continue
        hit = find_row(sec, r["block"], r["district_label"]) or find_row(t, r["block"], r["district_label"])
        res[(r["content_id"], r["block"], r["district_label"])] = hit
        print(k, r["district_label"], r["block"] or "-", hit, "| 기존", r["project_area_after"], r["site_area_after"], r["units_after"])
        if apply and hit:
            r["project_area_after"], r["site_area_after"] = f"{hit[0]:g}", f"{hit[1]:g}"
            r["project_area_before"] = r["site_area_before"] = r["units_before"] = ""
            r["floor_area_after"] = r["floor_area_before"] = ""
            r["units_after"] = str(hit[2]) if hit[2] else ""
    if apply:
        csv.DictWriter((W / "extraction_final.csv").open("w", encoding="utf-8-sig", newline=""), fn)
        w = csv.DictWriter((W / "extraction_final.csv").open("w", encoding="utf-8-sig", newline=""), fn)
        w.writeheader(); w.writerows(rows)
        new = {(r["content_id"], r["block"], r["district_label"]): r for r in rows if r["value_source"] == "pre2017"}
        for p in glob.glob(str(W / "by_district/*.json")):
            d = json.loads(Path(p).read_text(encoding="utf-8")); ch = False
            for r in d["rows"]:
                if r.get("value_source") == "pre2017":
                    n = new.get((r["content_id"], r["block"], r["district_label"]))
                    if n and (r["site_area_after"], r["units_after"]) != (n["site_area_after"], n["units_after"]):
                        for k in ("project_area_before","project_area_after","site_area_before","site_area_after","floor_area_before","floor_area_after","units_before","units_after"):
                            r[k] = n[k]
                        ch = True
            if ch:
                Path(p).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main("--apply" in sys.argv)
