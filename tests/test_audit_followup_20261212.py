"""PROJECT_AUDIT.md (2026-12-12) 후속 수정 회귀 테스트.

ISSUE-001 아카이브 이동, ISSUE-002 위원회 비동기화, ISSUE-003(a/b) 보존·KST,
ISSUE-004 이력 초기화 일원화, ISSUE-005 상태 병합, ISSUE-006 스마트 파일명,
ISSUE-007 워크플로 분리, ISSUE-008 README CSV.
"""

import threading
from pathlib import Path
from typing import Any

import pytest

mw_mod = pytest.importorskip("ui.main_window")
db_mod = pytest.importorskip("database")

MainWindow = mw_mod.MainWindow
DatabaseManager = db_mod.DatabaseManager

REPO_ROOT = Path(__file__).resolve().parent.parent


def _new_win() -> Any:
    return MainWindow.__new__(MainWindow)


def _stub_toast(monkeypatch: Any) -> list[str]:
    toasted: list[str] = []

    def fake_toast(self: Any, message: str, *args: Any, **kwargs: Any) -> None:
        toasted.append(message)

    monkeypatch.setattr(MainWindow, "_show_toast", fake_toast)
    return toasted


def _entries(*texts: str) -> list:
    from core.models import SubtitleEntry

    return [SubtitleEntry(t) for t in texts]


def test_move_to_alert_hit_searches_archived_entries(monkeypatch: Any) -> None:
    _stub_toast(monkeypatch)
    win = _new_win()
    tail = _entries("최신 발언 1", "최신 발언 2")
    archived = _entries("옛날 특검 발언")
    win.subtitles = tail
    focused: list[tuple[int, str]] = []
    monkeypatch.setattr(
        MainWindow,
        "_focus_loaded_session_result",
        lambda self, index, query="": focused.append((index, query)),
    )
    monkeypatch.setattr(
        MainWindow,
        "_iter_full_session_entries",
        lambda self, *a, **k: iter(list(tail) + list(archived)),
    )
    target_id = str(archived[0].entry_id)

    MainWindow._move_to_alert_hit(
        win, {"entry_id": target_id, "keyword": "특검", "text": "옛날 특검 발언"}
    )
    assert focused == [(len(tail), "특검")]


def test_move_to_alert_hit_falls_back_to_inline_search(monkeypatch: Any) -> None:
    toasted = _stub_toast(monkeypatch)
    win = _new_win()
    win.subtitles = _entries("무관한 발언")
    monkeypatch.setattr(
        MainWindow, "_iter_full_session_entries", lambda self, *a, **k: iter([])
    )
    filled: list[str] = []
    shown: list[bool] = []
    searched: list[bool] = []

    class _FakeInput:
        def setText(self, text: str) -> None:
            filled.append(text)

    win.search_input = _FakeInput()
    monkeypatch.setattr(MainWindow, "_show_search", lambda self: shown.append(True))
    monkeypatch.setattr(
        MainWindow, "_trigger_search_now", lambda self: searched.append(True)
    )

    MainWindow._move_to_alert_hit(
        win, {"entry_id": "no-such-id", "keyword": "특검", "text": ""}
    )
    assert filled == ["특검"]
    assert shown == [True]
    assert searched == [True]
    assert toasted == []


def test_move_to_alert_hit_without_search_input_toasts(monkeypatch: Any) -> None:
    toasted = _stub_toast(monkeypatch)
    win = _new_win()
    win.subtitles = []
    monkeypatch.setattr(
        MainWindow, "_iter_full_session_entries", lambda self, *a, **k: iter([])
    )

    MainWindow._move_to_alert_hit(
        win, {"entry_id": "no-such-id", "keyword": "특검", "text": ""}
    )
    assert toasted == ["원본 엔트리를 찾을 수 없습니다."]


