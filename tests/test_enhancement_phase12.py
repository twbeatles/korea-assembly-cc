"""PROJECT_ENHANCEMENT_PLAN Phase 1+2 회귀 테스트.

E-1 트레이 알림·쿨다운, E-2 스니펫·latest_only, E-3 적중 이력,
E-4 종료 자동 저장, E-5 검색 조건, N-3 CSV, M-1/M-2 CI 게이트.
"""

import csv
import io
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

mw_mod = pytest.importorskip("ui.main_window")
view_search_mod = pytest.importorskip("ui.main_window_impl.view_search")
db_mod = pytest.importorskip("database")

MainWindow = mw_mod.MainWindow
DatabaseManager = db_mod.DatabaseManager

REPO_ROOT = Path(__file__).resolve().parent.parent


def _new_win() -> Any:
    return MainWindow.__new__(MainWindow)


class _FakeTray:
    def __init__(self) -> None:
        self.messages: list[tuple[str, str]] = []

    def showMessage(self, title: str, message: str, *args: Any) -> None:
        self.messages.append((title, message))


class _FakeChip:
    def __init__(self) -> None:
        self.text = ""
        self.visible = False

    def setText(self, text: str) -> None:
        self.text = text

    def setVisible(self, visible: bool) -> None:
        self.visible = visible


def _stub_toast(monkeypatch: Any) -> list[str]:
    toasted: list[str] = []

    def fake_toast(self: Any, message: str, *args: Any, **kwargs: Any) -> None:
        toasted.append(message)

    monkeypatch.setattr(MainWindow, "_show_toast", fake_toast)
    return toasted


def test_alert_hidden_window_shows_tray_once_with_cooldown(monkeypatch: Any) -> None:
    from PySide6.QtWidgets import QSystemTrayIcon

    monkeypatch.setattr(
        QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: True)
    )
    toasted = _stub_toast(monkeypatch)
    win = _new_win()
    win._alert_keywords_cache = [("특검", "특검")]
    win.isVisible = lambda: False  # type: ignore[method-assign]
    win.isMinimized = lambda: False  # type: ignore[method-assign]
    tray = _FakeTray()
    win.tray_icon = tray

    assert MainWindow._check_keyword_alert(win, "특검 도입을 의결합니다") == "특검"
    assert len(tray.messages) == 1
    assert "특검" in tray.messages[0][1]
    assert any("특검" in msg for msg in toasted)

    # 쿨다운 안의 같은 키워드는 트레이가 다시 뜨지 않는다 (토스트는 그대로).
    assert MainWindow._check_keyword_alert(win, "특검 재표결") == "특검"
    assert len(tray.messages) == 1

    # 다른 키워드는 새로 알린다.
    win._alert_keywords_cache = [("특검", "특검"), ("법안", "법안")]
    assert MainWindow._check_keyword_alert(win, "법안 통과") == "법안"
    assert len(tray.messages) == 2


def test_alert_visible_window_skips_tray(monkeypatch: Any) -> None:
    from PySide6.QtWidgets import QApplication, QSystemTrayIcon

    monkeypatch.setattr(
        QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: True)
    )
    alerted: list[Any] = []
    monkeypatch.setattr(QApplication, "alert", staticmethod(lambda *a: alerted.append(a)))
    _stub_toast(monkeypatch)
    win = _new_win()
    win._alert_keywords_cache = [("특검", "특검")]
    win.isVisible = lambda: True  # type: ignore[method-assign]
    win.isMinimized = lambda: False  # type: ignore[method-assign]
    win.isActiveWindow = lambda: False  # type: ignore[method-assign]
    tray = _FakeTray()
    win.tray_icon = tray

    assert MainWindow._check_keyword_alert(win, "특검 통과") == "특검"
    assert tray.messages == []
    assert len(alerted) == 1


def test_alert_no_match_returns_none(monkeypatch: Any) -> None:
    _stub_toast(monkeypatch)
    win = _new_win()
    win._alert_keywords_cache = [("특검", "특검")]
    assert MainWindow._check_keyword_alert(win, "산회합니다") is None
    win._alert_keywords_cache = []
    assert MainWindow._check_keyword_alert(win, "특검 통과") is None


def test_search_snippet_centers_match() -> None:
    win = _new_win()
    body = "가" * 250 + "특검" + "나" * 250
    snippet = MainWindow._build_db_search_snippet(win, body, "특검")
    assert "특검" in snippet
    assert snippet.startswith("…")
    assert snippet.endswith("…")
    assert len(snippet) < len(body)

    short = MainWindow._build_db_search_snippet(win, "특검 통과", "특검")
    assert short == "특검 통과"


