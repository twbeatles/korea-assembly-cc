# -*- coding: utf-8 -*-
"""A-1 회귀: ui/ 파사드 `__all__` 확립.

- 모든 ui.* 파사드 모듈은 `__all__`을 정의한다.
- `__all__`의 모든 이름은 실제로 존재하고 중복이 없다.
- 테스트가 monkeypatch하는 공개 표면은 `__all__`에 포함된다.
"""

import pytest

MODULES = [
    "ui",
    "ui.dialogs",
    "ui.main_window",
    "ui.main_window_capture",
    "ui.main_window_common",
    "ui.main_window_database",
    "ui.main_window_persistence",
    "ui.main_window_pipeline",
    "ui.main_window_types",
    "ui.main_window_ui",
    "ui.main_window_view",
    "ui.themes",
    "ui.widgets",
]

# tests/에서 모듈 애트리뷰트로 읽거나 monkeypatch하는 공개 표면.
PATCHED_SURFACE = {
    "ui.main_window": {
        "Config",
        "MainWindow",
        "QApplication",
        "QMessageBox",
        "RecoverableWebDriverError",
        "WebDriverWait",
        "utils",
        "webdriver",
    },
    "ui.widgets": {
        "OverlayAnchor",
        "set_state_property",
    },
    "ui.main_window_persistence": {
        "Config",
        "QFileDialog",
        "QMessageBox",
        "utils",
    },
    "ui.main_window_capture": {
        "LiveBroadcastDialog",
        "QMessageBox",
    },
    "ui.main_window_database": {
        "QDialog",
    },
    "ui.main_window_pipeline": {
        "QMessageBox",
    },
}


def test_facade_modules_define_all() -> None:
    for name in MODULES:
        module = pytest.importorskip(name)
        assert isinstance(getattr(module, "__all__", None), list), name
        assert len(module.__all__) == len(set(module.__all__)), name
        for public in module.__all__:
            assert hasattr(module, public), f"{name}.{public}"


def test_patched_surface_is_in_all() -> None:
    for name, expected in PATCHED_SURFACE.items():
        module = pytest.importorskip(name)
        assert expected <= set(module.__all__), name
