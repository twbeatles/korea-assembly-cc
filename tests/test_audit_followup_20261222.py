"""PROJECT_AUDIT.md (2026-12-22) 후속 수정 회귀 테스트.

ISSUE-001 run별 중지 신호, ISSUE-002 최초 접속 네트워크 오류 재시도, ISSUE-003 종료 의사 보존,
ISSUE-004 저장 확인 자막 수, ISSUE-005 HWP 재시도, G-1 무자막·방송 종료 알림,
H-1 재연결 뒤 행 번호 재사용, H-2 복구 탐색 부분 결과, H-3 DB 스트리밍 잠금 범위.
"""

from __future__ import annotations

import threading
import time
from types import SimpleNamespace
from typing import Any

import pytest
from selenium.common.exceptions import TimeoutException, WebDriverException

from core.config import Config
from core.file_io import atomic_write_json
from core.models import SubtitleEntry
from core.recovery_candidates import discover_recovery_candidates
from core.resource_budget import ResourceLimitExceeded
from tests.test_audit_remediation_20261103 import NOW, qt_window  # noqa: F401
from ui.main_window_common import NoBroadcastError, RecoverableWebDriverError

LIVE_URL = "https://assembly.webcast.go.kr/main/player.asp?xcode=10&xcgcd=DCM000010224400201"


@pytest.fixture(autouse=True)
def _no_modal(monkeypatch: pytest.MonkeyPatch) -> None:
    """예상 밖의 오류 창이 떠서 테스트가 멈추지 않게 한다."""
    from PySide6.QtWidgets import QMessageBox

    for name in ("critical", "warning", "information"):
        monkeypatch.setattr(
            QMessageBox, name, staticmethod(lambda *_a, **_k: QMessageBox.StandardButton.Ok)
        )
    monkeypatch.setattr(QMessageBox, "exec", lambda _self: 0)


