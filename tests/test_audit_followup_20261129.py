# -*- coding: utf-8 -*-
"""PROJECT_AUDIT 2026-11-29 후속 회귀 테스트 (Phase 2/3).

- 추정 2건 종결용 진단 카운터: stable row와 대기 fallback 후보의 겹침,
  내부 창(4KB)을 넘는 원본 입력의 빈도를 잰다.
"""

from __future__ import annotations

import threading
from datetime import datetime
from typing import Any

from core.live_capture import create_empty_live_capture_ledger
from core.models import CaptureQualityState
from core.subtitle_pipeline import create_empty_capture_state
from ui.main_window import MainWindow

NOW = datetime(2026, 11, 29, 10, 0, 0)


class _FakeTimer:
    def __init__(self) -> None:
        self.active = False
        self.last_msec: int | None = None

    def start(self, msec: int) -> None:
        self.active = True
        self.last_msec = msec

    def stop(self) -> None:
        self.active = False

    def isActive(self) -> bool:
        return self.active


def _build_window() -> Any:
    win: Any = MainWindow.__new__(MainWindow)
    win.is_running = True
    win.subtitle_lock = threading.Lock()
    win.capture_state = create_empty_capture_state()
    win.live_capture_ledger = create_empty_live_capture_ledger()
    win.subtitles = win.capture_state.entries
    win._pending_subtitle_reset_timer = _FakeTimer()
    win._pending_subtitle_reset_source = ""
    win._fallback_commit_timer = _FakeTimer()
    win._fallback_commit_candidate = None
    win._fallback_commit_token = 0
    win._capture_quality = CaptureQualityState()
    win._ensure_capture_runtime_state = lambda: None
    win._normalize_subtitle_text_for_option = lambda text: str(text or "")
    win._current_capture_settings = lambda: {}
    win._apply_capture_pipeline_refresh = lambda **_kwargs: None
    win._mark_session_dirty = lambda: None
    win._invalidate_destructive_undo = lambda: None
    win._schedule_initial_recovery_snapshot_if_needed = lambda _entries: False
    win._build_prepared_entries_snapshot = lambda: list(win.capture_state.entries)
    win._set_preview_text = lambda _text: None
    win._sync_capture_state_entries = lambda force_refresh=False: None
    return win


def _payload(text: str, *, stable: bool = False) -> dict[str, Any]:
    return {
        "raw": text,
        "rows": [
            {"nodeKey": "row1", "text": text, "unstableKey": not stable}
        ],
        "selector": "#viewSubtit .smi_word",
        "source_mode": "smi-window",
    }


def test_stable_row_with_pending_fallback_is_counted() -> None:
    win = _build_window()
    MainWindow._apply_structured_preview_payload(win, _payload("대기 후보"), NOW)
    assert isinstance(win._fallback_commit_candidate, dict)
    assert win._capture_quality.stable_row_pending_fallback_drops == 0
    MainWindow._apply_structured_preview_payload(
        win, _payload("확정 발언", stable=True), NOW
    )
    assert win._capture_quality.stable_row_pending_fallback_drops == 1


def test_stable_row_without_pending_fallback_is_not_counted() -> None:
    win = _build_window()
    MainWindow._apply_structured_preview_payload(
        win, _payload("확정 발언", stable=True), NOW
    )
    assert win._capture_quality.stable_row_pending_fallback_drops == 0


def test_oversized_raw_is_counted() -> None:
    win = _build_window()
    MainWindow._apply_structured_preview_payload(win, _payload("가" * 5000), NOW)
    assert win._capture_quality.oversized_raw_inputs == 1


def test_normal_sized_raw_is_not_counted() -> None:
    win = _build_window()
    MainWindow._apply_structured_preview_payload(win, _payload("보통 자막"), NOW)
    assert win._capture_quality.oversized_raw_inputs == 0
