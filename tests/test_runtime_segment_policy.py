# -*- coding: utf-8 -*-
"""runtime_segment_policy 손상 입력 벡터 테스트 (순수 함수, Qt 불필요)."""

from __future__ import annotations

import json

from core.resource_budget import ResourceLimitExceeded
from core.runtime_segment_policy import classify_segment_load_failure


def test_missing_file_is_skipped() -> None:
    reason = classify_segment_load_failure(FileNotFoundError("missing.json"))
    assert reason is not None and "FileNotFoundError" in reason


def test_permission_error_is_skipped() -> None:
    reason = classify_segment_load_failure(PermissionError("denied"))
    assert reason is not None


def test_integrity_value_error_is_skipped() -> None:
    reason = classify_segment_load_failure(ValueError("entry_count 불일치"))
    assert reason is not None


def test_corrupt_json_is_skipped() -> None:
    try:
        json.loads("{broken")
    except json.JSONDecodeError as exc:
        reason = classify_segment_load_failure(exc)
    else:  # pragma: no cover - 파서가 고장나지 않는 한 도달 불가
        raise AssertionError("malformed JSON이 파싱되면 안 된다")
    assert reason is not None and "JSONDecodeError" in reason


def test_path_traversal_rejection_is_skipped() -> None:
    reason = classify_segment_load_failure(ValueError("runtime root 밖"))
    assert reason is not None


def test_budget_exceeded_propagates() -> None:
    exceeded = ResourceLimitExceeded("bytes", limit=1, observed=2)
    assert classify_segment_load_failure(exceeded) is None


def test_unknown_error_propagates() -> None:
    assert classify_segment_load_failure(RuntimeError("boom")) is None
    assert classify_segment_load_failure(KeyboardInterrupt()) is None
