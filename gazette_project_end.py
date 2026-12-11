"""고시 원문 텍스트에서 블록별 사업기간 종료월을 읽어 workflow/project_end.csv로 저장한다.

입력: extraction_final.csv의 행과 extraction/<content_id>.json의 text_source, section_lines(해당 고시 구간).
규칙: 고시 구간에서 '사업(시행)기간' 항목을 찾아 그 항목 안의 '~ YYYY. MM' 값을 모은다.
  - 값이 하나면 그 값(single).
  - (변경)/변경후/→ 표시가 있으면 그 뒤의 마지막 값(changed).
  - 표 배치(기정·변경 열)처럼 값이 여럿이고 표시가 없으면 마지막 값(last).
  - 한 고시에 여러 블록이 있고 종료월이 여럿이면, 블록명이 같은 줄·앞 줄에 있는 값만 붙인다(block). 아니면 비운다.
근거로 원문 파일·줄 번호·발췌를 남긴다.
"""
import csv
import json
import re
import collections
from pathlib import Path

W = Path(".baze-files/outputs/history_2017_2026/workflow")
OUT = W / "project_end.csv"
HEAD = re.compile(r"사\s*업\s*(?:시\s*행\s*)?기\s*간")
END = re.compile(r"[~～∼〜]\s*[’'‘]?((?:19|20)?\d{2})\s*[.년]\s*(\d{1,2})(?!\d)")
LOOSE = re.compile(r"((?:19|20)\d{2})\s*\.\s*(\d{1,2})(?!\d)")
MARK = re.compile(r"\(\s*변\s*경\s*(?:후)?\s*\)|변경\s*후|→|⇒")
STOP = re.compile(r"^\s*(?:\d{1,2}\s*[.)]|[가-하]\.\s|[ㅇ○◦·ᄋ]\s|※|◉)")
PERIOD_ONLY = re.compile(r"사업기간\s*(?:변경|연장|만)")


def ym(y, m):
    m = int(m)
    y = y if len(y) == 4 else "20" + y
    return f"{y}-{m:02d}" if 1 <= m <= 12 else None


def items(lines):
    """구간 안의 '사업기간' 항목: (시작 줄 번호, 항목 줄들)."""
    out = []
    for i, ln in enumerate(lines):
        m = HEAD.search(ln)
        if not m or PERIOD_ONLY.search(ln[m.start():m.start() + 12]):
            continue
        seg = [ln[m.start():]]
        for nxt in lines[i + 1:i + 4]:
            if not nxt.strip() or STOP.search(nxt) or HEAD.search(nxt) or "기 타" in nxt or "기타" in nxt[:8]:
                break
            seg.append(nxt)
        out.append((i, seg))
    return out


def pick(seg):
    text = "\n".join(seg)
    ends = [e for e in (ym(*x) for x in END.findall(text)) if e]
    if not ends:  # '2 02 9 .1 2.'처럼 숫자가 띄어진 경우에만 붙여 다시 읽는다
        text = re.sub(r"(?<=[\d.])[ \t]+(?=[\d.])", "", text)
        ends = [e for e in (ym(*x) for x in END.findall(text)) if e]
    if not ends:
        # PDF 글자 순서가 뒤섞여 '2028.06.～'처럼 물결표 앞에 온 경우: 항목 안 마지막 연월
        loose = [ym(*e) for e in LOOSE.findall(text)] if re.search(r"[~～∼〜]", text) else []
        loose = [e for e in loose if e]
        return (loose[-1], "loose") if loose else (None, None)
    if len(set(ends)) == 1:
        return ends[0], "single"
    marks = list(MARK.finditer(text))
    if marks:
        after = [ym(*e) for e in END.findall(text[marks[-1].end():])]
        after = [e for e in after if e]
        if after:
            return after[-1], "changed"
    return ends[-1], "last"


DATE = re.compile(r"(?<![\d,])[’'‘]?((?:20)?\d{2})\s*\.\s*(\d{1,2})(?!\d)")
TILDE = re.compile(r"[~～∼〜]")


def read_after(lines, t):
    """물결표 줄 t의 마지막 물결표 뒤, 없으면 다음 줄들에서 날짜를 읽어 마지막 값(변경 열)을 돌려준다."""
    for i in range(t, min(t + 6, len(lines))):
        tail = lines[i][[m.end() for m in TILDE.finditer(lines[i])][-1]:] if i == t else lines[i]
        ds = [d for d in (ym(*x) for x in DATE.findall(tail)) if d and d >= "2005"]
        if not ds:
            ds = [d for d in (ym(*x) for x in DATE.findall(re.sub(r"(?<=[\d.])[ \t]+(?=[\d.])", "", tail))) if d and d >= "2005"]
        if ds:
            return ds[-1], i
        if i > t and TILDE.search(lines[i]):
            break
    return None, None


