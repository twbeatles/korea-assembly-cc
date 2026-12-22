# -*- coding: utf-8 -*-
"""UI/UX 전면 점검(2026-12-23) 회귀 테스트. 상세는 docs/UI_UX_PLAN_20261223.md."""

import re
import time
from datetime import datetime, timedelta
from pathlib import Path

import pytest

pytest.importorskip("ui.main_window")
from PySide6.QtWidgets import QAbstractButton, QApplication, QDialog, QLineEdit, QPushButton  # noqa: E402

from core.config import Config  # noqa: E402
from core.models import SubtitleEntry  # noqa: E402
from tests.test_audit_remediation_20261103 import qt_window as qt_window  # noqa: E402
from ui.dialogs import LiveBroadcastDialog  # noqa: E402
from ui.icons import ICON_NAMES, draw_icon_pixmap  # noqa: E402
from ui.themes import DARK_THEME, LIGHT_THEME, get_palette  # noqa: E402


def _luminance(color: str) -> float:
    channels = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast(a: str, b: str) -> float:
    high, low = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def _entries(count: int = 6) -> list[SubtitleEntry]:
    base = datetime(2026, 12, 22, 14, 0, 0)
    return [
        SubtitleEntry(f"예산 질의 {i}번입니다.", base + timedelta(minutes=2 * i))
        for i in range(count)
    ]


def _pump(app, seconds: float = 0.05) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        app.processEvents()


@pytest.mark.parametrize("is_dark", [True, False])
def test_palette_text_contrast_meets_aa(is_dark: bool) -> None:
    p = get_palette(is_dark)
    foregrounds = ["text", "text_muted", *(k for k in p if k.startswith("state_"))]
    pairs = [(fg, bg) for fg in foregrounds for bg in ("bg", "surface")]
    pairs += [
        ("text", "surface_alt"),
        ("text", "accent_soft"),
        ("accent", "accent_soft"),
        ("accent_fg", "accent"),
        ("accent_fg", "accent_hover"),
        ("selection_text", "selection"),
        ("on_solid", "start_bg"),
        ("on_solid", "start_hover"),
        ("on_solid", "stop_bg"),
        ("on_solid", "stop_hover"),
    ]
    low = {pair: round(_contrast(p[pair[0]], p[pair[1]]), 2) for pair in pairs}
    assert {pair: ratio for pair, ratio in low.items() if ratio < 4.5} == {}


def test_theme_image_files_exist_and_are_bundled() -> None:
    for theme in (DARK_THEME, LIGHT_THEME):
        urls = re.findall(r'url\("([^"]+)"\)', theme)
        assert urls
        assert all(Path(url).is_file() for url in urls)
    assert "('assets/ui', 'assets/ui')" in Path("subtitle_extractor.spec").read_text(
        encoding="utf-8"
    )


def test_every_icon_draws_something(qt_window) -> None:
    for name in ICON_NAMES:
        image = draw_icon_pixmap(name, "#000000", 24).toImage()
        assert any(
            image.pixelColor(x, y).alpha() for x in range(24) for y in range(24)
        ), name


def test_font_size_setting_changes_rendered_caption_size(qt_window) -> None:
    win, app = qt_window
    assert win.font_size == Config.DEFAULT_FONT_SIZE == 12
    win.show()
    sizes = []
    for points in (12, 24):
        win._set_font_size(points)
        _pump(app)
        sizes.append(win.subtitle_text.fontInfo().pixelSize())
    assert sizes[1] > sizes[0] * 1.8


def test_controls_are_not_squashed_at_minimum_size(qt_window) -> None:
    win, app = qt_window
    win.resize(win.minimumSize())
    win.show()
    win._set_preview_text("인식 중인 문장")
    win._show_search()
    _pump(app)
    for widget in (win.url_combo, win.keyword_input, win.live_btn, win.start_btn, win.search_input):
        assert widget.height() >= widget.minimumSizeHint().height()


def test_empty_state_guides_then_disappears(qt_window) -> None:
    win, app = qt_window
    view = win.subtitle_text
    assert not view._empty_state.isHidden()
    assert view.empty_action.text() == "생중계 목록 열기"
    win.is_running = True
    win._apply_capture_controls_state(True)
    assert view.empty_action.isHidden()
    assert "기다리고" in view.empty_title.text()
    win._replace_subtitles_and_refresh(_entries())
    _pump(app)
    assert view._empty_state.isHidden()


