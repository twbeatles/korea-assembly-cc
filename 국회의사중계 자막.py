# -*- coding: utf-8 -*-
"""
국회 의사중계 자막 추출기
- 버전 표기는 README.md 기준
- 참조 코드 기반 안정성 강화
- PySide6 모던 UI
- 추가 기능: 자동저장, 실시간 저장, 검색 필터, URL 히스토리, SRT/VTT 내보내기, 통계, 하이라이트, 세션 저장
"""

import argparse
import json
import os
from pathlib import Path
import sys
import time
from typing import Any, cast

# HiDPI 지원 - PySide6 임포트 전에 설정 필요
os.environ['QT_ENABLE_HIGHDPI_SCALING'] = '1'
os.environ['QT_AUTO_SCREEN_SCALE_FACTOR'] = '1'


_CLI_CONSOLE_ATTACHED = False


def _ensure_cli_console_output() -> None:
    global _CLI_CONSOLE_ATTACHED
    if _CLI_CONSOLE_ATTACHED or os.name != "nt" or not bool(getattr(sys, "frozen", False)):
        return
    _CLI_CONSOLE_ATTACHED = True
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        attached = bool(kernel32.AttachConsole(-1))
        already_attached = int(kernel32.GetLastError()) == 5
        if attached or already_attached:
            sys.stdout = open("CONOUT$", "w", encoding="utf-8", buffering=1)
            sys.stderr = open("CONOUT$", "w", encoding="utf-8", buffering=1)
    except Exception:
        pass


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="국회 의사중계 자막 추출기")
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="GUI 없이 import/resource/storage smoke 검증을 실행합니다.",
    )
    parser.add_argument(
        "--smoke-storage-preflight",
        action="store_true",
        help="GUI 없이 저장소 preflight만 실행합니다.",
    )
    parser.add_argument(
        "--smoke-storage-dir",
        default="",
        help="smoke preflight에 사용할 임시 저장소 루트입니다.",
    )
    parser.add_argument(
        "--smoke-output",
        default="",
        help=(
            "smoke 결과 JSON을 stdout 외에 추가로 기록할 파일 경로입니다. "
            "frozen + console=False 환경에서 stdout이 사라지는 경우 사용합니다."
        ),
    )
    parser.add_argument(
        "--smoke-instantiate-window",
        action="store_true",
        help="--smoke 실행 시 offscreen 가능한 MainWindow() 생성/정리까지 검증합니다.",
    )
    parser.add_argument("--apply-update", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--recover-update", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--update-target", default="", help=argparse.SUPPRESS)
    parser.add_argument("--update-staged", default="", help=argparse.SUPPRESS)
    parser.add_argument("--update-backup", default="", help=argparse.SUPPRESS)
    parser.add_argument("--update-parent-pid", default=0, type=int, help=argparse.SUPPRESS)
    parser.add_argument("--update-expected-sha256", default="", help=argparse.SUPPRESS)
    parser.add_argument("--update-expected-size", default=0, type=int, help=argparse.SUPPRESS)
    parser.add_argument("--update-result-file", default="", help=argparse.SUPPRESS)
    parser.add_argument("--update-no-relaunch", action="store_true", help=argparse.SUPPRESS)
    return parser.parse_args(argv)


def _print_json_line(payload: dict[str, object], *, output_path: str = "") -> None:
    line = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    wrote = False
    original_stdout = getattr(sys, "stdout", None)
    original_stderr = getattr(sys, "stderr", None)
    if _write_json_line(original_stdout, line):
        wrote = True
    elif _write_json_line(original_stderr, line):
        wrote = True

    if not wrote:
        _ensure_cli_console_output()
        if _write_json_line(getattr(sys, "stdout", None), line):
            wrote = True
        elif _write_json_line(getattr(sys, "stderr", None), line):
            wrote = True

    if not wrote and os.name == "nt":
        try:
            with open("CONOUT$", "w", encoding="utf-8", buffering=1) as console:
                console.write(f"{line}\n")
                console.flush()
        except OSError:
            pass

    target = str(output_path or "").strip()
    if not target:
        return
    try:
        out_path = Path(target).resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(line + "\n", encoding="utf-8")
    except Exception:
        # smoke의 신뢰도는 exit code로 판단되므로 파일 기록 실패는 무시한다.
        pass


