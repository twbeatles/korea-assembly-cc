# -*- coding: utf-8 -*-
"""큐 포화(held trim) 이후에도 순서 보장과 복구가 유지되는지 검증한다.

`_hold_out_of_order_preview`는 상한(`PREVIEW_HELD_MAX`)을 넘기면 가장 오래된
항목부터 버리고 카운터·토스트로 알린다. 남은 항목은 sequence 오름차순으로
적용되어야 하며, 이미 반영된 sequence는 다시 적용되지 않아야 한다.
(모달 등으로 UI drain이 멈춘 뒤 full-window 재수집이 들어오는 상황의 단위 보장)
"""

from __future__ import annotations

from typing import Any

from core.config import Config
from tests.test_support.queue_harness import build_queue_window, record_handler
from ui.main_window import MainWindow


def _build_saturation_window() -> MainWindow:
    return build_queue_window()


def test_held_trim_drops_oldest_and_keeps_sequence_order() -> None:
    win = _build_saturation_window()
    total = int(Config.PREVIEW_HELD_MAX) + 50
    for sequence in range(1, total + 1):
        MainWindow._hold_out_of_order_preview(
            win,
            7,
            float(sequence),
            {"raw": f"preview-{sequence}", "worker_sequence": sequence},
            msg_type="preview",
        )

    held = win.__dict__["_preview_held_by_run"][7]
    assert len(held) == int(Config.PREVIEW_HELD_MAX)
    # 오래된 50건이 버려지고 카운터에 기록된다.
    assert win.__dict__["_overflow_drop_total"] == 50
    assert held[0][0] == 51.0
    assert held[-1][0] == float(total)

    applied: list[tuple[str, Any]] = []
    drained = MainWindow._drain_held_previews(
        win, handler=record_handler(applied)
    )
    assert drained == int(Config.PREVIEW_HELD_MAX)
    sequences = [float(item[1]["worker_sequence"]) for item in applied]
    assert sequences == sorted(sequences)
    assert sequences[0] == 51.0
    assert sequences[-1] == float(total)
    # 보류 저장소는 비워지고 수신 위치가 전진한다.
    assert win.__dict__["_preview_held_by_run"].get(7) in (None, [], {})
    assert win.__dict__["_preview_last_received_sequence_by_run"][7] == total


def test_drain_skips_already_received_sequences() -> None:
    win = _build_saturation_window()
    win._preview_last_received_sequence_by_run = {7: 100}
    for sequence in range(90, 111):
        MainWindow._hold_out_of_order_preview(
            win,
            7,
            float(sequence),
            {"raw": f"preview-{sequence}", "worker_sequence": sequence},
            msg_type="preview",
        )

    applied: list[tuple[str, Any]] = []
    MainWindow._drain_held_previews(win, handler=record_handler(applied))
    sequences = [int(item[1]["worker_sequence"]) for item in applied]
    assert sequences == list(range(101, 111))
