# -*- coding: utf-8 -*-
"""QSS가 파일로만 받을 수 있는 체크/화살표 이미지를 ui.icons 도형으로 다시 만든다."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def main() -> int:
    from PySide6.QtGui import QGuiApplication

    from ui.icons import draw_icon_pixmap
    from ui.themes_impl.palettes import _DARK_PALETTE, _LIGHT_PALETTE

    app = QGuiApplication.instance() or QGuiApplication([])
    target = ROOT / "assets" / "ui"
    target.mkdir(parents=True, exist_ok=True)
    for tone, palette in (("dark", _DARK_PALETTE), ("light", _LIGHT_PALETTE)):
        draw_icon_pixmap("check", palette["accent_fg"], 48).save(
            str(target / f"check_{tone}.png")
        )
        draw_icon_pixmap("chevron_down", palette["text_muted"], 48).save(
            str(target / f"chevron_{tone}.png")
        )
    del app
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
