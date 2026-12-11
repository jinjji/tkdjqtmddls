"""Rule-based first pass for approval-history linking (no LLM).

Confirms only unambiguous rows; everything else is left as `unresolved` with a
reason so that a later (cheaper, narrower) agent step can finish it.
Outputs: workflow/approval-link-auto/<district>.json and autolink_report.json
"""
import argparse
import json
import re
from collections import Counter
from pathlib import Path
from unicodedata import normalize

from gazette_approval_batches import GROUPED, TEXT_DIRS, WORKFLOW, verify_text_evidence

FIELDS = (("세대수", "units", "세대"), ("사업면적", "project_area", "㎡"),
          ("대지면적", "site_area", "㎡"), ("연면적", "floor_area", "㎡"))
NOTICE_REF = re.compile(r"제\s*(\d{4})\s*-\s*(\d+)\s*호")
_text_cache = {}


def _load_preseed():
    path = WORKFLOW / "pre2017" / "preseed.json"
    if not path.is_file():
        return {}
    return {(k.split("|")[0], int(k.split("|")[1])): v for k, v in json.loads(path.read_text(encoding="utf-8")).items()}


PRESEED = _load_preseed()  # 전자관보 API로 찾은 2017년 이전 선행 고시(workflow/pre2017/preseed.json)


def num(value):
    if value in (None, ""):
        return None
    try:
        return float(value)
    except ValueError:
        return None


def block_key(block):
    text = normalize("NFC", block or "").upper()
    text = re.sub(r"블록|BL|[\s\-_.()]", "", text)
    return text


def norm(text):
    return re.sub(r"[^0-9A-Za-z가-힣]", "", normalize("NFC", text or ""))


def text_file(cid):
    for directory in TEXT_DIRS:
        path = directory / f"{cid}.txt"
        if path.is_file():
            return path
    return None


def lines_of(cid):
    if cid not in _text_cache:
        path = text_file(cid)
        _text_cache[cid] = (path, path.read_text(encoding="utf-8").splitlines() if path else [])
    return _text_cache[cid]


def num_patterns(value):
    value = num(value)
    if value is None:
        return []
    forms = {f"{value:,.2f}", f"{value:.2f}", f"{value:,.1f}", f"{value:.1f}"}
    if value == int(value):
        forms |= {f"{int(value):,}", str(int(value))}
    forms = {f.rstrip("0").rstrip(".") if "." in f and f.endswith("0") else f for f in forms} | forms
    return [re.compile(r"(?<![\d,.])" + re.escape(f) + r"(?![\d,]|\.\d)") for f in forms]


def find_line(cid, predicate):
    _, lines = lines_of(cid)
    for number, line in enumerate(lines, 1):
        if predicate(line):
            return number, line.strip()
    return None


def evidence_for(cid, labels, values, need_value=False):
    """One compiled_text evidence item: a title line plus one value line each.

    need_value: fail unless at least one of `values` is actually found in the text
    (guards against notices whose stored text lacks the body)."""
    path, lines = lines_of(cid)
    if not path:
        return None
    keys = [norm(label) for label in labels if len(norm(label)) >= 3]
    title = find_line(cid, lambda line: any(k in norm(line) for k in keys))
    if not title:
        return None
    picked = [title]
    found = 0
    for value in values:
        patterns = num_patterns(value)
        if not patterns:
            continue
        hit = find_line(cid, lambda line: any(p.search(line) for p in patterns))
        if hit:
            found += 1
            if hit not in picked:
                picked.append(hit)
    if need_value and values and not found:
        return None
    span = [min(n for n, _ in picked), max(n for n, _ in picked)]
    item = {"content_id": cid, "source_type": "compiled_text",
            "source_path": str(path), "lines": span,
            "excerpts": [text[:110] for _, text in picked]}
    try:
        verify_text_evidence(item, Path.cwd())
    except (ValueError, KeyError):
        return None
    return item


def has_number(cid, value):
    patterns = num_patterns(value)
    return bool(patterns) and bool(find_line(cid, lambda line: any(p.search(line) for p in patterns)))


LAND = re.compile(r"공부\s*(?:면적|편입)|편입\s*면적|토지\s*(?:조서|명세)|지\s*목.*(?:공부|편입)")


