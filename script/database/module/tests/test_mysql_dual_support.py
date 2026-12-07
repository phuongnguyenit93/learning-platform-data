"""Unit tests for dual MySQL (default) / Oracle (--db oracle) database scripts."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

DATABASE_MODULE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DATABASE_MODULE))
sys.path.insert(0, str(DATABASE_MODULE / "overview"))
sys.path.insert(0, str(DATABASE_MODULE / "reference"))
sys.path.insert(0, str(DATABASE_MODULE / "roadmap"))
sys.path.insert(0, str(DATABASE_MODULE / "knowledge"))

import _missing_data_report as missing_report  # noqa: E402
import _module_source_sync as common  # noqa: E402
import _overview_sync as overview_sync  # noqa: E402
import _reference_sync as reference_sync  # noqa: E402
import _roadmap_sync as roadmap_sync  # noqa: E402
import _knowledge_menu_sync as knowledge_sync  # noqa: E402
import _knowledge_metadata_sync as metadata_sync  # noqa: E402


class FakeMySQLCursor:
    def __init__(self, responses: list[object] | None = None) -> None:
        self.calls: list[tuple[str, object]] = []
        self.many_calls: list[tuple[str, list[dict]]] = []
        self.responses = list(responses or [])
        self.lastrowid = 500
        self.rowcount = 0

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def execute(self, sql: str, params=None) -> None:
        self.calls.append((sql, params))

    def executemany(self, sql: str, rows: list[dict]) -> None:
        self.many_calls.append((sql, rows))
        self.rowcount = len(rows)

    def fetchone(self):
        return self.responses.pop(0) if self.responses else None

    def fetchall(self):
        return self.responses.pop(0) if self.responses else []


class FakeMySQLConnection:
    def __init__(self, responses: list[object] | None = None) -> None:
        self.cur = FakeMySQLCursor(responses)
        self.commits = 0
        self.rollbacks = 0

    def cursor(self):
        return self.cur

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1


class MySQLDualSupportTests(unittest.TestCase):
    def test_bind_conversion_and_safe_error(self) -> None:
        self.assertEqual(
            common.to_mysql_binds("WHERE MODULE_ID = :module_id AND CODE = :lang_code"),
            "WHERE MODULE_ID = %(module_id)s AND CODE = %(lang_code)s",
        )
        self.assertEqual(common.safe_db_error(RuntimeError(1062, "Duplicate entry 'secret'")), "RuntimeError (code=1062)")
        self.assertEqual(common.safe_db_error(RuntimeError("ORA-00001: unique constraint")), "ORA-00001")

    def test_overview_mysql_insert_and_update(self) -> None:
        conn = FakeMySQLConnection(responses=[(11,), []])
        overview_sync.merge_module(
            None, conn, "learning_platform.", 11, "# Hello\n", "vi", dialect="mysql"
        )
        self.assertEqual(conn.commits, 1)
        insert_sql, insert_params = conn.cur.calls[-1]
        self.assertIn("INSERT INTO learning_platform.MODULE_OVERVIEW", insert_sql)
        self.assertNotIn("MERGE INTO", insert_sql)
        self.assertEqual(insert_params["content"], "# Hello\n")

        conn_upd = FakeMySQLConnection(responses=[(11,), [(99, "# Old\n")]])
        overview_sync.merge_module(
            None, conn_upd, "learning_platform.", 11, "# New\n", "vi", dialect="mysql"
        )
        self.assertEqual(conn_upd.commits, 1)
        upd_sql, upd_params = conn_upd.cur.calls[-1]
        self.assertIn("UPDATE learning_platform.MODULE_OVERVIEW SET CONTENT = %(content)s", upd_sql)
        self.assertEqual(upd_params["id"], 99)

    def test_reference_mysql_insert_new_row(self) -> None:
        entry = reference_sync.ReferenceEntry("https://example.com/doc", "Doc", "Desc", 1)
        # Responses: lock module -> (11,), dup check -> None, ref select -> None, trans select -> None
        conn = FakeMySQLConnection(responses=[(11,), None, None, None])
        reference_sync.merge_module(
            conn, "learning_platform.", 11, (entry,), "vi", dialect="mysql"
        )
        self.assertEqual(conn.commits, 1)
        sqls = [sql for sql, _ in conn.cur.calls]
        self.assertTrue(any("INSERT INTO learning_platform.MODULE_REFERENCE " in s for s in sqls))
        self.assertTrue(any("INSERT INTO learning_platform.MODULE_REFERENCE_LANGUAGE " in s for s in sqls))
        self.assertFalse(any("MERGE INTO" in s for s in sqls))

    def test_roadmap_mysql_insert_new_milestone(self) -> None:
        source = roadmap_sync.ModuleSource(Path("m"), "SAMPLE", Path("m/roadmap.yml"))
        milestone = roadmap_sync.Milestone("basics", 1, "Basics", "Learn basics", "Goal 1")
        # Responses: lock -> (11,), dup -> None, roadmap select -> None, trans select -> None
        conn = FakeMySQLConnection(responses=[(11,), None, None, None])
        roadmap_sync.merge_module(
            conn, "learning_platform.", source, (milestone,), "vi", 11, dialect="mysql"
        )
        self.assertEqual(conn.commits, 1)
        sqls = [sql for sql, _ in conn.cur.calls]
        self.assertTrue(any("INSERT INTO learning_platform.MODULE_ROADMAP " in s for s in sqls))
        self.assertTrue(any("INSERT INTO learning_platform.MODULE_ROADMAP_LANGUAGE " in s for s in sqls))
        self.assertFalse(any("MERGE INTO" in s for s in sqls))

    def test_missing_data_report_mysql_query(self) -> None:
        sql = missing_report.build_query(
            missing_report.REPORT_SPECS["roadmap"], "learning_platform.", dialect="mysql"
        )
        self.assertIn("WITH RECURSIVE GROUP_PATHS", sql)
        self.assertIn("CONCAT(", sql)
        self.assertIn("COALESCE(", sql)
        self.assertNotIn("SYS_CONNECT_BY_PATH", sql)
        self.assertNotIn("NVL(", sql)
        self.assertNotIn("||", sql)

    def test_metadata_batch_uses_mysql_binds_without_setinputsizes(self) -> None:
        lesson = knowledge_sync.Lesson(
            "intro-001", "Intro", 0, "WRITTEN", "BASIC", "# Body",
            "Focus text", None, None, None, "Summary text", True,
        )
        source = knowledge_sync.SourceModule(
            Path("module/test"), "TEST",
            (knowledge_sync.Locale("vi", (knowledge_sync.Chapter("intro", "Intro", 0, (lesson,)),)),),
        )
        rows = {("intro", "intro-001", "vi"): (77, (None, None, None, None, None))}
        cursor = FakeMySQLCursor()
        counts = metadata_sync.plan_metadata(
            object(), cursor, "learning_platform.", source, rows, apply=True, dialect="mysql"
        )
        self.assertEqual(counts["updated_rows"], 1)
        self.assertEqual(len(cursor.many_calls), 1)
        sql, bindings = cursor.many_calls[0]
        self.assertIn("FOCUS = %(focus)s", sql)
        self.assertIn("SUMMARY = %(summary)s", sql)
        self.assertIn("WHERE KNOWLEDGE_ID = %(knowledge_id)s AND LANGUAGE_CODE = %(language)s", sql)
        self.assertEqual(bindings[0]["knowledge_id"], 77)


if __name__ == "__main__":
    unittest.main()
