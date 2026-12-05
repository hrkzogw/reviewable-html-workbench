"""Record what the agent did for each resolved comment, and check nothing was skipped.

ユーザーが解決したスレッドを文書へ反映したあと、スレッドごとに
「どう読んだか」と「反映したか・見送ったか」を annotations/applied.json に
1 回分 (cycle) ずつ追記する。頼まれていない変更は空でも必ず書かせる。

check_applied は、解決済みなのに最新の反映報告が付いていないスレッドを数える。
「最新の反映報告」は、スレッドの最後の返信が本モジュールの書いた
implementation_note であること、で判定する。報告のあとに話し直した
(再オープンして返信が増えた) スレッドは、もう一度報告が要る。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from scripts.html_review_workbench.comment_store import CommentStore
from scripts.html_review_workbench.common import (
    now_iso,
    resolve_bundle_json_path as _resolve_bundle_json_path,
    write_json,
)


DEFAULT_APPLIED_PATH = "annotations/applied.json"
OUTCOMES = ("applied", "declined")
REPORT_KIND = "implementation_note"


class AppliedRecordError(ValueError):
    """Raised when an applied record is incomplete or refers to unknown threads."""


def resolve_bundle_json_path(root: Path, relative_path: str) -> Path:
    return _resolve_bundle_json_path(root, relative_path, label="applied", error=AppliedRecordError)


def load_applied(root: Path, applied_path: str = DEFAULT_APPLIED_PATH) -> dict[str, Any]:
    path = resolve_bundle_json_path(root.resolve(), applied_path)
    if not path.is_file():
        return {"schema_version": "1.0", "cycles": []}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise AppliedRecordError(f"applied record is invalid JSON: {path}") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("cycles"), list):
        raise AppliedRecordError("applied record must contain a cycles array")
    return payload


def record_applied(
    root: Path,
    record: dict[str, Any],
    *,
    comments_path: str = "annotations/comments.json",
    applied_path: str = DEFAULT_APPLIED_PATH,
    agent_author: str = "agent",
) -> dict[str, Any]:
    root = root.resolve()
    store = CommentStore(root, comments_path)
    comments = store.read("document")
    known_ids = {thread["id"] for thread in comments["comments"]}

    entries = _validated_entries(record, known_ids)
    unrequested = _validated_unrequested(record)

    applied = load_applied(root, applied_path)
    _check_previous_cycles(entries, latest_cycle_by_thread(applied))
    cycle_no = len(applied["cycles"]) + 1
    cycle = {
        "cycle": cycle_no,
        "at": now_iso(),
        "entries": entries,
        "unrequested_changes": unrequested,
    }
    applied["cycles"].append(cycle)
    write_json(resolve_bundle_json_path(root, applied_path), applied, ensure_parent=True)

    for entry in entries:
        store.add_reply(
            document_id=str(comments["document_id"]),
            thread_id=entry["comment_id"],
            author=agent_author,
            role="agent",
            kind=REPORT_KIND,
            body=report_body(entry),
            keep_status=True,
        )

    return {
        "status": "ok",
        "cycle": cycle_no,
        "entries": len(entries),
        "unrequested_changes": unrequested,
        "thread_ids": [entry["comment_id"] for entry in entries],
    }


def check_applied(
    root: Path,
    *,
    comments_path: str = "annotations/comments.json",
    applied_path: str = DEFAULT_APPLIED_PATH,
) -> dict[str, Any]:
    root = root.resolve()
    comments = CommentStore(root, comments_path).read("document")
    applied = load_applied(root, applied_path)
    recorded_ids = {
        entry["comment_id"] for cycle in applied["cycles"] for entry in cycle.get("entries", [])
    }

    pending: list[str] = []
    for thread in comments["comments"]:
        if thread.get("status") != "resolved":
            continue
        replies = thread.get("replies", [])
        last = replies[-1] if replies else None
        reported_last = (
            isinstance(last, dict) and last.get("role") == "agent" and last.get("kind") == REPORT_KIND
        )
        if thread["id"] not in recorded_ids or not reported_last:
            pending.append(thread["id"])

    problems: list[str] = []
    if applied["cycles"] and "unrequested_changes" not in applied["cycles"][-1]:
        problems.append("latest cycle has no unrequested_changes")

    return {
        "ok": not pending and not problems,
        "pending": pending,
        "problems": problems,
        "cycles": len(applied["cycles"]),
    }


def latest_cycle_by_thread(applied: dict[str, Any]) -> dict[str, int]:
    """Return, for each thread already recorded, the number of its latest cycle."""
    latest: dict[str, int] = {}
    for cycle in applied["cycles"]:
        for entry in cycle.get("entries", []):
            latest[entry["comment_id"]] = int(cycle["cycle"])
    return latest


def rework_ids(root: Path, threads: list[dict[str, Any]], applied_path: str = DEFAULT_APPLIED_PATH) -> list[str]:
    """Threads waiting for the agent again after an earlier applied record (reopened)."""
    try:
        recorded = latest_cycle_by_thread(load_applied(root, applied_path))
    except AppliedRecordError:
        return []
    return [
        thread["id"]
        for thread in threads
        if thread.get("status") == "needs_agent_review" and thread["id"] in recorded
    ]


def rework_counts(root: Path, threads: list[dict[str, Any]], applied_path: str = DEFAULT_APPLIED_PATH) -> dict[str, int]:
    """For each reopened thread, how many times it was already applied (2 以上は同じ指摘の繰り返し)."""
    try:
        applied = load_applied(root, applied_path)
    except AppliedRecordError:
        return {}
    counts: dict[str, int] = {}
    for cycle in applied["cycles"]:
        for entry in cycle.get("entries", []):
            counts[entry["comment_id"]] = counts.get(entry["comment_id"], 0) + 1
    return {thread_id: counts[thread_id] for thread_id in rework_ids(root, threads, applied_path)}


def _check_previous_cycles(entries: list[dict[str, Any]], latest: dict[str, int]) -> None:
    # やり直しは前回の読みを見てから書く。前回の番号を書かせ、食い違えば止める
    for entry in entries:
        expected = latest.get(entry["comment_id"])
        given = entry.get("previous_cycle")
        if expected is None:
            if given is not None:
                raise AppliedRecordError(f"previous_cycle given but no earlier record: {entry['comment_id']}")
            continue
        if given != expected:
            raise AppliedRecordError(
                f"rework of {entry['comment_id']} must set previous_cycle to {expected} "
                "(read that cycle's reading first)"
            )


def report_body(entry: dict[str, Any]) -> str:
    lines = [f"読み: {entry['reading']}"]
    if entry["outcome"] == "applied":
        lines.append("結果: 反映しました")
    else:
        lines.append(f"結果: 見送りました（理由: {entry['reason']}）")
    return "\n".join(lines)


def _validated_entries(record: dict[str, Any], known_ids: set[str]) -> list[dict[str, Any]]:
    raw_entries = record.get("entries")
    if not isinstance(raw_entries, list) or not raw_entries:
        raise AppliedRecordError("entries must be a non-empty array")
    entries: list[dict[str, Any]] = []
    for raw in raw_entries:
        if not isinstance(raw, dict):
            raise AppliedRecordError("each entry must be an object")
        comment_id = str(raw.get("comment_id", "")).strip()
        reading = str(raw.get("reading", "")).strip()
        outcome = raw.get("outcome")
        if comment_id not in known_ids:
            raise AppliedRecordError(f"unknown comment_id: {comment_id or '(empty)'}")
        if not reading:
            raise AppliedRecordError(f"reading is required: {comment_id}")
        if outcome not in OUTCOMES:
            raise AppliedRecordError(f"outcome must be one of {OUTCOMES}: {comment_id}")
        entry: dict[str, Any] = {"comment_id": comment_id, "reading": reading, "outcome": outcome}
        if outcome == "declined":
            reason = str(raw.get("reason", "")).strip()
            if not reason:
                raise AppliedRecordError(f"reason is required when declined: {comment_id}")
            entry["reason"] = reason
        if raw.get("previous_cycle") is not None:
            entry["previous_cycle"] = int(raw["previous_cycle"])
        entries.append(entry)
    return entries


def _validated_unrequested(record: dict[str, Any]) -> list[str]:
    if "unrequested_changes" not in record:
        raise AppliedRecordError("unrequested_changes is required (use [] when there are none)")
    value = record["unrequested_changes"]
    if not isinstance(value, list) or not all(isinstance(item, str) and item.strip() for item in value):
        raise AppliedRecordError("unrequested_changes must be an array of non-empty strings")
    return [item.strip() for item in value]
