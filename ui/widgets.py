# -*- coding: utf-8 -*-

from PySide6.QtCore import QEvent, QObject, QTimer
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QFrame, QGroupBox, QHBoxLayout, QLabel, QLayout, QWidget

__all__ = [
    "CollapsibleGroupBox",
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


class CollapsibleGroupBox(QGroupBox):
    """접기/펼치기 가능한 그룹박스 - 클릭으로 내용 숨기기/보이기"""
    
    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self._is_collapsed = False
        self._title = title
        self._animation = None
        self._content_widget = None
        
        # 제목 설정 (접기 아이콘 포함)
        self._update_title()
        
        # 클릭 가능하게 설정
        self.setCheckable(False)
        
        # 스타일 설정 - 제목 클릭 가능하게
        self.setStyleSheet(self.styleSheet() + """
            CollapsibleGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 8px;
            }
        """)
    
    def _update_title(self):
        """접기/펼치기 상태에 따라 제목 업데이트"""
        icon = "▼" if not self._is_collapsed else "▶"
        self.setTitle(f"{icon} {self._title}")
    
    def mousePressEvent(self, event: QMouseEvent | None) -> None:
        """제목 영역 클릭 시 접기/펼치기"""
        if event is None:
            return
        # 제목 영역 (상단 30px) 클릭 감지
        if event.pos().y() < 25:
            self.toggle_collapsed()
        else:
            super().mousePressEvent(event)
    
    def toggle_collapsed(self):
        """접기/펼치기 토글"""
        self._is_collapsed = not self._is_collapsed
        self._update_title()
        
        # 내용 위젯들 숨기기/보이기
        layout = self.layout()
        if layout:
            for i in range(layout.count()):
                item = layout.itemAt(i)
                if item is None:
                    continue
                widget = item.widget()
                if widget:
                    widget.setVisible(not self._is_collapsed)
                # 레이아웃 아이템 (중첩 레이아웃)
                else:
                    child_layout = item.layout()
                    if child_layout is not None:
                        self._set_layout_visible(child_layout, not self._is_collapsed)
        
        # 크기 조정
        if self._is_collapsed:
            self.setMaximumHeight(35)
        else:
            self.setMaximumHeight(16777215)  # QWIDGETSIZE_MAX
    
    def _set_layout_visible(self, layout: QLayout, visible: bool) -> None:
        """레이아웃 내 모든 위젯 가시성 설정"""
        for i in range(layout.count()):
            item = layout.itemAt(i)
            if item is None:
                continue
            widget = item.widget()
            if widget:
                widget.setVisible(visible)
            else:
                child_layout = item.layout()
                if child_layout is not None:
                    self._set_layout_visible(child_layout, visible)
    
    def is_collapsed(self) -> bool:
        """현재 접힘 상태 반환"""
        return self._is_collapsed
    
    def set_collapsed(self, collapsed: bool):
        """접힘 상태 설정"""
        if self._is_collapsed != collapsed:
            self.toggle_collapsed()


# ============================================================
# 토스트 알림 위젯
# ============================================================

class ToastWidget(QFrame):
    """비차단 토스트 알림 위젯 - 스택 처리 지원, 테마 인식 모던 디자인"""

    # (accent, dark_bg, light_bg)
    _PALETTE = {
        "info": ("#58a6ff", "#1c2128", "#0969da", "#ffffff"),
        "success": ("#3fb950", "#10231a", "#2da44e", "#f3fbf5"),
        "warning": ("#d29922", "#241f12", "#9a6700", "#fff8e6"),
        "error": ("#f85149", "#241418", "#cf222e", "#fff0f0"),
    }

    def __init__(self, parent, message: str, duration: int = 3000,
                 toast_type: str = "info", y_offset: int = 10, on_close=None,
                 is_dark: bool = True):
        super().__init__(parent)
        self.setObjectName("toastWidget")
        self.on_close = on_close
        self._toast_type = toast_type if toast_type in self._PALETTE else "info"

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(10)

        # 아이콘 (개선된 이모지)
        icons = {"info": "ℹ️", "success": "✅", "warning": "⚠️", "error": "❌"}
        icon_label = QLabel(icons.get(self._toast_type, "ℹ️"))
        icon_label.setObjectName("toastIcon")
        layout.addWidget(icon_label)

        # 메시지
        msg_label = QLabel(message)
        msg_label.setObjectName("toastMessage")
        msg_label.setWordWrap(True)
        layout.addWidget(msg_label, 1)

        self.apply_theme(is_dark)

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
        accent, dark_bg, accent_light, light_bg = self._PALETTE[self._toast_type]
        if is_dark:
            bg_color = dark_bg
            accent_color = accent
            text_color = "#e6edf3"
        else:
            bg_color = light_bg
            accent_color = accent_light
            text_color = "#24292f"

        self.setStyleSheet(f"""
            QFrame#toastWidget {{
                background-color: {bg_color};
                border: 1px solid {accent_color};
                border-left: 4px solid {accent_color};
                border-radius: 10px;
                padding: 12px;
            }}
            QLabel {{
                color: {text_color};
                font-size: 13px;
                font-weight: 500;
                background: transparent;
            }}
            QLabel#toastIcon {{
                font-size: 16px;
                min-width: 24px;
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


# ============================================================
# 자막 데이터 클래스
# ============================================================

