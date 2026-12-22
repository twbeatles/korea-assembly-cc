# -*- coding: utf-8 -*-

"""Dark/Light semantic palettes (SRP: 색상 토큰만 소유).

본문·보조 텍스트·상태색은 놓이는 배경에서 4.5:1 이상을 유지한다
(`tests/test_ui_ux_refresh_20261223.py`가 확인한다).
"""

from __future__ import annotations

_DARK_PALETTE = {
    "bg": "#0d1117",
    "surface": "#161b22",
    "surface_alt": "#21262d",
    "surface_hover": "#2d333b",
    "border": "#30363d",
    "border_strong": "#6e7681",
    "text": "#e6edf3",
    "text_muted": "#9da7b3",
    "accent": "#58a6ff",
    "accent_hover": "#79b8ff",
    "accent_fg": "#0d1117",
    "accent_soft": "#152a45",
    "selection": "#1f5fae",
    "selection_text": "#ffffff",
    "start_bg": "#1a7f37",
    "start_hover": "#176f30",
    "stop_bg": "#cf222e",
    "stop_hover": "#b31d28",
    "on_solid": "#ffffff",
    "danger_soft": "#3a1a1d",
    "btn_disabled_bg": "#161b22",
    "btn_disabled_text": "#6e7681",
    "scrollbar_handle": "#484f58",
    "scrollbar_handle_hover": "#6e7681",
    # 상태 표시(상태 라벨/연결 칩/토스트) 전용 전경색
    "state_info": "#58a6ff",
    "state_success": "#3fb950",
    "state_warning": "#d29922",
    "state_error": "#ff7b72",
    "state_running": "#bc8cff",
    "state_idle": "#9da7b3",
}

_LIGHT_PALETTE = {
    "bg": "#ffffff",
    "surface": "#f6f8fa",
    "surface_alt": "#eaeef2",
    "surface_hover": "#dfe4ea",
    "border": "#d0d7de",
    "border_strong": "#818b98",
    "text": "#1f2328",
    "text_muted": "#57606a",
    "accent": "#0969da",
    "accent_hover": "#0757b5",
    "accent_fg": "#ffffff",
    "accent_soft": "#eaf3ff",
    "selection": "#0969da",
    "selection_text": "#ffffff",
    "start_bg": "#1a7f37",
    "start_hover": "#176f30",
    "stop_bg": "#cf222e",
    "stop_hover": "#b31d28",
    "on_solid": "#ffffff",
    "danger_soft": "#ffebe9",
    "btn_disabled_bg": "#f6f8fa",
    "btn_disabled_text": "#818b98",
    "scrollbar_handle": "#afb8c1",
    "scrollbar_handle_hover": "#818b98",
    # 상태 표시(상태 라벨/연결 칩/토스트) 전용 전경색
    "state_info": "#0969da",
    "state_success": "#1a7f37",
    "state_warning": "#8a5a00",
    "state_error": "#cf222e",
    "state_running": "#8250df",
    "state_idle": "#57606a",
}