HEADER = re.compile(r"◉\s*국토교통부\s*고시\s*제\s*(\d{4})\s*-\s*(\d+)\s*호")


def own_lines(cid, notice_no):
    """같은 관보 면에 붙은 다른 고시를 빼고, 이 고시 머리글부터 다음 고시 머리글 전까지만 돌려준다."""
    _, lines = lines_of(cid)
    want = short_no(notice_no)
    starts = [(n, f"{m.group(1)}-{m.group(2)}") for n, line in enumerate(lines)
              for m in [HEADER.search(line)] if m]
    mine = [n for n, no in starts if no == want]
    if not mine:
        return lines
    begin = mine[0]
    end = next((n for n, _ in starts if n > begin), len(lines))
    return lines[begin:end]


def has_land_schedule(cid, notice_no):
    return any(LAND.search(line) for line in own_lines(cid, notice_no))


def cited_numbers(cid, notice_no):
    return {f"{y}-{n}" for y, n in NOTICE_REF.findall("\n".join(own_lines(cid, notice_no)[:80]))}


def short_no(notice_no):
    match = NOTICE_REF.search(notice_no)
    return f"{match.group(1)}-{match.group(2)}" if match else None


def compare(state, row):
    """Count matches/conflicts between the row's base values and the last applied state."""
    detail, match, conflict = {}, 0, 0
    detail["_unverified"] = 0
    for label, key, unit in FIELDS:
        prior = state.get(key)
        before = num(row.get(f"{key}_before"))
        after = num(row.get(f"{key}_after"))
        base = before if before is not None else (after if row["event_type"] != "변경승인" else None)
        detail[label] = {"unit": unit, "predecessor_applied": prior,
                         "current_before": before, "current_after": after}
        if base is not None and prior is None:
            detail["_unverified"] += 1
        if prior is None or base is None:
            continue
        if abs(prior - base) < 0.011:
            match += 1
        else:
            conflict += 1
    return detail, match, conflict


def apply_state(state, row):
    for _, key, _ in FIELDS:
        after = num(row.get(f"{key}_after"))
        if after is not None:
            state[key] = after
        elif num(row.get(f"{key}_before")) is not None and key not in state:
            state[key] = num(row.get(f"{key}_before"))


LOT = re.compile(r"([가-힣]+(?:동|리|읍|면|가))\s*(\d+(?:-\d+)?)")


SAME = re.compile(r"^(?:좌\s*동|〃|동\s*일|변경\s*없음|상\s*동)$")


def clean_name(name):
    name = re.sub(r"\((?:변경\s*없음|좌\s*동)\)", "", name or "")
    return norm(name)


def lots(row):
    if SAME.match((row.get("location") or "").strip()):
        return set()
    return {f"{d}{n}" for d, n in LOT.findall(normalize("NFC", row.get("location") or ""))}


