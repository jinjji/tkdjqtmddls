"""Assign and save local Luna reviews using the existing gazette CLI."""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / ".baze-files/outputs/history_2017_2026/luna_parallel"


def gazette(*args):
    command = [sys.executable, "-B", "gazette_text_review_save.py", *map(str, args)]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    if result.returncode:
        raise ValueError(result.stderr.strip() or result.stdout.strip())
    return result.stdout


def json_lines(output):
    return [json.loads(line) for line in output.splitlines() if line.strip()]


def write_json(path, payload):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def saved_rows(ids):
    return {row["content_id"]: row for row in json_lines(gazette("check", *ids))} if ids else {}


def assigned_batches(run):
    for path in sorted(run.glob("batch-*/assignment.json")):
        yield path.parent, json.loads(path.read_text(encoding="utf-8"))


def collect(manifest, saved, run, official):
    by_id = {row["content_id"]: row for row in manifest}
    errors = []
    verified = 0
    attempted = set()
    for folder, batch in reversed(list(assigned_batches(run))):
        for task in batch:
            cid = task["content_id"]
            path = folder / f"{cid}.json"
            if cid in attempted or saved[cid]["status"] != "미저장" or not path.is_file():
                continue
            attempted.add(cid)
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
                if record.get("content_id") != cid:
                    raise ValueError("배정 ID와 결과 ID가 다릅니다")
                expected = {key: by_id[cid][key] for key in ("notice_no", "published_date", "body_path")}
                expected.update(record)
                if official and not record.get("official_source"):
                    raise ValueError("전자관보 원문 근거가 필요합니다")
                if official:
                    expected["body_path"] = record["official_source"]["transcript"]
                gazette("save", path)
                actual = saved_rows([cid])[cid]
                if actual != expected:
                    raise ValueError("재조회 결과가 제출값과 다릅니다")
                verified += 1
            except (ValueError, OSError, AttributeError) as error:
                errors.append({"content_id": cid, "path": str(path.relative_to(ROOT)), "error": str(error)})
    return {"verified": verified, "errors": errors}


def assign(manifest, saved, count, retry_batch, run):
    batches = list(assigned_batches(run))
    if retry_batch:
        prior = next((rows for path, rows in batches if path.name == retry_batch), None)
        if prior is None:
            raise ValueError(f"배정 기록 없음: {retry_batch}")
        candidates = prior
    else:
        already_assigned = {r["content_id"] for _, rows in batches for r in rows}
        candidates = [r for r in manifest if r["content_id"] not in already_assigned]
    pending = [r for r in candidates if saved[r["content_id"]]["status"] == "미저장"][:count]
    if not pending:
        return {"assigned": 0}
    number = max((int(path.name.split("-")[1]) for path, _ in batches), default=0) + 1
    folder = run / f"batch-{number:04}"
    folder.mkdir()
    write_json(folder / "assignment.json", pending)
    return {"assigned": len(pending), "assignment": str((folder / "assignment.json").relative_to(ROOT))}


def report(saved, run):
    status = json.loads(gazette("status"))
    protected = json.loads((run / "protected_sha256.json").read_text(encoding="utf-8"))
    changed = [path for path, digest in protected.items()
               if not (ROOT / path).is_file() or hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != digest]
    completed = [row for row in saved.values() if row["status"] == "1차 완료"]
    waiting = {r["content_id"] for folder, batch in assigned_batches(run) for r in batch
               if (folder / (r["content_id"] + ".waiting.json")).is_file()
               and saved[r["content_id"]]["status"] == "미저장"}
    return {
        "original_access_pending": len(waiting),
        "unprocessed": sum(r["status"] == "미저장" for r in saved.values()) - len(waiting),
        "initial_notices": len(saved),
        "complete": len(completed),
        "followup": sum(row["status"] == "후속 검토" for row in saved.values()),
        "with_households": sum(
            any(fact.get("item") == "세대수" and fact.get("status") == "확인"
                for target in row.get("targets", []) for fact in target["facts"])
            for row in saved.values()
        ),
        "unsaved": sum(row["status"] == "미저장" for row in saved.values()),
        "changed_protected_files": changed,
        **status,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("assign", "collect", "report"))
    parser.add_argument("--count", type=int, default=8, choices=range(1, 13), metavar="1-12")
    parser.add_argument("--retry-batch")
    parser.add_argument("--run-dir", type=Path, default=RUN)
    args = parser.parse_args()
    run = args.run_dir.resolve()
    official = run.name == "luna_parallel_737"
    if official and args.action == "assign" and not (run / "preflight.json").is_file():
        parser.error("전자관보 원문 확인 후 preflight.json을 기록해야 배정할 수 있습니다.")
    manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    saved = saved_rows([row["content_id"] for row in manifest])
    if args.action == "assign":
        result = assign(manifest, saved, args.count, args.retry_batch, run)
    elif args.action == "collect":
        result = collect(manifest, saved, run, official)
    else:
        result = report(saved, run)
    print(json.dumps(result, ensure_ascii=False))
    if result.get("errors"):
        sys.exit(1)


if __name__ == "__main__":
    main()
