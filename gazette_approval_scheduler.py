"""Run one district at a time under the signed-in Codex quota."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import selectors
import subprocess
import sys
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
STATE = Path.home() / "Library/Application Support/GazetteApproval"
CHECKER = [sys.executable, "-B", "gazette_approval_batches.py"]
TARGET_DISTRICTS = 400
SEOUL = ZoneInfo("Asia/Seoul")


def read_quota(codex):
    with subprocess.Popen([codex, "app-server"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, bufsize=0) as server:
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(server.stdout, selectors.EVENT_READ)
                pending = b""

                def rpc(message):
                    nonlocal pending
                    server.stdin.write(json.dumps(message).encode() + b"\n")
                    deadline = time.monotonic() + 30
                    while time.monotonic() < deadline:
                        while b"\n" in pending:
                            line, pending = pending.split(b"\n", 1)
                            reply = json.loads(line)
                            if reply.get("id") == message["id"]:
                                return reply["result"]
                        if not selector.select(max(0, deadline - time.monotonic())):
                            break
                        chunk = os.read(server.stdout.fileno(), 65536)
                        if not chunk:
                            break
                        pending += chunk
                    raise RuntimeError(f"No response for {message['method']}")

                rpc({"id": 1, "method": "initialize", "params": {
                    "clientInfo": {"name": "gazette_approval_scheduler", "version": "1.0"}}})
                server.stdin.write(b'{"method":"initialized"}\n')
                limits = rpc({"id": 2, "method": "account/rateLimits/read"})
        finally:
            server.terminate()
    bucket = (limits.get("rateLimitsByLimitId") or {}).get("codex") or limits["rateLimits"]
    windows = [bucket.get(name) for name in ("primary", "secondary")]
    return next((w for w in windows if w and w.get("windowDurationMins") == 300), None), bucket


def report():
    return json.loads(subprocess.check_output(CHECKER, cwd=ROOT))


def run(codex, model, check):
    until = STATE / "resume-after"
    if not check and until.exists() and time.time() < int(until.read_text()):
        return
    before = report()
    if before["districts_done"] >= TARGET_DISTRICTS:
        print(f"Target reached: {before['districts_done']} districts.", flush=True)
        return
    batch = before["next_batch"]
    if not batch:
        print("District queue complete.", flush=True)
        return
    district = batch["pending"][0]
    window, bucket = read_quota(codex)
    if not window or window.get("resetsAt") is None:
        raise RuntimeError("The signed-in account did not return a five-hour quota with a reset time.")
    remaining = 100 - window["usedPercent"]
    print(json.dumps({"district": district, "remaining_percent": remaining,
                      "reset": window["resetsAt"]}, ensure_ascii=False), flush=True)
    if check:
        return
    blocked = [w["resetsAt"] for name in ("primary", "secondary")
               if (w := bucket.get(name)) and w.get("resetsAt")
               and (w["usedPercent"] >= 100 or (w == window and remaining <= 2))]
    if blocked:
        reset_time = datetime.fromtimestamp(max(blocked), SEOUL)
        wake_time = datetime.combine(reset_time.date(), datetime.min.time(), SEOUL).replace(
            hour=1, minute=45)
        if wake_time <= reset_time:
            wake_time += timedelta(days=1)
        wake = int(wake_time.timestamp())
        temporary = until.with_suffix(".tmp")
        temporary.write_text(str(wake))
        temporary.replace(until)
        return
    if bucket.get("rateLimitReachedType"):
        raise RuntimeError("Codex reports a usage limit. No district was started.")
    until.unlink(missing_ok=True)
    prompt = f"""APPROVAL_LINK_GUIDE.md와 AGENTS.md를 읽고 {district!r} 한 지구만 승인 연결 1차 작업을 하세요.
저장된 로컬 고시 텍스트와 기존 검토 기록을 먼저 활용하세요. 텍스트만으로 판단이 어려운 대상만 연결 보류와 후속 확인 근거를 기록하세요.
미확정 행은 연결 보류와 구체적 followup을 남기세요. 텍스트 증빙의 파일과 줄을 검증하세요.
최종 파일 경로는 `.baze-files/outputs/history_2017_2026/workflow/approval-link/{district}.json`입니다. `approval-link-pilot`에는 쓰지 마세요.
결과 JSON은 정식 `approval-link` 디렉터리 안 임시 파일에서 완성 및 검증한 뒤 같은 디렉터리의 최종 경로로 원자적으로 이동하세요.
새 판정 기준이 있으면 APPROVAL_LINK_GUIDE.md를 갱신하세요.
기존 결과, 원본 데이터, 사이트, SQLite를 수정하지 마세요. 커밋하지 마세요.
저장 후 기본 경로의 `gazette_approval_batches.py`를 실행해 검증하세요. 완료 지구 수가 늘지 않으면 최종 답변 전에 원인을 고쳐 기본 경로에 저장하세요."""
    subprocess.run([codex, "exec", "-c", 'approval_policy="never"',
                    "-c", 'approvals_reviewer="auto_review"', "--ephemeral", "--model", model,
                    "--sandbox", "workspace-write", prompt], cwd=ROOT, check=True)
    after = report()
    if after["districts_done"] <= before["districts_done"]:
        raise RuntimeError(f"No validated district result was saved for {district}.")
    if after["districts_done"] > TARGET_DISTRICTS:
        raise RuntimeError(f"District target exceeded: {after['districts_done']}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex", required=True)
    parser.add_argument("--model", default="gpt-6-luna")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / "worker.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            sys.exit(0)
        run(args.codex, args.model, args.check)