def _wait_until(app: Any, predicate: Any, timeout: float = 5.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    return bool(predicate())


class _Driver:
    def __init__(self) -> None:
        self.current_url = LIVE_URL
        self.quit_called = threading.Event()

    def get(self, _url: str) -> None:
        return None

    def set_page_load_timeout(self, _value: float) -> None:
        return None

    set_script_timeout = set_page_load_timeout
    implicitly_wait = set_page_load_timeout

    def quit(self) -> None:
        self.quit_called.set()


# --- ISSUE-001 -----------------------------------------------------------


def _prepare_capture(win: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Config, "THREAD_STOP_TIMEOUT", 0.1)
    monkeypatch.setattr(Config, "RECONNECT_BASE_DELAY", 0.05)
    monkeypatch.setattr(win, "_get_current_url", lambda: LIVE_URL)
    win.selector_combo.setCurrentText("#viewSubtit")
    win._raise_if_no_broadcast_landing = lambda *_a: None
    win._activate_subtitle = lambda _driver: True
    win._resolve_active_selector = lambda _driver, candidates: (candidates, candidates[0])
    win._inject_mutation_observer = lambda *_a, **_k: (False, ())
    win._check_driver_health = lambda _driver: (1, "ok")
    win._read_subtitle_probe_by_selectors = lambda *_a, **_k: {"text": "", "found": True}
    win._find_subtitle_selector = lambda _driver: ""


def test_restart_does_not_revive_previous_worker_blocked_in_chrome_start(
    qt_window, monkeypatch
) -> None:
    win, app = qt_window
    _prepare_capture(win, monkeypatch)
    release_first = threading.Event()
    created: list[_Driver] = []

    def create(_options: object) -> _Driver:
        first = not created
        driver = _Driver()
        created.append(driver)
        if first:
            release_first.wait(5)
        return driver

    win._create_chrome_driver = create
    win._start()
    old_worker = win.worker
    assert _wait_until(app, lambda: len(created) == 1)
    win._stop()
    assert old_worker.is_alive()

    win._start()
    new_worker = win.worker
    try:
        assert _wait_until(app, lambda: len(created) == 2 and win.driver is created[1])
        release_first.set()
        old_worker.join(3)
        assert not old_worker.is_alive()
        assert created[0].quit_called.is_set()
        assert new_worker.is_alive()
        assert win.driver is created[1]
        assert len(created) == 2
    finally:
        release_first.set()
        win._stop()
        new_worker.join(3)
        old_worker.join(3)


def test_stopped_worker_does_not_retry_after_restart(qt_window) -> None:
    win, _app = qt_window
    old_stop = threading.Event()
    old_stop.set()
    win.stop_event = threading.Event()  # 새 run의 신호
    win._get_reconnect_delay = lambda _attempt: 0.0
    attempts: list[int] = []

    def fail(*_a: Any, **_k: Any) -> Any:
        attempts.append(1)
        raise RecoverableWebDriverError("invalid session id")

    win._open_capture_driver_session = fail
    with win._bind_worker_stop_event(old_stop):
        with pytest.raises(RecoverableWebDriverError):
            win._open_initial_capture_driver_session(object(), LIVE_URL, ".row")
    assert len(attempts) <= 1
    assert win._worker_stop_event() is win.stop_event


def test_stop_reports_browser_still_starting(qt_window, monkeypatch) -> None:
    win, app = qt_window
    _prepare_capture(win, monkeypatch)
    release = threading.Event()
    started = threading.Event()

    def create(_options: object) -> _Driver:
        started.set()
        release.wait(5)
        return _Driver()

    win._create_chrome_driver = create
    toasts: list[str] = []
    win._show_toast = lambda message, *_a, **_k: toasts.append(str(message))
    win._start()
    worker = win.worker
    assert _wait_until(app, started.is_set)
    win._stop()
    release.set()
    worker.join(3)
    assert any("이전 Chrome" in message for message in toasts)


# --- ISSUE-002 -----------------------------------------------------------


@pytest.mark.parametrize(
    "error",
    [
        WebDriverException("unknown error: net::ERR_NAME_NOT_RESOLVED"),
        WebDriverException("unknown error: net::ERR_CONNECTION_REFUSED"),
        TimeoutException("timeout: Timed out receiving message from renderer: 30.000"),
    ],
)
def test_initial_navigation_retries_transient_network_error(qt_window, monkeypatch, error) -> None:
    win, _app = qt_window
    _prepare_capture(win, monkeypatch)
    drivers: list[_Driver] = []

    def create(_options: object) -> _Driver:
        driver = _Driver()
        if not drivers:

            def broken_get(_url: str) -> None:
                raise error

            driver.get = broken_get  # type: ignore[method-assign]
        drivers.append(driver)
        return driver

    win._create_chrome_driver = create
    result = win._open_initial_capture_driver_session(object(), LIVE_URL, "#viewSubtit")
    assert len(drivers) == 2
    assert result[0] is drivers[1]
    assert drivers[0].quit_called.is_set()


@pytest.mark.parametrize(
    "error, expected",
    [
        (WebDriverException("unknown error: net::ERR_CERT_DATE_INVALID"), WebDriverException),
        (WebDriverException("unexpected alert: 잘못된 요청"), NoBroadcastError),
    ],
)
def test_initial_navigation_does_not_retry_permanent_error(
    qt_window, monkeypatch, error, expected
) -> None:
    win, _app = qt_window
    _prepare_capture(win, monkeypatch)
    attempts: list[int] = []

    def create(_options: object) -> _Driver:
        attempts.append(1)
        driver = _Driver()

        def broken_get(_url: str) -> None:
            raise error

        driver.get = broken_get  # type: ignore[method-assign]
        return driver

    win._create_chrome_driver = create
    with pytest.raises(expected):
        win._open_initial_capture_driver_session(object(), LIVE_URL, "#viewSubtit")
    assert len(attempts) == 1


# --- ISSUE-003 -----------------------------------------------------------


class _Tray:
    def __init__(self) -> None:
        self.messages: list[str] = []

    def isVisible(self) -> bool:
        return True

    def showMessage(self, *args: Any) -> None:
        self.messages.append(str(args[1]))

    def hide(self) -> None:
        return None


def _patch_question(monkeypatch: pytest.MonkeyPatch, answers: dict[str, Any]) -> None:
    from PySide6.QtWidgets import QMessageBox

    def question(*args: Any, **_kwargs: Any) -> Any:
        for prefix, answer in answers.items():
            if str(args[1]).startswith(prefix):
                return answer
        raise AssertionError(f"예상하지 못한 확인 창: {args[1]}")

    monkeypatch.setattr(QMessageBox, "question", staticmethod(question))


def test_tray_exit_with_save_really_exits(qt_window, monkeypatch, tmp_path) -> None:
    from PySide6.QtWidgets import QMessageBox

    win, app = qt_window
    button = QMessageBox.StandardButton
    _patch_question(monkeypatch, {"트레이": button.No, "종료 확인": button.Save})
    target = tmp_path / "saved.json"
    win._choose_session_snapshot_path = lambda **_k: str(target)
    win.minimize_to_tray = True
    win.tray_icon = _Tray()
    win._replace_subtitles_and_refresh([SubtitleEntry("자막", NOW)])
    win._mark_session_dirty()
    win.is_running = True

    win.close()
    assert _wait_until(app, win._is_background_shutdown_active)
    assert target.exists()
    assert win.tray_icon.messages == []


def test_cancelled_tray_quit_keeps_minimize_setting(qt_window, monkeypatch) -> None:
    from PySide6.QtWidgets import QMessageBox

    win, _app = qt_window
    _patch_question(monkeypatch, {"종료": QMessageBox.StandardButton.No})
    win.minimize_to_tray = True
    win.tray_icon = _Tray()
    win.is_running = True
    win._quit_from_tray()
    win.is_running = False
    assert win.minimize_to_tray is True

    # 취소한 종료 의사는 남지 않아 다음 닫기는 다시 트레이로 간다.
    win.close()
    assert win.tray_icon.messages
    assert not win._is_background_shutdown_active()
    win.minimize_to_tray = False


# --- ISSUE-004 -----------------------------------------------------------


def test_dirty_prompt_counts_archived_subtitles(qt_window, monkeypatch) -> None:
    from PySide6.QtWidgets import QMessageBox

    win, _app = qt_window
    seen: list[str] = []

    def question(*args: Any, **_kwargs: Any) -> Any:
        seen.append(str(args[2]))
        return QMessageBox.StandardButton.Cancel

    monkeypatch.setattr(QMessageBox, "question", staticmethod(question))
    win._replace_subtitles_and_refresh([SubtitleEntry("가", NOW), SubtitleEntry("나", NOW)])
    win._mark_session_dirty()
    win._runtime_archived_count = 500
    try:
        win._run_after_dirty_session_action("종료", lambda: None)
    finally:
        win._runtime_archived_count = 0
    assert "502개" in seen[0]


# --- ISSUE-005 -----------------------------------------------------------


@pytest.mark.parametrize("shutting_down, expected", [(False, 2), (True, 1)])
def test_hwp_retry_depends_on_shutdown_not_capture_stop(
    qt_window, monkeypatch, tmp_path, shutting_down, expected
) -> None:
    from PySide6.QtWidgets import QFileDialog

    win, _app = qt_window
    attempts: list[int] = []

    def dispatch(*_a: Any) -> Any:
        attempts.append(1)
        raise RuntimeError("COM busy")

    def load(name: str) -> Any:
        if name == "win32com.client":
            return SimpleNamespace(Dispatch=dispatch)
        raise ImportError(name)

    win._import_optional_module = load
    monkeypatch.setattr(
        QFileDialog, "getSaveFileName", staticmethod(lambda *_a, **_k: (str(tmp_path / "a.hwp"), ""))
    )
    win._emit_control_message = lambda *_a, **_k: None
    win._replace_subtitles_and_refresh([SubtitleEntry("자막", NOW)])
    jobs: list[Any] = []
    win._save_in_background = lambda job, path, *_a: jobs.append((job, path))
    win._save_hwp()
    win.stop_event.set()  # 수집을 중지한 상태
    win._is_background_shutdown_active = lambda: shutting_down
    job, path = jobs[0]
    with pytest.raises(Exception):
        job(path)
    del win._is_background_shutdown_active
    assert len(attempts) == expected


# --- G-1 -----------------------------------------------------------------


def _idle_window(win: Any, rows: object) -> list[str]:
    win.is_running = True
    win._activate_capture_run()
    win.connection_status = "connected"
    win._set_capture_source_metadata(LIVE_URL, "본회의")
    win.start_time = time.time() - Config.CAPTION_IDLE_NOTICE_SECONDS - 5
    win.capture_state.last_observer_event_at = None
    win._fetch_live_list = lambda: rows
    messages: list[str] = []
    win._show_toast = lambda message, *_a, **_k: messages.append(str(message))
    return messages


def _row(xstat: str) -> dict[str, object]:
    return {
        "ok": True,
        "result": [
            {"xcgcd": "DCM000010224400201", "xcode": "10", "xname": "본회의", "xstat": xstat}
        ],
    }


@pytest.mark.parametrize(
    "rows, expected",
    [
        (_row("1"), "방송은 진행 중"),
        (_row("0"), "방송이 종료된 것으로 보입니다"),
        ({"ok": True, "result": []}, "방송이 종료된 것으로 보입니다"),
        ({"ok": False, "error": "x"}, "방송 상태를 확인하지 못했습니다"),
    ],
)
def test_caption_idle_notice_reports_broadcast_state(qt_window, rows, expected) -> None:
    win, app = qt_window
    messages = _idle_window(win, rows)
    try:
        win._check_caption_idle()
        assert _wait_until(app, lambda: any(expected in message for message in messages))
        count = len(messages)
        win._check_caption_idle()
        win._wait_active_background_threads(timeout=3)
        app.processEvents()
        assert len(messages) == count  # 같은 무자막 구간에서 반복하지 않는다.
        assert win.is_running  # 자동으로 중지하지 않는다.
    finally:
        win.is_running = False


def test_caption_idle_notice_skips_recent_caption_and_reconnecting(qt_window) -> None:
    win, _app = qt_window
    _idle_window(win, _row("1"))
    calls: list[int] = []
    win._fetch_live_list = lambda: calls.append(1)
    try:
        win.connection_status = "reconnecting"
        win._check_caption_idle()
        win.connection_status = "connected"
        win.capture_state.preview_text = "새 자막"
        win._check_caption_idle()
        win._wait_active_background_threads(timeout=3)
        assert calls == []
    finally:
        win.is_running = False


def test_keepalive_of_unchanged_caption_does_not_hide_idle_state(qt_window) -> None:
    win, app = qt_window
    win._replace_subtitles_and_refresh([SubtitleEntry("산회를 선포합니다", NOW)])
    messages = _idle_window(win, _row("0"))
    try:
        win._handle_keepalive("산회를 선포합니다")  # 마지막 문장이 화면에 남은 상태
        win._check_caption_idle()
        assert _wait_until(app, lambda: any("종료된 것으로" in m for m in messages))
    finally:
        win.is_running = False


def test_caption_idle_result_from_previous_run_is_ignored(qt_window) -> None:
    win, _app = qt_window
    messages = _idle_window(win, _row("1"))
    try:
        win._handle_caption_idle_result({"run_id": -1, "state": "ended", "idle_seconds": 700})
        assert messages == []
    finally:
        win.is_running = False


# --- H-1 -----------------------------------------------------------------


def _rows(*items: tuple[str, str]) -> dict[str, Any]:
    return {
        "raw": " ".join(text for _key, text in items),
        "rows": [
            {"nodeKey": key, "text": text, "speakerChannel": "unknown", "unstableKey": False}
            for key, text in items
        ],
        "selector": "#viewSubtit .smi_word",
        "frame_path": [],
    }


def _texts(win: Any) -> list[str]:
    return [entry.text for entry in win.subtitles]


def test_reused_row_number_after_reconnect_keeps_previous_caption(qt_window) -> None:
    win, _app = qt_window
    win._apply_structured_preview_payload(_rows(("class:stxt1", "예산안을 심사하겠습니다")), now=NOW)
    win._apply_structured_preview_payload(_rows(("class:stxt2", "제안설명을 듣겠습니다")), now=NOW)
    win._on_capture_reconnected({"attempt": 1})
    win._apply_structured_preview_payload(_rows(("class:stxt1", "다음은 법률안을 상정합니다")), now=NOW)
    win._apply_structured_preview_payload(_rows(("class:stxt2", "의결하겠습니다")), now=NOW)
    assert _texts(win) == [
        "예산안을 심사하겠습니다",
        "제안설명을 듣겠습니다",
        "다음은 법률안을 상정합니다",
        "의결하겠습니다",
    ]


def test_same_row_continues_growing_after_reconnect(qt_window) -> None:
    win, _app = qt_window
    win._apply_structured_preview_payload(_rows(("class:stxt7", "예산안을 심사하")), now=NOW)
    win._on_capture_reconnected({"attempt": 1})
    win._apply_structured_preview_payload(_rows(("class:stxt7", "예산안을 심사하겠습니다")), now=NOW)
    assert _texts(win) == ["예산안을 심사하겠습니다"]


def test_renumbered_replay_right_after_reconnect_is_not_duplicated(qt_window) -> None:
    win, _app = qt_window
    win._apply_structured_preview_payload(
        _rows(("class:stxt1", "예산안을 심사하겠습니다"), ("class:stxt2", "제안설명을 듣겠습니다")),
        now=NOW,
    )
    win._on_capture_reconnected({"attempt": 1})
    win._apply_structured_preview_payload(_rows(("class:stxt1", "제안설명을 듣겠습니다")), now=NOW)
    assert _texts(win) == ["예산안을 심사하겠습니다", "제안설명을 듣겠습니다"]


# --- H-2 -----------------------------------------------------------------


@pytest.mark.parametrize(
    "option", [{"max_candidates": 2}, {"max_total_bytes": 60}, {"max_paths": 1}]
)
def test_recovery_scan_returns_partial_result_when_limit_callback_given(tmp_path, option) -> None:
    import os

    for index in range(3):
        path = tmp_path / f"backup_{index}.json"
        atomic_write_json(path, {"created": f"2026-12-2{index}T00:00:00", "subtitles": []})
        os.utime(path, (1_000_000 + index, 1_000_000 + index))
    (tmp_path / "runtime" / "empty").mkdir(parents=True)
    limits: list[str] = []
    candidates = discover_recovery_candidates(
        recovery_state_file=tmp_path / "missing.json",
        backup_dir=tmp_path,
        runtime_session_dir=tmp_path / "runtime",
        on_limit=lambda exc: limits.append(exc.resource),
        **option,
    )
    assert limits
    assert candidates[0].path.name == "backup_2.json"  # 최신 후보를 먼저 확인한다.


def test_recovery_scan_cancel_is_never_reported_as_partial(tmp_path) -> None:
    atomic_write_json(tmp_path / "backup_0.json", {"subtitles": []})
    with pytest.raises(ResourceLimitExceeded):
        discover_recovery_candidates(
            recovery_state_file=tmp_path / "missing.json",
            backup_dir=tmp_path,
            runtime_session_dir=tmp_path / "runtime",
            cancel_check=lambda: True,
            on_limit=lambda _exc: None,
        )


# --- H-3 -----------------------------------------------------------------


def _saved_db(tmp_path: Any, count: int) -> tuple[Any, int]:
    from core.database_manager import DatabaseManager

    db = DatabaseManager(str(tmp_path / "stream.db"))
    session_id = db.save_session(
        {"url": LIVE_URL, "subtitles": [SubtitleEntry(f"자막 {i}", NOW).to_dict() for i in range(count)]}
    )
    return db, session_id


def test_subtitle_stream_releases_database_lock_between_batches(tmp_path) -> None:
    db, session_id = _saved_db(tmp_path, 5)
    try:
        stream = iter(db.iter_session_subtitles(session_id, batch_size=2))
        texts = [next(stream)["text"]]
        acquired: list[bool] = []

        def probe() -> None:
            ok = db.lock.acquire(timeout=1)
            acquired.append(ok)
            if ok:
                db.lock.release()

        thread = threading.Thread(target=probe)
        thread.start()
        thread.join(3)
        texts.extend(row["text"] for row in stream)
        assert acquired == [True]
        assert texts == [f"자막 {i}" for i in range(5)]
    finally:
        db.close_all()


def test_subtitle_stream_fails_when_session_deleted_midway(tmp_path) -> None:
    db, session_id = _saved_db(tmp_path, 5)
    try:
        stream = iter(db.iter_session_subtitles(session_id, batch_size=2))
        next(stream)
        assert db.delete_session(session_id)
        with pytest.raises(RuntimeError):
            list(stream)
    finally:
        db.close_all()


def test_subtitle_stream_keeps_order_with_null_and_duplicate_sequence(tmp_path) -> None:
    from core.database_manager import DatabaseManager

    db = DatabaseManager(str(tmp_path / "s.db"))
    try:
        session_id = db.save_session(
            {"subtitles": [SubtitleEntry(f"문장 {index}", NOW) for index in range(7)]}
        )
        with db.lock:
            connection = db._get_connection()
            ids = [
                row["id"]
                for row in connection.execute("SELECT id FROM subtitles ORDER BY id").fetchall()
            ]
            for row_id, sequence in zip(ids, [None, None, None, 1, 1, 1, 2]):
                connection.execute(
                    "UPDATE subtitles SET sequence = ? WHERE id = ?", (sequence, row_id)
                )
            connection.commit()
        for batch_size in (1, 2, 3, 10):
            rows = list(db.iter_session_subtitles(session_id, batch_size=batch_size))
            assert [row["text"] for row in rows] == [f"문장 {index}" for index in range(7)]
    finally:
        db.close_all()
