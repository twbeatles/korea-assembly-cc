# -*- coding: utf-8 -*-

from __future__ import annotations

from typing import Any, Optional

from core import utils
from core.subtitle_pipeline_impl.history import (
    _normalize_runtime_text,
)
from core.subtitle_pipeline_impl.types import (
    IncrementalExtractResult,
    LARGE_APPEND_MIN,
    MIN_COMPACT_ANCHOR,
    RECENT_DUPLICATE_MIN_LENGTH,
    SUFFIX_LENGTH,
)


def _slice_from_compact_index(text: str, compact_index: int) -> str:
    return utils.clean_text_display(utils.slice_from_compact_index(text, compact_index))

def find_compact_suffix_prefix_overlap(
    history_compact: str,
    raw_compact: str,
    min_overlap: int = MIN_COMPACT_ANCHOR,
) -> int:
    max_overlap = min(len(history_compact), len(raw_compact))
    for length in range(max_overlap, min_overlap - 1, -1):
        if history_compact[-length:] == raw_compact[:length]:
            return length
    return 0

def _extract_from_compact_history(
    normalized_raw: str,
    raw_compact: str,
    compact_history: str,
    settings: Optional[dict[str, Any]] = None,
) -> IncrementalExtractResult:
    """이미 정규화·압축된 값으로 증분을 추출한다 (내부 공용 본체).

    공개 함수들은 raw 정규화·압축과 history 압축을 한 번씩만 수행하고 이
    함수를 호출한다. 분기·반환 의미론은 기존 본체와 바이트 단위로 같다
    (PIPELINE_LOCK.md 글로벌 히스토리 + suffix `rfind` 의미론 유지).
    """
    if not raw_compact:
        return IncrementalExtractResult("", False, True, False, "empty")

    if not compact_history:
        return IncrementalExtractResult(normalized_raw, False, False, False, "no_history")

    if raw_compact == compact_history:
        return IncrementalExtractResult("", True, True, False, "identical_history")

    if (
        len(raw_compact) >= RECENT_DUPLICATE_MIN_LENGTH
        and raw_compact in compact_history
    ):
        return IncrementalExtractResult("", False, True, False, "contained_in_history")

    suffix = compact_history[-SUFFIX_LENGTH:]
    if suffix:
        first_pos = raw_compact.find(suffix)
        last_pos = raw_compact.rfind(suffix)
        if last_pos >= 0:
            compact_start = last_pos + len(suffix)
            text = _slice_from_compact_index(normalized_raw, compact_start)
            predicted_append = max(0, len(raw_compact) - compact_start)
            return IncrementalExtractResult(
                text,
                True,
                not bool(text),
                (
                    first_pos != last_pos
                    and predicted_append > max(LARGE_APPEND_MIN, len(raw_compact) // 3)
                ),
                "suffix" if text else "suffix_duplicate",
            )

    if len(compact_history) >= MIN_COMPACT_ANCHOR:
        history_pos = raw_compact.rfind(compact_history)
        if history_pos >= 0:
            compact_start = history_pos + len(compact_history)
            text = _slice_from_compact_index(normalized_raw, compact_start)
            return IncrementalExtractResult(
                text,
                True,
                not bool(text),
                False,
                "history" if text else "history_duplicate",
            )

    overlap = find_compact_suffix_prefix_overlap(compact_history, raw_compact)
    if overlap > 0:
        text = _slice_from_compact_index(normalized_raw, overlap)
        return IncrementalExtractResult(
            text,
            True,
            not bool(text),
            False,
            "overlap" if text else "overlap_duplicate",
        )

    return IncrementalExtractResult(normalized_raw, False, False, False, "full")

def extract_incremental_text_from_history(
    raw_text: str,
    history_compact: str,
    settings: Optional[dict[str, Any]] = None,
) -> IncrementalExtractResult:
    normalized_raw = _normalize_runtime_text(raw_text, settings)
    raw_compact = utils.compact_subtitle_text(normalized_raw)
    compact_history = utils.compact_subtitle_text(history_compact)
    return _extract_from_compact_history(
        normalized_raw, raw_compact, compact_history, settings
    )

def extract_incremental_text_with_recent_history(
    raw_text: str,
    history_compact: str,
    recent_history_compact: str,
    settings: Optional[dict[str, Any]] = None,
    *,
    _histories_are_compact: bool = False,
) -> IncrementalExtractResult:
    """recent/full 두 history로 증분을 추출한다.

    `_histories_are_compact=True`면 두 history 인자가 이미 압축되어 있음을
    호출자가 보증하고 재압축을 건너뛴다. 파이프라인 코어(`commit_live_row`,
    `apply_preview`)는 `confirmed_compact` 계열만 넘기므로 True를 쓴다.
    그 외 호출자는 기본값(False)으로 기존 동작이 유지된다.
    """
    normalized_raw = _normalize_runtime_text(raw_text, settings)
    raw_compact = utils.compact_subtitle_text(normalized_raw)
    if _histories_are_compact:
        recent_history = recent_history_compact
        full_history = history_compact
    else:
        recent_history = utils.compact_subtitle_text(recent_history_compact)
        full_history = utils.compact_subtitle_text(history_compact)

    if recent_history and recent_history != full_history:
        recent_result = _extract_from_compact_history(
            normalized_raw,
            raw_compact,
            recent_history,
            settings,
        )
        if recent_result.matched or recent_result.duplicate:
            return recent_result

    return _extract_from_compact_history(
        normalized_raw, raw_compact, full_history, settings
    )

# fast-anything 스왑 철회 (2026-12-05):
# `extract_incremental_text_from_history` Rust 포트는 x64 CI 차등 테스트에서
# Python과 바이트 발산 10건이 확인됐다(`\x1c-\x1f` 공백 처리 차이. 프로젝트 공백
# 계약상 Python이 올바르다). fast-anything CLI가 없는 환경이라 스왑 블록을 직접
# 제거하고 Python 원본으로 고정한다. .pyd 파일 자체는 `.fast/lib/`에 남겨두며,
# 재포트는 Rust 소스 수정 + x64 재빌드 + 차등 green이 조건이다.
# (상세: docs/RUST_PORT_PLAN.md §0, tests/test_rust_python_parity.py)