def test_theme_shortcut_path_updates_toggle_and_timestamp_color(qt_window) -> None:
    win, _app = qt_window
    before = win.theme_toggle_btn.property("iconName")
    win._toggle_theme()
    assert win.theme_toggle_btn.property("iconName") != before
    assert (
        win._timestamp_fmt.foreground().color().name()
        == get_palette(win.is_dark_theme)["text_muted"]
    )


def test_reopening_search_restores_results(qt_window) -> None:
    win, app = qt_window
    win.show()
    win._replace_subtitles_and_refresh(_entries())
    win._show_search()
    win.search_input.setText("예산")
    win._trigger_search_now()
    assert len(win.search_matches) == 6
    win._hide_search()
    assert win.search_matches == []
    win._show_search()
    _pump(app)
    assert len(win.search_matches) == 6


def test_focus_view_keeps_stats_preference(qt_window) -> None:
    win, _app = qt_window
    win._toggle_stats_panel() if not win.stats_group.isHidden() else None
    win._toggle_top_header()
    assert win.top_header_container.isHidden() and win.focus_view_action.isChecked()
    win._toggle_top_header()
    assert not win.top_header_container.isHidden()
    assert win.stats_group.isHidden()


def test_settings_panel_returns_to_saved_state_after_capture(qt_window) -> None:
    win, _app = qt_window
    win.settings.setValue("settings_panel_visible", True)
    win._set_settings_panel_visible(False)
    win._reset_ui()
    assert not win.settings_group.isHidden() and win.settings_btn.isChecked()


def test_preview_keeps_its_place_only_while_running(qt_window) -> None:
    win, _app = qt_window
    win.is_running = True
    win._set_preview_text("")
    assert not win.preview_frame.isHidden()
    win._reset_ui()
    assert win.preview_frame.isHidden()


def test_icon_only_buttons_have_accessible_names(qt_window) -> None:
    win, _app = qt_window
    unnamed = [
        button.objectName()
        for button in win.findChildren(QAbstractButton)
        if button.property("iconName") and not button.text() and not button.accessibleName()
    ]
    assert unnamed == []


def test_db_search_form_keeps_input_on_invalid_date(qt_window, monkeypatch) -> None:
    win, _app = qt_window
    seen: list[str] = []

    def fake_exec(dialog):
        query, date_from, _date_to = dialog.findChildren(QLineEdit)[:3]
        submit = next(b for b in dialog.findChildren(QPushButton) if b.text() == "검색")
        query.setText("예산")
        date_from.setText("12/22")
        submit.click()
        assert dialog.result() != QDialog.DialogCode.Accepted
        assert date_from.property("invalid") == "true"
        seen.append(query.text())
        date_from.setText("2026-12-22")
        submit.click()
        return dialog.result()

    monkeypatch.setattr(QDialog, "exec", fake_exec)
    result = win._collect_db_search_filters()
    assert seen == ["예산"]
    assert result is not None
    assert result[0] == "예산" and result[1]["date_from"] == "2026-12-22"


def _live_payload() -> dict[str, object]:
    return {
        "ok": True,
        "result": [
            {"xstat": "1", "xcgcd": code, "xcode": code[-1], "xname": name, "time": ""}
            for code, name in (("L1", "가 위원회"), ("L2", "나 위원회"))
        ],
    }


def test_live_dialog_refresh_keeps_list_and_selection() -> None:
    app = QApplication.instance() or QApplication([])
    dialog = LiveBroadcastDialog()
    token = dialog._fetch_request_token
    dialog._on_fetch_done(token, _live_payload())
    assert dialog.tree.currentItem().text(1) == "가 위원회"
    dialog.tree.setCurrentItem(dialog.tree.topLevelItem(1))
    dialog._on_fetch_done(token, _live_payload())
    assert dialog.tree.currentItem().text(1) == "나 위원회"
    dialog._on_fetch_done(token, {"ok": False, "error": "끊김", "error_type": "network"})
    assert dialog.tree.topLevelItemCount() == 2
    assert "새로고침" in dialog.msg_label.text()
    dialog._mark_closing()
    del app


def test_caption_line_height_applies_to_appended_blocks(qt_window) -> None:
    win, _app = qt_window
    win._replace_subtitles_and_refresh(_entries())
    win._render_subtitles(force_full=True)
    block = win.subtitle_text.document().begin()
    heights = set()
    while block.isValid():
        heights.add(block.blockFormat().lineHeight())
        block = block.next()
    assert heights == {float(Config.CAPTION_LINE_HEIGHT_PERCENT)}