def _save_lineage_session(db: Any, lineage: str, text: str) -> int:
    from core.models import SubtitleEntry

    return int(
        db.save_session(
            {
                "url": "https://assembly.webcast.go.kr/main/player.asp?xcode=10",
                "committee_name": "본회의",
                "lineage_id": lineage,
                "subtitles": [SubtitleEntry(text)],
                "duration_seconds": 10,
                "version": "test",
            }
        )
    )


def test_search_latest_only_dedupes_lineage(tmp_path: Any) -> None:
    db = DatabaseManager(str(tmp_path / "history.db"))
    try:
        for i in range(3):
            _save_lineage_session(db, "lineage-1", f"특검 {i}호 법안 심의")
        latest = db.search_subtitles("특검")
        assert len(latest) == 1
        assert "특검 2호" in latest[0]["text"]
        all_versions = db.search_subtitles("특검", latest_only=False)
        assert len(all_versions) == 3
    finally:
        db.close_all()


def test_search_filters_by_committee_and_date(tmp_path: Any) -> None:
    from core.models import SubtitleEntry

    db = DatabaseManager(str(tmp_path / "history.db"))
    try:
        db.save_session(
            {
                "url": "https://example.com/a",
                "committee_name": "법제사법위원회",
                "subtitles": [SubtitleEntry("특검법 상정")],
                "duration_seconds": 5,
                "version": "test",
            }
        )
        db.save_session(
            {
                "url": "https://example.com/b",
                "committee_name": "본회의",
                "subtitles": [SubtitleEntry("특검법 의결")],
                "duration_seconds": 5,
                "version": "test",
            }
        )
        names = db.list_committee_names()
        assert "법제사법위원회" in names and "본회의" in names

        only_law = db.search_subtitles("특검법", committee_name="법제사법위원회")
        assert len(only_law) == 1
        assert only_law[0]["committee_name"] == "법제사법위원회"

        # timezone.utc는 Python 3.10 호환용 (datetime.UTC는 3.11+)
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")  # noqa: UP017
        assert len(db.search_subtitles("특검법", date_from=today)) == 2
        assert db.search_subtitles("특검법", date_from="2999-01-01") == []
        assert db.search_subtitles("특검법", date_to="2000-01-01") == []
        assert db.search_subtitles("   ") == []
    finally:
        db.close_all()


def test_alert_history_records_and_moves(monkeypatch: Any) -> None:
    from core.models import SubtitleEntry

    _stub_toast(monkeypatch)
    win = _new_win()
    chip = _FakeChip()
    win.alert_history_chip = chip
    focused: list[tuple[int, str]] = []
    monkeypatch.setattr(
        MainWindow,
        "_focus_loaded_session_result",
        lambda self, index, query="": focused.append((index, query)),
    )

    entries = [SubtitleEntry("첫 발언"), SubtitleEntry("특검 통과")]
    win.subtitles = entries
    entry_id = str(entries[1].entry_id)
    for keyword in ("특검", "예산", "법안"):
        MainWindow._record_alert_hit(win, entry_id, keyword, f"{keyword} 본문")

    assert chip.text == "🔔 3"
    assert chip.visible is True
    MainWindow._move_to_alert_hit(
        win, {"entry_id": entry_id, "keyword": "특검", "text": "특검 본문"}
    )
    assert focused == [(1, "특검")]

    MainWindow._clear_alert_history(win)
    assert win._alert_hits == []
    assert chip.text == "🔔 0"


def _stub_auto_save_env(monkeypatch: Any, tmp_path: Any, dirty: bool = True) -> dict:
    from core.config import Config

    monkeypatch.setattr(Config, "SESSION_DIR", str(tmp_path / "sessions"))
    monkeypatch.setattr(
        Config, "AUTO_SAVE_LEDGER_FILE", str(tmp_path / "ledger.json")
    )
    calls: dict[str, Any] = {}

    def fake_snapshot(self: Any) -> list:
        from core.models import SubtitleEntry

        return [SubtitleEntry("자동 저장 자막")]

    def fake_stream(self: Any) -> tuple:
        return (None, [])

    def fake_save(self: Any, path: str, entries: list, **kwargs: Any) -> bool:
        calls["path"] = path
        calls["entries"] = entries
        return True

    monkeypatch.setattr(MainWindow, "_build_persistent_entries_snapshot", fake_snapshot)
    monkeypatch.setattr(MainWindow, "_snapshot_runtime_stream_context", fake_stream)
    monkeypatch.setattr(MainWindow, "_start_async_session_snapshot_save", fake_save)
    monkeypatch.setattr(MainWindow, "_has_dirty_session", lambda self: dirty)
    monkeypatch.setattr(
        MainWindow, "_generate_smart_filename", lambda self, ext: f"auto.{ext}"
    )
    monkeypatch.setattr(MainWindow, "_build_capture_summary_text", lambda self: "")
    toasted = _stub_toast(monkeypatch)
    calls["toasted"] = toasted
    return calls