def assign(lines, anchors):
    """사업 위치(anchors: 행 번호→줄)마다 가장 가까운 물결표 줄을 하나씩 짝짓는다."""
    lo = min(anchors.values()) - 3 if anchors else 0
    tl = [i for i in range(max(0, lo), len(lines)) if TILDE.search(lines[i])]
    # 기간 칸은 보통 사업명 줄과 같거나 뒤에 온다: 앞쪽 줄은 0.5만큼 불리하게 본다
    pairs = sorted((abs(t - at) + (0.5 if t < at else 0), k, t) for k, at in anchors.items() for t in tl)
    used_k, used_t, out = set(), set(), {}
    for _, k, t in pairs:
        if k in used_k or t in used_t:
            continue
        used_k.add(k)
        used_t.add(t)
        out[k] = t
    return out


def locate(lines, label, block):
    """표에서 사업(지구·블록)이 시작하는 줄. 제목·전문에 나온 이름은 건너뛰도록 '사업개요' 뒤부터 찾는다."""
    nl, nb = norm_block((label or "").split()[0] if (label or "").strip() else ""), norm_block(block)
    lo = next((i for i, ln in enumerate(lines) if re.search(r"사\s*업\s*개\s*요", ln)),
              next((i for i, ln in enumerate(lines) if "사업명칭" in ln), 0))
    if nb:
        for i in range(lo, len(lines)):
            here = norm_block(" ".join(lines[max(0, i - 2):i + 1]))
            if nb in norm_block(lines[i]) and (not nl or nl[:3] in here):
                return i
    if nl:
        for i in range(lo, len(lines)):
            if nl in norm_block(lines[i]):
                return i
    return None


def norm_block(b):
    return re.sub(r"[\s\-‐–()]|블록|블럭|BL", "", b or "").upper()


def main():
    rows = list(csv.DictReader((W / "extraction_final.csv").open(encoding="utf-8-sig")))
    by_cid = collections.defaultdict(list)
    for r in rows:
        by_cid[r["content_id"]].append(r)
    out, stat = [], collections.Counter()
    for cid, rs in by_cid.items():
        meta_p = W / "extraction" / f"{cid}.json"
        meta = json.loads(meta_p.read_text(encoding="utf-8")) if meta_p.exists() else {}
        src, sec = meta.get("text_source"), meta.get("section_lines")
        found, lines, a = [], [], 0
        if src and sec and Path(src).exists():
            all_lines = Path(src).read_text(encoding="utf-8").splitlines()
            a, b = sec
            lines = all_lines[a - 1:b]
            for i, seg in items(lines):
                e, how = pick(seg)
                if e:
                    found.append((e, how, a + i, " / ".join(s.strip() for s in seg)[:160], lines[max(0, i - 1)] + " " + lines[i]))
        else:
            stat["원문 구간 없음"] += 1
        for r in rs:
            rec = {"content_id": cid, "notice_no": r["notice_no"], "event_type": r["event_type"],
                   "district_label": r["district_label"], "block": r["block"], "end": "", "method": "",
                   "source": src or "", "line": "", "excerpt": ""}
            if r["event_type"] == "승인취소":
                rec["method"] = "취소 고시"
            elif not found or (len(rs) > 1 and len({f[0] for f in found}) > 1):
                # 여러 사업 표: 사업 위치마다 가장 가까운 기간 칸(물결표 줄)을 짝지어 읽는다
                e = None
                if lines:
                    if len(rs) > 1:
                        anchors = {k: x for k, x in ((k, locate(lines, q["district_label"], q["block"])) for k, q in enumerate(rs)) if x is not None}
                        t = assign(lines, anchors).get(rs.index(r))
                    else:
                        tl = [i for i in range(len(lines)) if TILDE.search(lines[i])]
                        t = tl[-1] if tl else None
                    if t is not None:
                        e, at = read_after(lines, t)
                if e:
                    rec.update(end=e, method="table" if len(rs) > 1 else "table-single", line=a + at,
                               excerpt=" / ".join(l.strip() for l in lines[max(0, at - 2):at + 1])[:160])
                else:
                    rec["method"] = "기간 미기재" if len(rs) == 1 or not found else "여러 블록 귀속 불명"
            elif len({f[0] for f in found}) == 1 or len(rs) == 1:
                e, how, line, ex, _ = found[0]
                rec.update(end=e, method=how, line=line, excerpt=ex)
            else:
                nb = norm_block(r["block"])
                hit = [f for f in found if nb and nb in norm_block(f[4])]
                if len({h[0] for h in hit}) == 1:
                    e, how, line, ex, _ = hit[0]
                    rec.update(end=e, method="block", line=line, excerpt=ex)
                else:
                    rec["method"] = "여러 블록 귀속 불명"
            if rec["end"] and rec["end"] < f"{int(r['date'][:4]) - 1}{r['date'][4:7]}":
                rec.update(end="", method="기간 판독 의심(고시일보다 1년 넘게 이전)")
            stat[rec["method"]] += 1
            out.append(rec)
    with OUT.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    print(f"{len(out)}행 → {OUT}")
    for k, v in stat.most_common():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