def _write_json_line(stream: object, line: str) -> bool:
    """스트림에 JSON 한 줄을 기록한다.

    Windows CI 등에서 stdout 인코딩이 cp949/cp1252 이면 한글 payload 가
    UnicodeEncodeError 로 실패한다. 텍스트 기록 실패 시 UTF-8 버퍼 기록과
    reconfigure 를 순서대로 시도한다.
    """
    payload = f"{line}\n"
    write = getattr(stream, "write", None)
    flush = getattr(stream, "flush", None)
    if callable(write):
        try:
            write(payload)
            if callable(flush):
                flush()
            return True
        except (OSError, UnicodeError, ValueError):
            pass

    buffer = getattr(stream, "buffer", None)
    if buffer is not None:
        try:
            buffer.write(payload.encode("utf-8"))
            buffer_flush = getattr(buffer, "flush", None)
            if callable(buffer_flush):
                buffer_flush()
            return True
        except (OSError, ValueError, AttributeError):
            pass

    reconfigure = getattr(stream, "reconfigure", None)
    if callable(reconfigure) and callable(write):
        try:
            reconfigure(encoding="utf-8", errors="replace")
            write(payload)
            if callable(flush):
                flush()
            return True
        except Exception:
            pass
    return False


def _run_storage_preflight_for_cli(storage_dir: str = "") -> tuple[bool, str, dict[str, str]]:
    from core.config import Config, run_storage_preflight

    storage_dir = str(storage_dir or "").strip()
    if storage_dir:
        root = Path(storage_dir).resolve()
        _apply_cli_storage_override(Config, root)
        ok, error = run_storage_preflight(
            root,
            database_path=root / "subtitle_history.db",
            preset_file=root / "committee_presets.json",
            url_history_file=root / "url_history.json",
            recovery_state_file=root / "session_recovery.json",
        )
        return ok, error, {
            "storage_dir": str(root),
            "storage_mode": "override",
        }

    ok, error = Config.run_storage_preflight()
    return ok, error, {
        "storage_dir": str(Config.STORAGE_DIR),
        "storage_mode": str(Config.STORAGE_MODE),
    }


def _apply_cli_storage_override(config_class: Any, root: Path) -> None:
    config_class.STORAGE_DIR = str(root)
    config_class.STORAGE_MODE = "override"
    # Constructor smoke must isolate QSettings as well as JSON/DB files.
    config_class.SETTINGS_INI_PATH = str(root / "settings.ini")
    config_class.LOG_DIR = str(root / "logs")
    config_class.SESSION_DIR = str(root / "sessions")
    config_class.REALTIME_DIR = str(root / "realtime_output")
    config_class.BACKUP_DIR = str(root / "backups")
    config_class.RUNTIME_SESSION_DIR = str(root / "backups" / "runtime_sessions")
    config_class.PRESET_FILE = str(root / "committee_presets.json")
    config_class.URL_HISTORY_FILE = str(root / "url_history.json")
    config_class.RECOVERY_STATE_FILE = str(root / "session_recovery.json")
    config_class.DATABASE_PATH = str(root / "subtitle_history.db")
    # 원장 읽고 쓰기는 `_auto_save_ledger_path()` helper가 SESSION_DIR에서
    # 호출 시점에 계산하지만, 하위 호환 상수도 함께 갱신한다.
    config_class.AUTO_SAVE_LEDGER_FILE = str(root / "sessions" / "auto_save_ledger.json")


def _run_window_instantiation_smoke(
    application_class: Any,
    window_class: Any,
) -> dict[str, object]:
    app = application_class.instance()
    app_created = False
    if app is None:
        app = application_class(["assembly-subtitle-smoke"])
        app_created = True
    if not isinstance(app, application_class):
        raise RuntimeError("QApplication 인스턴스를 초기화할 수 없습니다.")

    window: Any | None = None
    try:
        window = cast(Any, window_class)()
        if window is None:
            raise RuntimeError("MainWindow 인스턴스를 생성할 수 없습니다.")
        window_obj = cast(Any, window)
        title = str(window_obj.windowTitle() or "").strip()
        if not title:
            raise RuntimeError("MainWindow 제목이 비어 있습니다.")
        return {
            "window_instantiated": True,
            "window_title": title,
            "qapplication_created": app_created,
        }
    finally:
        if window is not None:
            try:
                begin_shutdown = getattr(window, "_begin_background_shutdown", None)
                if callable(begin_shutdown):
                    begin_shutdown()
                begin_db_shutdown = getattr(window, "_begin_db_worker_shutdown", None)
                if callable(begin_db_shutdown):
                    begin_db_shutdown()
                shutdown_db = getattr(window, "_shutdown_db_worker", None)
                if callable(shutdown_db):
                    shutdown_db(timeout=1.0)
                window.close()
                window.deleteLater()
            except Exception:
                pass
        try:
            app.processEvents()
            app.processEvents()
        except Exception:
            pass


