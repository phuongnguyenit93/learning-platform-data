#!/usr/bin/env python3
"""Unit and integration tests for script/translate/*.py (uses isolated temp directories only)."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
TRANSLATE_DIR = REPO_ROOT / "script" / "translate"
STEP4_REFRESH = REPO_ROOT / "script" / "module-generate" / "step4" / "refresh_menu_status.py"
sys.path.insert(0, str(TRANSLATE_DIR))

from sync_knowledge_en_titles import sync_module_lessons  # noqa: E402
from sync_menu_metadata import sync_module  # noqa: E402


def _build_fixture_module(base: Path) -> Path:
    mod = base / "sample-mod"
    en = mod / "content" / "knowledge" / "en"
    ch1 = en / "1.overview"
    ch2 = en / "2.advanced-topics"
    ch1.mkdir(parents=True)
    ch2.mkdir(parents=True)

    (mod / "module-info.json").write_text(
        json.dumps(
            {
                "SERVICE_NAME": {"VALUE": "SAMPLE_MOD"},
                "MODULE_LANGUAGE": {"VALUE": ["vi", "en"]},
            }
        ),
        encoding="utf-8",
    )

    # Translated EN menu.yml (includes colon and quotes to stress YAML quoting)
    (en / "menu.yml").write_text(
        "menu:\n"
        "- level1: 'Overview: Core Concepts'\n"
        "  level2:\n"
        "  - What Is Sample Mod?\n"
        "  - 'Architecture: Components and Flows'\n"
        "  - Empty Lesson Skeleton\n"
        "- level1: Advanced Topics\n"
        "  level2:\n"
        "  - Performance Tuning\n"
        "  - Lesson Without Heading\n",
        encoding="utf-8",
    )

    # Untranslated Vietnamese menu-level-1-slug.yml
    (en / "menu-level-1-slug.yml").write_text(
        "menu:\n"
        "- title: Tổng quan\n"
        "  slug: overview\n"
        "  index: 0\n"
        "- title: Chủ đề nâng cao\n"
        "  slug: advanced-topics\n"
        "  index: 1\n",
        encoding="utf-8",
    )

    # Untranslated Vietnamese menu-detail-status.yml with rich Step 6 multiline summary
    (en / "menu-detail-status.yml").write_text(
        "menu:\n"
        "- slug: overview\n"
        "  title: Tổng quan\n"
        "  childs:\n"
        "  - slug: overview-001\n"
        "    title: Sample Mod là gì\n"
        "    status: WRITTEN\n"
        "    difficult: BASIC\n"
        "    focus: Core focus text\n"
        "    problemSolved: Core problem text\n"
        "    mechanism: Core mechanism text\n"
        "    applicationValue: Core value text\n"
        "    summary: |-\n"
        "      # 0. Định hướng học tập\n"
        "\n"
        "      ## 1. Mục đích của bài học\n"
        "      Giữ nguyên nguyên văn multiline summary.\n"
        "  - slug: overview-002\n"
        "    title: Kiến trúc thành phần và luồng xử lý\n"
        "    status: WRITTEN\n"
        "    difficult: INTERMEDIATE\n"
        "    focus: ''\n"
        "    problemSolved: ''\n"
        "    mechanism: ''\n"
        "    applicationValue: ''\n"
        "    summary: ''\n"
        "  - slug: overview-003\n"
        "    title: Bài học trống\n"
        "    status: ''\n"
        "    difficult: ''\n"
        "    focus: ''\n"
        "    problemSolved: ''\n"
        "    mechanism: ''\n"
        "    applicationValue: ''\n"
        "    summary: ''\n"
        "- slug: advanced-topics\n"
        "  title: Chủ đề nâng cao\n"
        "  childs:\n"
        "  - slug: advanced-topics-001\n"
        "    title: Tối ưu hiệu năng\n"
        "    status: WRITTEN\n"
        "    difficult: ADVANCED\n"
        "    focus: ''\n"
        "    problemSolved: ''\n"
        "    mechanism: ''\n"
        "    applicationValue: ''\n"
        "    summary: ''\n"
        "  - slug: advanced-topics-002\n"
        "    title: Bài không có H1\n"
        "    status: WRITTEN\n"
        "    difficult: BASIC\n"
        "    focus: ''\n"
        "    problemSolved: ''\n"
        "    mechanism: ''\n"
        "    applicationValue: ''\n"
        "    summary: ''\n",
        encoding="utf-8",
    )

    # Lesson YAMLs (Vietnamese titles)
    lessons_yml = [
        (ch1 / "overview-001.yml", "Tổng quan", "Sample Mod là gì", "WRITTEN"),
        (ch1 / "overview-002.yml", "Tổng quan", "Kiến trúc thành phần và luồng xử lý", "WRITTEN"),
        (ch1 / "overview-003.yml", "Tổng quan", "Bài học trống", ""),
        (ch2 / "advanced-topics-001.yml", "Chủ đề nâng cao", "Tối ưu hiệu năng", "WRITTEN"),
        (ch2 / "advanced-topics-002.yml", "Chủ đề nâng cao", "Bài không có H1", "WRITTEN"),
    ]
    for path, l1, l2, st in lessons_yml:
        st_val = f"'{st}'" if st == "" else st
        path.write_text(
            f"menuLevel1: {l1}\nmenuLevel2: {l2}\nstatus: {st_val}\n",
            encoding="utf-8",
        )

    # Lesson Markdowns:
    # 1. Vietnamese H1 + CRLF body
    (ch1 / "overview-001.md").write_bytes(
        "# Sample Mod là gì\r\n\r\n## Nội dung\r\nDòng body giữ nguyên 100%.\r\n".encode("utf-8")
    )
    # 2. Pre-existing English H1 with different wording (should be overwritten strictly!)
    (ch1 / "overview-002.md").write_text(
        "# Old English Architecture Title\n\n## Details\nBody stays intact.\n",
        encoding="utf-8",
    )
    # 3. Empty markdown (must remain 0 bytes!)
    (ch1 / "overview-003.md").write_bytes(b"")
    # 4. Already matching English H1 (unchanged)
    (ch2 / "advanced-topics-001.md").write_text(
        "# Performance Tuning\n\n## Tips\nUse profiling.\n",
        encoding="utf-8",
    )
    # 5. Non-empty markdown without leading H1 (must be skipped safely & reported)
    (ch2 / "advanced-topics-002.md").write_text(
        "## Only H2 Here\nNo H1 heading.\n",
        encoding="utf-8",
    )
    return mod


class TestTranslateScripts(unittest.TestCase):
    def test_script1_dry_run_and_apply_preserves_step6_fields(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mod = _build_fixture_module(Path(tmp))
            en = mod / "content" / "knowledge" / "en"
            slug_before = (en / "menu-level-1-slug.yml").read_bytes()
            detail_before = (en / "menu-detail-status.yml").read_bytes()

            # Dry run makes zero writes
            dry = sync_module(mod, lang="en", dry_run=True)
            self.assertTrue(dry["slug_file_updated"])
            self.assertTrue(dry["detail_file_updated"])
            self.assertEqual(dry["slug_titles_changed"], 2)
            self.assertEqual(dry["detail_chapters_changed"], 2)
            self.assertEqual(dry["detail_lessons_changed"], 5)
            self.assertEqual((en / "menu-level-1-slug.yml").read_bytes(), slug_before)
            self.assertEqual((en / "menu-detail-status.yml").read_bytes(), detail_before)

            # Apply updates only titles and preserves multiline summary block scalar verbatim
            res = sync_module(mod, lang="en", dry_run=False)
            self.assertTrue(res["slug_file_updated"])
            self.assertTrue(res["detail_file_updated"])

            slug_doc = yaml.safe_load((en / "menu-level-1-slug.yml").read_text(encoding="utf-8"))
            self.assertEqual(slug_doc["menu"][0]["title"], "Overview: Core Concepts")
            self.assertEqual(slug_doc["menu"][0]["slug"], "overview")
            self.assertEqual(slug_doc["menu"][1]["title"], "Advanced Topics")

            detail_raw = (en / "menu-detail-status.yml").read_text(encoding="utf-8")
            self.assertIn("summary: |-\n      # 0. Định hướng học tập", detail_raw)
            detail_doc = yaml.safe_load(detail_raw)
            c0 = detail_doc["menu"][0]["childs"][0]
            self.assertEqual(c0["title"], "What Is Sample Mod?")
            self.assertEqual(c0["focus"], "Core focus text")
            self.assertEqual(c0["difficult"], "BASIC")
            self.assertEqual(
                detail_doc["menu"][0]["childs"][1]["title"],
                "Architecture: Components and Flows",
            )

            # Second run is idempotent
            res2 = sync_module(mod, lang="en", dry_run=False)
            self.assertFalse(res2["slug_file_updated"])
            self.assertFalse(res2["detail_file_updated"])

    def test_script2_strict_sync_and_step4_validator_compatibility(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mod = _build_fixture_module(Path(tmp))
            en = mod / "content" / "knowledge" / "en"

            # First sync menu metadata (Script 1)
            sync_module(mod, lang="en", dry_run=False)

            # Dry run Script 2 touches nothing
            md1_before = (en / "1.overview" / "overview-001.md").read_bytes()
            yml1_before = (en / "1.overview" / "overview-001.yml").read_bytes()
            dry = sync_module_lessons(mod, lang="en", dry_run=True)
            self.assertEqual(dry["yml_updated"], 5)
            self.assertEqual(dry["md_updated"], 2)  # overview-001 (VI) + overview-002 (old EN)
            self.assertEqual(dry["md_unchanged"], 1)  # advanced-topics-001
            self.assertEqual(dry["md_skipped_empty"], 1)  # overview-003
            self.assertEqual(dry["md_no_h1_count"], 1)  # advanced-topics-002
            self.assertEqual((en / "1.overview" / "overview-001.md").read_bytes(), md1_before)
            self.assertEqual((en / "1.overview" / "overview-001.yml").read_bytes(), yml1_before)

            # Apply Script 2
            res = sync_module_lessons(mod, lang="en", dry_run=False)
            self.assertEqual(res["yml_updated"], 5)
            self.assertEqual(res["md_updated"], 2)

            # Verify CRLF preserved in overview-001.md and exact body untouched
            md1_after = (en / "1.overview" / "overview-001.md").read_bytes()
            self.assertEqual(
                md1_after,
                "# What Is Sample Mod?\r\n\r\n## Nội dung\r\nDòng body giữ nguyên 100%.\r\n".encode("utf-8"),
            )
            # Verify pre-existing English H1 was strictly synced to en/menu.yml
            md2_after = (en / "1.overview" / "overview-002.md").read_text(encoding="utf-8")
            self.assertTrue(md2_after.startswith("# Architecture: Components and Flows\n\n## Details\n"))
            # Verify empty markdown stayed 0 bytes
            self.assertEqual((en / "1.overview" / "overview-003.md").read_bytes(), b"")
            # Verify no-H1 markdown stayed untouched
            self.assertEqual(
                (en / "2.advanced-topics" / "advanced-topics-002.md").read_text(encoding="utf-8"),
                "## Only H2 Here\nNo H1 heading.\n",
            )
            # Verify lesson YAML values + status preserved
            y2 = yaml.safe_load((en / "1.overview" / "overview-002.yml").read_text(encoding="utf-8"))
            self.assertEqual(y2["menuLevel1"], "Overview: Core Concepts")
            self.assertEqual(y2["menuLevel2"], "Architecture: Components and Flows")
            self.assertEqual(y2["status"], "WRITTEN")

            # Verify repo's official STEP 4 refresh_menu_status.py --lang en --dry-run PASSES!
            proc = subprocess.run(
                [sys.executable, str(STEP4_REFRESH), "--module", str(mod), "--lang", "en", "--dry-run"],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr or proc.stdout)

            # Idempotent on 2nd run
            res2 = sync_module_lessons(mod, lang="en", dry_run=False)
            self.assertEqual(res2["yml_updated"], 0)
            self.assertEqual(res2["md_updated"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
