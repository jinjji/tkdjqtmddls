from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import gazette_workflow as workflow


def target(kind, block="A-1BL", prior=None, **extra):
    return {
        "district": "가람", "block": block, "block_status": "확인" if block else "미기재",
        "event_type": kind, "prior_notice_no": prior, **extra,
    }


def review(number, targets):
    return {
        "content_id": str(number), "notice_no": f"2020-{number}",
        "published_date": f"2020-01-{number:02}", "official_url": "https://www.gwanbo.go.kr",
        "official_source": {"pages": [1]}, "status": "1차 완료",
        "targets": targets, "target_count": len(targets),
    }


class GazetteWorkflowTests(unittest.TestCase):
    def test_multiple_targets_and_approval_chain(self):
        reviews = [
            review(1, [target("최초승인"), target("최초승인", None)]),
            review(2, [target("변경승인", prior="2020-1")]),
            review(3, [target("승인취소", prior="2020-2")]),
            review(4, [target("재승인", prior="2020-3")]),
            review(5, [target("정정고시", prior="2020-4")]),
            review(6, [target("변경승인", prior="2016-11", prior_outside_scope=True,
                              prior_scope_reason="원문에 2016년 선행 고시 명시")]),
            review(7, [target("변경승인", None, prior="2020-1")]),
        ]
        reviews[0]["common_facts"] = [{"item": "세대수", "value": 20}]
        occurrences = list(workflow.occurrence_rows(reviews))
        inventory = {r["content_id"]: r for r in reviews}
        rows = list(workflow.approval_rows(occurrences, inventory, {}))
        self.assertEqual(len(occurrences), 8)
        self.assertEqual(sum(row["block"] is None for row in occurrences), 2)
        self.assertTrue(all("common_facts" not in row for row in occurrences))
        chain = {row["content_id"]: row for row in rows if row["block"]}
        for number in range(2, 6):
            self.assertEqual(chain[str(number)]["predecessor_id"], chain[str(number - 1)]["occurrence_id"])
        self.assertEqual(chain["6"]["status"], "범위 밖 선행 고시")
        self.assertEqual(rows[-1]["status"], "연결 보류")

    def test_gates_require_complete_reviews_and_current_collection(self):
        done = review(1, [target("최초승인")])
        done["legacy_review"] = "기존 검토"
        inventory = {"1": done}
        with TemporaryDirectory() as temp, patch.object(workflow, "load_inventory", return_value=inventory):
            workspace = Path(temp)
            workflow.run("inventory", workspace)
            workflow.run("review", workspace)
            with self.assertRaisesRegex(ValueError, "검토 대기 1건"):
                workflow.run("link", workspace)
            with patch.object(workflow, "review_rows", return_value=[done]):
                workflow.run("review", workspace)
                with self.assertRaisesRegex(ValueError, "최신 사업 대상"):
                    workflow.run("link", workspace)
                self.assertEqual(workflow.run("collect", workspace)["occurrences"], 1)
                self.assertEqual(workflow.run("link", workspace)["history_status"], {"이력 시작": 1})

    def test_complete_requires_official_source_and_reconciled_targets(self):
        record = review(1, [target("최초승인")])
        with self.assertRaisesRegex(ValueError, "공식 원문"):
            workflow.check_review(dict(record, official_source=None), record)
        with self.assertRaisesRegex(ValueError, "대상 수"):
            workflow.check_review(dict(record, scope_checked=True, target_count=2), record)


if __name__ == "__main__":
    unittest.main()
