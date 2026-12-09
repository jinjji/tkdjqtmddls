"""Build compact per-district cards for agents: only the rows the rule step could not settle."""
import json
import sys
from pathlib import Path

from gazette_approval_batches import GROUPED, WORKFLOW

FIELDS = ("units", "project_area", "site_area", "floor_area")


def card(district):
    group = next(g for g in json.loads((WORKFLOW / GROUPED).read_text(encoding="utf-8"))["districts"]
                 if g["district"] == district)
    auto = json.loads((WORKFLOW / "approval-link-auto" / f"{district}.json").read_text(encoding="utf-8"))
    done = {(r["content_id"], r["target_index"]): r for r in auto["records"]}
    why = {(u["content_id"], u["target_index"]): u["reason"] for u in auto["unresolved"]}
    rows = []
    for notice in sorted(group["notices"], key=lambda n: (n["date"], n["notice_no"])):
        for index, t in enumerate(notice["targets"]):
            key = (notice["content_id"], index)
            values = {f: [t.get(f + "_before"), t.get(f + "_after")] for f in FIELDS
                      if t.get(f + "_before") not in (None, "") or t.get(f + "_after") not in (None, "")}
            row = {"content_id": notice["content_id"], "target_index": index, "notice_no": notice["notice_no"],
                   "date": notice["date"], "event": t["event_type"], "block": t["block"],
                   "project": t["project_name"], "location": t["location"], "values[기정,변경]": values}
            if key in done:
                r = done[key]
                row["auto"] = {"status": r["status"], "cycle": r.get("cycle"), "order": r.get("order"),
                               "predecessor": (r.get("predecessor") or {}).get("notice_no")}
            else:
                row["TODO"] = why[key]
            rows.append(row)
    return {"district": district, "labels": group["source_district_labels"], "rows": rows}


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[2:]:
        (out / f"{name}.card.json").write_text(json.dumps(card(name), ensure_ascii=False, indent=1), encoding="utf-8")
