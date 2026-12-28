"""PROJECT_AUDIT.md (2026-12-28) 후속 수정 회귀 테스트.

ISSUE-001·002 큐 콜백 안 모달 연기, ISSUE-003 증분 렌더 잔상,
ISSUE-004 백그라운드 스레드 UI 직접 호출 금지, ISSUE-005 문장 정리 시각
분배, ISSUE-006 종료 메뉴, ISSUE-007 삭제 뒤 검색 상태, ISSUE-008 태그
삭제 구분, ISSUE-009 날짜 비교, 프리셋 가져오기 키·덮어쓰기 확인,
세션 버전 major.minor 호환, H-2 UTF-16 렌더 오프셋.
"""

from __future__ import annotations

import queue
import threading
import time
from datetime import date, datetime
from types import SimpleNamespace
from typing import Any

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

from core.config import Config
from core.export_text import resolve_cue_time_range
from core.models import SubtitleEntry
from core.reflow import _split_entry_by_sentences
from tests.test_audit_remediation_20261103 import qt_window  # noqa: F401
from ui.main_window_impl.pipeline_messages import _is_compatible_session_version


@pytest.fixture(autouse=True)
def _no_modal(monkeypatch: pytest.MonkeyPatch) -> None:
    """예상 밖의 오류 창이 떠서 테스트가 멈추지 않게 한다."""
    from PySide6.QtWidgets import QDialog, QInputDialog

    for name in ("critical", "warning", "information"):
        monkeypatch.setattr(
            QMessageBox, name, staticmethod(lambda *_a, **_k: QMessageBox.StandardButton.Ok)
        )
    monkeypatch.setattr(QMessageBox, "exec", lambda _self: 0)
    monkeypatch.setattr(QDialog, "exec", lambda _self: 0)
    monkeypatch.setattr(QDialog, "open", lambda _self: None)
    monkeypatch.setattr(
        QInputDialog,
        "getItem",
        staticmethod(lambda *_a, **_k: ("", False)),
    )
    monkeypatch.setattr(
        QInputDialog,
        "getText",
        staticmethod(lambda *_a, **_k: ("", False)),
    )