def test_auto_save_on_stop_saves_once_without_dialog(tmp_path: Any, monkeypatch: Any) -> None:
    calls = _stub_auto_save_env(monkeypatch, tmp_path)
    win = _new_win()
    win.auto_save_session_on_stop = True

    MainWindow._maybe_auto_save_session_on_stop(win, for_app_exit=False)

    assert str(calls["path"]).endswith(".json")
    assert Path(calls["path"]).parent.name == "sessions"
    assert len(calls["entries"]) == 1


def test_auto_save_skipped_for_app_exit_disabled_or_clean(
    tmp_path: Any, monkeypatch: Any
) -> None:
    calls = _stub_auto_save_env(monkeypatch, tmp_path)
    win = _new_win()

    win.auto_save_session_on_stop = True
    MainWindow._maybe_auto_save_session_on_stop(win, for_app_exit=True)
    assert "path" not in calls

    win.auto_save_session_on_stop = False
    MainWindow._maybe_auto_save_session_on_stop(win, for_app_exit=False)
    assert "path" not in calls


def test_auto_save_skipped_when_not_dirty(tmp_path: Any, monkeypatch: Any) -> None:
    _stub_auto_save_env(monkeypatch, tmp_path, dirty=False)
    saved: list[str] = []
    monkeypatch.setattr(
        MainWindow,
        "_start_async_session_snapshot_save",
        lambda self, path, entries, **kw: saved.append(path) or True,
    )
    win = _new_win()
    win.auto_save_session_on_stop = True
    MainWindow._maybe_auto_save_session_on_stop(win, for_app_exit=False)
    assert saved == []


def test_search_date_validation_and_summary() -> None:
    win = _new_win()
    assert MainWindow._is_valid_search_date("2026-12-01") is True
    assert MainWindow._is_valid_search_date("2026-13-01") is False
    assert MainWindow._is_valid_search_date("12/01") is False
    summary = MainWindow._format_search_filter_summary(
        win,
        {
            "committee_name": "본회의",
            "date_from": "2026-12-01",
            "date_to": "",
            "latest_only": False,
        },
    )
    assert "본회의" in summary
    assert "2026-12-01" in summary
    assert "이전 저장본 포함" in summary
    assert MainWindow._format_search_filter_summary(win, {}) == ""


def test_csv_sanitizes_formula_and_round_trips(monkeypatch: Any) -> None:
    from core.models import SubtitleEntry

    win = _new_win()
    assert MainWindow._sanitize_csv_cell("=SUM(A1:A2)") == "'=SUM(A1:A2)"
    assert MainWindow._sanitize_csv_cell("+cmd") == "'+cmd"
    assert MainWindow._sanitize_csv_cell("일반 자막, 쉼표 포함") == "일반 자막, 쉼표 포함"

    entries = [
        SubtitleEntry("일반 자막, 쉼표 포함\n개행 포함"),
        SubtitleEntry('=HYPERLINK("x") 따옴표 "포함"'),
    ]
    monkeypatch.setattr(
        MainWindow,
        "_iter_full_session_entries",
        lambda self, prepared, **kw: iter(prepared),
    )
    rows = list(MainWindow._iter_csv_rows(win, entries))
    assert rows[0] == [
        "entry_id",
        "start_time",
        "end_time",
        "text",
        "speaker_changed",
        "speaker_channel",
    ]
    assert len(rows) == 3

    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    for row in rows:
        writer.writerow(row)
    buffer.seek(0)
    parsed = list(csv.reader(io.StringIO(buffer.getvalue())))
    assert len(parsed) == 3
    assert parsed[1][3] == "일반 자막, 쉼표 포함\n개행 포함"
    assert parsed[2][3].startswith("'=HYPERLINK")


def test_csv_export_entry_point_exists() -> None:
    assert callable(getattr(MainWindow, "_save_csv", None))


def test_site_drift_workflow_contract() -> None:
    workflow = (REPO_ROOT / ".github" / "workflows" / "site-drift.yml").read_text(
        encoding="utf-8"
    )
    # 업무시간 외에는 중계가 없어 정기 실행(schedule/cron)을 두지 않고 수동 실행만 허용한다.
    assert "\n  schedule:" not in workflow
    assert "- cron:" not in workflow
    assert "workflow_dispatch" in workflow
    assert "--fail-on-drift" in workflow
    assert "--fail-on-name-drift" in workflow
    assert "drift-report.json" in workflow


def test_pipeline_timing_gate_in_ci() -> None:
    ci = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "measure_pipeline_timing.py --check" in ci


def test_docs_single_source_contract() -> None:
    agents = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    changelog = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    claude = (REPO_ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    gemini = (REPO_ROOT / "GEMINI.md").read_text(encoding="utf-8")
    assert "CHANGELOG.md" in agents
    assert "## v" in changelog
    assert "AGENTS.md" in claude
    assert "AGENTS.md" in gemini
