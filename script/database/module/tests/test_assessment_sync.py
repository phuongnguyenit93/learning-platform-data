"""Unit tests for dual MySQL/Oracle Quiz, Interview, and CaseStudy sync scripts."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

DATABASE_MODULE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DATABASE_MODULE))

import _assessment_sync as sync  # noqa: E402
import _missing_data_report as missing_report  # noqa: E402


SAMPLE_QUIZ_YAML = """
quiz:
  - groupID: 1
    groupName: "Core Concepts"
    questions:
      - index: 0
        question: "What is X?"
        readmeRelated:
          anchorList:
            - intro-001
            - intro-002
        answers:
          - id: A
            answer: "Option A"
            explanation: "Why A"
          - id: B
            answer: "Option B"
            explanation: "Why B"
          - id: C
            answer: "Option C"
            explanation: "Why C"
          - id: D
            answer: "Option D"
            explanation: "Why D"
        correctAnswerId: B
"""

SAMPLE_INTERVIEW_YAML = """
interviewQuestion:
  - groupID: 1
    groupName: "Architecture"
    questions:
      - index: 0
        question: "Explain caching?"
        knowledge: "Cache-aside, TTL, invalidation"
        answer: "**Answer:** Use cache-aside."
        readmeRelated:
          anchorList:
            - intro-001
"""

SAMPLE_CASESTUDY_YAML = """
caseStudy:
  - groupID: 1
    groupName: "Production Incidents"
    cases:
      - index: 0
        situation: "High latency during spike."
        resolve: "Add queue and read replica."
        knowledge: "Async decoupling and CQRS."
        answer: "### Detailed fix\\n```sql\\nSELECT 1;\\n```"
        readmeRelated:
          anchorList:
            - intro-001
