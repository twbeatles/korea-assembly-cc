# -*- coding: utf-8 -*-
"""자막 파이프라인 타이밍 측정 (합성 이벤트, opt-in).

실제 생중계 없이도 재현 가능한 합성 입력으로 다음을 잰다.
- 연속 변경 스트림의 첫 commit 지연·최대 대기 commit 여부
- reset 경계의 대기 후보 flush 여부와 발언 보존
- stable row와 대기 fallback 후보의 겹침 횟수
- 내부 창(4KB)을 넘는 원본 입력 횟수

실행: python scripts/measure_pipeline_timing.py [--check] [--output result.json]
`--check`는 기본 임계값(첫 commit 2.2초 이내·reset 경계 발언 보존)을
어기면 non-zero로 종료한다. Qt 없이 동작하므로 CI·헤드리스에서 돈다.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.live_capture import create_empty_live_capture_ledger
from core.models import CaptureQualityState
from core.subtitle_pipeline import create_empty_capture_state
from ui.main_window import MainWindow

NOW = datetime(2026, 11, 29, 10, 0, 0)

FIRST_COMMIT_BUDGET_MS = 2200


class _FakeTimer:
    def __init__(self) -> None:
        self.active = False
        self.last_msec: int | None = None

    def start(self, msec: int) -> None:
        self.active = True
        self.last_msec = msec

    def stop(self) -> None:
        self.active = False

    def isActive(self) -> bool:
        return self.active


def _build_window() -> Any:
    win: Any = MainWindow.__new__(MainWindow)
    win.is_running = True
    win.subtitle_lock = threading.Lock()
    win.capture_state = create_empty_capture_state()
    win.live_capture_ledger = create_empty_live_capture_ledger()
    win.subtitles = win.capture_state.entries
    win._pending_subtitle_reset_timer = _FakeTimer()
    win._pending_subtitle_reset_source = ""
    win._fallback_commit_timer = _FakeTimer()
    win._fallback_commit_candidate = None
    win._fallback_commit_token = 0
    win._capture_quality = CaptureQualityState()
    win._ensure_capture_runtime_state = lambda: None
    win._normalize_subtitle_text_for_option = lambda text: str(text or "")
    win._current_capture_settings = lambda: {}
    win._apply_capture_pipeline_refresh = lambda **_kwargs: None
    win._mark_session_dirty = lambda: None
    win._invalidate_destructive_undo = lambda: None
    win._schedule_initial_recovery_snapshot_if_needed = lambda _entries: False
    win._build_prepared_entries_snapshot = lambda: list(win.capture_state.entries)
    win._set_preview_text = lambda _text: None
    win._sync_capture_state_entries = lambda force_refresh=False: None
    return win


def _payload(text: str, *, stable: bool = False) -> dict[str, Any]:
    return {
        "raw": text,
        "rows": [
            {"nodeKey": "row1", "text": text, "unstableKey": not stable}
        ],
        "selector": "#viewSubtit .smi_word",
        "source_mode": "smi-window",
    }


def _fire_fallback_timer_if_due(win: Any, now: datetime) -> None:
    candidate = win._fallback_commit_candidate
    timer = win._fallback_commit_timer
    if not candidate or not timer.active or timer.last_msec is None:
        return
    due_at = candidate["first_seen_at"] + timedelta(milliseconds=timer.last_msec)
    if now >= due_at:
        timer.active = False
        MainWindow._commit_fallback_candidate(win, int(candidate["token"]), now)


def _texts(win: Any) -> list[str]:
    return [entry.text for entry in win.capture_state.entries]


def measure_continuous_change(step_ms: int = 200, steps: int = 25) -> dict[str, Any]:
    """200ms 간격으로 자라는 텍스트를 steps회 주입하고 첫 commit 지연을 잰다."""
    win = _build_window()
    words: list[str] = []
    moment = NOW
    first_commit_at: datetime | None = None
    for index in range(steps):
        words.append(f"단어{index}")
        MainWindow._apply_structured_preview_payload(win, _payload(" ".join(words)), moment)
        if first_commit_at is None and win.capture_state.entries:
            first_commit_at = moment
        moment += timedelta(milliseconds=step_ms)
        _fire_fallback_timer_if_due(win, moment)
        if first_commit_at is None and win.capture_state.entries:
            first_commit_at = moment
    latency_ms = (
        (first_commit_at - NOW).total_seconds() * 1000.0
        if first_commit_at is not None
        else None
    )
    return {
        "scenario": "continuous_change",
        "steps": steps,
        "step_ms": step_ms,
        "first_commit_latency_ms": latency_ms,
        "entries": len(win.capture_state.entries),
        "max_wait_commits": win._capture_quality.fallback_max_wait_commits,
        "within_budget": latency_ms is not None and latency_ms <= FIRST_COMMIT_BUDGET_MS,
    }


def measure_reset_boundary() -> dict[str, Any]:
    """후보 대기 중 reset + 새 발언이 들어올 때 직전 발언 보존을 잰다."""
    win = _build_window()
    moment = NOW
    MainWindow._apply_structured_preview_payload(win, _payload("존경하는 위원장님"), moment)
    moment += timedelta(milliseconds=400)
    _fire_fallback_timer_if_due(win, moment)
    moment += timedelta(milliseconds=600)
    MainWindow._apply_structured_preview_payload(
        win, _payload("존경하는 위원장님 이상으로 질의를 마치겠습니다"), moment
    )
    moment += timedelta(milliseconds=200)
    MainWindow._schedule_deferred_subtitle_reset(win, "polling_cleared")
    moment += timedelta(milliseconds=150)
    MainWindow._apply_structured_preview_payload(
        win, _payload("다음은 김철수 위원님 질의하시겠습니다"), moment
    )
    moment += timedelta(milliseconds=400)
    _fire_fallback_timer_if_due(win, moment)
    texts = _texts(win)
    preserved = (
        " ".join(texts[:-1]) == "존경하는 위원장님 이상으로 질의를 마치겠습니다"
        and texts[-1:] == ["다음은 김철수 위원님 질의하시겠습니다"]
    )
    return {
        "scenario": "reset_boundary",
        "preserved_previous_utterance": preserved,
        "entries": len(texts),
        "reset_flushes": win._capture_quality.fallback_reset_flushes,
    }


def measure_stable_overlap() -> dict[str, Any]:
    """stable row와 대기 fallback 후보가 겹치는 경우를 잰다."""
    win = _build_window()
    MainWindow._apply_structured_preview_payload(win, _payload("대기 후보"), NOW)
    pending_before = isinstance(win._fallback_commit_candidate, dict)
    MainWindow._apply_structured_preview_payload(win, _payload("확정 발언", stable=True), NOW)
    return {
        "scenario": "stable_overlap",
        "had_pending_candidate": pending_before,
        "drops": win._capture_quality.stable_row_pending_fallback_drops,
    }


def measure_oversized_raw() -> dict[str, Any]:
    """내부 창을 넘는 원본 입력의 탐지를 잰다."""
    win = _build_window()
    MainWindow._apply_structured_preview_payload(win, _payload("가" * 5000), NOW)
    big = win._capture_quality.oversized_raw_inputs
    win2 = _build_window()
    MainWindow._apply_structured_preview_payload(win2, _payload("보통 자막"), NOW)
    return {
        "scenario": "oversized_raw",
        "oversized_counted": big,
        "normal_counted": win2._capture_quality.oversized_raw_inputs,
    }


def build_report() -> dict[str, Any]:
    measurements = [
        measure_continuous_change(),
        measure_reset_boundary(),
        measure_stable_overlap(),
        measure_oversized_raw(),
    ]
    problems = [
        name
        for name, ok in [
            ("continuous_change", measurements[0]["within_budget"]),
            ("reset_boundary", measurements[1]["preserved_previous_utterance"]),
            (
                "stable_overlap",
                measurements[2]["drops"] == 1
                if measurements[2]["had_pending_candidate"]
                else True,
            ),
            (
                "oversized_raw",
                measurements[3]["oversized_counted"] == 1
                and measurements[3]["normal_counted"] == 0,
            ),
        ]
        if not ok
    ]
    return {
        "ok": not problems,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "measurements": measurements,
        "problems": problems,
    }


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="자막 파이프라인 타이밍 측정 (합성 이벤트)")
    parser.add_argument(
        "--check",
        action="store_true",
        help="임계값(첫 commit 2.2초 이내·reset 경계 보존 등) 위반 시 non-zero로 종료합니다.",
    )
    parser.add_argument(
        "--output",
        default="",
        help="리포트를 저장할 JSON 경로 (비우면 stdout만 출력합니다).",
    )
    parser.add_argument(
        "--live-url",
        default="",
        help="실제 국회 의사중계 URL로 N초간 실측한다 (Chrome 필요, headless).",
    )
    parser.add_argument(
        "--live-seconds",
        type=float,
        default=60.0,
        help="실측 수집 시간(초). 15~300 사이로 클램프된다.",
    )
    return parser.parse_args(argv)


def _clamp_live_seconds(value: float) -> float:
    try:
        seconds = float(value)
    except (TypeError, ValueError):
        return 60.0
    return min(300.0, max(15.0, seconds))


def measure_live(url: str, seconds: float) -> dict[str, Any]:
    """실제 URL로 headless 수집을 seconds초간 돌려 지표를 잰다.

    종료는 항상 _stop() → DB worker 종료 → 창 정리 순으로 bounded 처리한다.
    방송이 없으면 entries 0건 + 사유 기록으로 정상 종료한다(실패 아님).
    """
    import shutil
    import tempfile
    import time

    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication

    from core.config import Config
    from core.url_policy import validate_assembly_url
    from ui.main_window import MainWindow

    normalized_url, url_error = validate_assembly_url(url)
    if normalized_url is None:
        return {
            "scenario": "live",
            "ok": False,
            "url": str(url or ""),
            "error": url_error or "올바른 국회 의사중계 URL이 아닙니다.",
        }
    seconds = _clamp_live_seconds(seconds)
    tmp_root = Path(tempfile.mkdtemp(prefix="kacc-live-measure-"))
    patched = {
        "STORAGE_DIR": ".",
        "SESSION_DIR": "sessions",
        "BACKUP_DIR": "backups",
        "REALTIME_DIR": "realtime",
        "RUNTIME_SESSION_DIR": "backups/runtime",
        "DATABASE_PATH": "test.db",
        "RECOVERY_STATE_FILE": "recovery.json",
        "PRESET_FILE": "presets.json",
        "URL_HISTORY_FILE": "history.json",
        "SETTINGS_INI_PATH": "settings.ini",
        "LOG_DIR": "logs",
    }
    saved: dict[str, object] = {}
    for field, relative in patched.items():
        saved[field] = getattr(Config, field)
        setattr(Config, field, str(tmp_root / relative))
    import os as _os

    _os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_root))

    app = QApplication.instance()
    created_app = False
    if app is None:
        app = QApplication(["kacc-live-measure"])
        created_app = True
    win: Any = None
    started_at = time.monotonic()
    try:
        win = MainWindow()
        try:
            win.headless_check.setChecked(True)
        except Exception:
            pass
        try:
            win.url_combo.setEditText(normalized_url)
        except Exception:
            pass
        try:
            if not str(win.selector_combo.currentText() or "").strip():
                win.selector_combo.setEditText(Config.DEFAULT_SELECTORS[0])
        except Exception:
            pass
        win._start()
        pump_errors = 0
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            try:
                app.processEvents()
            except Exception:
                pump_errors += 1
            try:
                win._process_message_queue()
            except Exception:
                pump_errors += 1
            time.sleep(0.1)
            if not bool(getattr(win, "is_running", False)):
                worker = getattr(win, "worker", None)
                if worker is None or not bool(worker.is_alive()):
                    break
        entries = list(getattr(win, "capture_state", None).entries or []) if getattr(win, "capture_state", None) is not None else []
        quality_state = getattr(win, "_capture_quality", None)
        quality = quality_state.to_dict() if quality_state is not None else {}
        connection = str(getattr(win, "connection_status", "") or "")
        try:
            win._stop()
        except Exception:
            pass
        for _ in range(50):
            try:
                app.processEvents()
            except Exception:
                break
            worker = getattr(win, "worker", None)
            if worker is None or not bool(worker.is_alive()):
                break
            time.sleep(0.1)
        try:
            win._shutdown_db_worker(timeout=10.0)
        except Exception:
            pass
        return {
            "scenario": "live",
            "ok": True,
            "url": normalized_url,
            "seconds": seconds,
            "elapsed": round(time.monotonic() - started_at, 1),
            "entries": len(entries),
            "connection": connection,
            "quality": quality,
            "pump_errors": pump_errors,
        }
    except Exception as exc:
        return {
            "scenario": "live",
            "ok": False,
            "url": normalized_url,
            "seconds": seconds,
            "elapsed": round(time.monotonic() - started_at, 1),
            "error": str(exc),
        }
    finally:
        try:
            if win is not None:
                try:
                    win._begin_background_shutdown()
                except Exception:
                    pass
                try:
                    win.close()
                except Exception:
                    pass
                try:
                    win.deleteLater()
                except Exception:
                    pass
            try:
                app.processEvents()
                app.processEvents()
            except Exception:
                pass
        finally:
            shutil.rmtree(str(tmp_root), ignore_errors=True)
        for field, value in saved.items():
            try:
                setattr(Config, field, value)
            except Exception:
                pass
        _ = created_app


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    logging.disable(logging.INFO)
    try:
        if str(getattr(args, "live_url", "") or "").strip():
            report = measure_live(
                str(args.live_url), float(getattr(args, "live_seconds", 60.0))
            )
            problems: list[str] = [] if report.get("ok") else ["live_harness"]
            report = {**report, "problems": problems}
        else:
            report = build_report()
    except Exception as exc:
        print(
            json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2)
        )
        return 1
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
    print(text)
    if args.check and (not report.get("ok") or bool(report.get("problems"))):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
