"""본문 직접 정리 대상(읽지 못한 고시 · 기존 CSV와 다른 고시 · 복수 사업 고시)의 원문 구간과 배치를 만든다.
출력(workflow/ 아래):
  notice_text/<콘텐츠ID>.txt   원문 구간. 줄마다 '원본파일 줄번호<TAB>본문'
  notice_text/<콘텐츠ID>.meta.json   고시 정보와 묶음(A/B/C), 기존 CSV 행, 불일치 항목
  manual_batches/batch-NN.json       에이전트 배정 목록
실행: /Users/jinji/Coding/.venv/bin/python -B gazette_manual_prepare.py [강제로 포함할 콘텐츠ID ...]
"""
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import gazette_extract as ge

ROOT = Path(__file__).parent
W = ROOT / ".baze-files/outputs/history_2017_2026/workflow"
OLD = W / "history-first-pass/공공주택_고시별_사업정보.csv"
UNREAD = {"partial", "overview_not_parsed", "section_not_found", "multi_target_review"}
OLD_COLS = ["지구", "블록", "사업명", "사업위치", "세대수", "사업면적(㎡)", "대지면적(㎡)", "연면적(㎡)", "주택유형", "기정 세대수",
            "기정 사업면적(㎡)", "기정 대지면적(㎡)", "기정 연면적(㎡)", "사업 대상 ID"]
MAX_LINES_PER_BATCH, MAX_NOTICES_PER_BATCH, BIG = 1800, 12, 1500


def main():
    recs = json.loads((ge.OUT / "_all.json").read_text(encoding="utf-8"))
    notices = {n["콘텐츠고유번호"]: n for n in csv.DictReader(ge.NOTICES.open(encoding="utf-8-sig"))}
    diffs = defaultdict(list)
    for d in csv.DictReader((W / "extraction_vs_old_diffs.csv").open(encoding="utf-8-sig")):
        diffs[d["content_id"]].append({"field": d["field"], "auto_value": float(d["new"]), "old_csv_value": float(d["old"])})
    old = defaultdict(list)
    for r in csv.DictReader(OLD.open(encoding="utf-8-sig")):
        old[r["콘텐츠 ID"]].append({k: r[k] for k in OLD_COLS})
    groups = defaultdict(set)
    for a in recs:
        if a["status"] in UNREAD:
            groups[a["content_id"]].add("A")
    for cid in diffs:
        groups[cid].add("B")
    for cid, rows in old.items():
        if len(rows) > 1:
            groups[cid].add("C")
    for cid in sys.argv[1:]:  # 본문을 새로 확보해 다시 읽어야 하는 고시를 강제로 포함
        groups[cid].add("A")
    td = W / "notice_text"
    td.mkdir(parents=True, exist_ok=True)
    byid = {a["content_id"]: a for a in recs}
    items = []
    done = {x.stem for x in (W / "extraction_manual").glob("*.json") if not x.name.startswith("_")} if (W / "extraction_manual").exists() else set()
    for cid in sorted(groups):
        n, a = notices[cid], byid[cid]
        m = re.search(r"tocId=([A-Za-z]?\d+)", n["원문뷰어경로"])
        text, src = ge.read_text(m.group(1))
        lines = text.splitlines()
        if a.get("section_lines") and a["status"] != "section_not_found":
            s, e = a["section_lines"]
        else:
            s, e = 1, len(lines)
        body = "\n".join(f"{i}\t{lines[i - 1]}" for i in range(s, e + 1))
        (td / f"{cid}.txt").write_text(body + "\n", encoding="utf-8")
        meta = {"content_id": cid, "notice_no": n["고시번호"], "date": n["고시일"], "type": n["승인유형"], "title": n["원본제목"],
                "groups": sorted(groups[cid]), "auto_status": a["status"], "auto_reasons": a["reasons"], "text_source": src,
                "section_lines": [s, e], "n_lines": e - s + 1, "old_csv_rows": old.get(cid, []), "old_csv_row_count": len(old.get(cid, [])),
                "diffs_vs_old_csv": diffs.get(cid, [])}
        (td / f"{cid}.meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
        if cid not in done:
            items.append(meta)
    # 배치: 큰 고시는 따로, 나머지는 크기·건수 상한으로 묶는다. 복수 사업(C)은 Opus용 배치로 분리.
    batches = []
    for kind, pool in (("opus", [m for m in items if "C" in m["groups"]]), ("sonnet", [m for m in items if "C" not in m["groups"]])):
        pool.sort(key=lambda m: -m["n_lines"])
        cur, size = [], 0
        for m in pool:
            if m["n_lines"] >= BIG:
                batches.append({"model": kind, "notices": [m["content_id"]], "lines": m["n_lines"]})
                continue
            if cur and (size + m["n_lines"] > MAX_LINES_PER_BATCH or len(cur) >= MAX_NOTICES_PER_BATCH):
                batches.append({"model": kind, "notices": [x["content_id"] for x in cur], "lines": size})
                cur, size = [], 0
            cur.append(m)
            size += m["n_lines"]
        if cur:
            batches.append({"model": kind, "notices": [x["content_id"] for x in cur], "lines": size})
    bd = W / "manual_batches"
    bd.mkdir(exist_ok=True)
    for f in bd.glob("batch-*.json"):
        f.unlink()
    for i, b in enumerate(batches, 1):
        b["batch"] = f"batch-{i:02d}"
        (bd / f"{b['batch']}.json").write_text(json.dumps(b, ensure_ascii=False, indent=1), encoding="utf-8")
    summary = {"notices": len(items), "groups": dict(Counter(g for m in items for g in m["groups"])), "batches": len(batches),
               "batch_sizes": [(b["batch"], b["model"], len(b["notices"]), b["lines"]) for b in batches]}
    (bd / "_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("notices", "groups", "batches")}, ensure_ascii=False))
    for t in summary["batch_sizes"]:
        print(*t)


if __name__ == "__main__":
    main()
