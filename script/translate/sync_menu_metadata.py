#!/usr/bin/env python3
"""Sync translated content/knowledge/<lang>/menu.yml titles into
menu-level-1-slug.yml and menu-detail-status.yml without touching any other fields.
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
    read_slugs,
    validate_existing_detail_status,
    windows_long_path,
)


def _format_yaml_scalar(value: str) -> str:
    """Format a single-line YAML string scalar safely using PyYAML."""
    dumped = yaml.safe_dump(
        value,
        allow_unicode=True,
        default_flow_style=False,
        width=10_000,
        line_break="\n",
    )
    lines = dumped.splitlines()
    # PyYAML appends '...' for bare top-level scalars
    if lines and lines[-1] == "...":
        lines = lines[:-1]
    if len(lines) != 1:
        # Fallback to double-quoted single-line scalar if multiline
        return json.dumps(value, ensure_ascii=False)
    return lines[0]


def _mapping_lookup(node: yaml.MappingNode, label: str) -> dict[str, tuple[yaml.Node, yaml.Node]]:
    if not isinstance(node, yaml.MappingNode):
        raise Step3Error(f"Expected YAML mapping at {label}")
    out: dict[str, tuple[yaml.Node, yaml.Node]] = {}
    for k_node, v_node in node.value:
        key = k_node.value
        if key in out:
            raise Step3Error(f"Duplicate YAML key {key!r} at {label}")
        out[key] = (k_node, v_node)
    return out


def _apply_span_replacements(raw: str, replacements: list[tuple[int, int, str]]) -> str:
    """Replace non-overlapping character spans in reverse offset order."""
    if not replacements:
        return raw
    ordered = sorted(replacements, key=lambda r: r[0], reverse=True)
    result = raw
    for start, end, new_text in ordered:
        result = result[:start] + new_text + result[end:]
    return result


def _atomic_write_utf8(path: Path, text: str) -> None:
    lp_path = windows_long_path(path)
    fd, tmp_name = tempfile.mkstemp(dir=str(lp_path.parent), prefix=".tmp_sync_", suffix=".yml")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(text.encode("utf-8"))
        os.replace(tmp_path, lp_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def _sync_slug_file(
    slug_path: Path, chapters: list[tuple[str, list[str]]], *, dry_run: bool
) -> tuple[bool, int]:
    lp_slug = windows_long_path(slug_path)
    raw_bytes = lp_slug.read_bytes()
    has_bom = raw_bytes.startswith(b"\xef\xbb\xbf")
    raw = raw_bytes.decode("utf-8-sig")

    root = yaml.compose(raw, Loader=StrictLoader)
    outer = _mapping_lookup(root, "menu-level-1-slug.yml")
    if set(outer) != {"menu"} or not isinstance(outer["menu"][1], yaml.SequenceNode):
        raise Step3Error(f"Invalid menu-level-1-slug.yml root: {slug_path}")

    seq = outer["menu"][1].value
    if len(seq) != len(chapters):
        raise Step3Error(
            f"Chapter count mismatch in {slug_path}: slug={len(seq)} != menu={len(chapters)}"
        )

    replacements: list[tuple[int, int, str]] = []
    titles_changed = 0
    for i, (item_node, (new_title, _)) in enumerate(zip(seq, chapters)):
        item_map = _mapping_lookup(item_node, f"menu-level-1-slug[{i}]")
        if set(item_map) != {"title", "slug", "index"}:
            raise Step3Error(f"Invalid keys in menu-level-1-slug[{i}]: {sorted(item_map)}")
        _, title_node = item_map["title"]
        current_title = yaml.safe_load(raw[title_node.start_mark.index : title_node.end_mark.index])
        if current_title != new_title:
            replacements.append(
                (title_node.start_mark.index, title_node.end_mark.index, _format_yaml_scalar(new_title))
            )
            titles_changed += 1

    if not replacements:
        # Still validate against read_slugs
        read_slugs(lp_slug, chapters)
        return False, 0

    updated = _apply_span_replacements(raw, replacements)
    # Validate updated YAML before touching disk
    parsed = yaml.load(updated, Loader=StrictLoader)
    if not isinstance(parsed, dict) or len(parsed.get("menu", [])) != len(chapters):
        raise Step3Error(f"Updated menu-level-1-slug.yml failed structure validation: {slug_path}")
    for i, (item, (expected_title, _)) in enumerate(zip(parsed["menu"], chapters)):
        if item["title"] != expected_title or item["index"] != i:
            raise Step3Error(f"Updated menu-level-1-slug.yml mismatch at index {i}: {slug_path}")

    if not dry_run:
        out_text = ("\ufeff" + updated) if has_bom else updated
        _atomic_write_utf8(slug_path, out_text)
        read_slugs(lp_slug, chapters)

    return True, titles_changed


def _sync_detail_file(
    detail_path: Path, chapters: list[tuple[str, list[str]]], slugs: list[str], *, dry_run: bool
) -> tuple[bool, int, int]:
    lp_detail = windows_long_path(detail_path)
    raw_bytes = lp_detail.read_bytes()
    has_bom = raw_bytes.startswith(b"\xef\xbb\xbf")
    raw = raw_bytes.decode("utf-8-sig")

    root = yaml.compose(raw, Loader=StrictLoader)
    outer = _mapping_lookup(root, "menu-detail-status.yml")
    if set(outer) != {"menu"} or not isinstance(outer["menu"][1], yaml.SequenceNode):
        raise Step3Error(f"Invalid menu-detail-status.yml root: {detail_path}")

    ch_nodes = outer["menu"][1].value
    if len(ch_nodes) != len(chapters):
        raise Step3Error(
            f"Chapter count mismatch in {detail_path}: detail={len(ch_nodes)} != menu={len(chapters)}"
        )

    replacements: list[tuple[int, int, str]] = []
    ch_changed = 0
    child_changed = 0

    for i, (ch_node, (new_l1, new_l2_list), expected_slug) in enumerate(
        zip(ch_nodes, chapters, slugs), start=1
    ):
        ch_map = _mapping_lookup(ch_node, f"menu-detail-status chapter {i}")
        if set(ch_map) != {"slug", "title", "childs"}:
            raise Step3Error(f"Invalid chapter keys at chapter {i} in {detail_path}")
        slug_val = ch_map["slug"][1].value
        if slug_val != expected_slug:
            raise Step3Error(
                f"Chapter {i} slug mismatch in {detail_path}: {slug_val!r} != {expected_slug!r}"
            )
        _, ch_title_node = ch_map["title"]
        cur_ch_title = yaml.safe_load(raw[ch_title_node.start_mark.index : ch_title_node.end_mark.index])
        if cur_ch_title != new_l1:
            replacements.append(
                (
                    ch_title_node.start_mark.index,
                    ch_title_node.end_mark.index,
                    _format_yaml_scalar(new_l1),
                )
            )
            ch_changed += 1

        childs_node = ch_map["childs"][1]
        if not isinstance(childs_node, yaml.SequenceNode) or len(childs_node.value) != len(new_l2_list):
            raise Step3Error(
                f"Child count mismatch at chapter {i} in {detail_path}: "
                f"detail={len(childs_node.value) if isinstance(childs_node, yaml.SequenceNode) else 'invalid'} "
                f"!= menu={len(new_l2_list)}"
            )

        for j, (child_node, new_l2) in enumerate(zip(childs_node.value, new_l2_list), start=1):
            c_map = _mapping_lookup(child_node, f"menu-detail-status ch{i} child{j}")
            expected_child_slug = f"{expected_slug}-{j:03d}"
            if c_map["slug"][1].value != expected_child_slug:
                raise Step3Error(
                    f"Child slug mismatch at ch{i} child{j} in {detail_path}: "
                    f"{c_map['slug'][1].value!r} != {expected_child_slug!r}"
                )
            _, c_title_node = c_map["title"]
            cur_c_title = yaml.safe_load(raw[c_title_node.start_mark.index : c_title_node.end_mark.index])
            if cur_c_title != new_l2:
                replacements.append(
                    (
                        c_title_node.start_mark.index,
                        c_title_node.end_mark.index,
                        _format_yaml_scalar(new_l2),
                    )
                )
                child_changed += 1

    expected_detail = {
        "menu": [
            {
                "slug": slug,
                "title": l1,
                "childs": [
                    {"slug": f"{slug}-{j:03d}", "title": l2, "status": ""}
                    for j, l2 in enumerate(l2_list, 1)
                ],
            }
            for (l1, l2_list), slug in zip(chapters, slugs)
        ]
    }

    if not replacements:
        validate_existing_detail_status(lp_detail, expected_detail)
        return False, 0, 0

    updated = _apply_span_replacements(raw, replacements)
    # Validate parsed updated YAML in memory before writing
    parsed = yaml.load(updated, Loader=StrictLoader)
    if not isinstance(parsed, dict) or len(parsed.get("menu", [])) != len(chapters):
        raise Step3Error(f"Updated menu-detail-status.yml failed validation: {detail_path}")

    if not dry_run:
        out_text = ("\ufeff" + updated) if has_bom else updated
        _atomic_write_utf8(detail_path, out_text)
        validate_existing_detail_status(lp_detail, expected_detail)

    return True, ch_changed, child_changed


def sync_module(mod_dir: Path, *, lang: str = "en", dry_run: bool = False) -> dict:
    k_root = knowledge_root(mod_dir, lang)
    menu_path = windows_long_path(k_root / "menu.yml")
    slug_path = k_root / "menu-level-1-slug.yml"
    detail_path = k_root / "menu-detail-status.yml"

    chapters = read_menu(menu_path)
    # Read slugs order (ignoring title mismatch before sync)
    slug_doc = load_yaml_object(windows_long_path(slug_path))
    if set(slug_doc) != {"menu"} or not isinstance(slug_doc["menu"], list):
        raise Step3Error(f"Invalid menu-level-1-slug.yml: {slug_path}")
    slugs = [item["slug"] for item in slug_doc["menu"]]
    if len(slugs) != len(chapters):
        raise Step3Error(f"Slug count {len(slugs)} != chapter count {len(chapters)} in {mod_dir}")

    slug_updated, slug_titles_changed = _sync_slug_file(slug_path, chapters, dry_run=dry_run)
    detail_updated, detail_ch_changed, detail_child_changed = _sync_detail_file(
        detail_path, chapters, slugs, dry_run=dry_run
    )

    return {
        "module": mod_dir.as_posix(),
        "lang": lang,
        "dry_run": dry_run,
        "chapters": len(chapters),
        "lessons": sum(len(l2) for _, l2 in chapters),
        "slug_file_updated": slug_updated,
        "slug_titles_changed": slug_titles_changed,
        "detail_file_updated": detail_updated,
        "detail_chapters_changed": detail_ch_changed,
        "detail_lessons_changed": detail_child_changed,
    }


def discover_active_modules(repo_root: Path) -> list[Path]:
    return sorted(
        {
            p.parent
            for p in (repo_root / "module").rglob("module_activate.json")
            if json.loads(p.read_text(encoding="utf-8-sig")).get("isModule") is True
        }
    )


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
        results = [sync_module(m, lang=args.lang, dry_run=args.dry_run) for m in targets]
        summary = {
            "modules_processed": len(results),
            "dry_run": args.dry_run,
            "slug_files_updated": sum(1 for r in results if r["slug_file_updated"]),
            "detail_files_updated": sum(1 for r in results if r["detail_file_updated"]),
            "total_slug_titles_changed": sum(r["slug_titles_changed"] for r in results),
            "total_detail_chapters_changed": sum(r["detail_chapters_changed"] for r in results),
            "total_detail_lessons_changed": sum(r["detail_lessons_changed"] for r in results),
        }
        print(json.dumps(summary if args.all else results[0], ensure_ascii=False, indent=2))
        return 0
    except (Step3Error, OSError, UnicodeError, ValueError, KeyError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
