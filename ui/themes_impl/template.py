# -*- coding: utf-8 -*-

"""QSS template (SRP: 스타일 구조만 소유)."""

from __future__ import annotations

from string import Template

# ============================================================
# QSS 템플릿 (string.Template, $토큰)
#
# 자막 본문(QTextEdit)과 미리보기에는 font-size를 두지 않는다.
# QSS 크기는 setFont()보다 우선해 "글자 크기" 설정을 무효로 만든다.
# ============================================================

_THEME_TEMPLATE = Template(
    """
QMainWindow, QWidget {
    background-color: $bg;
    color: $text;
    font-family: '맑은 고딕', 'Malgun Gothic', 'Segoe UI', sans-serif;
}
QLabel, QCheckBox {
    background: transparent;
    color: $text;
}
QFrame { border: none; }
QToolTip {
    background-color: $surface_alt;
    color: $text;
    border: 1px solid $border_strong;
    padding: 6px;
}

/* ===== 버튼 ===== */
QPushButton, QToolButton {
    background-color: $surface_alt;
    color: $text;
    border: 1px solid $border;
    border-radius: 6px;
    padding: 6px 12px;
    min-height: 20px;
    font-size: 13px;
}
QPushButton:hover, QToolButton:hover {
    background-color: $surface_hover;
    border-color: $border_strong;
}
QPushButton:pressed, QToolButton:pressed { background-color: $border; }
QPushButton:focus, QToolButton:focus { border: 1px solid $accent; }
QPushButton:disabled, QToolButton:disabled {
    background-color: $btn_disabled_bg;
    color: $btn_disabled_text;
    border-color: $border;
}
QPushButton[role="primary"] {
    background-color: $accent;
    color: $accent_fg;
    border-color: $accent;
    font-weight: 600;
}
QPushButton[role="primary"]:hover { background-color: $accent_hover; }
QPushButton[role="primary"]:focus { border: 1px solid $text; }
QPushButton[role="danger"] { color: $state_error; }
QPushButton[role="danger"]:hover {
    background-color: $danger_soft;
    border-color: $state_error;
}
QPushButton[role="primary"]:disabled, QPushButton[role="danger"]:disabled {
    background-color: $btn_disabled_bg;
    color: $btn_disabled_text;
    border-color: $border;
}
QPushButton::menu-indicator {
    image: url("$icon_chevron");
    subcontrol-origin: padding;
    subcontrol-position: center right;
    width: 12px;
    height: 12px;
    right: 8px;
}
QPushButton#presetButton { padding-right: 26px; }

/* 수집 시작/중지 */
QPushButton#startBtn, QPushButton#stopBtn {
    color: $on_solid;
    font-weight: 600;
    padding: 6px 16px;
}
QPushButton#startBtn { background-color: $start_bg; border-color: $start_bg; }
QPushButton#startBtn:hover { background-color: $start_hover; }
QPushButton#stopBtn { background-color: $stop_bg; border-color: $stop_bg; }
QPushButton#stopBtn:hover { background-color: $stop_hover; }
QPushButton#startBtn:focus, QPushButton#stopBtn:focus { border: 1px solid $text; }
QPushButton#startBtn:disabled, QPushButton#stopBtn:disabled {
    background-color: $btn_disabled_bg;
    color: $btn_disabled_text;
    border: 1px solid $border;
}
/* 수집 중 시작 버튼 - 비활성이지만 '진행 중' 상태로 보이게 */
QPushButton#startBtn[capturing="true"]:disabled {
    background-color: $surface;
    color: $state_success;
    border: 1px solid $state_success;
}

/* 도구 모음: 평소에는 배경 없이, 켜진 토글은 강조색으로 */
QPushButton#toolbarButton, QToolButton#saveButton {
    background-color: transparent;
    border-color: transparent;
    padding: 5px 10px;
}
QPushButton#toolbarButton:hover, QToolButton#saveButton:hover {
    background-color: $surface_alt;
    border-color: $border;
}
QPushButton#toolbarButton:focus, QToolButton#saveButton:focus { border-color: $accent; }
QPushButton#toolbarButton:checked {
    background-color: $accent_soft;
    color: $accent;
}
QPushButton#toolbarButton:disabled {
    background-color: transparent;
    border-color: transparent;
    color: $btn_disabled_text;
}
QToolButton#saveButton { padding-right: 28px; }
QToolButton#saveButton::menu-button {
    border: none;
    border-left: 1px solid $border;
    width: 22px;
}
QToolButton#saveButton::menu-arrow {
    image: url("$icon_chevron");
    width: 12px;
    height: 12px;
}

/* 최신 자막 플로팅 버튼 */
QPushButton#scrollToBottom {
    background-color: $accent;
    color: $accent_fg;
    border: 1px solid $accent;
    border-radius: 16px;
    padding: 5px 14px;
    font-weight: 600;
}
QPushButton#scrollToBottom:hover { background-color: $accent_hover; }

/* ===== 입력 ===== */
QLineEdit, QComboBox {
    background-color: $bg;
    color: $text;
    border: 1px solid $border_strong;
    border-radius: 6px;
    padding: 6px 10px;
    min-height: 20px;
    font-size: 13px;
    selection-background-color: $selection;
    selection-color: $selection_text;
    placeholder-text-color: $text_muted;
}
QLineEdit:focus, QComboBox:focus { border: 1px solid $accent; }
QLineEdit:disabled, QComboBox:disabled {
    background-color: $btn_disabled_bg;
    color: $text_muted;
    border-color: $border;
}
QLineEdit[invalid="true"] { border: 1px solid $state_error; }
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: center right;
    border: none;
    width: 28px;
}
QComboBox::down-arrow {
    image: url("$icon_chevron");
    width: 14px;
    height: 14px;
}
QComboBox QAbstractItemView {
    background-color: $surface;
    color: $text;
    border: 1px solid $border_strong;
    selection-background-color: $accent_soft;
    selection-color: $text;
    padding: 4px;
    outline: none;
}

QCheckBox {
    spacing: 7px;
    font-size: 13px;
    padding: 3px 4px;
    border: 1px solid transparent;
    border-radius: 4px;
}
QCheckBox:focus { border-color: $accent; }
QCheckBox:disabled { color: $btn_disabled_text; }
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid $border_strong;
    background-color: $bg;
}
QCheckBox::indicator:hover { border-color: $accent; }
QCheckBox::indicator:checked {
    background-color: $accent;
    border-color: $accent;
    image: url("$icon_check");
}
QCheckBox::indicator:disabled {
    background-color: $surface_alt;
    border-color: $border;
}
QCheckBox::indicator:checked:disabled {
    background-color: $border_strong;
    border-color: $border_strong;
}

/* ===== 자막 본문 ===== */
QTextEdit {
    background-color: $bg;
    color: $text;
    border: 1px solid $border;
    border-radius: 8px;
    padding: 12px 16px;
    selection-background-color: $selection;
    selection-color: $selection_text;
}
QTextEdit:focus { border-color: $border_strong; }
QWidget#captionEmptyState { background: transparent; }
QLabel#emptyTitle { font-size: 17px; font-weight: 600; }
QLabel#emptyBody { font-size: 13px; color: $text_muted; }

/* 인식 중(미확정) 자막 */
QFrame#previewFrame {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: 8px;
}
QLabel#previewTitle { color: $state_running; font-weight: 600; font-size: 13px; }
QLabel#previewText { color: $text_muted; }

/* ===== 패널 ===== */
QFrame#settingsPanel, QFrame#statsPanel, QFrame#searchBar {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: 8px;
}
QLabel#fieldLabel { font-size: 13px; color: $text_muted; }
QLabel#panelTitle { font-size: 13px; font-weight: 600; }
QLabel#statName { font-size: 12px; color: $text_muted; }
QLabel#statValue { font-size: 16px; font-weight: 600; }
QLabel#dialogTitle { font-size: 16px; font-weight: 600; }
QLabel#dialogNote { font-size: 12px; color: $text_muted; }
QLabel#formError { font-size: 13px; color: $state_error; }
QLabel#searchCount { color: $text_muted; font-size: 13px; padding: 0 6px; }
QPushButton#iconButton {
    background-color: transparent;
    border-color: transparent;
    padding: 5px;
    min-width: 20px;
}
QPushButton#iconButton:hover { background-color: $surface_hover; }
QPushButton#iconButton:focus { border-color: $accent; }

QGroupBox {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: 8px;
    margin-top: 18px;
    padding: 12px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 6px;
}

/* ===== 목록/표 ===== */
QListWidget, QTreeWidget {
    background-color: $bg;
    border: 1px solid $border;
    border-radius: 8px;
    padding: 4px;
    font-size: 13px;
    outline: none;
}
QListWidget:focus, QTreeWidget:focus { border-color: $accent; }
QListWidget::item, QTreeWidget::item { padding: 7px 8px; }
QListWidget::item:hover, QTreeWidget::item:hover { background-color: $surface_alt; }
QListWidget::item:selected, QTreeWidget::item:selected {
    background-color: $accent_soft;
    color: $text;
}
QHeaderView::section {
    background-color: $surface;
    color: $text_muted;
    border: none;
    border-bottom: 1px solid $border;
    padding: 6px 8px;
    font-size: 12px;
}

/* ===== 진행 표시 ===== */
QProgressBar {
    background-color: $surface_alt;
    border: none;
    border-radius: 3px;
    text-align: center;
}
QProgressBar::chunk { background-color: $accent; border-radius: 3px; }
QProgressBar#captureProgress {
    max-height: 3px;
    min-height: 3px;
    border-radius: 1px;
}
QProgressBar#captureProgress::chunk { border-radius: 1px; }

/* ===== 상태바 ===== */
QFrame#statusBar {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: 8px;
}
QLabel#countLabel { color: $text_muted; font-size: 13px; }

/* 상태 메시지 - statusType 동적 속성으로 색상 결정 */
QLabel#statusLabel, QLabel#statusNote { font-weight: 600; font-size: 13px; }
QLabel#statusLabel[statusType="info"], QLabel#statusNote[statusType="info"] { color: $state_info; }
QLabel#statusLabel[statusType="success"], QLabel#statusNote[statusType="success"] { color: $state_success; }
QLabel#statusLabel[statusType="warning"], QLabel#statusNote[statusType="warning"] { color: $state_warning; }
QLabel#statusLabel[statusType="error"], QLabel#statusNote[statusType="error"] { color: $state_error; }
QLabel#statusLabel[statusType="running"], QLabel#statusNote[statusType="running"] { color: $state_running; }

/* 연결 상태 칩 - connState 동적 속성으로 색상 결정 */
QLabel#connectionIndicator {
    background-color: $bg;
    border: 1px solid $border;
    border-radius: 6px;
    padding: 3px 8px;
    font-size: 13px;
    font-weight: 600;
    color: $state_idle;
}
QLabel#connectionIndicator[connState="connecting"] { color: $state_info; }
QLabel#connectionIndicator[connState="connected"] { color: $state_success; }
QLabel#connectionIndicator[connState="reconnecting"] { color: $state_warning; }
QLabel#connectionIndicator[connState="disconnected"] { color: $state_error; }

/* ===== 메뉴 ===== */
QMenuBar {
    background-color: $surface;
    border-bottom: 1px solid $border;
    padding: 2px 6px;
}
QMenuBar::item { background: transparent; padding: 6px 12px; border-radius: 6px; }
QMenuBar::item:selected { background-color: $surface_hover; }
QMenu {
    background-color: $surface;
    border: 1px solid $border_strong;
    padding: 4px;
}
QMenu::item { padding: 7px 28px; border-radius: 4px; }
QMenu::item:selected { background-color: $accent_soft; color: $text; }
QMenu::item:disabled { color: $btn_disabled_text; background: transparent; }
QMenu::separator { height: 1px; background-color: $border; margin: 4px 8px; }

/* ===== 스크롤바/스플리터 ===== */
QScrollBar:vertical { background: transparent; width: 12px; margin: 2px; }
QScrollBar:horizontal { background: transparent; height: 12px; margin: 2px; }
QScrollBar::handle { background: $scrollbar_handle; border-radius: 4px; }
QScrollBar::handle:vertical { min-height: 36px; }
QScrollBar::handle:horizontal { min-width: 36px; }
QScrollBar::handle:hover { background: $scrollbar_handle_hover; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: none; }
QSplitter::handle { background: transparent; }
"""
)