def cluster_blank(rows):
    """블록이 없는 행을 같은 (동·리, 지번) 또는 같은 사업명으로 묶는다."""
    parent = list(range(len(rows)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i in range(len(rows)):
        for j in range(i):
            same_lot = lots(rows[i]) & lots(rows[j])
            same_name = clean_name(rows[i]["project_name"]) and clean_name(rows[i]["project_name"]) == clean_name(rows[j]["project_name"])
            if same_lot or same_name:
                parent[find(i)] = find(j)
    clusters = {}
    for i, row in enumerate(rows):
        clusters.setdefault(find(i), []).append(row)
    return list(clusters.values())


def build_chains(group):
    flat = []
    for notice in group["notices"]:
        for index, target in enumerate(notice["targets"]):
            flat.append({**target, "content_id": notice["content_id"], "target_index": index,
                         "notice_no": notice["notice_no"], "date": notice["date"],
                         "official_url": notice["official_url"]})
    chains, blank = {}, []
    keys = {block_key(t["block"]) for t in flat}
    loose = []
    for row in flat:
        key = block_key(row["block"])
        if key:
            chains.setdefault(("B", key), []).append(row)
        elif keys == {""}:
            blank.append(row)
        else:
            loose.append(row)
    for number, rows in enumerate(cluster_blank(blank)):
        chains[("L", f"c{number}")] = rows
    return flat, chains, loose


def project_id(group, row, ckey):
    return f"{group['district']}|{ckey[1]}"


def make_record(group, row, ckey, status, **extra):
    base = {k: row[k] for k in ("content_id", "notice_no", "date", "event_type", "district_label",
                                 "block", "project_name", "official_url", "target_index")}
    base.update({"district": group["district"], "project_id": project_id(group, row, ckey),
                 "status": status, "basis": "규칙 기반 자동 연결", "followup": None})
    base.update(extra)
    return base


def process_chain(group, ckey, rows, labels, resolved, unresolved, unscoped=(), district_rows=()):
    def seq(r):
        m = NOTICE_REF.search(r["notice_no"])
        return int(m.group(1)) * 100000 + int(m.group(2)) if m else 0
    rows = sorted(rows, key=lambda r: (r["date"], 0 if r["event_type"] == "승인취소" else 1, seq(r)))
    same_day = Counter(r["date"] for r in rows)
    allowed = all(n == 1 or {r["event_type"] for r in rows if r["date"] == d} == {"승인취소", "최초승인"}
                  and n == 2 for d, n in same_day.items())
    if not allowed:
        for r in rows:
            unresolved[(r["content_id"], r["target_index"])] = "같은 날 고시 순서 불명"
        return
    state, history, cycle, order, last, open_cycle = {}, [], 0, 0, None, False
    broken = None
    for row in rows:
        key = (row["content_id"], row["target_index"])
        if broken:
            unresolved[key] = f"앞선 행 미해결: {broken}"
            continue
        event = row["event_type"]
        cid = row["content_id"]
        refs = cited_numbers(cid, row["notice_no"])

        def fail(reason):
            nonlocal broken
            broken = reason
            unresolved[key] = reason

        if event == "최초승인":
            if open_cycle or (cycle and last["event_type"] != "승인취소"):
                fail("최초승인 앞에 열린 회차 존재")
                continue
            ev = evidence_for(cid, labels, [row.get("units_after"), row.get("project_area_after")],
                              need_value=True)
            if not ev:
                fail("본문에서 지구명 또는 값 줄을 찾지 못함")
                continue
            reason = "같은 지구·블록의 앞선 승인 이력이 없는 최초승인"
            if cycle:
                reason = f"{last['notice_no']}로 앞선 회차가 취소된 뒤의 새 승인(새 회차 0차)"
            cycle, order, open_cycle = cycle + 1, 0, True
            state.clear()
            apply_state(state, row)
            resolved[key] = make_record(group, row, ckey, "이력 시작", cycle=cycle, order=0,
                                        reason=reason, evidence=[ev], predecessor=None)
            last = row
            history.append(row)
            continue
        if not last and (cid, row.get("target_index", 0)) in PRESEED:
            seed = PRESEED[(cid, row.get("target_index", 0))]
            ev = evidence_for(cid, labels, [])
            cev = evidence_for(seed["cand_cid"], labels, [row.get(k) for k in ("units_before", "project_area_before", "site_area_before")])
            if ev and cev:
                cycle, order, open_cycle = 1, 1, True
                state.clear()
                apply_state(state, row)
                if event == "승인취소":
                    open_cycle = False
                resolved[key] = make_record(
                    group, row, ckey, "범위 밖 선행 고시", cycle=1, order=1, cited_notice_no=seed["ref"],
                    predecessor=None, candidates=[],
                    reason=(f"전자관보 API로 찾은 기준 기간 이전 고시 {seed['ref']}호({seed['date']})의 본문 값이 "
                            "이 고시의 기정 값(세대수·면적)과 일치하고 기준 기간 내 선행 고시가 없음"),
                    evidence=[ev, cev], review_flag=seed.get("flag"))
                last = row
                history.append(row)
                continue
        if not last:
            old_refs = sorted(r for r in refs if int(r.split("-")[0]) <= 2016)
            new_refs = [r for r in refs if int(r.split("-")[0]) >= 2017 and r != short_no(row["notice_no"])]
            if event not in ("변경승인", "승인취소", "경미한 변경") or not old_refs or new_refs:
                fail("기준 기간 내 선행 최초승인 없음(범위 밖 선행 여부 확인 필요)")
                continue
            rival = None
            for other in district_rows:  # 다른 묶음에 같은 값을 가진 기간 내 선행 후보가 있으면 범위 밖으로 단정하지 않는다
                if other["date"] < row["date"] and other["content_id"] != cid:
                    st = {}
                    for _, k, _ in FIELDS:
                        v = num(other.get(k + "_after"))
                        v = v if v is not None else num(other.get(k + "_before"))
                        if v is not None:
                            st[k] = v
                    _, m, cf = compare(st, row)
                    if m >= 2 and not cf:
                        rival = other
                        break
            if rival:
                fail("기간 내 다른 고시와 기정값이 일치(선행 후보 확인 필요)")
                continue
            ref_pat = re.compile(r"제\s*" + old_refs[-1].split("-")[0] + r"\s*-\s*" + old_refs[-1].split("-")[1] + r"\s*호")
            hit = find_line(cid, lambda line: ref_pat.search(line))
            ev = evidence_for(cid, labels, [])
            if not (hit and ev):
                fail("본문에서 지구명 또는 인용 줄을 찾지 못함")
                continue
            ev["lines"] = [min(ev["lines"][0], hit[0]), max(ev["lines"][1], hit[0])]
            ev["excerpts"].append(hit[1][:110])
            cycle, order, open_cycle = 1, 1, True
            state.clear()
            apply_state(state, row)
            if event == "승인취소":
                open_cycle = False
            resolved[key] = make_record(group, row, ckey, "범위 밖 선행 고시", cycle=1, order=1,
                                        cited_notice_no=old_refs[-1], predecessor=None, candidates=[],
                                        reason=f"본문이 기준 기간(2017-01-01) 이전 고시 {old_refs[-1]}호를 직접 인용하며 기준 기간 내 선행 고시가 없음",
                                        evidence=[ev])
            last = row
            history.append(row)
            continue
        if not open_cycle:
            fail("취소 이후 새 승인 없이 변경 고시")
            continue
        between = [u for u in unscoped if last["date"] <= u["date"] <= row["date"]]
        if between:
            fail("사이 날짜에 사업 구분이 불명한 다른 고시 존재")
            continue
        predecessor_ref = {k: last[k] for k in ("content_id", "notice_no", "date", "target_index")}
        predecessor_ref["district"] = group["district"]
        if event == "승인취소":
            cited = [h for h in history if short_no(h["notice_no"]) in refs]
            if not cited:
                fail("취소 고시가 선행 승인번호를 인용하지 않음")
                continue
            ev_now = evidence_for(cid, labels, [])
            ev_prev = evidence_for(last["content_id"], labels, [])
            if not (ev_now and ev_prev):
                fail("본문에서 지구명 줄을 찾지 못함")
                continue
            order += 1
            resolved[key] = make_record(group, row, ckey, "연결", cycle=cycle, order=order,
                                        cited_notice_no=cited[-1]["notice_no"],
                                        reason="취소 고시가 선행 승인 고시번호를 인용하고 같은 블록의 열린 회차를 닫음",
                                        predecessor=predecessor_ref, evidence=[ev_now, ev_prev])
            open_cycle = False
            history.append(row)
            last = row
            continue
        cited = [h for h in history if short_no(h["notice_no"]) in refs]
        if event == "정정고시":
            if not cited:
                fail("정정 고시가 대상 고시번호를 인용하지 않음")
                continue
            target = cited[-1]
            ev_now = evidence_for(cid, labels, [])
            ev_prev = evidence_for(target["content_id"], labels, [])
            if not (ev_now and ev_prev):
                fail("본문에서 지구명 줄을 찾지 못함")
                continue
            ref = {k: target[k] for k in ("content_id", "notice_no", "date", "target_index")}
            ref["district"] = group["district"]
            resolved[key] = make_record(group, row, ckey, "연결", cycle=cycle, order=order,
                                        cited_notice_no=target["notice_no"], predecessor=ref,
                                        reason="정정 고시가 대상 고시번호를 직접 인용(차수 유지)",
                                        evidence=[ev_now, ev_prev])
            apply_state(state, row)
            history.append(row)
            last = row
            continue
        # 변경승인 / 경미한 변경
        if has_land_schedule(cid, row["notice_no"]) and has_land_schedule(last["content_id"], last["notice_no"]):
            fail("양쪽에 토지명세가 있어 필지별 공부·편입면적 대조 필요")
            continue
        comparisons, match, conflict = compare(state, row)
        unverified = comparisons.pop("_unverified")
        for _, fkey, _ in FIELDS:  # 구조화 값이 양쪽 본문에서 재현되는지
            prior, before = state.get(fkey), num(row.get(f"{fkey}_before"))
            if prior is not None and before is not None and abs(prior - before) < 0.011:
                if not (has_number(cid, before) and has_number(last["content_id"], prior)):
                    match -= 1
                    unverified += 1
        cite_last = any(short_no(h["notice_no"]) == short_no(last["notice_no"]) for h in cited)
        if conflict or (unverified and not cite_last) or not (match >= 2 or (cite_last and match >= 1)):
            fail(f"값 대조 불충분(일치 {match}, 충돌 {conflict}) 또는 선행 인용 없음")
            continue
        used = [row.get(f"{k}_before") for _, k, _ in FIELDS if num(row.get(f"{k}_before")) is not None]
        ev_now = evidence_for(cid, labels, used[:2], need_value=True)
        ev_prev = evidence_for(last["content_id"], labels, [state.get(k) for _, k, _ in FIELDS][:2],
                               need_value=True)
        if not (ev_now and ev_prev):
            fail("본문에서 지구명 또는 값 줄을 찾지 못함")
            continue
        if event == "변경승인":
            order += 1
        resolved[key] = make_record(group, row, ckey, "연결", cycle=cycle, order=order,
                                    cited_notice_no=last["notice_no"] if cite_last else None,
                                    comparisons=comparisons, candidates=[], predecessor=predecessor_ref,
                                    reason=f"같은 지구·블록의 직전 유효 고시와 기정값 {match}개 일치, 충돌 없음",
                                    evidence=[ev_now, ev_prev])
        apply_state(state, row)
        history.append(row)
        last = row


def run(workflow, only=None):
    groups = json.loads((workflow / GROUPED).read_text(encoding="utf-8"))["districts"]
    out = workflow / "approval-link-auto"
    out.mkdir(exist_ok=True)
    totals, reasons, per = Counter(), Counter(), {}
    for group in groups:
        if only and group["district"] not in only:
            continue
        flat, chains, loose = build_chains(group)
        resolved, unresolved = {}, {}
        labels = list({group["district"], *group.get("source_district_labels", [])})
        for ckey, rows in chains.items():
            others = list(loose)
            if ckey[0] == "L":
                others += [r for k, rs in chains.items() if k != ckey for r in rs]
            process_chain(group, ckey, rows, labels, resolved, unresolved, others, flat)
        for row in loose:
            unresolved[(row["content_id"], row["target_index"])] = "블록 없음/혼재로 사업 구분 필요"
        for r in unresolved.values():
            reasons[r.split(":")[0].split("(")[0]] += 1
        for r in resolved.values():
            totals[r["status"]] += 1
        per[group["district"]] = {"target_count": group["target_count"], "resolved": len(resolved),
                                  "unresolved": len(unresolved)}
        payload = {"district": group["district"], "target_count": group["target_count"],
                   "records": sorted(resolved.values(), key=lambda r: (r["date"], r["content_id"], r["target_index"])),
                   "unresolved": [{"content_id": c, "target_index": i, "reason": why}
                                  for (c, i), why in sorted(unresolved.items())]}
        (out / f"{group['district']}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    report = {"districts": len(per), "rows_resolved": sum(v["resolved"] for v in per.values()),
              "rows_unresolved": sum(v["unresolved"] for v in per.values()),
              "districts_fully_resolved": sum(1 for v in per.values() if not v["unresolved"]),
              "by_status": dict(totals), "unresolved_reasons": dict(reasons.most_common()),
              "per_district": per}
    (workflow / "autolink_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1),
                                                    encoding="utf-8")
    return {k: v for k, v in report.items() if k != "per_district"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workflow", type=Path, default=WORKFLOW)
    parser.add_argument("--only", nargs="*")
    args = parser.parse_args()
    print(json.dumps(run(args.workflow, set(args.only) if args.only else None),
                     ensure_ascii=False, indent=1))
