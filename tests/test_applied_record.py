from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.html_review_workbench.applied_record import (
    AppliedRecordError,
    check_applied,
    record_applied,
)


class RecordAppliedTest(unittest.TestCase):
    def test_record_keeps_thread_resolved_and_writes_reading_reply(self) -> None:
        """反映の報告を書いても、スレッドの解決が外れないことを見張る。

        壊れたら起きる不都合: 反映の報告のたびに解決済みのスレッドが
        「返信あり」に戻り、ユーザーがもう一度解決し直す手間が生まれる。
        期待値の出所: comment_store.add_reply は agent の返信で status を
        needs_user_reply にする。反映の記録はその遷移を起こさない、と決めた。
        """
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_comments(root, [_thread("cmt-a", status="resolved")])

            result = record_applied(
                root,
                {
                    "entries": [
                        {"comment_id": "cmt-a", "reading": "見出しを短くしてほしい", "outcome": "applied"}
                    ],
                    "unrequested_changes": [],
                },
            )

            self.assertEqual(result["cycle"], 1)
            thread = _read_thread(root, "cmt-a")
            self.assertEqual(thread["status"], "resolved")
            last = thread["replies"][-1]
            self.assertEqual(last["kind"], "implementation_note")
            self.assertIn("見出しを短くしてほしい", last["body"])

            applied = json.loads((root / "annotations/applied.json").read_text(encoding="utf-8"))
            self.assertEqual(len(applied["cycles"]), 1)
            self.assertEqual(applied["cycles"][0]["unrequested_changes"], [])

    def test_unrequested_changes_must_be_stated_even_when_empty(self) -> None:
        """頼まれていない変更の欄を省くと記録できないことを見張る。

        壊れたら起きる不都合: 範囲を広げた変更があっても申告されず、
        ユーザーが差分を目で探すことになる。
        """
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_comments(root, [_thread("cmt-a", status="resolved")])
            with self.assertRaises(AppliedRecordError):
                record_applied(
                    root,
                    {"entries": [{"comment_id": "cmt-a", "reading": "x", "outcome": "applied"}]},
                )

    def test_declined_requires_reason(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_comments(root, [_thread("cmt-a", status="resolved")])
            with self.assertRaises(AppliedRecordError):
                record_applied(
                    root,
                    {
                        "entries": [{"comment_id": "cmt-a", "reading": "x", "outcome": "declined"}],
                        "unrequested_changes": [],
                    },
                )

    def test_unknown_comment_id_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_comments(root, [_thread("cmt-a", status="resolved")])
            with self.assertRaises(AppliedRecordError):
                record_applied(
                    root,
                    {
                        "entries": [{"comment_id": "cmt-zzz", "reading": "x", "outcome": "applied"}],
                        "unrequested_changes": [],
                    },
                )


class CheckAppliedTest(unittest.TestCase):
    def test_resolved_thread_without_record_is_pending(self) -> None:
        """解決済みなのに反映の記録が無いスレッドで止まることを見張る。

        壊れたら起きる不都合: 合意した指摘が文書に入らないまま、
        「コメント反映済み」の通知だけが届く。
        """
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_comments(
                root,
                [
                    _thread("cmt-done", status="resolved"),
                    _thread("cmt-forgotten", status="resolved"),
                    _thread("cmt-open", status="needs_user_reply"),
                ],
            )
            record_applied(
                root,
                {
                    "entries": [{"comment_id": "cmt-done", "reading": "x", "outcome": "applied"}],
                    "unrequested_changes": [],
                },
            )

            result = check_applied(root)

            self.assertFalse(result["ok"])
            self.assertEqual(result["pending"], ["cmt-forgotten"])

    def test_all_recorded_is_ok(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_comments(root, [_thread("cmt-a", status="resolved")])
            record_applied(
                root,
                {
                    "entries": [
                        {"comment_id": "cmt-a", "reading": "x", "outcome": "declined", "reason": "範囲外"}
                    ],
                    "unrequested_changes": ["表の列の順を入れ替えた"],
                },
            )
            result = check_applied(root)
            self.assertTrue(result["ok"])
            self.assertEqual(result["pending"], [])

    def test_thread_discussed_again_after_record_is_pending(self) -> None:
        """記録のあとに再オープンして話し直したスレッドは、もう一度記録が要ることを見張る。

        壊れたら起きる不都合: 二度目の合意が古い記録で「反映済み」とみなされる。
        """
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_comments(root, [_thread("cmt-a", status="resolved")])
            record_applied(
                root,
                {
                    "entries": [{"comment_id": "cmt-a", "reading": "x", "outcome": "applied"}],
                    "unrequested_changes": [],
                },
            )
            payload = json.loads((root / "annotations/comments.json").read_text(encoding="utf-8"))
            thread = payload["comments"][0]
            thread["replies"].append(
                {
                    "id": "rep-again",
                    "author": "agent",
                    "role": "agent",
                    "kind": "answer",
                    "body": "もう一度直します",
                    "created_at": "2026-05-18T00:00:00+00:00",
                }
            )
            thread["status"] = "resolved"
            (root / "annotations/comments.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

            result = check_applied(root)
            self.assertEqual(result["pending"], ["cmt-a"])


class ReworkTest(unittest.TestCase):
    def test_rework_entry_must_point_to_previous_cycle(self) -> None:
        """前の回で記録したスレッドを記録し直すとき、前回の番号を求めることを見張る。

        壊れたら起きる不都合: やり直しが前回の読みを見ずに書かれ、同じ読み違いを繰り返す。
        """
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_comments(root, [_thread("cmt-a", status="resolved")])
            first = {"entries": [{"comment_id": "cmt-a", "reading": "x", "outcome": "applied"}], "unrequested_changes": []}
            record_applied(root, first)
            with self.assertRaises(AppliedRecordError):
                record_applied(root, first)
            again = {
                "entries": [
                    {"comment_id": "cmt-a", "reading": "前回は x と読んだ。今回は y", "outcome": "applied", "previous_cycle": 1}
                ],
                "unrequested_changes": [],
            }
            self.assertEqual(record_applied(root, again)["cycle"], 2)

    def test_wrong_previous_cycle_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_comments(root, [_thread("cmt-a", status="resolved"), _thread("cmt-b", status="resolved")])
            record_applied(root, {"entries": [{"comment_id": "cmt-a", "reading": "x", "outcome": "applied"}], "unrequested_changes": []})
            record_applied(root, {"entries": [{"comment_id": "cmt-b", "reading": "x", "outcome": "applied"}], "unrequested_changes": []})
            with self.assertRaises(AppliedRecordError):
                record_applied(
                    root,
                    {"entries": [{"comment_id": "cmt-a", "reading": "y", "outcome": "applied", "previous_cycle": 2}], "unrequested_changes": []},
                )

    def test_ingest_lists_reopened_recorded_threads_as_rework(self) -> None:
        """反映を記録したあとで再オープンされたスレッドが rework_ids に出ることを見張る。

        壊れたら起きる不都合: 「もう一度」の指摘が初めての指摘と区別されず、
        前回の読みを確かめないまま同じ直し方を繰り返す。
        期待値の出所: UI の再オープンは痕跡を残さないので、記録の側から判定すると決めた。
        """
        from scripts.html_review_workbench.ingest_review import ingest_review

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_comments(root, [_thread("cmt-a", status="resolved"), _thread("cmt-new", status="needs_agent_review")])
            record_applied(root, {"entries": [{"comment_id": "cmt-a", "reading": "x", "outcome": "applied"}], "unrequested_changes": []})
            payload = json.loads((root / "annotations/comments.json").read_text(encoding="utf-8"))
            payload["comments"][0]["status"] = "needs_agent_review"
            (root / "annotations/comments.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

            ingest_review(root)

            state = json.loads((root / "annotations/review-cycle-state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["rework_ids"], ["cmt-a"])

    def test_ingest_counts_how_many_times_a_thread_was_reworked(self) -> None:
        """同じスレッドが何回やり直しになったかを数えることを見張る。

        壊れたら起きる不都合: 同じ趣旨の指摘の繰り返しに気づけず、好みとして残す合図が出ない。
        """
        from scripts.html_review_workbench.ingest_review import ingest_review

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_comments(root, [_thread("cmt-a", status="resolved")])
            record_applied(root, {"entries": [{"comment_id": "cmt-a", "reading": "x", "outcome": "applied"}], "unrequested_changes": []})
            record_applied(
                root,
                {"entries": [{"comment_id": "cmt-a", "reading": "y", "outcome": "applied", "previous_cycle": 1}], "unrequested_changes": []},
            )
            payload = json.loads((root / "annotations/comments.json").read_text(encoding="utf-8"))
            payload["comments"][0]["status"] = "needs_agent_review"
            (root / "annotations/comments.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

            ingest_review(root)

            state = json.loads((root / "annotations/review-cycle-state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["rework_counts"], {"cmt-a": 2})


def _write_comments(root: Path, threads: list[dict[str, object]]) -> None:
    annotations = root / "annotations"
    annotations.mkdir(parents=True, exist_ok=True)
    payload = {"schema_version": "1.0", "document_id": "doc", "comments": threads}
    (annotations / "comments.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _thread(thread_id: str, *, status: str) -> dict[str, object]:
    return {
        "id": thread_id,
        "document_id": "doc",
        "block_id": "overview",
        "selected_text": "text",
        "prefix": "",
        "suffix": "",
        "comment": "ここを直して",
        "status": status,
        "created_at": "2026-05-17T00:00:00+00:00",
        "replies": [],
    }


def _read_thread(root: Path, thread_id: str) -> dict[str, object]:
    payload = json.loads((root / "annotations/comments.json").read_text(encoding="utf-8"))
    for thread in payload["comments"]:
        if thread["id"] == thread_id:
            return thread
    raise AssertionError(thread_id)


if __name__ == "__main__":
    unittest.main()
