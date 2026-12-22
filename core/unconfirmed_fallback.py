# -*- coding: utf-8 -*-
"""미확정 필터가 막은 container fallback 을 언제 풀지 정하는 게이트 (순수 함수).

Chrome 확장 `src/content/unconfirmed-fallback.ts` 와 같은 규칙이며
`parity/pipeline-vectors.json` 의 `unconfirmedFallbackGate` 벡터로 함께 검증한다.

- 화면에 인식 중(하이라이트) 자막 줄이 있으면 확정될 때까지 기다린다. 한 줄이 확정되기까지
  실측 최대 14.6초가 걸리므로 차단 횟수로 풀면 미완성 문장이 저장된다.
  대기 시간이 지나도 확정된 줄이 없으면 사이트의 확정 표시가 깨진 것으로 보고 풀며,
  확정된 줄을 다시 읽을 때까지 푼 상태를 유지한다.
- 자막 줄 없이 하이라이트만 있으면 연속 차단 횟수로 푼다. 첫 줄이 뜨기 전에도 배경이 있는
  상자의 `로딩중..` 때문에 횟수가 쌓이므로, 이 허용은 읽는 순간 인식 중인 줄이 있으면 쓰지 않는다.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from core.config import Config


@dataclass(frozen=True)
class UnconfirmedFallbackGate:
    block_streak: int = 0
    # 확정된 줄 없이 인식 중인 줄만 보이기 시작한 시각(ms)
    pending_rows_since: float | None = None


# 이번 읽기에서 container fallback 을 어디까지 허용할지. 최종 판정은 읽는 문서의 줄 상태로 한다.
UnconfirmedFallbackAllowance = Literal["none", "without-pending-rows", "always"]


def resolve_unconfirmed_fallback_allowance(
    gate: UnconfirmedFallbackGate, now_ms: float
) -> UnconfirmedFallbackAllowance:
    if gate.pending_rows_since is not None:
        waited_ms = now_ms - gate.pending_rows_since
        return (
            "always" if waited_ms >= Config.UNCONFIRMED_PENDING_ROWS_WAIT_MS else "none"
        )
    if gate.block_streak >= Config.UNCONFIRMED_FALLBACK_ALLOW_STREAK:
        return "without-pending-rows"
    return "none"


def is_unconfirmed_fallback_allowed(
    allowance: UnconfirmedFallbackAllowance, pending_row_count: int
) -> bool:
    """`capture_dom.py` probe JS 의 `shouldBlockContainerFallback` 첫 조건과 같은 판정."""
    return allowance == "always" or (
        allowance == "without-pending-rows" and pending_row_count <= 0
    )


def update_unconfirmed_fallback_gate(
    gate: UnconfirmedFallbackGate,
    now_ms: float,
    *,
    blocked: bool,
    pending_row_count: int,
    confirmed_row_count: int,
    found_text: bool,
) -> UnconfirmedFallbackGate:
    if confirmed_row_count <= 0 and pending_row_count > 0:
        since = gate.pending_rows_since
        return UnconfirmedFallbackGate(0, now_ms if since is None else since)
    if blocked:
        return UnconfirmedFallbackGate(gate.block_streak + 1)
    if found_text:
        return UnconfirmedFallbackGate()
    return UnconfirmedFallbackGate(gate.block_streak)