def test_replace_subtitles_clears_alert_history() -> None:
    win = _new_win()
    win.subtitle_lock = threading.Lock()
    win._alert_hits = [
        {"entry_id": "a", "keyword": "특검", "text": "t", "timestamp": ""}
    ]
    win._reset_stream_state_after_subtitle_change = lambda **k: None  # type: ignore[method-assign]
    win._cancel_runtime_search = lambda: None  # type: ignore[method-assign]
    win._invalidate_runtime_segment_caches = lambda: None  # type: ignore[method-assign]
    win._mark_runtime_tail_dirty = lambda: None  # type: ignore[method-assign]
    win._rebuild_stats_cache = lambda: None  # type: ignore[method-assign]
    win._schedule_ui_refresh = lambda **k: None  # type: ignore[method-assign]
    win._current_capture_settings = dict  # type: ignore[method-assign]
    win._runtime_search_revision = 0

    MainWindow._replace_subtitles_and_refresh(win, _entries("새 세션 발언"))
    assert win._alert_hits == []


def test_replace_subtitles_keeps_history_for_undo() -> None:
    win = _new_win()
    win.subtitle_lock = threading.Lock()
    hits = [{"entry_id": "a", "keyword": "특검", "text": "t", "timestamp": ""}]
    win._alert_hits = hits
    win._reset_stream_state_after_subtitle_change = lambda **k: None  # type: ignore[method-assign]
    win._cancel_runtime_search = lambda: None  # type: ignore[method-assign]
    win._invalidate_runtime_segment_caches = lambda: None  # type: ignore[method-assign]
    win._mark_runtime_tail_dirty = lambda: None  # type: ignore[method-assign]
    win._rebuild_stats_cache = lambda: None  # type: ignore[method-assign]
    win._schedule_ui_refresh = lambda **k: None  # type: ignore[method-assign]
    win._current_capture_settings = dict  # type: ignore[method-assign]
    win._runtime_search_revision = 0

    MainWindow._replace_subtitles_and_refresh(
        win, _entries("복원 발언"), keep_alert_history=True
    )
    assert win._alert_hits == hits


class _FakeCombo:
    def __init__(self, current: str = "") -> None:
        self.items: list[tuple[str, str]] = [("전체 위원회", "")]
        self._current = current

    def currentData(self) -> str:
        return self._current

    def blockSignals(self, _block: bool) -> None:
        return None

    def clear(self) -> None:
        self.items = []

    def addItem(self, label: str, data: str) -> None:
        self.items.append((label, data))

    def findData(self, data: str) -> int:
        for i, (_label, value) in enumerate(self.items):
            if value == data:
                return i
        return -1

    def setCurrentIndex(self, index: int) -> None:
        self._current = self.items[index][1]


def test_committee_list_result_populates_open_form(monkeypatch: Any) -> None:
    win = _new_win()
    combo = _FakeCombo(current="본회의")
    win._db_search_form_state = {"combo": combo}

    MainWindow._handle_db_task_result(
        win, "db_committee_list", ["법제사법위원회", "본회의"], {}
    )
    assert win._db_committee_name_cache == ["법제사법위원회", "본회의"]
    assert ("본회의", "본회의") in combo.items
    assert combo.currentData() == "본회의"


def test_committee_list_error_is_silent(monkeypatch: Any) -> None:
    _stub_toast(monkeypatch)
    win = _new_win()
    # QMessageBox가 뜨면 실패 (headless에서도 호출 자체가 문제).
    called: list[str] = []
    import ui.main_window_impl.database_worker as worker_mod

    monkeypatch.setattr(
        worker_mod.QMessageBox, "warning", lambda *a, **k: called.append("warn")
    )
    MainWindow._handle_db_task_error(win, "db_committee_list", "boom", {})
    assert called == []


def test_committee_refresh_skipped_while_shutting_down(monkeypatch: Any) -> None:
    win = _new_win()
    win.db = object()
    win.db_available = True
    win._db_tasks_inflight = set()
    win._is_background_shutdown_active = lambda: True  # type: ignore[method-assign]

    def fail_run(*args: Any, **kwargs: Any) -> bool:
        raise AssertionError("must not start during shutdown")

    monkeypatch.setattr(MainWindow, "_run_db_task", fail_run)
    MainWindow._refresh_db_committee_cache(win)


