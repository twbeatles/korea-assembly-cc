# -*- coding: utf-8 -*-

from PySide6.QtCore import QEvent, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ui.themes import get_palette

__all__ = [
    "CaptionView",
    "OverlayAnchor",
    "ToastWidget",
    "set_state_property",
]


def set_state_property(widget: QWidget | None, name: str, value: str) -> bool:
    """QSS 선택자용 동적 속성을 갱신하고 변경 시에만 스타일을 다시 적용한다."""
    if widget is None:
        return False
    if widget.property(name) == value:
        return False
    widget.setProperty(name, value)
    style = widget.style()
    if style is not None:
        style.unpolish(widget)
        style.polish(widget)
    widget.update()
    return True


class OverlayAnchor(QObject):
    """overlay 위젯을 host 하단 중앙에 띄워 둔다.

    레이아웃에 넣지 않으므로 표시/숨김 시 주변 위젯이 밀리지 않는다.
    """

    _WATCHED_EVENTS = (QEvent.Type.Resize, QEvent.Type.Show)

    def __init__(self, host: QWidget, overlay: QWidget, bottom_margin: int = 16):
        super().__init__(host)
        self._host = host
        self._overlay = overlay
        self._bottom_margin = bottom_margin
        host.installEventFilter(self)
        overlay.installEventFilter(self)

    def eventFilter(self, a0: QObject | None, a1: QEvent | None) -> bool:
        if a1 is not None and a1.type() in self._WATCHED_EVENTS:
            self.reposition()
        return False

    def reposition(self) -> None:
        self._overlay.adjustSize()
        width = self._overlay.width()
        height = self._overlay.height()
        x = max(0, (self._host.width() - width) // 2)
        y = max(0, self._host.height() - height - self._bottom_margin)
        self._overlay.move(x, y)
        self._overlay.raise_()


class CaptionView(QTextEdit):
    """자막 본문 뷰어: 읽기 좋은 줄 길이 유지 + 자막이 없을 때 안내 표시."""

    emptyActionRequested = Signal()

    # 한글 전각 기준 한 줄 최대 글자 수. 넓은 창에서도 눈이 줄을 놓치지 않게 한다.
    MAX_LINE_CHARS = 56

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setUndoRedoEnabled(False)

        self._side_margin = 0
        self._empty_state = QWidget(self.viewport())
        self._empty_state.setObjectName("captionEmptyState")
        layout = QVBoxLayout(self._empty_state)
        layout.setContentsMargins(24, 12, 24, 12)
        layout.setSpacing(10)
        layout.addStretch()
        self.empty_title = QLabel()
        self.empty_title.setObjectName("emptyTitle")
        self.empty_body = QLabel()
        self.empty_body.setObjectName("emptyBody")
        for label in (self.empty_title, self.empty_body):
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setWordWrap(True)
            layout.addWidget(label)
        self.empty_action = QPushButton()
        self.empty_action.setCursor(Qt.CursorShape.PointingHandCursor)
        self.empty_action.clicked.connect(self.emptyActionRequested)
        layout.addWidget(self.empty_action, 0, Qt.AlignmentFlag.AlignCenter)
        layout.addStretch()
        self._empty_state.hide()

    def set_empty_state(self, title: str, body: str, action: str = "") -> None:
        """빈 화면 안내를 표시한다. ``action``이 비면 버튼을 숨긴다."""
        self.empty_title.setText(title)
        self.empty_body.setText(body)
        self.empty_action.setText(action)
        self.empty_action.setVisible(bool(action))
        self._empty_state.setGeometry(self.viewport().rect())
        self._empty_state.show()

    def clear_empty_state(self) -> None:
        self._empty_state.hide()

    def _update_line_measure(self) -> None:
        limit = self.fontMetrics().horizontalAdvance("가") * self.MAX_LINE_CHARS
        available = self.viewport().width() + self._side_margin * 2
        margin = max(0, (available - limit) // 2)
        if margin != self._side_margin:
            self._side_margin = margin
            self.setViewportMargins(margin, 0, margin, 0)

    def resizeEvent(self, e: QResizeEvent) -> None:
        QTextEdit.resizeEvent(self, e)
        self._update_line_measure()
        self._empty_state.setGeometry(self.viewport().rect())

    def changeEvent(self, e: QEvent) -> None:
        QTextEdit.changeEvent(self, e)
        if e.type() == QEvent.Type.FontChange and hasattr(self, "_side_margin"):
            self._update_line_measure()


# ============================================================
# 토스트 알림 위젯
# ============================================================

class ToastWidget(QFrame):
    """비차단 토스트 알림 위젯 - 스택 처리 지원, 테마 인식 모던 디자인"""

    _TYPES = ("info", "success", "warning", "error")

    def __init__(self, parent, message: str, duration: int = 3000,
                 toast_type: str = "info", y_offset: int = 10, on_close=None,
                 is_dark: bool = True):
        super().__init__(parent)
        self.setObjectName("toastWidget")
        self.on_close = on_close
        self._toast_type = toast_type if toast_type in self._TYPES else "info"

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 14, 8)
        layout.setSpacing(4)

        # 아이콘 (개선된 이모지)
        icons = {"info": "ℹ️", "success": "✅", "warning": "⚠️", "error": "❌"}
        icon_label = QLabel(icons.get(self._toast_type, "ℹ️"))
        icon_label.setObjectName("toastIcon")
        layout.addWidget(icon_label)

        # 메시지
        msg_label = QLabel(message)
        msg_label.setObjectName("toastMessage")
        layout.addWidget(msg_label, 1)

        self.apply_theme(is_dark)
        # 짧은 문장은 한 줄로 두고, 부모보다 길 때만 줄을 바꾼다.
        max_text_width = max(200, (parent.width() if parent else 640) - 160)
        if msg_label.sizeHint().width() > max_text_width:
            msg_label.setWordWrap(True)
            msg_label.setFixedWidth(max_text_width)

        # 위치 설정 (부모 위젯 상단 중앙 + y_offset)
        self.adjustSize()
        if parent:
            parent_rect = parent.rect()
            x = (parent_rect.width() - self.width()) // 2
            self.move(x, y_offset)

        self.show()
        self.raise_()

        # 자동 사라짐
        QTimer.singleShot(duration, self._fade_out)

    def apply_theme(self, is_dark: bool) -> None:
        """현재 테마에 맞춰 토스트 색상을 갱신한다."""
        palette = get_palette(is_dark)
        accent_color = palette[f"state_{self._toast_type}"]
        text_color = palette["text"]

        self.setStyleSheet(f"""
            QFrame#toastWidget {{
                background-color: {palette["surface_alt"]};
                border: 1px solid {accent_color};
                border-radius: 8px;
            }}
            QLabel {{
                color: {text_color};
                font-size: 13px;
                background: transparent;
            }}
            QLabel#toastIcon {{
                font-size: 15px;
                min-width: 22px;
            }}
            QLabel#toastMessage {{
                color: {text_color};
                padding-left: 8px;
            }}
        """)
    
    def _fade_out(self):
        """토스트 사라지기"""
        if self.on_close:
            self.on_close(self)
        self.hide()
        self.deleteLater()