def _run_smoke(args: argparse.Namespace) -> int:
    output_path = str(getattr(args, "smoke_output", "") or "")
    try:
        from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: F401
        from PySide6.QtGui import QFont  # noqa: F401
        from selenium import webdriver  # noqa: F401

        from core.config import Config
        from core.hwpx_export import build_hwpx_bytes
        from core.live_capture import reconcile_live_capture
        from ui.main_window import MainWindow
    except ImportError as exc:
        _print_json_line(
            {
                "ok": False,
                "kind": "smoke",
                "error_type": "dependency_import",
                "error": str(exc),
            },
            output_path=output_path,
        )
        return 1

    ok, error, storage_payload = _run_storage_preflight_for_cli(args.smoke_storage_dir)
    try:
        from core import utils as _smoke_core_utils
        from core.subtitle_pipeline_impl import incremental as _smoke_incremental
    except ImportError:
        _smoke_core_utils = None
        _smoke_incremental = None

    def _rust_port_live(module: Any, func_name: str, python_module: str) -> bool:
        func = getattr(module, func_name, None) if module is not None else None
        module_name = getattr(func, "__module__", "") or ""
        return bool(module_name) and module_name != python_module

    def _rust_port_load_error(extension_module: str) -> str:
        # 스왑 블록이 이미 sys.path에 .fast/lib을 등록했으므로, 재시도 import의
        # 성공/실패가 현재 환경의 로드 가능 여부를 그대로 보여준다.
        try:
            import importlib as _importlib

            _importlib.import_module(extension_module)
        except Exception as exc:
            return (str(exc) or type(exc).__name__)[:500]
        return ""

    import platform as _platform_mod

    rust_port_modules = {
        "get_word_diff": "fa_core_text_utils_get_word_diff",
        "flatten_subtitle_text": "fa_core_text_utils_flatten_subtitle_text",
        "extract_incremental_text_from_history": (
            "fa_core_subtitle_pipeline_impl_incremental_"
            "extract_incremental_text_from_history"
        ),
    }
    rust_ports = {
        "get_word_diff": _rust_port_live(_smoke_core_utils, "get_word_diff", "core.text_utils"),
        "flatten_subtitle_text": _rust_port_live(
            _smoke_core_utils, "flatten_subtitle_text", "core.text_utils"
        ),
        "extract_incremental_text_from_history": _rust_port_live(
            _smoke_incremental,
            "extract_incremental_text_from_history",
            "core.subtitle_pipeline_impl.incremental",
        ),
    }
    readme_path = Path(Config.get_resource_path("README.md"))
    hwpx_assets_path = Path(Config.get_resource_path("assets/hwpx"))
    resource_ok = readme_path.exists() and hwpx_assets_path.exists()
    imports_ok = MainWindow.__name__ == "MainWindow" and callable(reconcile_live_capture)
    hwpx_error = ""
    try:
        hwpx_ok = build_hwpx_bytes([]).startswith(b"PK")
    except Exception as exc:
        hwpx_ok = False
        hwpx_error = str(exc)
    window_payload: dict[str, object] = {}
    window_ok = True
    if bool(getattr(args, "smoke_instantiate_window", False)):
        try:
            window_payload = _run_window_instantiation_smoke(QApplication, MainWindow)
        except Exception as exc:
            window_ok = False
            window_payload = {
                "window_instantiated": False,
                "window_title": "",
                "error_type": "window_instantiation",
                "error": str(exc),
            }
    smoke_ok = bool(ok and resource_ok and imports_ok and hwpx_ok)
    smoke_ok = bool(smoke_ok and window_ok)
    payload: dict[str, object] = {
        "ok": smoke_ok,
        "kind": "smoke",
        "version": Config.VERSION,
        "storage": storage_payload,
        "storage_preflight": ok,
        "resource_ok": resource_ok,
        "imports_ok": imports_ok,
        "rust_ports": rust_ports,
        # 아키텍처별 폴백 진단용: ARM64 등 .pyd 미지원 환경에서 폴백 사유를 남긴다.
        "python_arch": _platform_mod.machine(),
        "rust_ports_disabled_by_env": bool(os.environ.get("FAST_ANYTHING_DISABLE")),
        "rust_port_errors": {
            name: _rust_port_load_error(module_name)
            for name, module_name in rust_port_modules.items()
        },
        "hwpx_ok": hwpx_ok,
        "error": (error or hwpx_error) if window_ok else str(window_payload.get("error", "")),
    }
    payload.update(window_payload)
    _print_json_line(payload, output_path=output_path)
    return 0 if smoke_ok else 2