def test_committee_refresh_uses_background_task(monkeypatch: Any) -> None:
    win = _new_win()
    kicked: list[str] = []

    class _FakeDb:
        def list_committee_names(self) -> list[str]:
            return ["본회의"]

    win.db = _FakeDb()
    win.db_available = True
    win._db_tasks_inflight = set()
    win._is_background_shutdown_active = lambda: False  # type: ignore[method-assign]

    def fake_run(self: Any, task_name: str, worker: Any, **kwargs: Any) -> bool:
        kicked.append(task_name)
        assert worker() == ["본회의"]
        return True

    monkeypatch.setattr(MainWindow, "_run_db_task", fake_run)
    MainWindow._refresh_db_committee_cache(win)
    assert kicked == ["db_committee_list"]


def test_auto_save_prunes_beyond_keep_count(tmp_path: Any, monkeypatch: Any) -> None:
    from core.config import Config

    sessions = tmp_path / "sessions"
    sessions.mkdir()
    monkeypatch.setattr(Config, "SESSION_DIR", str(sessions))
    monkeypatch.setattr(Config, "AUTO_SAVE_LEDGER_FILE", str(tmp_path / "ledger.json"))
    monkeypatch.setattr(Config, "AUTO_SAVED_SESSION_KEEP_COUNT", 3)
    win = _new_win()

    existing = []
    for i in range(5):
        p = sessions / f"auto_{i}.json"
        p.write_text("{}", encoding="utf-8")
        existing.append(str(p))
    outsider = tmp_path / "outside.json"
    outsider.write_text("{}", encoding="utf-8")
    new_path = str(sessions / "auto_new.json")
    Path(new_path).write_text("{}", encoding="utf-8")
    MainWindow._write_auto_save_ledger(win, existing + [str(outsider)])

    MainWindow._prune_old_auto_saved_sessions(win, new_path)

    assert not Path(existing[0]).exists()
    assert not Path(existing[1]).exists()
    assert not Path(existing[2]).exists()
    assert Path(existing[3]).exists() and Path(existing[4]).exists()
    assert Path(new_path).exists()
    assert outsider.exists()
    assert MainWindow._read_auto_save_ledger(win) == existing[3:] + [new_path]


def test_search_date_uses_kst_day_bounds(tmp_path: Any) -> None:
    from core.models import SubtitleEntry

    db = DatabaseManager(str(tmp_path / "history.db"))
    try:
        db.save_session(
            {
                "url": "https://example.com/a",
                "committee_name": "본회의",
                "subtitles": [SubtitleEntry("KST 자정 직후 발언")],
                "duration_seconds": 5,
                "version": "test",
            }
        )
        # KST 2026-12-12 00:30 == UTC 2026-12-11 15:30 으로 되돌린다.
        conn = db._get_connection()
        conn.execute(
            "UPDATE sessions SET created_at = ?",
            ("2026-12-11 15:30:00",),
        )
        conn.commit()

        assert db.search_subtitles(
            "자정", date_from="2026-12-12", date_to="2026-12-12"
        )
        assert (
            db.search_subtitles("자정", date_from="2026-12-11", date_to="2026-12-11")
            == []
        )
        # 다음 날까지 포함하면 조회된다.
        assert db.search_subtitles(
            "자정", date_from="2026-12-11", date_to="2026-12-12"
        )
    finally:
        db.close_all()


