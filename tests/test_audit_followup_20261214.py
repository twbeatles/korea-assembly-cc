"""PROJECT_AUDIT.md (2026-12-14) 후속 수정 회귀 테스트.

ISSUE-001 저장 후 undo dirty, ISSUE-002 worker 종료 자동 저장, ISSUE-003 DB 표시 KST,
ISSUE-004 자동 저장 보존 정리 시점·수동 저장 소유권, ISSUE-005 INI 키워드 list 값.
"""

from pathlib import Path
from typing import Any

import pytest

mw_mod = pytest.importorskip("ui.main_window")
pipeline_mod = pytest.importorskip("ui.main_window_pipeline")

MainWindow = mw_mod.MainWindow


def _new_win() -> Any:
    return MainWindow.__new__(MainWindow)


def _entries(*texts: str) -> list:
    from core.models import SubtitleEntry

    return [SubtitleEntry(t) for t in texts]


# --- ISSUE-001 -----------------------------------------------------------


def _undo_win(original: list) -> tuple[Any, list]:
    win = _new_win()
    restored: list = []
    win._show_toast = lambda *a, **k: None
    win._is_runtime_mutation_blocked = lambda *_a, **_k: False
    win._update_destructive_undo_action_state = lambda: None
    win._set_capture_source_metadata = lambda *a, **k: None
    win._replace_subtitles_and_refresh = lambda entries, **k: restored.append(
        [e.text for e in entries]
    )
    win._build_persistent_entries_snapshot = lambda: [e.clone() for e in original]
    win._reset_session_revision(dirty=False)
    return win, restored


def test_undo_after_save_marks_session_dirty() -> None:
    original = _entries("원본 1", "원본 2")
    win, restored = _undo_win(original)

    MainWindow._store_destructive_undo_snapshot(win)
    win._mark_session_dirty()
    # session_save_done 경로와 같은 revision 확인으로 저장 완료
    assert win._clear_session_dirty(saved_revision=win._get_session_revision())
    assert win._has_dirty_session() is False

    assert MainWindow._restore_last_destructive_change(win) is True
    assert restored[-1] == ["원본 1", "원본 2"]
    # 복원된 내용은 마지막 저장본과 다르므로 저장 확인이 필요하다.
    assert win._has_dirty_session() is True


def test_undo_without_intervening_save_restores_clean_state() -> None:
    original = _entries("원본")
    win, _restored = _undo_win(original)

    MainWindow._store_destructive_undo_snapshot(win)
    win._mark_session_dirty()

    assert MainWindow._restore_last_destructive_change(win) is True
    assert win._has_dirty_session() is False


# --- ISSUE-002 -----------------------------------------------------------


class _FakeBox:
    calls: list[str] = []

    class StandardButton:
        Open = 1
        Ok = 2

    class Icon:
        Warning = 1

    def __init__(self, *_a: Any) -> None:
        pass

    @staticmethod
    def critical(*_a: Any, **_k: Any) -> None:
        _FakeBox.calls.append("modal")

    def setWindowTitle(self, *_a: Any) -> None:
        pass

    def setIcon(self, *_a: Any) -> None:
        pass

    def setText(self, *_a: Any) -> None:
        pass

    def setStandardButtons(self, *_a: Any) -> None:
        pass

    def button(self, *_a: Any) -> None:
        return None

    def exec(self) -> int:
        _FakeBox.calls.append("modal")
        return _FakeBox.StandardButton.Ok


class _FakeProgress:
    def hide(self) -> None:
        pass


