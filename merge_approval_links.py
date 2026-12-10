"""Merge approval-link results into one table covering every target row.

Priority per row: verified result (approval-link/, approval-link-pilot/) >
agent draft result (approval-link-drafts/, only if listed in `accepted`) >
rule-based auto result (approval-link-auto/) > '대기'.
Output: workflow/approval_links_all.csv and approval_links_summary.json
"""
import csv
import json
from collections import Counter
from pathlib import Path

from gazette_approval_batches import GROUPED, WORKFLOW

LAYERS = (("검증", "approval-link"), ("검증", "approval-link-pilot"), ("에이전트", "approval-link-agent"),
          ("자동", "approval-link-auto"))


def load(directory, district):
    path = WORKFLOW / directory / f"{district}.json"
    if not path.is_file():
        return {}
    return {(r["content_id"], r["target_index"]): r
            for r in json.loads(path.read_text(encoding="utf-8")).get("records", [])}


def main():
    groups = json.loads((WORKFLOW / GROUPED).read_text(encoding="utf-8"))["districts"]
    rows, counts = [], Counter()
    for group in groups:
        layers = [(name, load(directory, group["district"])) for name, directory in LAYERS]
        for notice in group["notices"]:
            for index, target in enumerate(notice["targets"]):
                key = (notice["content_id"], index)
                source, rec = "대기", None
                for name, data in layers:
                    if key in data:
                        source, rec = name, data[key]
                        break
                pred = (rec or {}).get("predecessor") or {}
                status = rec["status"] if rec else "대기"
                counts[(source, status)] += 1
                rows.append({
                    "district": group["district"], "content_id": notice["content_id"], "target_index": index,
                    "notice_no": notice["notice_no"], "date": notice["date"], "event_type": target["event_type"],
                    "block": target["block"], "project_name": target["project_name"],
                    "status": status, "source": source, "cycle": (rec or {}).get("cycle"),
                    "order": (rec or {}).get("order"), "predecessor_content_id": pred.get("content_id"),
                    "predecessor_notice_no": pred.get("notice_no"),
                    "cited_notice_no": (rec or {}).get("cited_notice_no") or "", "reason": (rec or {}).get("reason", ""),
                    "review_flag": (rec or {}).get("review_flag") or ""})
    out = WORKFLOW / "approval_links_all.csv"
    with out.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summary = {"rows": len(rows), "by_source_status": {f"{s}/{t}": n for (s, t), n in sorted(counts.items())}}
    (WORKFLOW / "approval_links_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1),
                                                          encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