def test_save_done_status_keeps_stop_summary(monkeypatch: Any) -> None:
    _stub_toast(monkeypatch)
    win = _new_win()
    statuses: list[tuple[str, str]] = []
    win._set_status = lambda message, level: statuses.append((message, level))  # type: ignore[method-assign]
    win._clear_recovery_state = lambda: None  # type: ignore[method-assign]
    win._clear_session_dirty = lambda *a, **k: True  # type: ignore[method-assign]
    win._resume_pending_deferred_action = lambda: None  # type: ignore[method-assign]
    win._apply_saved_session_db_identity = lambda info: None  # type: ignore[method-assign]
    win.db = None
    win.db_available = False
    win._is_stopping = False
    win._auto_save_status_note = "12문장 · 345자 · 00:10:05"

    MainWindow._handle_message(
        win,
        "session_save_done",
        {
            "saved_count": 12,
            "db_saved": True,
            "snapshot_revision": 1,
            "save_operation_id": "op",
        },
    )
    assert statuses
    assert "12문장" in statuses[-1][0]
    assert "세션 저장 완료" in statuses[-1][0]


def test_save_done_without_auto_note_unchanged(monkeypatch: Any) -> None:
    _stub_toast(monkeypatch)
    win = _new_win()
    statuses: list[tuple[str, str]] = []
    win._set_status = lambda message, level: statuses.append((message, level))  # type: ignore[method-assign]
    win._clear_recovery_state = lambda: None  # type: ignore[method-assign]
    win._clear_session_dirty = lambda *a, **k: True  # type: ignore[method-assign]
    win._resume_pending_deferred_action = lambda: None  # type: ignore[method-assign]
    win._apply_saved_session_db_identity = lambda info: None  # type: ignore[method-assign]
    win.db = None
    win.db_available = False
    win._is_stopping = False

    MainWindow._handle_message(
        win,
        "session_save_done",
        {
            "saved_count": 3,
            "db_saved": True,
            "snapshot_revision": 1,
            "save_operation_id": "op",
        },
    )
    assert statuses[-1][0] == "세션 저장 완료 (3개, DB 저장 포함)"


def test_auto_save_uses_smart_filename(tmp_path: Any, monkeypatch: Any) -> None:
    from core.config import Config
    from core.models import SubtitleEntry

    sessions = tmp_path / "sessions"
    monkeypatch.setattr(Config, "SESSION_DIR", str(sessions))
    monkeypatch.setattr(Config, "AUTO_SAVE_LEDGER_FILE", str(tmp_path / "ledger.json"))
    win = _new_win()
    win.auto_save_session_on_stop = True
    monkeypatch.setattr(MainWindow, "_has_dirty_session", lambda self: True)
    monkeypatch.setattr(
        MainWindow,
        "_build_persistent_entries_snapshot",
        lambda self: [SubtitleEntry("자동 저장 자막")],
    )
    monkeypatch.setattr(
        MainWindow, "_snapshot_runtime_stream_context", lambda self: (None, [])
    )
    win._get_capture_source_url = lambda **k: "https://assembly.webcast.go.kr/main/player.asp?xcode=10"  # type: ignore[method-assign]
    win._get_capture_source_committee = lambda **k: "본회의"  # type: ignore[method-assign]
    monkeypatch.setattr(
        MainWindow, "_build_capture_summary_text", lambda self: "1문장"
    )
    saved: list[str] = []
    monkeypatch.setattr(
        MainWindow,
        "_start_async_session_snapshot_save",
        lambda self, path, entries, **kw: saved.append(path) or True,
    )
    _stub_toast(monkeypatch)

    MainWindow._maybe_auto_save_session_on_stop(win, for_app_exit=False)

    assert len(saved) == 1
    name = Path(saved[0]).name
    assert "본회의" in name and name.endswith(".json")
    assert win._auto_save_status_note == "1문장"


def test_drift_workflow_has_independent_jobs() -> None:
    workflow = (REPO_ROOT / ".github" / "workflows" / "site-drift.yml").read_text(
        encoding="utf-8"
    )
    assert "drift:" in workflow
    assert "live-smoke:" in workflow
    assert "--fail-on-drift" in workflow
    assert "--fail-on-name-drift" in workflow


def test_readme_lists_csv_export_format() -> None:
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "TXT · SRT · VTT · CSV" in readme
