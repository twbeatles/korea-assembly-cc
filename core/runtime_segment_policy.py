# -*- coding: utf-8 -*-
"""Runtime segment 로드 실패 판정 (순수 함수).

렌더·검색 경로의 관대 로더(`_load_runtime_segment_entries_or_skip`)가
어떤 실패를 건너뛰고 어떤 실패를 전파할지 결정한다. Qt·스레드·파일 상태에
의존하지 않으므로 손상 입력 벡터로 직접 테스트한다.
"""

from __future__ import annotations

from core.resource_budget import ResourceLimitExceeded


def classify_segment_load_failure(exc: BaseException) -> str | None:
    """실패를 건너뛰어도 되면 사유 문자열, 전파해야 하면 None을 돌려준다.

    - 건너뜀: 파일 부재·권한 등 OSError, 무결성·형식 오류 ValueError
      (JSONDecodeError 포함).
    - 전파: 예산 초과(ResourceLimitExceeded), 그 밖의未知 예외.
    """
    if isinstance(exc, ResourceLimitExceeded):
        return None
    if isinstance(exc, (OSError, ValueError)):
        return f"{type(exc).__name__}: {exc}"
    return None
