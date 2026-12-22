# -*- coding: utf-8 -*-

"""Qt 표준 버튼(확인/취소/예/아니요)과 기본 메뉴를 한국어로 표시한다."""

from __future__ import annotations

from PySide6.QtCore import QLibraryInfo, QTranslator
from PySide6.QtWidgets import QApplication

__all__ = ["install_korean_qt_translation"]


def install_korean_qt_translation(app: QApplication) -> bool:
    """Qt 번역 파일이 없으면 영어 표시를 유지하고 False를 돌려준다."""
    translator = QTranslator(app)
    directory = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if not translator.load("qtbase_ko", directory):
        return False
    return app.installTranslator(translator)