def _run_storage_preflight_smoke(args: argparse.Namespace) -> int:
    output_path = str(getattr(args, "smoke_output", "") or "")
    try:
        from core.config import Config
    except ImportError as exc:
        _print_json_line(
            {
                "ok": False,
                "kind": "storage_preflight",
                "error_type": "dependency_import",
                "error": str(exc),
            },
            output_path=output_path,
        )
        return 1

    ok, error, storage_payload = _run_storage_preflight_for_cli(args.smoke_storage_dir)
    _print_json_line(
        {
            "ok": ok,
            "kind": "storage_preflight",
            "version": Config.VERSION,
            "storage": storage_payload,
            "error": error,
        },
        output_path=output_path,
    )
    return 0 if ok else 2


def main(argv: list[str] | None = None) -> int:
    """메인 함수 - 예외 처리 강화"""
    args = _parse_args(sys.argv[1:] if argv is None else argv)
    if args.recover_update:
        from core.update_installer import (
            recover_update_backup, relaunch_updated_executable, write_update_result,
        )
        try:
            restored = recover_update_backup(args.update_target, args.update_backup)
            if restored and args.update_result_file:
                write_update_result(args.update_result_file, {
                    "status": "rolled_back", "target": args.update_target,
                    "backup": args.update_backup, "error": "Interrupted update recovered by user",
                })
            if not args.update_no_relaunch:
                relaunch_updated_executable(args.update_target)
            return 0
        except Exception as exc:
            _print_json_line({"ok": False, "kind": "update_recovery", "error": str(exc)})
            return 1
    if args.apply_update:
        from scripts.apply_update import main as apply_update_main

        return apply_update_main(
            [
                "--target",
                args.update_target,
                "--staged",
                args.update_staged,
                "--backup",
                args.update_backup,
                "--parent-pid",
                str(args.update_parent_pid),
                "--expected-sha256",
                args.update_expected_sha256,
                "--expected-size",
                str(args.update_expected_size),
                "--result-file",
                args.update_result_file,
            ]
            + (["--no-relaunch"] if args.update_no_relaunch else [])
        )
    if args.smoke:
        return _run_smoke(args)
    if args.smoke_storage_preflight:
        return _run_storage_preflight_smoke(args)

    try:
        try:
            from PySide6.QtWidgets import QApplication, QMessageBox
            from PySide6.QtGui import QFont
        except ImportError:
            print("PySide6 필요: pip install PySide6")
            return 1

        try:
            from selenium import webdriver  # noqa: F401
        except ImportError:
            print("selenium 필요: pip install selenium")
            return 1

        from core.config import Config
        from core.logging_utils import ensure_file_logging, logger
        from ui.main_window import MainWindow

        # IDLE 호환성을 위한 이벤트 루프 체크
        app = QApplication.instance()
        if app is None:
            app = QApplication(sys.argv)
        if not isinstance(app, QApplication):
            raise RuntimeError("QApplication 인스턴스를 초기화할 수 없습니다.")

        preflight_ok, preflight_error = Config.run_storage_preflight()
        if not preflight_ok:
            QMessageBox.critical(
                None,
                "저장소 초기화 실패",
                (
                    "필수 저장 경로를 준비하지 못해 프로그램을 시작할 수 없습니다.\n\n"
                    f"저장 모드: {Config.STORAGE_MODE}\n"
                    f"저장 루트: {Config.STORAGE_DIR}\n\n"
                    f"{preflight_error}"
                ),
            )
            return 1
        ensure_file_logging()

        from ui.qt_translation import install_korean_qt_translation

        install_korean_qt_translation(app)
        app.setStyle("Fusion")
        app.setFont(QFont("맑은 고딕", 10))

        window = cast(Any, MainWindow)()
        window.show()

        # IDLE에서 실행 시 exec() 대신 processEvents 사용
        if hasattr(sys, 'ps1'):  # IDLE/인터프리터 환경
            while window.isVisible():
                app.processEvents()
                time.sleep(0.01)
            return 0
        else:
            return int(app.exec())

    except Exception as e:
        from PySide6.QtWidgets import QMessageBox
        from core.logging_utils import logger

        logger.exception(f"프로그램 오류: {e}")
        QMessageBox.critical(None, "오류", f"프로그램 실행 중 오류 발생:\n{e}")
        return 1


if __name__ == '__main__':
    sys.exit(main())