"""


class FakeAssessmentCursor:
    def __init__(self, section_menus: dict[str, int]) -> None:
        self.section_menus = section_menus
        self.groups: dict[int, tuple[int, int]] = {}
        self.items: dict[tuple[int, int], tuple[int, int, str | None]] = {}
        self.next_id = 100
        self.calls: list[str] = []
        self.many_calls: list[tuple[str, list[dict]]] = []
        self.input_sizes: list[dict] = []
        self._pending: list = []
        self._pending_one = (1,)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def setinputsizes(self, **kwargs):
        self.input_sizes.append(kwargs)

    def execute(self, sql: str, *args, **kwargs):
        self.calls.append(sql)
        upper = " ".join(sql.upper().split())
        if "FOR UPDATE" in upper:
            self._pending_one = (42,)
        elif "FROM LEARNING_PLATFORM.MODULE_MENU SECTION" in upper or "FROM X.MODULE_MENU SECTION" in upper:
            self._pending = [(mid, slug) for slug, mid in self.section_menus.items()]
        elif upper.startswith("SELECT ID, GROUP_NO, SORT_ORDER"):
            self._pending = [(gid, gno, order) for gno, (gid, order) in self.groups.items()]
        elif upper.startswith("SELECT I.ID, I.GROUP_ID, I.ITEM_INDEX, I.SORT_ORDER, I.CORRECT_ANSWER_ID"):
            self._pending = [(iid, gid, idx, order, corr) for (gid, idx), (iid, order, corr) in self.items.items()]
        elif upper.startswith("SELECT I.ID, I.GROUP_ID, I.ITEM_INDEX, I.SORT_ORDER "):
            self._pending = [(iid, gid, idx, order) for (gid, idx), (iid, order, _) in self.items.items()]
        else:
            self._pending = []

    def executemany(self, sql: str, rows: list[dict]):
        self.many_calls.append((sql, rows))
        upper = " ".join(sql.upper().split())
        if "INSERT INTO " in upper and "_GROUP (" in upper:
            for row in rows:
                self.next_id += 1
                self.groups[row["group_no"]] = (self.next_id, row["sort_order"])
        elif "INSERT INTO " in upper and (
            "MODULE_QUIZ (" in upper or "MODULE_INTERVIEW (" in upper or "MODULE_CASESTUDY (" in upper
        ):
            for row in rows:
                self.next_id += 1
                self.items[(row["group_id"], row["item_index"])] = (
                    self.next_id, row["sort_order"], row.get("correct_answer_id")
                )

    def fetchone(self):
        return self._pending_one

    def fetchall(self):
        return list(self._pending)

    def __iter__(self):
        return iter(self._pending)


class FakeConnection:
    def __init__(self, section_menus: dict[str, int]) -> None:
        self.cur = FakeAssessmentCursor(section_menus)
        self.commits = 0
        self.rollbacks = 0

    def cursor(self):
        return self.cur

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1


class FakeOracleDriver:
    DB_TYPE_CLOB = "ORACLE_CLOB"


class AssessmentSyncTests(unittest.TestCase):
    def _write_temp(self, content: str, name: str) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / name
        path.write_text(content, encoding="utf-8")
        return path

    def test_parse_all_three_kinds(self) -> None:
        quiz_groups = sync.read_assessment_yaml("quiz", self._write_temp(SAMPLE_QUIZ_YAML, "quiz.yml"))
        self.assertEqual(len(quiz_groups), 1)
        self.assertEqual(quiz_groups[0].items[0].correct_answer_id, "B")
        self.assertEqual(quiz_groups[0].items[0].anchors, ("intro-001", "intro-002"))
        self.assertEqual(len(quiz_groups[0].items[0].options), 4)

        interview_groups = sync.read_assessment_yaml(
            "interview", self._write_temp(SAMPLE_INTERVIEW_YAML, "interview.yml")
        )
        self.assertEqual(interview_groups[0].items[0].knowledge, "Cache-aside, TTL, invalidation")

        case_groups = sync.read_assessment_yaml(
            "casestudy", self._write_temp(SAMPLE_CASESTUDY_YAML, "casestudy.yml")
        )
        self.assertIn("SELECT 1;", case_groups[0].items[0].answer or "")

    def test_missing_anchor_in_module_menu_blocks_plan(self) -> None:
        groups = sync.read_assessment_yaml("quiz", self._write_temp(SAMPLE_QUIZ_YAML, "quiz.yml"))
        snap = sync.ModuleSnapshot(section_menus={"intro-001": 10})
        with self.assertRaisesRegex(sync.SyncError, "intro-002"):
            sync.plan_module("quiz", groups, "vi", snap, "SAMPLE")

    def test_apply_mysql_and_oracle_for_all_three_kinds(self) -> None:
        samples = (
            ("quiz", SAMPLE_QUIZ_YAML, "quiz.yml"),
            ("interview", SAMPLE_INTERVIEW_YAML, "interview.yml"),
            ("casestudy", SAMPLE_CASESTUDY_YAML, "casestudy.yml"),
        )
        for kind, raw_yaml, filename in samples:
            groups = sync.read_assessment_yaml(kind, self._write_temp(raw_yaml, filename))
            for dialect, prefix, driver in (
                ("mysql", "learning_platform.", object()),
                ("oracle", "X.", FakeOracleDriver),
            ):
                with self.subTest(kind=kind, dialect=dialect):
                    conn = FakeConnection({"intro-001": 10, "intro-002": 11})
                    counts = sync.apply_module(
                        kind, driver, conn, prefix, 42, "SAMPLE", groups, "vi", dialect=dialect
                    )
                    self.assertEqual(conn.commits, 1)
                    self.assertEqual(counts["group_insert"], 1)
                    self.assertEqual(counts["item_insert"], 1)
                    self.assertTrue(
                        any("RELATED_MENU" in sql for sql, _ in conn.cur.many_calls)
                    )
                    if dialect == "mysql":
                        self.assertEqual(conn.cur.input_sizes, [])
                        self.assertTrue(any("%(module_id)s" in sql for sql in conn.cur.calls))
                    else:
                        self.assertTrue(len(conn.cur.input_sizes) >= 1)
                        self.assertTrue(any(":module_id" in sql for sql in conn.cur.calls))

    def test_missing_report_specs_registered_for_assessments(self) -> None:
        for kind in ("quiz", "interview", "casestudy"):
            sql_mysql = missing_report.build_query(
                missing_report.REPORT_SPECS[kind], "learning_platform.", dialect="mysql"
            )
            sql_oracle = missing_report.build_query(
                missing_report.REPORT_SPECS[kind], "LEARNING_PLATFORM.", dialect="oracle"
            )
            self.assertIn("WITH RECURSIVE", sql_mysql)
            self.assertIn("SYS_CONNECT_BY_PATH", sql_oracle)


if __name__ == "__main__":
    unittest.main()
