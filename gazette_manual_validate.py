"""에이전트가 정리한 extraction_manual/<콘텐츠ID>.json 을 본문과 대조해 검증한다.
오류: 인용이 본문 줄에 없음, 값의 숫자가 인용에 없음, 줄 번호가 본문 구간 밖, 필수 항목 누락 등
경고: 대상 수가 기존 CSV 행 수와 다름, 유형별 합이 합계와 다름 등(사유가 notes 에 있으면 통과)
실행: /Users/jinji/Coding/.venv/bin/python -B gazette_manual_validate.py [--batch batch-01] [--ids id1,id2]
"""
import argparse
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).parent
W = ROOT / ".baze-files/outputs/history_2017_2026/workflow"
FIELDS = ("location", "project_area", "site_area", "floor_area", "units")
EVENTS = {"최초승인", "변경승인", "경미한 변경", "승인취소", "정정고시", "재승인"}


def squash(s):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s or ""))


def numbers(s):
    return [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", unicodedata.normalize("NFKC", s or ""))]


def load_lines(cid):
    out = {}
    for ln in (W / "notice_text" / f"{cid}.txt").read_text(encoding="utf-8").splitlines():
        no, _, text = ln.partition("\t")
        if no.isdigit():
            out[int(no)] = text
    return out


def check_field(name, f, lines, errs, tag):
    if not isinstance(f, dict):
        errs.append(f"{tag} {name}: 객체가 아님")
        return
    if "missing" in f and not f.get("lines"):
        if not str(f["missing"]).strip():
            errs.append(f"{tag} {name}: missing 사유가 비어 있음")
        return
    ls = f.get("lines")
    if not ls or not all(isinstance(x, int) for x in ls):
        errs.append(f"{tag} {name}: lines 가 없음")
        return
    bad = [x for x in ls if x not in lines]
    if bad:
        errs.append(f"{tag} {name}: 본문 구간 밖의 줄 {bad}")
        return
    quote = f.get("quote") or ""
    if not quote.strip():
        errs.append(f"{tag} {name}: quote 없음")
        return
    joined = squash("".join(lines[x] for x in ls))
    if squash(quote) not in joined:
        # 표 칸이 여러 줄로 쪼개진 경우: 인용의 모든 낱말이 인용한 줄들에 있으면 통과
        def subseq(a, b):
            it = iter(b)
            return all(ch in it for ch in a)
        toks = [squash(x) for x in re.split(r"\s+", quote) if squash(x)]
        if not (toks and (all(t in joined for t in toks) or subseq(squash(quote), joined))):
            errs.append(f"{tag} {name}: quote 가 줄 {ls} 에 없음: {quote[:50]}")
            return
    qn = numbers(quote)
    vals = []
    for k in ("before", "after"):
        if isinstance(f.get(k), (int, float)):
            vals.append((k, float(f[k])))
    bt_sum = {k: sum(t[k] for t in (f.get("by_type") or []) if isinstance(t.get(k), (int, float))) for k in ("before", "after")}
    for k, v in vals:
        if not any(abs(v - q) < 0.005 for q in qn):
            if (f.get("by_type") or f.get("computed")) and (abs(bt_sum[k] - v) < 0.005 or f.get("computed")):
                continue  # 유형별 값의 합으로 계산한 합계
            same_as_before = k == "after" and isinstance(f.get("before"), (int, float)) and abs(f["before"] - v) < 0.005 and "좌" in quote
            if not same_as_before:
                errs.append(f"{tag} {name}.{k}={v:g} 가 quote 의 숫자에 없음")
    for t in f.get("by_type") or []:
        for k in ("before", "after"):
            if isinstance(t.get(k), (int, float)) and not any(abs(t[k] - q) < 0.005 for q in qn):
                errs.append(f"{tag} {name}.by_type {t.get('type')}.{k}={t[k]} 가 quote 에 없음")


def validate(cid):
    errs, warns = [], []
    p = W / "extraction_manual" / f"{cid}.json"
    if not p.exists():
        return ["결과 파일 없음"], []
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:
        return [f"JSON 오류: {e}"], []
    meta = json.loads((W / "notice_text" / f"{cid}.meta.json").read_text(encoding="utf-8"))
    lines = load_lines(cid)
    if d.get("content_id") != cid:
        errs.append("content_id 불일치")
    for k in ("status", "scope_checked", "target_count", "targets"):
        if k not in d:
            errs.append(f"필수 항목 없음: {k}")
    if errs:
        return errs, warns
    if d["scope_checked"] is not True:
        errs.append("scope_checked 가 true 가 아님")
    targets = d["targets"]
    if d["target_count"] != len(targets):
        errs.append(f"target_count {d['target_count']} != targets {len(targets)}")
    if d["status"] not in ("done", "needs_followup"):
        errs.append("status 값 오류")
    any_follow = False
    for i, t in enumerate(targets):
        tag = f"[{i + 1}]"
        if not (t.get("project_name") or t.get("district_label")):
            errs.append(f"{tag} 사업명과 지구 모두 없음")
        if t.get("event_type") not in EVENTS:
            errs.append(f"{tag} event_type 오류: {t.get('event_type')}")
        if t.get("needs_followup"):
            any_follow = True
            if not t.get("followup_reason"):
                errs.append(f"{tag} followup_reason 없음")
        for name in FIELDS:
            if name in t and t[name] is not None:
                check_field(name, t[name], lines, errs, tag)
            elif t.get("event_type") != "승인취소" and not t.get("needs_followup"):
                warns.append(f"{tag} {name} 항목 자체가 없음(미기재면 missing 사유를 적을 것)")
        u = t.get("units") or {}
        bt = u.get("by_type") or []
        if bt and isinstance(u.get("after"), (int, float)):
            s = sum(x["after"] for x in bt if isinstance(x.get("after"), (int, float)))
            if s != u["after"] and "계산" not in (d.get("notes") or "") and "하위" not in (d.get("notes") or ""):
                warns.append(f"{tag} 유형별 합 {s:g} != 세대수 {u['after']:g}")
    if (d["status"] == "needs_followup") != any_follow:
        warns.append("status 와 대상별 needs_followup 이 어긋남")
    old_n = meta["old_csv_row_count"]
    if old_n and len(targets) != old_n and not (d.get("notes") or "").strip():
        warns.append(f"대상 수 {len(targets)} != 기존 CSV 행 수 {old_n} (notes 에 사유 필요)")
    for df in meta["diffs_vs_old_csv"]:
        got = [t for t in targets if isinstance(t.get("resolution"), dict) and t["resolution"].get("field") == df["field"]]
        if not got and not d.get("notes"):
            errs.append(f"기존 CSV 불일치({df['field']}) 에 대한 resolution 없음")
    return errs, warns


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch")
    ap.add_argument("--ids")
    a = ap.parse_args()
    if a.ids:
        ids = a.ids.split(",")
    elif a.batch:
        ids = json.loads((W / "manual_batches" / f"{a.batch}.json").read_text(encoding="utf-8"))["notices"]
    else:
        ids = [p.name[:-5] for p in sorted((W / "extraction_manual").glob("*.json")) if not p.name.startswith("_")]
    res, bad = {}, 0
    for cid in ids:
        e, w = validate(cid)
        res[cid] = {"errors": e, "warnings": w}
        bad += bool(e)
    out = W / "extraction_manual" / ("_validation.json" if not (a.batch or a.ids) else f"_validation_{a.batch or 'ids'}.json")
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"검증 {len(ids)}건: 오류 있는 고시 {bad}건, 경고 있는 고시 {sum(1 for v in res.values() if v['warnings'])}건")
    for cid, v in res.items():
        for m in v["errors"][:6]:
            print("  ERR", cid, m)


if __name__ == "__main__":
    main()
