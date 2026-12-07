#!/usr/bin/env python3
"""Shared dual-DB (MySQL default, --db oracle) sync for Quiz, Interview, and CaseStudy.

Reads exported STEP 6 YAML files:
    module/.../content/quiz/<lang>/quiz.yml
    module/.../content/interview/<lang>/interview.yml
    module/.../content/casestudy/<lang>/casestudy.yml

Only existing MODULE rows are eligible. Related knowledge anchors are resolved
against existing MODULE_MENU SECTION rows (FK-backed). Default mode is read-only
(--dry-run); --apply commits one module at a time and never deletes groups, items,
or unselected language translations.
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
import sys
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _module_source_sync import (  # noqa: E402
    DEFAULT_DB, ModuleSource, SyncError, add_db_argument, connect_db,
    discover_sources, exec_many, exec_sql, print_problems,
    read_module_language_index, resolve_dialect, safe_db_error, validate_text,
)


ANSWER_IDS = ("A", "B", "C", "D")
BATCH_SIZE = 100


class StrictLoader(yaml.SafeLoader):
    """Reject duplicate YAML mapping keys."""


def _unique_mapping(loader: StrictLoader, node: yaml.MappingNode) -> dict:
    loader.flatten_mapping(node)
    result: dict[Any, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=True)
        if not isinstance(key, str) or key in result:
            raise SyncError(f"Duplicate/non-string YAML key: {key!r}")
        result[key] = loader.construct_object(value_node, deep=True)
    return result


StrictLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _unique_mapping
)


@dataclass(frozen=True)
class AssessmentSpec:
    kind: str
    root_key: str
    collection_key: str
    group_table: str
    group_lang_table: str
    item_table: str
    item_lang_table: str
    item_fk_col: str
    related_table: str
    option_lang_table: str | None = None


SPECS: dict[str, AssessmentSpec] = {
    "quiz": AssessmentSpec(
        kind="quiz",
        root_key="quiz",
        collection_key="questions",
        group_table="MODULE_QUIZ_GROUP",
        group_lang_table="MODULE_QUIZ_GROUP_LANGUAGE",
        item_table="MODULE_QUIZ",
        item_lang_table="MODULE_QUIZ_LANGUAGE",
        item_fk_col="QUIZ_ID",
        related_table="MODULE_QUIZ_RELATED_MENU",
        option_lang_table="MODULE_QUIZ_OPTION_LANGUAGE",
    ),
    "interview": AssessmentSpec(
        kind="interview",
        root_key="interviewQuestion",
        collection_key="questions",
        group_table="MODULE_INTERVIEW_GROUP",
        group_lang_table="MODULE_INTERVIEW_GROUP_LANG",
        item_table="MODULE_INTERVIEW",
        item_lang_table="MODULE_INTERVIEW_LANGUAGE",
        item_fk_col="INTERVIEW_ID",
        related_table="MODULE_INTERVIEW_RELATED_MENU",
    ),
    "casestudy": AssessmentSpec(
        kind="casestudy",
        root_key="caseStudy",
        collection_key="cases",
        group_table="MODULE_CASESTUDY_GROUP",
        group_lang_table="MODULE_CASESTUDY_GROUP_LANG",
        item_table="MODULE_CASESTUDY",
        item_lang_table="MODULE_CASESTUDY_LANGUAGE",
        item_fk_col="CASESTUDY_ID",
        related_table="MODULE_CASESTUDY_RELATED_MENU",
    ),
}


@dataclass(frozen=True)
class QuizOption:
    option_id: str
    answer_text: str
    explanation: str


@dataclass(frozen=True)
class AssessmentItem:
    item_index: int
    sort_order: int
    anchors: tuple[str, ...]
    # Quiz fields
    correct_answer_id: str | None = None
    question: str | None = None
    options: tuple[QuizOption, ...] = ()
    # Interview / CaseStudy fields
    knowledge: str | None = None
    answer: str | None = None
    # CaseStudy fields
    situation: str | None = None
    resolve: str | None = None


@dataclass(frozen=True)
class AssessmentGroup:
    group_no: int
    sort_order: int
    group_name: str
    items: tuple[AssessmentItem, ...]


@dataclass
class ModuleSnapshot:
    groups: dict[int, tuple[int, int]] = field(default_factory=dict)  # group_no -> (id, sort_order)
    group_names: dict[tuple[int, str], str] = field(default_factory=dict)  # (group_id, lang) -> name
    items: dict[tuple[int, int], tuple[int, int, str | None]] = field(default_factory=dict)  # (group_id, item_index) -> (id, sort_order, correct_answer_id)
    item_langs: dict[tuple[int, str], tuple] = field(default_factory=dict)  # (item_id, lang) -> tuple
    quiz_options: dict[tuple[int, str, str], tuple[str, str]] = field(default_factory=dict)  # (quiz_id, opt_id, lang) -> (text, explanation)
    related: dict[int, list[tuple[int, int]]] = field(default_factory=dict)  # item_id -> [(menu_id, sort_order)]
    section_menus: dict[str, int] = field(default_factory=dict)  # section_slug -> menu_id


def _lob(value: Any) -> str | None:
    if value is None:
        return None
    if hasattr(value, "read"):
        value = value.read()
    return str(value)


def _nonempty_longtext(value: Any, context: str, *, required: bool = True) -> str | None:
    if value is None and not required:
        return None
    if not isinstance(value, str) or "\x00" in value:
        raise SyncError(f"{context}: expected text without NUL")
    if not value.strip():
        if required:
            raise SyncError(f"{context}: must not be blank")
        return None
    return value


def _parse_anchors(raw_related: Any, context: str) -> tuple[str, ...]:
    if raw_related is None:
        return ()
    if not isinstance(raw_related, dict):
        raise SyncError(f"{context}.readmeRelated: expected mapping")
    raw_list = raw_related.get("anchorList")
    if raw_list is None:
        anchor = raw_related.get("anchor")
        if isinstance(anchor, str) and anchor.strip():
            return (anchor.strip(),)
        return ()
    if not isinstance(raw_list, list):
        raise SyncError(f"{context}.readmeRelated.anchorList: expected list")
    seen: set[str] = set()
    result: list[str] = []
    for idx, entry in enumerate(raw_list, 1):
        if not isinstance(entry, str) or not entry.strip() or "\x00" in entry:
            raise SyncError(f"{context}.readmeRelated.anchorList[{idx}]: invalid anchor slug")
        slug = entry.strip()
        if slug not in seen:
            seen.add(slug)
            result.append(slug)
    return tuple(result)


def read_assessment_yaml(kind: str, path: Path) -> tuple[AssessmentGroup, ...]:
    spec = SPECS[kind]
    try:
        raw = path.read_bytes().decode("utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise SyncError(f"Could not read {kind} YAML: {path} ({type(exc).__name__})") from exc
    if "\x00" in raw:
        raise SyncError(f"{path}: contains NUL byte")
    try:
        doc = yaml.load(raw, Loader=StrictLoader)
    except yaml.YAMLError as exc:
        raise SyncError(f"Invalid {kind} YAML: {path} ({type(exc).__name__})") from exc
    if not isinstance(doc, dict) or not isinstance(doc.get(spec.root_key), list):
        raise SyncError(f"{path}: expected '{spec.root_key}' list")

    groups: list[AssessmentGroup] = []
    seen_groups: set[int] = set()
    for g_pos, raw_group in enumerate(doc[spec.root_key], 1):
        g_ctx = f"{path}: group[{g_pos}]"
        if not isinstance(raw_group, dict):
            raise SyncError(f"{g_ctx}: expected mapping")
        group_no = raw_group.get("groupID")
        if type(group_no) is not int or group_no < 1:
            raise SyncError(f"{g_ctx}.groupID: expected positive integer")
        if group_no in seen_groups:
            raise SyncError(f"{g_ctx}: duplicate groupID {group_no}")
        seen_groups.add(group_no)
        group_name = validate_text(raw_group.get("groupName"), limit=300, context=f"{g_ctx}.groupName")
        assert group_name is not None
        raw_items = raw_group.get(spec.collection_key)
        if not isinstance(raw_items, list) or not raw_items:
            raise SyncError(f"{g_ctx}.{spec.collection_key}: expected non-empty list")

        items: list[AssessmentItem] = []
        seen_indices: set[int] = set()
        for i_pos, raw_item in enumerate(raw_items):
            i_ctx = f"{g_ctx}.{spec.collection_key}[{i_pos}]"
            if not isinstance(raw_item, dict):
                raise SyncError(f"{i_ctx}: expected mapping")
            item_index = raw_item.get("index", i_pos)
            if type(item_index) is not int or item_index < 0:
                raise SyncError(f"{i_ctx}.index: expected non-negative integer")
            if item_index in seen_indices:
                raise SyncError(f"{i_ctx}: duplicate index {item_index}")
            seen_indices.add(item_index)
            anchors = _parse_anchors(raw_item.get("readmeRelated"), i_ctx)

            if kind == "quiz":
                question = _nonempty_longtext(raw_item.get("question"), f"{i_ctx}.question")
                correct = raw_item.get("correctAnswerId")
                if not isinstance(correct, str) or correct.strip() not in ANSWER_IDS:
                    raise SyncError(f"{i_ctx}.correctAnswerId: expected A, B, C, or D")
                raw_answers = raw_item.get("answers")
                if not isinstance(raw_answers, list) or len(raw_answers) != 4:
                    raise SyncError(f"{i_ctx}.answers: expected exactly 4 answers")
                opts_by_id: dict[str, QuizOption] = {}
                for opt_idx, raw_opt in enumerate(raw_answers, 1):
                    o_ctx = f"{i_ctx}.answers[{opt_idx}]"
                    if not isinstance(raw_opt, dict):
                        raise SyncError(f"{o_ctx}: expected mapping")
                    opt_id = raw_opt.get("id")
                    if not isinstance(opt_id, str) or opt_id.strip() not in ANSWER_IDS:
                        raise SyncError(f"{o_ctx}.id: expected A, B, C, or D")
                    opt_id = opt_id.strip()
                    if opt_id in opts_by_id:
                        raise SyncError(f"{o_ctx}: duplicate answer id {opt_id}")
                    ans_text = _nonempty_longtext(raw_opt.get("answer"), f"{o_ctx}.answer")
                    expl_text = _nonempty_longtext(raw_opt.get("explanation"), f"{o_ctx}.explanation")
                    assert ans_text is not None and expl_text is not None
                    opts_by_id[opt_id] = QuizOption(opt_id, ans_text, expl_text)
                if set(opts_by_id) != set(ANSWER_IDS):
                    raise SyncError(f"{i_ctx}.answers: must contain A, B, C, and D")
                items.append(AssessmentItem(
                    item_index=item_index,
                    sort_order=i_pos,
                    anchors=anchors,
                    correct_answer_id=correct.strip(),
                    question=question,
                    options=tuple(opts_by_id[oid] for oid in ANSWER_IDS),
                ))
            elif kind == "interview":
                question = _nonempty_longtext(raw_item.get("question"), f"{i_ctx}.question")
                knowledge = _nonempty_longtext(
                    raw_item.get("knowledge"), f"{i_ctx}.knowledge", required=False
                )
                answer = _nonempty_longtext(raw_item.get("answer"), f"{i_ctx}.answer")
                items.append(AssessmentItem(
                    item_index=item_index,
                    sort_order=i_pos,
                    anchors=anchors,
                    question=question,
                    knowledge=knowledge,
                    answer=answer,
                ))
            else:
                situation = _nonempty_longtext(raw_item.get("situation"), f"{i_ctx}.situation")
                resolve = _nonempty_longtext(raw_item.get("resolve"), f"{i_ctx}.resolve")
                knowledge = _nonempty_longtext(raw_item.get("knowledge"), f"{i_ctx}.knowledge")
                raw_answer = raw_item.get("answer")
                if raw_answer is None:
                    raw_answer = raw_item.get("code")
                answer = _nonempty_longtext(raw_answer, f"{i_ctx}.answer")
                items.append(AssessmentItem(
                    item_index=item_index,
                    sort_order=i_pos,
                    anchors=anchors,
                    situation=situation,
                    resolve=resolve,
                    knowledge=knowledge,
                    answer=answer,
                ))

        groups.append(AssessmentGroup(
            group_no=group_no,
            sort_order=g_pos - 1,
            group_name=group_name,
            items=tuple(items),
        ))
    return tuple(groups)


def read_module_snapshot(
    kind: str, connection: Any, prefix: str, module_id: int, *, dialect: str = "oracle",
) -> ModuleSnapshot:
    spec = SPECS[kind]
    snap = ModuleSnapshot()
    with connection.cursor() as cursor:
        exec_sql(
            cursor,
            f"SELECT ID, GROUP_NO, SORT_ORDER FROM {prefix}{spec.group_table} "
            "WHERE MODULE_ID = :module_id",
            {"module_id": module_id},
            dialect=dialect,
        )
        for gid, group_no, sort_order in cursor.fetchall():
            snap.groups[int(group_no)] = (int(gid), int(sort_order))

        exec_sql(
            cursor,
            f"SELECT gl.GROUP_ID, gl.LANGUAGE_CODE, gl.GROUP_NAME "
            f"FROM {prefix}{spec.group_lang_table} gl "
            f"JOIN {prefix}{spec.group_table} g ON g.ID = gl.GROUP_ID "
            "WHERE g.MODULE_ID = :module_id",
            {"module_id": module_id},
            dialect=dialect,
        )
        for gid, lang, gname in cursor.fetchall():
            snap.group_names[(int(gid), lang)] = gname

        if kind == "quiz":
            exec_sql(
                cursor,
                f"SELECT i.ID, i.GROUP_ID, i.ITEM_INDEX, i.SORT_ORDER, i.CORRECT_ANSWER_ID "
                f"FROM {prefix}{spec.item_table} i "
                f"JOIN {prefix}{spec.group_table} g ON g.ID = i.GROUP_ID "
                "WHERE g.MODULE_ID = :module_id",
                {"module_id": module_id},
                dialect=dialect,
            )
            for iid, gid, idx, sort_order, correct_id in cursor.fetchall():
                snap.items[(int(gid), int(idx))] = (int(iid), int(sort_order), correct_id)

            exec_sql(
                cursor,
                f"SELECT il.QUIZ_ID, il.LANGUAGE_CODE, il.QUESTION "
                f"FROM {prefix}{spec.item_lang_table} il "
                f"JOIN {prefix}{spec.item_table} i ON i.ID = il.QUIZ_ID "
                f"JOIN {prefix}{spec.group_table} g ON g.ID = i.GROUP_ID "
                "WHERE g.MODULE_ID = :module_id",
                {"module_id": module_id},
                dialect=dialect,
            )
            for iid, lang, question in cursor:
                snap.item_langs[(int(iid), lang)] = (_lob(question),)

            assert spec.option_lang_table is not None
            exec_sql(
                cursor,
                f"SELECT ol.QUIZ_ID, ol.OPTION_ID, ol.LANGUAGE_CODE, ol.ANSWER_TEXT, ol.EXPLANATION "
                f"FROM {prefix}{spec.option_lang_table} ol "
                f"JOIN {prefix}{spec.item_table} i ON i.ID = ol.QUIZ_ID "
                f"JOIN {prefix}{spec.group_table} g ON g.ID = i.GROUP_ID "
                "WHERE g.MODULE_ID = :module_id",
                {"module_id": module_id},
                dialect=dialect,
            )
            for iid, oid, lang, ans_text, expl in cursor:
                snap.quiz_options[(int(iid), oid, lang)] = (_lob(ans_text) or "", _lob(expl) or "")
        elif kind == "interview":
            exec_sql(
                cursor,
                f"SELECT i.ID, i.GROUP_ID, i.ITEM_INDEX, i.SORT_ORDER "
                f"FROM {prefix}{spec.item_table} i "
                f"JOIN {prefix}{spec.group_table} g ON g.ID = i.GROUP_ID "
                "WHERE g.MODULE_ID = :module_id",
                {"module_id": module_id},
                dialect=dialect,
            )
            for iid, gid, idx, sort_order in cursor.fetchall():
                snap.items[(int(gid), int(idx))] = (int(iid), int(sort_order), None)

            exec_sql(
                cursor,
                f"SELECT il.INTERVIEW_ID, il.LANGUAGE_CODE, il.QUESTION, il.KNOWLEDGE, il.ANSWER "
                f"FROM {prefix}{spec.item_lang_table} il "
                f"JOIN {prefix}{spec.item_table} i ON i.ID = il.INTERVIEW_ID "
                f"JOIN {prefix}{spec.group_table} g ON g.ID = i.GROUP_ID "
                "WHERE g.MODULE_ID = :module_id",
                {"module_id": module_id},
                dialect=dialect,
            )
            for iid, lang, question, knowledge, answer in cursor:
                snap.item_langs[(int(iid), lang)] = (_lob(question), _lob(knowledge), _lob(answer))
        else:
            exec_sql(
                cursor,
                f"SELECT i.ID, i.GROUP_ID, i.ITEM_INDEX, i.SORT_ORDER "
                f"FROM {prefix}{spec.item_table} i "
                f"JOIN {prefix}{spec.group_table} g ON g.ID = i.GROUP_ID "
                "WHERE g.MODULE_ID = :module_id",
                {"module_id": module_id},
                dialect=dialect,
            )
            for iid, gid, idx, sort_order in cursor.fetchall():
                snap.items[(int(gid), int(idx))] = (int(iid), int(sort_order), None)

            exec_sql(
                cursor,
                f"SELECT il.CASESTUDY_ID, il.LANGUAGE_CODE, il.SITUATION, il.RESOLVE, il.KNOWLEDGE, il.ANSWER "
                f"FROM {prefix}{spec.item_lang_table} il "
                f"JOIN {prefix}{spec.item_table} i ON i.ID = il.CASESTUDY_ID "
                f"JOIN {prefix}{spec.group_table} g ON g.ID = i.GROUP_ID "
                "WHERE g.MODULE_ID = :module_id",
                {"module_id": module_id},
                dialect=dialect,
            )
            for iid, lang, situation, resolve, knowledge, answer in cursor:
                snap.item_langs[(int(iid), lang)] = (
                    _lob(situation), _lob(resolve), _lob(knowledge), _lob(answer)
                )

        exec_sql(
            cursor,
            f"SELECT r.{spec.item_fk_col}, r.MENU_ID, r.SORT_ORDER "
            f"FROM {prefix}{spec.related_table} r "
            f"JOIN {prefix}{spec.item_table} i ON i.ID = r.{spec.item_fk_col} "
            f"JOIN {prefix}{spec.group_table} g ON g.ID = i.GROUP_ID "
            "WHERE g.MODULE_ID = :module_id "
            f"ORDER BY r.{spec.item_fk_col}, r.SORT_ORDER, r.MENU_ID",
            {"module_id": module_id},
            dialect=dialect,
        )
        for iid, menu_id, sort_order in cursor.fetchall():
            snap.related.setdefault(int(iid), []).append((int(menu_id), int(sort_order)))

        exec_sql(
            cursor,
            f"SELECT section.ID, section.SLUG "
            f"FROM {prefix}MODULE_MENU section "
            f"JOIN {prefix}MODULE_MENU chapter ON chapter.ID = section.MENU_PARENT_ID "
            "WHERE chapter.MODULE_ID = :module_id "
            "  AND chapter.NODE_TYPE = 'CHAPTER' "
            "  AND section.NODE_TYPE = 'SECTION'",
            {"module_id": module_id},
            dialect=dialect,
        )
        duplicates: set[str] = set()
        for menu_id, slug in cursor.fetchall():
            if slug in snap.section_menus:
                duplicates.add(slug)
            else:
                snap.section_menus[slug] = int(menu_id)
        for slug in duplicates:
            snap.section_menus.pop(slug, None)
    return snap


def _resolve_anchors(
    anchors: tuple[str, ...], section_menus: dict[str, int], context: str,
) -> list[tuple[int, int]]:
    resolved: list[tuple[int, int]] = []
    missing: list[str] = []
    for order, slug in enumerate(anchors):
        menu_id = section_menus.get(slug)
        if menu_id is None:
            missing.append(slug)
        else:
            resolved.append((menu_id, order))
    if missing:
        sample = ", ".join(missing[:5])
        raise SyncError(
            f"{context}: anchor slug(s) not found in MODULE_MENU ({sample}); "
            "sync Knowledge Menu for this module first"
        )
    return resolved


def _item_lang_tuple(kind: str, item: AssessmentItem) -> tuple:
    if kind == "quiz":
        return (item.question,)
    if kind == "interview":
        return (item.question, item.knowledge, item.answer)
    return (item.situation, item.resolve, item.knowledge, item.answer)


def plan_module(
    kind: str,
    groups: tuple[AssessmentGroup, ...],
    lang: str,
    snapshot: ModuleSnapshot,
    service_name: str,
) -> Counter[str]:
    counts: Counter[str] = Counter()
    for group in groups:
        counts["groups"] += 1
        existing_group = snapshot.groups.get(group.group_no)
        if existing_group is None:
            counts["group_insert"] += 1
            counts["group_lang_insert"] += 1
            group_id = None
        else:
            group_id, old_order = existing_group
            counts["group_update" if old_order != group.sort_order else "group_unchanged"] += 1
            old_name = snapshot.group_names.get((group_id, lang))
            if old_name is None:
                counts["group_lang_insert"] += 1
            elif old_name != group.group_name:
                counts["group_lang_update"] += 1
            else:
                counts["group_lang_unchanged"] += 1

        for item in group.items:
            counts["items"] += 1
            ctx = f"{service_name} {kind}[group={group.group_no},index={item.item_index}]"
            desired_related = _resolve_anchors(item.anchors, snapshot.section_menus, ctx)
            existing_item = snapshot.items.get((group_id, item.item_index)) if group_id is not None else None
            if existing_item is None:
                counts["item_insert"] += 1
                counts["item_lang_insert"] += 1
                if kind == "quiz":
                    counts["option_insert"] += 4
                counts["related_insert"] += len(desired_related)
                continue

            item_id, old_order, old_correct = existing_item
            item_changed = old_order != item.sort_order or (
                kind == "quiz" and old_correct != item.correct_answer_id
            )
            counts["item_update" if item_changed else "item_unchanged"] += 1

            old_lang = snapshot.item_langs.get((item_id, lang))
            incoming_lang = _item_lang_tuple(kind, item)
            if old_lang is None:
                counts["item_lang_insert"] += 1
            elif old_lang != incoming_lang:
                counts["item_lang_update"] += 1
            else:
                counts["item_lang_unchanged"] += 1

            if kind == "quiz":
                for opt in item.options:
                    old_opt = snapshot.quiz_options.get((item_id, opt.option_id, lang))
                    if old_opt is None:
                        counts["option_insert"] += 1
                    elif old_opt != (opt.answer_text, opt.explanation):
                        counts["option_update"] += 1
                    else:
                        counts["option_unchanged"] += 1

            old_related = snapshot.related.get(item_id, [])
            if old_related != desired_related:
                old_map = dict(old_related)
                new_map = dict(desired_related)
                counts["related_insert"] += sum(1 for m in new_map if m not in old_map)
                counts["related_update"] += sum(
                    1 for m, o in new_map.items() if m in old_map and old_map[m] != o
                )
                counts["related_delete"] += sum(1 for m in old_map if m not in new_map)
            else:
                counts["related_unchanged"] += len(desired_related)
    return counts


def _batch_exec(
    cursor: Any, sql: str, rows: list[dict[str, Any]], *, dialect: str,
    input_sizes: dict[str, Any] | None = None,
) -> None:
    for start in range(0, len(rows), BATCH_SIZE):
        chunk = rows[start:start + BATCH_SIZE]
        exec_many(cursor, sql, chunk, dialect=dialect, input_sizes=input_sizes)


def apply_module(
    kind: str,
    driver: Any,
    connection: Any,
    prefix: str,
    module_id: int,
    service_name: str,
    groups: tuple[AssessmentGroup, ...],
    lang: str,
    *,
    dialect: str | None = None,
) -> Counter[str]:
    spec = SPECS[kind]
    active_dialect = resolve_dialect(dialect, connection=connection, driver=driver)
    clob_type = None if active_dialect == "mysql" else getattr(driver, "DB_TYPE_CLOB", None)

    with connection.cursor() as cursor:
        exec_sql(
            cursor,
            f"SELECT ID FROM {prefix}MODULE WHERE ID = :module_id FOR UPDATE",
            {"module_id": module_id},
            dialect=active_dialect,
        )
        if cursor.fetchone() is None:
            raise SyncError(f"{active_dialect.upper()} MODULE.ID={module_id} disappeared before sync")

        snapshot = read_module_snapshot(kind, connection, prefix, module_id, dialect=active_dialect)
        counts = plan_module(kind, groups, lang, snapshot, service_name)

        # 1. Groups
        group_inserts = [
            {"module_id": module_id, "group_no": g.group_no, "sort_order": g.sort_order}
            for g in groups if g.group_no not in snapshot.groups
        ]
        if group_inserts:
            _batch_exec(
                cursor,
                f"INSERT INTO {prefix}{spec.group_table} (MODULE_ID, GROUP_NO, SORT_ORDER, IS_ACTIVE) "
                "VALUES (:module_id, :group_no, :sort_order, 1)",
                group_inserts,
                dialect=active_dialect,
            )
            exec_sql(
                cursor,
                f"SELECT ID, GROUP_NO, SORT_ORDER FROM {prefix}{spec.group_table} "
                "WHERE MODULE_ID = :module_id",
                {"module_id": module_id},
                dialect=active_dialect,
            )
            for gid, group_no, sort_order in cursor.fetchall():
                snapshot.groups[int(group_no)] = (int(gid), int(sort_order))

        group_updates = [
            {"sort_order": g.sort_order, "group_id": snapshot.groups[g.group_no][0]}
            for g in groups if snapshot.groups[g.group_no][1] != g.sort_order
        ]
        if group_updates:
            _batch_exec(
                cursor,
                f"UPDATE {prefix}{spec.group_table} SET SORT_ORDER = :sort_order "
                "WHERE ID = :group_id",
                group_updates,
                dialect=active_dialect,
            )

        # 2. Group translations
        gl_inserts: list[dict[str, Any]] = []
        gl_updates: list[dict[str, Any]] = []
        for g in groups:
            gid = snapshot.groups[g.group_no][0]
            old_name = snapshot.group_names.get((gid, lang))
            row = {"group_id": gid, "lang": lang, "group_name": g.group_name}
            if old_name is None:
                gl_inserts.append(row)
            elif old_name != g.group_name:
                gl_updates.append(row)
        if gl_inserts:
            _batch_exec(
                cursor,
                f"INSERT INTO {prefix}{spec.group_lang_table} (GROUP_ID, LANGUAGE_CODE, GROUP_NAME) "
                "VALUES (:group_id, :lang, :group_name)",
                gl_inserts,
                dialect=active_dialect,
            )
        if gl_updates:
            _batch_exec(
                cursor,
                f"UPDATE {prefix}{spec.group_lang_table} SET GROUP_NAME = :group_name "
                "WHERE GROUP_ID = :group_id AND LANGUAGE_CODE = :lang",
                gl_updates,
                dialect=active_dialect,
            )

        # 3. Items
        item_inserts: list[dict[str, Any]] = []
        item_updates: list[dict[str, Any]] = []
        for g in groups:
            gid = snapshot.groups[g.group_no][0]
            for item in g.items:
                existing = snapshot.items.get((gid, item.item_index))
                if existing is None:
                    row = {"group_id": gid, "item_index": item.item_index, "sort_order": item.sort_order}
                    if kind == "quiz":
                        row["correct_answer_id"] = item.correct_answer_id
                    item_inserts.append(row)
                else:
                    iid, old_order, old_correct = existing
                    if old_order != item.sort_order or (kind == "quiz" and old_correct != item.correct_answer_id):
                        row = {"item_id": iid, "sort_order": item.sort_order}
                        if kind == "quiz":
                            row["correct_answer_id"] = item.correct_answer_id
                        item_updates.append(row)

        if item_inserts:
            if kind == "quiz":
                _batch_exec(
                    cursor,
                    f"INSERT INTO {prefix}{spec.item_table} "
                    "(GROUP_ID, ITEM_INDEX, CORRECT_ANSWER_ID, SORT_ORDER, IS_ACTIVE) "
                    "VALUES (:group_id, :item_index, :correct_answer_id, :sort_order, 1)",
                    item_inserts,
                    dialect=active_dialect,
                )
                exec_sql(
                    cursor,
                    f"SELECT i.ID, i.GROUP_ID, i.ITEM_INDEX, i.SORT_ORDER, i.CORRECT_ANSWER_ID "
                    f"FROM {prefix}{spec.item_table} i "
                    f"JOIN {prefix}{spec.group_table} g ON g.ID = i.GROUP_ID "
                    "WHERE g.MODULE_ID = :module_id",
                    {"module_id": module_id},
                    dialect=active_dialect,
                )
                for iid, gid, idx, sort_order, correct_id in cursor.fetchall():
                    snapshot.items[(int(gid), int(idx))] = (int(iid), int(sort_order), correct_id)
            else:
                _batch_exec(
                    cursor,
                    f"INSERT INTO {prefix}{spec.item_table} "
                    "(GROUP_ID, ITEM_INDEX, SORT_ORDER, IS_ACTIVE) "
                    "VALUES (:group_id, :item_index, :sort_order, 1)",
                    item_inserts,
                    dialect=active_dialect,
                )
                exec_sql(
                    cursor,
                    f"SELECT i.ID, i.GROUP_ID, i.ITEM_INDEX, i.SORT_ORDER "
                    f"FROM {prefix}{spec.item_table} i "
                    f"JOIN {prefix}{spec.group_table} g ON g.ID = i.GROUP_ID "
                    "WHERE g.MODULE_ID = :module_id",
                    {"module_id": module_id},
                    dialect=active_dialect,
                )
                for iid, gid, idx, sort_order in cursor.fetchall():
                    snapshot.items[(int(gid), int(idx))] = (int(iid), int(sort_order), None)

        if item_updates:
            if kind == "quiz":
                _batch_exec(
                    cursor,
                    f"UPDATE {prefix}{spec.item_table} "
                    "SET SORT_ORDER = :sort_order, CORRECT_ANSWER_ID = :correct_answer_id "
                    "WHERE ID = :item_id",
                    item_updates,
                    dialect=active_dialect,
                )
            else:
                _batch_exec(
                    cursor,
                    f"UPDATE {prefix}{spec.item_table} SET SORT_ORDER = :sort_order "
                    "WHERE ID = :item_id",
                    item_updates,
                    dialect=active_dialect,
                )

        # 4. Item translations (+ quiz options)
        il_inserts: list[dict[str, Any]] = []
        il_updates: list[dict[str, Any]] = []
        opt_inserts: list[dict[str, Any]] = []
        opt_updates: list[dict[str, Any]] = []
        rel_inserts: list[dict[str, Any]] = []
        rel_updates: list[dict[str, Any]] = []
        rel_deletes: list[dict[str, Any]] = []

        for g in groups:
            gid = snapshot.groups[g.group_no][0]
            for item in g.items:
                iid = snapshot.items[(gid, item.item_index)][0]
                old_lang = snapshot.item_langs.get((iid, lang))
                incoming_lang = _item_lang_tuple(kind, item)
                if old_lang != incoming_lang:
                    if kind == "quiz":
                        row = {"item_id": iid, "lang": lang, "question": item.question}
                    elif kind == "interview":
                        row = {
                            "item_id": iid, "lang": lang,
                            "question": item.question, "knowledge": item.knowledge, "answer": item.answer,
                        }
                    else:
                        row = {
                            "item_id": iid, "lang": lang,
                            "situation": item.situation, "resolve": item.resolve,
                            "knowledge": item.knowledge, "answer": item.answer,
                        }
                    (il_inserts if old_lang is None else il_updates).append(row)

                if kind == "quiz":
                    for opt in item.options:
                        old_opt = snapshot.quiz_options.get((iid, opt.option_id, lang))
                        if old_opt != (opt.answer_text, opt.explanation):
                            orow = {
                                "item_id": iid, "option_id": opt.option_id, "lang": lang,
                                "answer_text": opt.answer_text, "explanation": opt.explanation,
                            }
                            (opt_inserts if old_opt is None else opt_updates).append(orow)

                ctx = f"{service_name} {kind}[group={g.group_no},index={item.item_index}]"
                desired_related = _resolve_anchors(item.anchors, snapshot.section_menus, ctx)
                old_map = dict(snapshot.related.get(iid, []))
                new_map = dict(desired_related)
                for menu_id, order in desired_related:
                    if menu_id not in old_map:
                        rel_inserts.append({"item_id": iid, "menu_id": menu_id, "sort_order": order})
                    elif old_map[menu_id] != order:
                        rel_updates.append({"item_id": iid, "menu_id": menu_id, "sort_order": order})
                for menu_id in old_map:
                    if menu_id not in new_map:
                        rel_deletes.append({"item_id": iid, "menu_id": menu_id})

        if kind == "quiz":
            clob_sizes = {"question": clob_type} if clob_type is not None else None
            if il_inserts:
                _batch_exec(
                    cursor,
                    f"INSERT INTO {prefix}{spec.item_lang_table} (QUIZ_ID, LANGUAGE_CODE, QUESTION) "
                    "VALUES (:item_id, :lang, :question)",
                    il_inserts, dialect=active_dialect, input_sizes=clob_sizes,
                )
            if il_updates:
                _batch_exec(
                    cursor,
                    f"UPDATE {prefix}{spec.item_lang_table} SET QUESTION = :question "
                    "WHERE QUIZ_ID = :item_id AND LANGUAGE_CODE = :lang",
                    il_updates, dialect=active_dialect, input_sizes=clob_sizes,
                )
            opt_sizes = (
                {"answer_text": clob_type, "explanation": clob_type}
                if clob_type is not None else None
            )
            assert spec.option_lang_table is not None
            if opt_inserts:
                _batch_exec(
                    cursor,
                    f"INSERT INTO {prefix}{spec.option_lang_table} "
                    "(QUIZ_ID, OPTION_ID, LANGUAGE_CODE, ANSWER_TEXT, EXPLANATION) "
                    "VALUES (:item_id, :option_id, :lang, :answer_text, :explanation)",
                    opt_inserts, dialect=active_dialect, input_sizes=opt_sizes,
                )
            if opt_updates:
                _batch_exec(
                    cursor,
                    f"UPDATE {prefix}{spec.option_lang_table} "
                    "SET ANSWER_TEXT = :answer_text, EXPLANATION = :explanation "
                    "WHERE QUIZ_ID = :item_id AND OPTION_ID = :option_id AND LANGUAGE_CODE = :lang",
                    opt_updates, dialect=active_dialect, input_sizes=opt_sizes,
                )
        elif kind == "interview":
            clob_sizes = (
                {"question": clob_type, "knowledge": clob_type, "answer": clob_type}
                if clob_type is not None else None
            )
            if il_inserts:
                _batch_exec(
                    cursor,
                    f"INSERT INTO {prefix}{spec.item_lang_table} "
                    "(INTERVIEW_ID, LANGUAGE_CODE, QUESTION, KNOWLEDGE, ANSWER) "
                    "VALUES (:item_id, :lang, :question, :knowledge, :answer)",
                    il_inserts, dialect=active_dialect, input_sizes=clob_sizes,
                )
            if il_updates:
                _batch_exec(
                    cursor,
                    f"UPDATE {prefix}{spec.item_lang_table} "
                    "SET QUESTION = :question, KNOWLEDGE = :knowledge, ANSWER = :answer "
                    "WHERE INTERVIEW_ID = :item_id AND LANGUAGE_CODE = :lang",
                    il_updates, dialect=active_dialect, input_sizes=clob_sizes,
                )
        else:
            clob_sizes = (
                {"situation": clob_type, "resolve": clob_type,
                 "knowledge": clob_type, "answer": clob_type}
                if clob_type is not None else None
            )
            if il_inserts:
                _batch_exec(
                    cursor,
                    f"INSERT INTO {prefix}{spec.item_lang_table} "
                    "(CASESTUDY_ID, LANGUAGE_CODE, SITUATION, RESOLVE, KNOWLEDGE, ANSWER) "
                    "VALUES (:item_id, :lang, :situation, :resolve, :knowledge, :answer)",
                    il_inserts, dialect=active_dialect, input_sizes=clob_sizes,
                )
            if il_updates:
                _batch_exec(
                    cursor,
                    f"UPDATE {prefix}{spec.item_lang_table} "
                    "SET SITUATION = :situation, RESOLVE = :resolve, "
                    "    KNOWLEDGE = :knowledge, ANSWER = :answer "
                    "WHERE CASESTUDY_ID = :item_id AND LANGUAGE_CODE = :lang",
                    il_updates, dialect=active_dialect, input_sizes=clob_sizes,
                )

        # 5. Related menu links (FK-backed to MODULE_MENU SECTION nodes)
        if rel_deletes:
            _batch_exec(
                cursor,
                f"DELETE FROM {prefix}{spec.related_table} "
                f"WHERE {spec.item_fk_col} = :item_id AND MENU_ID = :menu_id",
                rel_deletes, dialect=active_dialect,
            )
        if rel_inserts:
            _batch_exec(
                cursor,
                f"INSERT INTO {prefix}{spec.related_table} "
                f"({spec.item_fk_col}, MENU_ID, MENU_NODE_TYPE, SORT_ORDER) "
                "VALUES (:item_id, :menu_id, 'SECTION', :sort_order)",
                rel_inserts, dialect=active_dialect,
            )
        if rel_updates:
            _batch_exec(
                cursor,
                f"UPDATE {prefix}{spec.related_table} SET SORT_ORDER = :sort_order "
                f"WHERE {spec.item_fk_col} = :item_id AND MENU_ID = :menu_id",
                rel_updates, dialect=active_dialect,
            )
    connection.commit()
    return counts


def _has_changes(counts: Counter[str]) -> bool:
    return any(counts[k] for k in (
        "group_insert", "group_update", "group_lang_insert", "group_lang_update",
        "item_insert", "item_update", "item_lang_insert", "item_lang_update",
        "option_insert", "option_update",
        "related_insert", "related_update", "related_delete",
    ))


def run(kind: str, args: argparse.Namespace, *, single: bool) -> int:
    sources, missing, source_errors = discover_sources(
        args.lang, data_dir=kind, filename=f"{kind}.yml",
        module_arg=args.module if single else None,
    )
    errors = list(source_errors)
    parsed_sources: list[tuple[ModuleSource, tuple[AssessmentGroup, ...]]] = []
    empty = 0
    for source in sources:
        try:
            groups = read_assessment_yaml(kind, source.data_path)
            if not groups:
                empty += 1
                continue
            parsed_sources.append((source, groups))
        except SyncError as exc:
            errors.append(str(exc))

    if args.offline:
        total_groups = sum(len(g) for _, g in parsed_sources)
        total_items = sum(len(gr.items) for _, g in parsed_sources for gr in g)
        print(f"MODE=OFFLINE ENTITY={kind.upper()} LANG={args.lang}")
        print(
            f"MODULES sources={len(sources)} valid={len(parsed_sources)} "
            f"skipped_no_file={missing} skipped_empty={empty} failed={len(errors)}"
        )
        print(f"{kind.upper()} groups={total_groups} items={total_items}")
        print_problems(errors=errors, unmatched=[], entity=kind.upper())
        return 1 if errors else 0

    db = getattr(args, "db", DEFAULT_DB)
    driver, connection, prefix = connect_db(db)
    try:
        modules, languages = read_module_language_index(connection, prefix)
        if args.lang not in languages:
            raise SyncError(f"Language {args.lang!r} is not present in {db.upper()} LANGUAGE")

        unmatched: list[str] = []
        totals: Counter[str] = Counter()
        committed = 0
        unchanged_modules = 0
        matched = 0

        for source, groups in parsed_sources:
            module_id = modules.get(source.service_name)
            if module_id is None:
                unmatched.append(source.service_name)
                continue
            matched += 1
            try:
                if args.apply:
                    diff = apply_module(
                        kind, driver, connection, prefix, module_id,
                        source.service_name, groups, args.lang, dialect=db,
                    )
                    if _has_changes(diff):
                        committed += 1
                    else:
                        unchanged_modules += 1
                else:
                    snapshot = read_module_snapshot(
                        kind, connection, prefix, module_id, dialect=db
                    )
                    diff = plan_module(kind, groups, args.lang, snapshot, source.service_name)
                    if not _has_changes(diff):
                        unchanged_modules += 1
                totals.update(diff)
            except Exception as exc:
                connection.rollback()
                errors.append(
                    f"{source.service_name}: "
                    + (str(exc) if isinstance(exc, SyncError) else safe_db_error(exc))
                )

        if not args.apply:
            connection.rollback()

        print(f"DB={db.upper()} MODE={'APPLY' if args.apply else 'DRY_RUN'} ENTITY={kind.upper()} LANG={args.lang}")
        print(
            f"MODULES sources={len(sources)} matched={matched} "
            f"skipped_not_in_db={len(unmatched)} skipped_no_file={missing} "
            f"skipped_empty={empty} committed={committed} "
            f"unchanged={unchanged_modules} failed={len(errors)}"
        )
        print(
            f"GROUPS total={totals['groups']} insert={totals['group_insert']} "
            f"update={totals['group_update']} unchanged={totals['group_unchanged']} "
            f"lang_insert={totals['group_lang_insert']} lang_update={totals['group_lang_update']}"
        )
        print(
            f"ITEMS total={totals['items']} insert={totals['item_insert']} "
            f"update={totals['item_update']} unchanged={totals['item_unchanged']} "
            f"lang_insert={totals['item_lang_insert']} lang_update={totals['item_lang_update']}"
        )
        if kind == "quiz":
            print(
                f"OPTIONS insert={totals['option_insert']} "
                f"update={totals['option_update']} unchanged={totals['option_unchanged']}"
            )
        print(
            f"RELATED_MENU insert={totals['related_insert']} "
            f"update={totals['related_update']} delete={totals['related_delete']} "
            f"unchanged={totals['related_unchanged']}"
        )
        print_problems(errors=errors, unmatched=unmatched, entity=kind.upper())
        return 1 if errors else 0
    finally:
        connection.close()


def entrypoint(kind: str, *, single: bool) -> int:
    parser = argparse.ArgumentParser(
        description=f"Sync {kind}.yml to existing MODULE rows (MySQL default, --db oracle supported)."
    )
    if single:
        parser.add_argument(
            "--module", required=True,
            help="Repository-relative module path, e.g. module/infrastructure/devops/delivery-automation/ci-cd/jenkins",
        )
    parser.add_argument("--lang", default="vi", help="Language code (default vi)")
    add_db_argument(parser)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Preview only (default)")
    mode.add_argument("--offline", action="store_true", help="Validate YAML source only; no DB connection")
    mode.add_argument("--apply", action="store_true", help="Upsert changes into target DB")
    args = parser.parse_args()
    try:
        return run(kind, args, single=single)
    except (SyncError, OSError, ValueError) as exc:
        print(f"BLOCKED: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"BLOCKED: {safe_db_error(exc)}", file=sys.stderr)
        return 1
