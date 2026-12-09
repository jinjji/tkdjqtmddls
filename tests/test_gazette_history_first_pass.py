import unittest

import gazette_history_first_pass as first_pass


class FirstPassTests(unittest.TestCase):
    def setUp(self):
        self.parent = {
            "occurrence_id": "parent", "event_type": "승인취소",
            "district": "가람", "block": "A-1BL", "published_date": "2020-01-01",
            "evidence": {}, "errors": [],
        }
        self.parent["evidence"]["target_lines"] = [5]
        self.current = {
            **self.parent, "occurrence_id": "current", "event_type": "재승인",
            "notice_no": "2020-2", "prior_notice_no": "2020-1", "published_date": "2020-01-02",
            "evidence": {"prior_excerpts": ["종전 승인취소 고시 제2020-1호"]},
        }

    def test_reapproval_links_to_earlier_cancellation(self):
        status, _, parent = first_pass.decide(self.current, [self.parent], [self.parent])
        self.assertEqual((status, parent), (first_pass.LINK, "parent"))

    def test_unverified_citation_or_conflicting_project_holds(self):
        for changes in (
            {"evidence": {"prior_excerpts": []}},
            {"evidence": {"prior_excerpts": ["제2020-1호와 제2019-3호"]}},
            {"block": "A-11BL"},
            {"published_date": self.parent["published_date"]},
        ):
            with self.subTest(changes=changes):
                status, _, parent = first_pass.decide(dict(self.current, **changes), [self.parent], [self.parent])
                self.assertEqual((status, parent), (first_pass.HOLD, None))

    def test_read_failure_yields_error(self):
        status, _, parent = first_pass.decide(dict(self.current, errors=["원문 읽기 실패"]), [], [])
        self.assertEqual((status, parent), (first_pass.ERROR, None))

    def test_change_compares_before_quantities_to_predecessor_current_values(self):
        def count(phase, value):
            return {"item": "세대수", "phase": phase, "value": value,
                    "unit": "세대", "status": "확인"}

        current = dict(self.current, facts=[count("기정", "1,200"), count("변경", 1100)])
        parent = dict(self.parent, facts=[count("기정", 1400), count("변경", 1200)])
        self.assertEqual(first_pass.decide(current, [parent], [parent])[0], first_pass.LINK)
        parent["facts"][-1]["value"] = 1199
        status, reason, predecessor = first_pass.decide(current, [parent], [parent])
        self.assertEqual((status, reason, predecessor),
                         (first_pass.HOLD, "기정 세대수 또는 면적과 선행 고시 값 불일치", None))

    def test_pending_official_review_does_not_become_initial_approval(self):
        row = dict(self.current, evidence=None, event_type="최초승인",
                   pending_review={"reason": "연면적 원문 자릿수 확인 필요"})
        status, reason, parent = first_pass.decide(row, [], [])
        self.assertEqual((status, reason, parent), (first_pass.HOLD, "원문 검토 후속 확인 필요", None))

    def test_unverified_exact_identity_is_a_candidate_never_a_link(self):
        def row(cid, day, block="A-1BL"):
            return {"content_id":cid,"occurrence_id":cid,"notice_no":f"2020-{cid}",
                    "published_date":day,"official_url":f"https://example.test/{cid}",
                    "district":"가람","block":block,"event_type":"변경승인",
                    "evidence":None,"errors":[],"possible_references":{},"reference_source":None,
                    "legacy_targets":[]}
        rows = [row("1","2020-01-01"),row("2","2020-01-02"),
                row("3","2020-01-03"),row("4","2020-01-01","A-11BL")]
        history = list(first_pass.adjudicate(rows,{r["content_id"]:r for r in rows}))
        current = next(r for r in history if r["content_id"] == "2")
        self.assertEqual((current["status"],current["predecessor_id"]),(first_pass.HOLD,None))
        self.assertEqual([r["content_id"] for r in current["candidates"]],["1"])
        self.assertFalse(current["candidates"][0]["officially_reviewed"])
        missing = dict(rows[1],block=None)
        result = list(first_pass.adjudicate([rows[0],missing],{"1":rows[0],"2":missing}))[1]
        self.assertEqual(result["candidates"],[])

    def test_scope_uses_publication_date(self):
        row = dict(self.current, prior_notice_no="2016-1",
                   evidence={"prior_excerpts": ["제2016-1호"]}, prior_outside_scope=True,
                   prior_scope_reason="당시 관보 게재일 확인", prior_published_date="2016-12-31")
        self.assertEqual(first_pass.decide(row, [], [])[0], first_pass.OUTSIDE)
        self.assertEqual(first_pass.decide(dict(row, prior_published_date="2017-01-01"), [], [])[0], first_pass.HOLD)

    def test_correction_with_yearless_original_requires_cited_publication_date(self):
        row = dict(self.current, event_type="정정고시", prior_notice_no="제935호",
                   prior_published_date="2020-01-01",
                   evidence={"prior_excerpts": ["관보 제20656호(2020. 1. 1.) 국토교통부고시 제935호"]})
        self.assertEqual(first_pass.decide(row, [self.parent], [self.parent])[0], first_pass.LINK)
        row["evidence"] = {"prior_excerpts": ["국토교통부고시 제935호"]}
        self.assertEqual(first_pass.decide(row, [self.parent], [self.parent])[0], first_pass.HOLD)

    def test_verified_quantity_annotation_does_not_conflict_with_project_name(self):
        def facts(name, count):
            return [{"item": item, "value": value, "status": "확인"}
                    for item, value in (("사업명", name), ("세대수", count))]

        row = dict(self.current, facts=facts("가람 A-1BL 공공주택 건설사업(행복주택 630호)", 630))
        parent = dict(self.parent, facts=facts("가람 A-1BL 공공주택 건설사업(행복주택)", 630))
        self.assertEqual(first_pass.decide(row, [parent], [parent])[0], first_pass.LINK)
        parent["facts"] = facts("가람 A-1BL 공공주택 건설사업(행복주택)", 631)
        self.assertEqual(first_pass.decide(row, [parent], [parent])[0], first_pass.HOLD)

    def test_verify_rejects_missing_verdict_and_backward_chronology(self):
        with self.assertRaises(ValueError):
            first_pass.verify([self.current], [])
        earlier = dict(self.parent, status=first_pass.LINK, predecessor_id="current")
        later = dict(self.current, status=first_pass.START, predecessor_id=None)
        with self.assertRaises(ValueError):
            first_pass.verify([self.parent, self.current], [earlier, later])

    def test_explicit_location_comparison_is_limited_to_named_predecessor_and_item(self):
        parent = dict(self.parent, content_id="original", facts=[
            {"item": "사업위치", "value": "광혜원리 73번지 일원", "status": "확인"}])
        row = dict(self.current, facts=[
            {"item": "사업위치", "value": "광혜원리", "status": "확인"}],
            identity_comparison={"predecessor_content_id": "original", "equivalent_items": ["사업위치"],
                                 "reason": "원문 토지조서에서 정정 대상 필지를 대조함", "lines": [3]})
        self.assertEqual(first_pass.decide(row, [parent], [parent])[0], first_pass.LINK)
        for change in ({"predecessor_content_id": "different"}, {"equivalent_items": ["사업명"]},
                       {"reason": ""}, {"lines": []}):
            with self.subTest(change=change):
                changed = dict(row, identity_comparison={**row["identity_comparison"], **change})
                self.assertEqual(first_pass.decide(changed, [parent], [parent])[0], first_pass.HOLD)