def _wait_until(app: Any, predicate: Any, timeout: float = 5.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    app.processEvents()
    return bool(predicate())


def _entry(text: str, start: datetime, end: datetime) -> SubtitleEntry:
    entry = SubtitleEntry(text, start)
    entry.start_time = start
    entry.end_time = end
    return entry


# --- ISSUE-005: 문장 정리 시각 분배 (순수 함수) -----------------------------


def test_split_sentences_distributes_time_without_overlap() -> None:
    start = datetime(2026, 12, 28, 10, 0, 0)
    end = datetime(2026, 12, 28, 10, 0, 9)
    entry = _entry("첫 문장입니다. 둘째 문장입니다. 셋째 문장입니다.", start, end)
    pieces = _split_entry_by_sentences(entry)
    assert len(pieces) == 3
    first_start = pieces[0][0].start_time
    last_end = pieces[-1][0].end_time
    assert first_start == start
    assert last_end == end
    prev_end = None
    for piece, _boundary in pieces:
        cue_start, cue_end = resolve_cue_time_range(
            piece.start_time, piece.end_time, piece.timestamp
        )
        assert cue_end > cue_start
        if prev_end is not None:
            assert cue_start >= prev_end
        prev_end = cue_end


def test_split_sentences_without_times_still_sequential() -> None:
    timestamp = datetime(2026, 12, 28, 10, 0, 0)
    entry = SubtitleEntry("첫 문장입니다. 둘째 문장입니다.", timestamp)
    entry.start_time = None
    entry.end_time = None
    pieces = _split_entry_by_sentences(entry)
    assert len(pieces) == 2
    ranges = [
        resolve_cue_time_range(piece.start_time, piece.end_time, piece.timestamp)
        for piece, _boundary in pieces
    ]
    assert ranges[1][0] >= ranges[0][1]


# --- ISSUE-009: 날짜 파싱·비교 (순수 함수) ----------------------------------


def test_parse_search_date_accepts_unpadded() -> None:
    from ui.main_window_impl.database_dialogs_search import (
        MainWindowDatabaseDialogsSearchMixin as mixin,
    )

    assert mixin._parse_search_date("2026-9-1") == date(2026, 9, 1)
    assert mixin._parse_search_date("2026-09-01") == date(2026, 9, 1)
    assert mixin._parse_search_date("2026-13-40") is None
    assert mixin._parse_search_date("") is None


def test_unpadded_range_compares_by_date_not_string() -> None:
    from ui.main_window_impl.database_dialogs_search import (
        MainWindowDatabaseDialogsSearchMixin as mixin,
    )

    start = mixin._parse_search_date("2026-9-1")
    end = mixin._parse_search_date("2026-12-31")
    assert start is not None and end is not None
    assert not (end < start)
    assert mixin._parse_search_date("2026-12-1") > mixin._parse_search_date("2026-9-1")  # type: ignore[operator]


# --- 세션 버전 major.minor 호환 (순수 함수) ---------------------------------


def test_compatible_session_version_skips_prompt() -> None:
    assert _is_compatible_session_version("16.16.0", Config.VERSION) in (True, False)
    assert _is_compatible_session_version("16.99.0", "16.99.5") is True
    assert _is_compatible_session_version("16.99.0", "16.98.0") is False
    assert _is_compatible_session_version("unknown", "16.16.0") is False


# --- H-2: UTF-16 렌더 오프셋 -------------------------------------------------


def test_utf16_len_counts_supplementary_chars_as_two(qt_window: Any) -> None:
    win, _app = qt_window
    assert win._utf16_len("가") == 1
    assert win._utf16_len("😀") == 2
    assert win._utf16_len("a😀b") == 4


# --- ISSUE-006: 종료 메뉴는 항상 완전 종료 ----------------------------------


def test_exit_menu_requests_quit(qt_window: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    win, _app = qt_window
    win.minimize_to_tray = True
    called = []
    monkeypatch.setattr(win, "_quit_from_tray", lambda: called.append(True))
    target = None
    for top_action in win.menuBar().actions():
        menu = top_action.menu()
        if menu is None or top_action.text().replace("&", "") != "파일":
            continue
        for action in menu.actions():
            if action.text().replace("&", "") == "종료":
                target = action
    assert target is not None
    target.trigger()
    assert called == [True]


# --- ISSUE-007: 삭제 뒤 검색 상태 초기화 ------------------------------------


def test_delete_clears_search_state(qt_window: Any) -> None:
    win, _app = qt_window
    win.search_matches = [SimpleNamespace(entry_index=0, char_start=0, char_length=2)]
    win.search_idx = 0
    win._search_focus_entry_index = 0
    win._pending_search_focus_query = "n"
    win._clear_search_state_after_entry_delete()
    assert win.search_matches == []
    assert win.search_idx == 0
    assert win._search_focus_entry_index is None


# --- ISSUE-008: 태그 삭제와 지정 안 함 구분 ---------------------------------


def test_tag_empty_string_deletes_but_none_keeps(
    qt_window: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    win, _app = qt_window
    url = "https://assembly.webcast.go.kr/main/player.asp?xcode=10&xcgcd=DCM000010224400201"
    monkeypatch.setattr(win, "_save_url_history", lambda: None)
    monkeypatch.setattr(win, "_refresh_url_combo", lambda: None)
    win.url_history = {}
    win._add_to_history(url, "본회의")
    assert win.url_history.get(url) == "본회의"
    win._add_to_history(url, "")
    assert win.url_history.get(url) == ""
    win._add_to_history(url, "본회의")
    win._add_to_history(url, None)
    assert win.url_history.get(url) == "본회의"


# --- ISSUE-003: 증분 렌더 잔상 -----------------------------------------------


def test_incremental_render_refreshes_changed_tail(qt_window: Any) -> None:
    win, _app = qt_window
    base = datetime(2026, 12, 28, 10, 0, 0)
    first = SubtitleEntry("앞줄", base)
    win._replace_subtitles_and_refresh([first])
    win._render_subtitles()
    _app.processEvents()
    with win.subtitle_lock:
        win.subtitles[0].update_text("앞줄 추가 문구")
        win.subtitles.append(SubtitleEntry("둘째 줄", base))
    win._render_subtitles()
    _app.processEvents()
    rendered = win.subtitle_text.toPlainText().replace("\n", " ")
    assert "앞줄 추가 문구" in rendered
    assert "둘째 줄" in rendered


# --- ISSUE-004: 백그라운드 스레드에서는 UI를 직접 건드리지 않음 --------------


def test_backpressure_from_worker_thread_uses_control_queue(
    qt_window: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    win, _app = qt_window
    direct_calls: list[str] = []
    monkeypatch.setattr(win, "_set_status", lambda *a, **_k: direct_calls.append("status"))
    monkeypatch.setattr(win, "_show_toast", lambda *a, **_k: direct_calls.append("toast"))
    monkeypatch.setattr(Config, "OVERFLOW_DROP_NOTICE_INTERVAL", 0.0)
    win._queue_backpressure_notice_at = {}
    # 픽스처가 쌓은 위원회 캐시 결과 등 오래된 control 메시지를 비운다.
    _app.processEvents()
    while True:
        try:
            win.app_control_queue.get_nowait()
        except queue.Empty:
            break

    errors: list[BaseException] = []

    def _worker() -> None:
        try:
            win._notify_worker_queue_backpressure("포화", notice_key="test-key")
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    thread = threading.Thread(target=_worker)
    thread.start()
    thread.join(timeout=10)
    assert not errors
    assert direct_calls == []
    found = None
    while True:
        try:
            item = win.app_control_queue.get_nowait()
        except queue.Empty:
            break
        if item[0] == "queue_backpressure_notice":
            found = item
    assert found is not None
    queued = found

    handled: list[str] = []
    monkeypatch.setattr(win, "_set_status", lambda *a, **_k: handled.append("status"))
    monkeypatch.setattr(win, "_show_toast", lambda *a, **_k: handled.append("toast"))
    win._handle_message(queued[0], queued[1])
    assert handled == ["status", "toast"]


# --- ISSUE-002 보완: 병합된 스트림 메시지도 queue_drops에 기록 ---------------


def test_coalesced_preview_counts_queue_drops(qt_window: Any) -> None:
    win, _app = qt_window
    before = int(win._get_capture_quality_payload().get("queue_drops", 0) or 0)
    run_id = win._ensure_active_capture_run()
    for _ in range(5000):
        try:
            win.message_queue.put_nowait(("noop", None))
        except queue.Full:
            break
    win._emit_worker_message("preview", {"raw": "x"}, run_id=run_id)
    after = int(win._get_capture_quality_payload().get("queue_drops", 0) or 0)
    assert after == before + 1


# --- ISSUE-001·002: 큐 콜백 안 모달 연기 -------------------------------------


def test_error_modal_deferred_while_draining(
    qt_window: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    win, _app = qt_window
    calls: list[str] = []
    monkeypatch.setattr(
        QMessageBox,
        "critical",
        staticmethod(lambda *_a, **_k: calls.append("critical")),
    )
    win._in_queue_drain = True
    try:
        win._handle_message("error", "수집 오류")
    finally:
        win._in_queue_drain = False
    assert calls == []
    assert _wait_until(_app, lambda: calls == ["critical"])


def test_db_history_result_deferred_while_draining(qt_window: Any) -> None:
    win, _app = qt_window
    sessions = [
        {
            "id": 1,
            "created_at": "2026-12-28T00:00:00",
            "committee_name": "본회의",
            "total_subtitles": 3,
            "total_characters": 30,
            "is_latest_in_lineage": 1,
            "lineage_total": 1,
            "newer_versions": 0,
        }
    ]
    win._in_queue_drain = True
    try:
        win._handle_db_task_result("db_history_list", sessions, {})
    finally:
        win._in_queue_drain = False
    assert (win.__dict__.get("_db_history_dialog_state") or {}).get("sessions") is None
    assert _wait_until(
        _app,
        lambda: isinstance(
            (win.__dict__.get("_db_history_dialog_state") or {}).get("sessions"), list
        ),
    )


def test_session_load_done_deferred_while_draining(qt_window: Any) -> None:
    win, _app = qt_window
    payload = {
        "version": Config.VERSION,
        "subtitles": [SubtitleEntry("안녕", datetime(2026, 12, 28, 10, 0, 0))],
    }
    win._in_queue_drain = True
    try:
        win._handle_message("session_load_done", payload)
    finally:
        win._in_queue_drain = False
    assert win._get_global_subtitle_count() == 0
    assert _wait_until(_app, lambda: win._get_global_subtitle_count() == 1)


# --- DB 다이얼로그: 작업 중에도 닫기 가능 ------------------------------------


def test_history_dialog_close_stays_enabled_while_busy(qt_window: Any) -> None:
    from PySide6.QtWidgets import QListWidget, QPushButton

    win, _app = qt_window
    load_btn = QPushButton(win)
    delete_btn = QPushButton(win)
    close_btn = QPushButton(win)
    more_btn = QPushButton(win)
    win._db_history_dialog_state = {
        "load_btn": load_btn,
        "delete_btn": delete_btn,
        "close_btn": close_btn,
        "more_btn": more_btn,
        "list_widget": QListWidget(win),
        "status_label": None,
        "has_more": True,
        "sessions": [],
    }
    try:
        win.is_running = False
        win._set_db_history_dialog_busy(True, "불러오는 중...")
        assert close_btn.isEnabled()
        assert not delete_btn.isEnabled()
    finally:
        win._db_history_dialog_state = None

