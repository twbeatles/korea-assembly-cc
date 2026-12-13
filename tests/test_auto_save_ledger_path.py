# -*- coding: utf-8 -*-
"""B-1 회귀: 자동 저장 원장 경로가 저장소 재지정을 따라간다.

`Config.AUTO_SAVE_LEDGER_FILE`은 클래스 정의 시점에 고정되므로
`Config.SESSION_DIR` monkeypatch나 `_apply_cli_storage_override`를
따라가지 않았다. 원장 읽고 쓰기는 `_auto_save_ledger_path()` helper가
호출 시점에 `Config.SESSION_DIR`에서 계산한다.
"""

import importlib.util
from pathlib import Path
from typing import Any

import pytest

mw_mod = pytest.importorskip("ui.main_window")

MainWindow = mw_mod.MainWindow

REPO_ROOT = Path(__file__).resolve().parent.parent


def _new_win() -> Any:
    return MainWindow.__new__(MainWindow)


def test_ledger_follows_session_dir_monkeypatch(
    tmp_path: Any, monkeypatch: Any
) -> None:
    """SESSION_DIR만 바꿔도 원장이 그 폴더 아래에 생긴다."""
    from core.config import Config

    sessions = tmp_path / "sessions"
    sessions.mkdir()
    monkeypatch.setattr(Config, "SESSION_DIR", str(sessions))
    win = _new_win()

    MainWindow._write_auto_save_ledger(win, [str(sessions / "a.json")])

    assert (sessions / "auto_save_ledger.json").is_file()
    assert MainWindow._read_auto_save_ledger(win) == [str(sessions / "a.json")]


def test_cli_storage_override_moves_ledger(
    tmp_path: Any, monkeypatch: Any
) -> None:
    """`_apply_cli_storage_override` 뒤 원장이 override root 아래에 있다."""
    from core.config import Config

    entry = REPO_ROOT / "국회의사중계 자막.py"
    spec = importlib.util.spec_from_file_location("assembly_entry", entry)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    touched = (
        "STORAGE_DIR",
        "STORAGE_MODE",
        "SETTINGS_INI_PATH",
        "LOG_DIR",
        "SESSION_DIR",
        "REALTIME_DIR",
        "BACKUP_DIR",
        "RUNTIME_SESSION_DIR",
        "PRESET_FILE",
        "URL_HISTORY_FILE",
        "RECOVERY_STATE_FILE",
        "DATABASE_PATH",
        "AUTO_SAVE_LEDGER_FILE",
    )
    for name in touched:
        monkeypatch.setattr(Config, name, getattr(Config, name))

    root = (tmp_path / "override").resolve()
    module._apply_cli_storage_override(Config, root)

    assert Path(Config.AUTO_SAVE_LEDGER_FILE) == (
        root / "sessions" / "auto_save_ledger.json"
    )