def _terminal_win(monkeypatch: Any, *, stopping: bool = False) -> tuple[Any, list[str]]:
    _FakeBox.calls = []
    monkeypatch.setattr(pipeline_mod, "QMessageBox", _FakeBox)
    win = _new_win()
    win._is_stopping = stopping
    win.progress = _FakeProgress()
    for name in (
        "_finalize_terminal_capture_state",
        "_retire_capture_run",
        "_reset_ui",
        "_clear_preview",
    ):
        setattr(win, name, lambda *a, **k: None)
    win._update_tray_status = lambda *a, **k: None
    win._update_connection_status = lambda *a, **k: None
    win._schedule_status_update = lambda *a, **k: None
    win._build_capture_summary_text = lambda: ""
    win._exit_in_progress = False
    win._background_shutdown_initiated = False
    win._maybe_auto_save_session_on_stop = lambda for_app_exit: _FakeBox.calls.append(
        f"auto_save:{for_app_exit}"
    )
    return win, _FakeBox.calls


@pytest.mark.parametrize(
    "msg_type,data",
    [
        ("error", "연결 실패"),
        ("finished", {"success": False, "error": "재연결 소진"}),
        ("finished", {"success": True}),
        ("subtitle_not_found", "자막 없음"),
    ],
)
def test_worker_terminal_messages_trigger_auto_save(
    monkeypatch: Any, msg_type: str, data: Any
) -> None:
    win, calls = _terminal_win(monkeypatch)
    MainWindow._handle_message(win, msg_type, data)
    assert calls and calls[0] == "auto_save:False"
    # 모달보다 먼저 저장을 시작해야 사용자 응답을 기다리지 않는다.
    assert calls.count("auto_save:False") == 1


def test_worker_terminal_message_during_stop_does_not_auto_save(monkeypatch: Any) -> None:
    win, calls = _terminal_win(monkeypatch, stopping=True)
    MainWindow._handle_message(win, "finished", {"success": True})
    assert not any(c.startswith("auto_save") for c in calls)


# --- ISSUE-003 -----------------------------------------------------------


def test_db_timestamp_display_converts_utc_to_kst() -> None:
    from core.database_impl.search_stats import format_db_timestamp_kst

    assert format_db_timestamp_kst("2026-12-13 23:30:00") == "2026-12-14 08:30:00"
    assert format_db_timestamp_kst("2026-12-13 23:30:00", date_only=True) == "2026-12-14"
    assert format_db_timestamp_kst("") == ""
    assert format_db_timestamp_kst(None) == ""
    assert format_db_timestamp_kst("not-a-date-value-xx") == "not-a-date-value-xx"


def test_history_and_search_items_show_kst() -> None:
    win = _new_win()
    history = MainWindow._format_db_history_item(
        win,
        {"created_at": "2026-12-13 23:30:00", "committee_name": "본회의",
         "total_subtitles": 1, "total_characters": 5, "is_latest_in_lineage": 1},
    )
    assert "[2026-12-14 08:30:00]" in history
    search = MainWindow._format_db_search_item(
        win, {"created_at": "2026-12-13 23:30:00", "committee_name": "본회의",
              "text": "특검 발언"}, "특검",
    )
    assert search.startswith("[2026-12-14]")


# --- ISSUE-004 -----------------------------------------------------------


def _auto_save_env(tmp_path: Path, monkeypatch: Any, keep: int = 3) -> tuple[Path, list[str]]:
    from core.config import Config

    sessions = tmp_path / "sessions"
    sessions.mkdir()
    monkeypatch.setattr(Config, "SESSION_DIR", str(sessions))
    monkeypatch.setattr(Config, "AUTO_SAVED_SESSION_KEEP_COUNT", keep)
    existing = []
    for i in range(keep):
        p = sessions / f"auto_{i}.json"
        p.write_text("{}", encoding="utf-8")
        existing.append(str(p))
    return sessions, existing


