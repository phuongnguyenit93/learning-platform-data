#!/usr/bin/env python3
"""Strictly sync translated titles from content/knowledge/<lang>/menu.yml into:
1. Per-lesson YAML files (<index>.<chapter-slug>/<lesson-slug>.yml): menuLevel1 & menuLevel2.
2. Non-empty per-lesson Markdown files (<index>.<chapter-slug>/<lesson-slug>.md): top H1 (# ...).

Empty Markdown files are never modified. Non-empty Markdown files without a leading H1
are reported and skipped safely without corrupting content.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
STEP3_DIR = REPO_ROOT / "script" / "module-generate" / "step3"
sys.path.insert(0, str(STEP3_DIR))

from generate_menu_detail import (  # noqa: E402
    Step3Error,
    StrictLoader,
    knowledge_root,
    load_yaml_object,
    module_path,
    read_menu,
    windows_long_path,
)

from sync_menu_metadata import (  # noqa: E402
    _apply_span_replacements,
    _atomic_write_utf8,
    _format_yaml_scalar,
    _mapping_lookup,
    discover_active_modules,
)


def _sync_lesson_yml(yml_path: Path, new_l1: str, new_l2: str, *, dry_run: bool) -> bool:
    lp_yml = windows_long_path(yml_path)
    raw_bytes = lp_yml.read_bytes()
    has_bom = raw_bytes.startswith(b"\xef\xbb\xbf")
    raw = raw_bytes.decode("utf-8-sig")

    root = yaml.compose(raw, Loader=StrictLoader)
    mapping = _mapping_lookup(root, str(yml_path))
    if not {"menuLevel1", "menuLevel2", "status"}.issubset(mapping):
        raise Step3Error(f"Missing required keys in lesson YAML: {yml_path}")

    replacements: list[tuple[int, int, str]] = []
    for key, expected_val in (("menuLevel1", new_l1), ("menuLevel2", new_l2)):
        _, v_node = mapping[key]
        cur_val = yaml.safe_load(raw[v_node.start_mark.index : v_node.end_mark.index])
        if cur_val != expected_val:
            replacements.append(
                (v_node.start_mark.index, v_node.end_mark.index, _format_yaml_scalar(expected_val))
            )

    if not replacements:
        return False

    updated = _apply_span_replacements(raw, replacements)
    parsed = yaml.load(updated, Loader=StrictLoader)
    if parsed.get("menuLevel1") != new_l1 or parsed.get("menuLevel2") != new_l2:
        raise Step3Error(f"Updated lesson YAML verification failed: {yml_path}")

    if not dry_run:
        out_text = ("\ufeff" + updated) if has_bom else updated
        _atomic_write_utf8(yml_path, out_text)

    return True


def _sync_lesson_md_h1(md_path: Path, new_l2: str, *, dry_run: bool) -> str:
    """Return status: 'skipped_empty', 'skipped_no_h1', 'unchanged', or 'updated'."""
    lp_md = windows_long_path(md_path)
    raw_bytes = lp_md.read_bytes()
    if not raw_bytes.strip():
        return "skipped_empty"

    has_bom = raw_bytes.startswith(b"\xef\xbb\xbf")
    raw = raw_bytes.decode("utf-8-sig")

    lines = raw.splitlines(keepends=True)
    first_idx = None
    for idx, line in enumerate(lines):
        if line.strip():
            first_idx = idx
            break
    if first_idx is None:
        return "skipped_empty"

    first_line = lines[first_idx]
    if first_line.endswith("\r\n"):
        eol = "\r\n"
        body_line = first_line[:-2]
    elif first_line.endswith("\n"):
        eol = "\n"
        body_line = first_line[:-1]
    else:
        eol = ""
        body_line = first_line

    if not body_line.startswith("# "):
        return "skipped_no_h1"

    new_first_line = f"# {new_l2}{eol}"
    if first_line == new_first_line:
        return "unchanged"

    if not dry_run:
        lines[first_idx] = new_first_line
        updated = "".join(lines)
        out_text = ("\ufeff" + updated) if has_bom else updated
        _atomic_write_utf8(md_path, out_text)

    return "updated"


def sync_module_lessons(mod_dir: Path, *, lang: str = "en", dry_run: bool = False) -> dict:
    k_root = knowledge_root(mod_dir, lang)
    chapters = read_menu(windows_long_path(k_root / "menu.yml"))
    slug_doc = load_yaml_object(windows_long_path(k_root / "menu-level-1-slug.yml"))
    if set(slug_doc) != {"menu"} or not isinstance(slug_doc["menu"], list):
        raise Step3Error(f"Invalid menu-level-1-slug.yml in {k_root}")
    slugs = [item["slug"] for item in slug_doc["menu"]]
    if len(slugs) != len(chapters):
        raise Step3Error(f"Chapter count mismatch: slugs={len(slugs)} != menu={len(chapters)}")

    yml_total = 0
    yml_updated = 0
    md_total = 0
    md_updated = 0
    md_unchanged = 0
    md_skipped_empty = 0
    md_no_h1: list[str] = []

    for ch_i, ((en_l1, en_l2_list), ch_slug) in enumerate(zip(chapters, slugs), start=1):
        ch_dir = k_root / f"{ch_i}.{ch_slug}"
        if not windows_long_path(ch_dir).is_dir():
            raise Step3Error(f"Missing chapter directory: {ch_dir}")
        for l_j, en_l2 in enumerate(en_l2_list, start=1):
            stem = f"{ch_slug}-{l_j:03d}"
            yp = ch_dir / f"{stem}.yml"
            mp = ch_dir / f"{stem}.md"
            if windows_long_path(yp).is_file():
                yml_total += 1
                if _sync_lesson_yml(yp, en_l1, en_l2, dry_run=dry_run):
                    yml_updated += 1
            if windows_long_path(mp).is_file():
                md_total += 1
                state = _sync_lesson_md_h1(mp, en_l2, dry_run=dry_run)
                if state == "updated":
                    md_updated += 1
                elif state == "unchanged":
                    md_unchanged += 1
                elif state == "skipped_empty":
                    md_skipped_empty += 1
                elif state == "skipped_no_h1":
                    md_no_h1.append(f"{ch_i}.{ch_slug}/{stem}.md")

    return {
        "module": mod_dir.as_posix(),
        "lang": lang,
        "dry_run": dry_run,
        "yml_total": yml_total,
        "yml_updated": yml_updated,
        "md_total": md_total,
        "md_updated": md_updated,
        "md_unchanged": md_unchanged,
        "md_skipped_empty": md_skipped_empty,
        "md_no_h1_count": len(md_no_h1),
        "md_no_h1_samples": md_no_h1[:10],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--module", help="Path to a single module directory")
    group.add_argument("--all", action="store_true", help="Process all active modules under module/")
    parser.add_argument("--lang", default="en", help="Language folder under content/knowledge/ (default: en)")
    parser.add_argument("--dry-run", action="store_true", help="Validate and preview without writing")
    args = parser.parse_args()

    try:
        targets = discover_active_modules(REPO_ROOT) if args.all else [module_path(args.module)]
        results = [sync_module_lessons(m, lang=args.lang, dry_run=args.dry_run) for m in targets]
        if args.all:
            no_h1_all = [
                (r["module"], s) for r in results for s in r["md_no_h1_samples"]
            ]
            summary = {
                "modules_processed": len(results),
                "dry_run": args.dry_run,
                "yml_total": sum(r["yml_total"] for r in results),
                "yml_updated": sum(r["yml_updated"] for r in results),
                "md_total": sum(r["md_total"] for r in results),
                "md_updated": sum(r["md_updated"] for r in results),
                "md_unchanged": sum(r["md_unchanged"] for r in results),
                "md_skipped_empty": sum(r["md_skipped_empty"] for r in results),
                "md_no_h1_total": sum(r["md_no_h1_count"] for r in results),
                "md_no_h1_samples": no_h1_all[:20],
            }
            print(json.dumps(summary, ensure_ascii=False, indent=2))
        else:
            print(json.dumps(results[0], ensure_ascii=False, indent=2))
        return 0
    except (Step3Error, OSError, UnicodeError, ValueError, KeyError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
