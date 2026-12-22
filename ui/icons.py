# -*- coding: utf-8 -*-

"""앱 공용 선 아이콘 (SRP: 24x24 격자 벡터를 QIcon으로 그리기).

이모지는 글꼴·테마에 따라 색과 크기가 달라져 컨트롤 아이콘으로 쓰지 않는다.
QtSvg는 frozen 번들에서 제외되므로 QPainterPath로 직접 그린다.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QAbstractButton, QWidget

__all__ = [
    "ICON_NAMES",
    "draw_icon_pixmap",
    "make_icon",
    "refresh_icons",
    "set_button_icon",
]

_GRID = 24.0
_STROKE = 1.8

# 도형: ("line", x1, y1, x2, y2, ...) 꺾은선 / ("rect", x, y, w, h, r) / ("circle", cx, cy, r)
#       ("arc", x, y, w, h, 시작각, 회전각) / 이름 앞 "fill-" 은 채움
_SHAPES: dict[str, tuple[tuple, ...]] = {
    "save": (
        ("line", 12, 4, 12, 15),
        ("line", 7.5, 10.5, 12, 15, 16.5, 10.5),
        ("line", 4.5, 15, 4.5, 19.5, 19.5, 19.5, 19.5, 15),
    ),
    "search": (("circle", 10.5, 10.5, 6), ("line", 15, 15, 20, 20)),
    "copy": (
        ("rect", 9, 9, 11, 11, 2),
        ("line", 5.5, 15, 4, 15, 4, 4, 15, 4, 15, 5.5),
    ),
    "reflow": (
        ("line", 4, 6, 20, 6),
        ("line", 4, 12, 17, 12),
        ("arc", 14, 12, 6, 6, 90, -180),
        ("line", 17, 18, 12, 18),
        ("line", 14.5, 15.5, 12, 18, 14.5, 20.5),
        ("line", 4, 18, 8, 18),
    ),
    "trash": (
        ("line", 4, 7, 20, 7),
        ("line", 9, 7, 9, 4, 15, 4, 15, 7),
        ("line", 6, 7, 7, 20, 17, 20, 18, 7),
        ("line", 10, 11, 10, 16),
        ("line", 14, 11, 14, 16),
    ),
    "settings": (
        ("line", 4, 7, 12, 7),
        ("circle", 14.5, 7, 2.5),
        ("line", 17, 7, 20, 7),
        ("line", 4, 17, 7, 17),
        ("circle", 9.5, 17, 2.5),
        ("line", 12, 17, 20, 17),
    ),
    "stats": (
        ("line", 4, 20, 20, 20),
        ("line", 7, 16, 7, 11),
        ("line", 12, 16, 12, 5),
        ("line", 17, 16, 17, 8),
    ),
    "sun": (
        ("circle", 12, 12, 4),
        ("line", 12, 3, 12, 4.5),
        ("line", 12, 19.5, 12, 21),
        ("line", 3, 12, 4.5, 12),
        ("line", 19.5, 12, 21, 12),
        ("line", 5.6, 5.6, 6.7, 6.7),
        ("line", 17.3, 17.3, 18.4, 18.4),
        ("line", 5.6, 18.4, 6.7, 17.3),
        ("line", 17.3, 6.7, 18.4, 5.6),
    ),
    "moon": (("moon",),),
    "play": (("fill-line", 7.5, 5, 18.5, 12, 7.5, 19),),
    "stop": (("fill-rect", 6, 6, 12, 12, 1.5),),
    "record": (("fill-circle", 12, 12, 5),),
    "chevron_up": (("line", 6, 15, 12, 9, 18, 15),),
    "chevron_down": (("line", 6, 9, 12, 15, 18, 9),),
    "arrow_down": (
        ("line", 12, 5, 12, 19),
        ("line", 6, 13, 12, 19, 18, 13),
    ),
    "close": (("line", 6, 6, 18, 18), ("line", 18, 6, 6, 18)),
    "tag": (
        ("line", 4, 4, 12, 4, 20, 12, 12, 20, 4, 12, 4, 4),
        ("circle", 8.3, 8.3, 1.2),
    ),
    "broadcast": (
        ("fill-circle", 12, 12, 2),
        ("arc", 7, 7, 10, 10, -45, 90),
        ("arc", 7, 7, 10, 10, 135, 90),
        ("arc", 3, 3, 18, 18, -45, 90),
        ("arc", 3, 3, 18, 18, 135, 90),
    ),
    "committee": (
        ("line", 4, 9, 12, 4, 20, 9, 4, 9),
        ("line", 6.5, 12, 6.5, 17),
        ("line", 12, 12, 12, 17),
        ("line", 17.5, 12, 17.5, 17),
        ("line", 4, 20, 20, 20),
    ),
    "expand": (
        ("line", 9, 4, 4, 4, 4, 9),
        ("line", 15, 4, 20, 4, 20, 9),
        ("line", 9, 20, 4, 20, 4, 15),
        ("line", 15, 20, 20, 20, 20, 15),
    ),
    "collapse": (
        ("line", 4, 9, 9, 9, 9, 4),
        ("line", 20, 9, 15, 9, 15, 4),
        ("line", 4, 15, 9, 15, 9, 20),
        ("line", 20, 15, 15, 15, 15, 20),
    ),
    "bell": (
        ("line", 5, 17, 19, 17, 17, 14, 17, 10),
        ("arc", 7, 5, 10, 10, 0, 180),
        ("line", 7, 10, 7, 14, 5, 17),
        ("line", 10.5, 20, 13.5, 20),
    ),
    "check": (("line", 5, 12.5, 10, 17.5, 19, 7),),
}

ICON_NAMES = tuple(_SHAPES)


def _shape_path(shape: tuple) -> QPainterPath:
    kind = str(shape[0]).removeprefix("fill-")
    values = shape[1:]
    path = QPainterPath()
    if kind == "line":
        points = [QPointF(values[i], values[i + 1]) for i in range(0, len(values), 2)]
        path.moveTo(points[0])
        for point in points[1:]:
            path.lineTo(point)
    elif kind == "rect":
        x, y, w, h, radius = values
        path.addRoundedRect(QRectF(x, y, w, h), radius, radius)
    elif kind == "circle":
        cx, cy, radius = values
        path.addEllipse(QPointF(cx, cy), radius, radius)
    elif kind == "arc":
        x, y, w, h, start, sweep = values
        rect = QRectF(x, y, w, h)
        path.arcMoveTo(rect, start)
        path.arcTo(rect, start, sweep)
    elif kind == "moon":
        outer = QPainterPath()
        outer.addEllipse(QPointF(12, 12), 8, 8)
        cut = QPainterPath()
        cut.addEllipse(QPointF(16, 8.5), 7, 7)
        path = outer.subtracted(cut)
    return path


def draw_icon_pixmap(name: str, color: str, size: int, ratio: float = 1.0) -> QPixmap:
    """아이콘 하나를 지정 색·크기로 그린다."""
    pixmap = QPixmap(round(size * ratio), round(size * ratio))
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    scale = size * ratio / _GRID
    painter.scale(scale, scale)
    qcolor = QColor(color)
    pen = QPen(qcolor, _STROKE)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    for shape in _SHAPES[name]:
        path = _shape_path(shape)
        if str(shape[0]).startswith("fill-"):
            path.closeSubpath()
            painter.fillPath(path, qcolor)
        else:
            painter.strokePath(path, pen)
    painter.end()
    pixmap.setDevicePixelRatio(ratio)
    return pixmap


def make_icon(name: str, color: str, disabled_color: str, size: int = 18) -> QIcon:
    """일반/비활성 상태를 모두 가진 HiDPI 아이콘을 만든다."""
    icon = QIcon()
    for ratio in (1.0, 1.5, 2.0, 3.0):
        icon.addPixmap(draw_icon_pixmap(name, color, size, ratio), QIcon.Mode.Normal)
        icon.addPixmap(
            draw_icon_pixmap(name, disabled_color, size, ratio), QIcon.Mode.Disabled
        )
    return icon


def set_button_icon(
    button: QAbstractButton,
    name: str,
    palette: dict[str, str],
    *,
    role: str | None = None,
    size: int = 18,
) -> None:
    """버튼 아이콘을 지정한다. ``role``은 팔레트 토큰 이름이다."""
    if role is None:
        role = str(button.property("iconRole") or "text")
    button.setProperty("iconName", name)
    button.setProperty("iconRole", role)
    button.setIconSize(QSize(size, size))
    # "수집 중" 버튼은 비활성이지만 진행 상태를 알리므로 상태색을 그대로 쓴다.
    disabled = palette[role] if name == "record" else palette["btn_disabled_text"]
    button.setIcon(make_icon(name, palette[role], disabled, size))


def refresh_icons(root: QWidget, palette: dict[str, str]) -> None:
    """테마가 바뀌면 ``set_button_icon``으로 지정한 아이콘을 새 색으로 다시 그린다."""
    for button in root.findChildren(QAbstractButton):
        name = button.property("iconName")
        if name:
            set_button_icon(
                button, str(name), palette, size=button.iconSize().width()
            )