def test_auto_save_does_not_prune_before_save_succeeds(tmp_path: Any, monkeypatch: Any) -> None:
    sessions, existing = _auto_save_env(tmp_path, monkeypatch)
    win = _new_win()
    MainWindow._write_auto_save_ledger(win, existing)
    win.auto_save_session_on_stop = True
    monkeypatch.setattr(MainWindow, "_has_dirty_session", lambda self: True)
    monkeypatch.setattr(
        MainWindow, "_build_persistent_entries_snapshot", lambda self: _entries("자막")
    )
    monkeypatch.setattr(
        MainWindow, "_snapshot_runtime_stream_context", lambda self: (None, [])
    )
    monkeypatch.setattr(MainWindow, "_generate_smart_filename", lambda self, ext: f"자동.{ext}")
    monkeypatch.setattr(MainWindow, "_build_capture_summary_text", lambda self: "")
    monkeypatch.setattr(
        MainWindow, "_start_async_session_snapshot_save", lambda self, *a, **k: False
    )

    MainWindow._maybe_auto_save_session_on_stop(win, for_app_exit=False)

    assert all(Path(p).exists() for p in existing)
    assert MainWindow._read_auto_save_ledger(win) == existing
    assert win._pending_auto_save_path == ""


def _save_done_win(monkeypatch: Any) -> Any:
    monkeypatch.setattr(MainWindow, "_show_toast", lambda self, *a, **k: None)
    win = _new_win()
    win._set_status = lambda *a, **k: None
    win._clear_recovery_state = lambda: None
    win._clear_session_dirty = lambda *a, **k: True
    win._resume_pending_deferred_action = lambda: None
    win._apply_saved_session_db_identity = lambda info: None
    win._refresh_db_committee_cache = lambda: None
    win.db = None
    win.db_available = False
    win._is_stopping = False
    return win


def test_auto_save_success_records_and_prunes(tmp_path: Any, monkeypatch: Any) -> None:
    sessions, existing = _auto_save_env(tmp_path, monkeypatch)
    win = _save_done_win(monkeypatch)
    MainWindow._write_auto_save_ledger(win, existing)
    new_path = str(sessions / "auto_new.json")
    Path(new_path).write_text("{}", encoding="utf-8")
    win._pending_auto_save_path = new_path

    MainWindow._handle_message(
        win, "session_save_done",
        {"path": new_path, "saved_count": 1, "db_saved": False, "snapshot_revision": 1},
    )

    assert not Path(existing[0]).exists()
    assert MainWindow._read_auto_save_ledger(win) == existing[1:] + [new_path]
    assert win._pending_auto_save_path == ""


def test_manual_save_over_auto_saved_path_leaves_ledger(tmp_path: Any, monkeypatch: Any) -> None:
    _sessions, existing = _auto_save_env(tmp_path, monkeypatch)
    win = _save_done_win(monkeypatch)
    MainWindow._write_auto_save_ledger(win, existing)
    win._pending_auto_save_path = ""

    MainWindow._handle_message(
        win, "session_save_done",
        {"path": existing[1], "saved_count": 1, "db_saved": False, "snapshot_revision": 1},
    )

    assert MainWindow._read_auto_save_ledger(win) == [existing[0], existing[2]]
    assert all(Path(p).exists() for p in existing)


def test_save_failure_clears_pending_auto_save_path(monkeypatch: Any) -> None:
    monkeypatch.setattr(pipeline_mod, "QMessageBox", _FakeBox)
    win = _new_win()
    win._is_stopping = False
    win._set_status = lambda *a, **k: None
    win._clear_pending_deferred_action = lambda: None
    win._pending_auto_save_path = "x.json"
    MainWindow._handle_message(win, "session_save_failed", {"error": "disk full"})
    assert win._pending_auto_save_path == ""


# --- ISSUE-005 -----------------------------------------------------------


def test_settings_text_coerces_ini_list_values(tmp_path: Any) -> None:
    from PySide6.QtCore import QSettings

    from ui.main_window_impl.runtime_state import _coerce_settings_text

    ini = tmp_path / "settings.ini"
    ini.write_text("[General]\nhighlight_keywords=특검,예산\n", encoding="utf-8")
    raw = QSettings(str(ini), QSettings.Format.IniFormat).value("highlight_keywords", "")
    assert isinstance(raw, list)  # Qt 동작 전제 확인
    assert _coerce_settings_text(raw) == "특검,예산"
    assert _coerce_settings_text("a,b") == "a,b"
    assert _coerce_settings_text(None) == ""
