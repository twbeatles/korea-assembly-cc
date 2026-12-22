# -*- coding: utf-8 -*-

from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast
from uuid import uuid4

from PySide6.QtWidgets import QCheckBox, QMessageBox

from core import utils
from core.config import Config
from core.file_io import next_available_path
from core.logging_utils import logger
from core.models import CaptureQualityState, SubtitleEntry
from core.timestamp_blocks import (
    DisplayLayout,
    format_interval_label,
    normalize_block_interval,
)
from ui.main_window_impl.contracts import RuntimeHost


RuntimeBase = RuntimeHost if TYPE_CHECKING else object

# worker 스레드마다 자기 run의 중지 신호를 묶어 둔다.
_WORKER_STOP_BINDING = threading.local()


class MainWindowRuntimeDriverMixin(RuntimeBase):
    def _ensure_capture_quality_state(self) -> CaptureQualityState:
        current = self.__dict__.get("_capture_quality")
        if isinstance(current, CaptureQualityState):
            return current
        state = CaptureQualityState.from_mapping(current)
        self._capture_quality = state
        return state

    def _increment_capture_quality(self, name: str, count: int = 1) -> None:
        self._ensure_capture_quality_state().increment(name, count)

    def _get_capture_quality_payload(self) -> dict[str, int]:
        return self._ensure_capture_quality_state().to_dict()

    def _set_capture_quality_payload(self, value: object) -> None:
        self._capture_quality = CaptureQualityState.from_mapping(value)
    @staticmethod
    def _is_settings_status_ok(status_value: object) -> bool:
        if status_value is None:
            return True
        status_name = str(getattr(status_value, "name", "") or "")
        if status_name == "NoError":
            return True
        try:
            if int(cast(Any, status_value)) == 0:
                return True
        except Exception:
            pass
        return str(status_value) in {"0", "NoError", "Status.NoError", "QSettings.Status.NoError"}

    def _save_setting_value(
        self,
        key: str,
        value: object,
        *,
        context: str = "설정 저장",
    ) -> bool:
        settings = self.__dict__.get("settings")
        if settings is None:
            return False
        try:
            settings.setValue(key, value)
            sync = getattr(settings, "sync", None)
            if callable(sync):
                sync()
            status = getattr(settings, "status", None)
            if callable(status):
                status_value = status()
                if not self._is_settings_status_ok(status_value):
                    raise RuntimeError(f"QSettings status={status_value}")
            return True
        except Exception as exc:
            logger.warning("%s 실패 (%s): %s", context, key, exc)
            reporter = getattr(self, "_report_user_visible_warning", None)
            if callable(reporter):
                reporter(f"{context} 실패: {exc}")
            else:
                toaster = getattr(self, "_show_toast", None)
                if callable(toaster):
                    toaster(f"{context} 실패: {exc}", "warning", 4000)
            return False

    def _clear_session_db_identity(self) -> None:
        self.current_session_lineage_id = ""
        self.current_db_session_id = None

    def _ensure_session_lineage_id(self) -> str:
        lineage_id = str(self.__dict__.get("current_session_lineage_id", "") or "").strip()
        if not lineage_id:
            lineage_id = f"session-{uuid4().hex}"
            self.current_session_lineage_id = lineage_id
        return lineage_id

    def _apply_saved_session_db_identity(self, info: dict[str, Any]) -> None:
        if not isinstance(info, dict):
            return
        lineage_id = str(info.get("lineage_id", "") or "").strip()
        if lineage_id:
            self.current_session_lineage_id = lineage_id
        session_id = info.get("db_session_id")
        if session_id is None or session_id == "":
            return
        try:
            self.current_db_session_id = int(session_id)
        except Exception:
            self.current_db_session_id = None

    def _update_realtime_status_indicator(self) -> None:
        label = self.__dict__.get("realtime_status_label")
        if label is None:
            return

        status = str(self.__dict__.get("_realtime_save_status", "inactive") or "inactive")
        path = str(self.__dict__.get("_realtime_save_path", "") or "")
        if status == "active":
            label.setText("💾 실시간 저장 중")
            label.setToolTip(path or "실시간 저장이 정상 동작 중입니다.")
            label.setStyleSheet("color: #3fb950; background: transparent; border: none;")
            label.show()
            return
        if status == "failed":
            label.setText("⚠️ 실시간 저장 실패")
            label.setToolTip(path or "실시간 저장이 실패하여 현재 실행에서 중단되었습니다.")
            label.setStyleSheet("color: #d29922; background: transparent; border: none;")
            label.show()
            return
        if label.isVisible():
            label.hide()
        label.setText("")
        label.setToolTip("")

    def _set_realtime_save_status(self, status: str, *, path: str = "") -> None:
        normalized = str(status or "inactive").strip().lower() or "inactive"
        if normalized not in {"inactive", "active", "failed"}:
            normalized = "inactive"
        self._realtime_save_status = normalized
        self._realtime_save_path = str(path or "")
        self._realtime_save_active = normalized == "active"
        self._update_realtime_status_indicator()

    def _reset_realtime_save_run_state(self) -> None:
        self._realtime_error_count = 0
        self._set_realtime_save_status("inactive")

    def _get_db_degraded_message(self) -> str:
        reason = str(self.__dict__.get("db_degraded_reason", "") or "").strip()
        if reason:
            return reason
        if not bool(self.__dict__.get("db_available", False)):
            return "데이터베이스를 사용할 수 없어 DB 히스토리/검색/통계 기능이 비활성화되었습니다."
        if not bool(self.__dict__.get("fts_available", True)):
            return "FTS 검색을 사용할 수 없어 literal 검색만 동작합니다."
        return ""

    def _update_db_status_indicator(self) -> None:
        label = self.__dict__.get("db_status_label")
        if label is None:
            return

        db_available = bool(self.__dict__.get("db_available", False))
        fts_available = bool(self.__dict__.get("fts_available", False))
        tooltip = self._get_db_degraded_message()
        if not db_available:
            label.setText("⚠️ DB 비활성")
            label.setToolTip(tooltip)
            label.setStyleSheet("color: #ff9800; background: transparent; border: none;")
            label.show()
            return
        if not fts_available:
            label.setText("⚠️ DB 제한 모드")
            label.setToolTip(tooltip)
            label.setStyleSheet("color: #d29922; background: transparent; border: none;")
            label.show()
            return
        if label.isVisible():
            label.hide()
        label.setText("")
        label.setToolTip("")

    def _notify_initial_db_degraded_state(self) -> None:
        if bool(self.__dict__.get("_db_degraded_notified", False)):
            return
        db_available = bool(self.__dict__.get("db_available", False))
        fts_available = bool(self.__dict__.get("fts_available", False))
        if db_available and fts_available:
            return
        message = self._get_db_degraded_message()
        if not message:
            return
        self._db_degraded_notified = True
        self._set_status(message, "warning")
        self._show_toast(message, "warning", 5000)

    def _close_realtime_save_file(self) -> None:
        realtime_file = self.__dict__.get("realtime_file")
        if realtime_file is None:
            return
        try:
            realtime_file.close()
        except Exception:
            pass
        self.realtime_file = None

    def _disable_realtime_save_for_run(
        self,
        *,
        message: str,
        toast_message: str = "",
        error: object | None = None,
    ) -> None:
        if error is not None:
            logger.error("실시간 저장 중단: %s", error)
        self._close_realtime_save_file()
        self._set_capture_source_metadata(
            self.__dict__.get("_capture_source_url", ""),
            self.__dict__.get("_capture_source_committee", ""),
            headless=bool(self.__dict__.get("_capture_source_headless", False)),
            realtime=False,
        )
        self._set_realtime_save_status(
            "failed",
            path=str(message or ""),
        )
        self._set_status("실시간 저장 실패 - 이번 실행에서는 중단됨", "warning")
        if toast_message:
            self._show_toast(toast_message, "warning", 4000)

    def _open_realtime_save_for_run(self) -> bool:
        self._reset_realtime_save_run_state()
        self.realtime_file = None
        if not bool(getattr(self.realtime_save_check, "isChecked", lambda: False)()):
            return False

        try:
            Path(Config.REALTIME_DIR).mkdir(exist_ok=True)
            candidate = Path(Config.REALTIME_DIR) / (
                f"자막_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            )
            handle = None
            for _attempt in range(32):
                try:
                    handle = open(candidate, "x", encoding="utf-8-sig")
                    break
                except FileExistsError:
                    candidate = next_available_path(candidate)
            if handle is None:
                raise FileExistsError(f"realtime path exhausted: {candidate}")
            self.realtime_file = handle
            self._set_realtime_save_status("active", path=str(candidate))
            return True
        except Exception as e:
            logger.error("실시간 저장 파일 생성 오류: %s", e)
            self.realtime_file = None
            self._disable_realtime_save_for_run(
                message=str(e),
                toast_message="실시간 저장 파일을 열지 못해 이번 실행에서는 실시간 저장을 중단합니다.",
            )
            return False

    def _block_session_replacement_while_saving(self, action_name: str) -> bool:
        if not bool(self.__dict__.get("_session_save_in_progress", False)):
            return False
        action_label = str(action_name or "작업").strip() or "작업"
        self._set_status("세션 저장 마무리 대기 중...", "warning")
        self._show_toast(
            f"세션 저장 완료 후 다시 시도하세요. ({action_label})",
            "warning",
            3000,
        )
        return True

    def _update_destructive_undo_action_state(self) -> None:
        action = self.__dict__.get("undo_destructive_action")
        if action is None:
            return
        has_snapshot = bool(self.__dict__.get("_destructive_undo_snapshot"))
        try:
            action.setEnabled((not bool(self.__dict__.get("is_running", False))) and has_snapshot)
        except Exception:
            return

    def _clear_destructive_undo_state(self) -> None:
        self._destructive_undo_snapshot = None
        self._update_destructive_undo_action_state()

    def _invalidate_destructive_undo(self) -> None:
        if bool(self.__dict__.get("_restoring_destructive_undo", False)):
            return
        self._clear_destructive_undo_state()

    def _store_destructive_undo_snapshot(self) -> bool:
        if bool(self.__dict__.get("_restoring_destructive_undo", False)):
            return False

        entries = self._build_persistent_entries_snapshot()
        dirty_at_snapshot = self._has_dirty_session()
        self._destructive_undo_snapshot = {
            "subtitles": entries,
            "capture_source_url": str(self.__dict__.get("_capture_source_url", "") or ""),
            "capture_source_committee": str(self.__dict__.get("_capture_source_committee", "") or ""),
            "capture_source_headless": bool(self.__dict__.get("_capture_source_headless", False)),
            "capture_source_realtime": bool(self.__dict__.get("_capture_source_realtime", False)),
            "current_url": str(self.__dict__.get("current_url", "") or ""),
            "dirty": dirty_at_snapshot,
            # 스냅샷 이후 저장이 있었는지 판단하는 기준. 저장되면 saved revision이 바뀐다.
            "saved_revision": int(self.__dict__.get("_session_saved_revision", 0) or 0),
        }
        self._update_destructive_undo_action_state()
        return True

    def _notify_destructive_undo_available(self) -> None:
        self._update_destructive_undo_action_state()
        self._show_toast("되돌리기 가능 (Ctrl+Z)", "info", 2500)

    def _restore_last_destructive_change(self) -> bool:
        if self._is_runtime_mutation_blocked("되돌리기"):
            return False

        snapshot = self.__dict__.get("_destructive_undo_snapshot")
        if not isinstance(snapshot, dict):
            self._show_toast("되돌릴 변경이 없습니다.", "info", 2000)
            return False

        self._restoring_destructive_undo = True
        try:
            entries = [
                entry.clone()
                for entry in snapshot.get("subtitles", [])
                if isinstance(entry, SubtitleEntry)
            ]
            self._replace_subtitles_and_refresh(
                entries,
                keep_history_from_subtitles=bool(entries),
                # undo 복원은 entry_id를 그대로 살리므로 적중 이력을 유지한다.
                keep_alert_history=True,
            )
            self._set_capture_source_metadata(
                str(snapshot.get("capture_source_url", "") or ""),
                str(snapshot.get("capture_source_committee", "") or ""),
                headless=bool(snapshot.get("capture_source_headless", False)),
                realtime=bool(snapshot.get("capture_source_realtime", False)),
            )
            restored_current_url = str(snapshot.get("current_url", "") or "")
            self.current_url = restored_current_url
            url_combo = self.__dict__.get("url_combo")
            if url_combo is not None:
                try:
                    url_combo.setCurrentText(restored_current_url)
                except Exception:
                    try:
                        url_combo.setEditText(restored_current_url)
                    except Exception:
                        pass
            # 스냅샷 이후 저장이 끼었다면 복원된 내용은 마지막 저장본과 다르다.
            # 이때 스냅샷 당시의 clean 상태를 되살리면 저장 확인이 생략되므로 dirty로 둔다.
            saved_since_snapshot = int(
                self.__dict__.get("_session_saved_revision", 0) or 0
            ) != int(snapshot.get("saved_revision", 0) or 0)
            if bool(snapshot.get("dirty", False)) or saved_since_snapshot:
                self._mark_session_dirty()
            else:
                self._clear_session_dirty()
            self._show_toast("마지막 파괴적 변경을 되돌렸습니다.", "success", 2500)
            return True
        finally:
            self._restoring_destructive_undo = False
            self._clear_destructive_undo_state()

    def _is_auto_clean_newlines_enabled(self) -> bool:
        checkbox = self.__dict__.get("auto_clean_newlines_check")
        if checkbox is not None:
            try:
                return bool(checkbox.isChecked())
            except Exception:
                pass
        return bool(
            self.__dict__.get(
                "auto_clean_newlines_enabled",
                Config.AUTO_CLEAN_NEWLINES_DEFAULT,
            )
        )

    def _is_exit_in_progress(self) -> bool:
        return bool(self.__dict__.get("_exit_in_progress", False)) or bool(
            self.__dict__.get("_background_shutdown_initiated", False)
        )

    def _is_runtime_mutation_blocked(self, action_name: str) -> bool:
        action_label = str(action_name or "작업").strip() or "작업"
        if self._is_exit_in_progress():
            self._show_toast(
                f"종료 중에는 {action_label}을 할 수 없습니다.",
                "warning",
                2500,
            )
            return True
        if not self.is_running:
            return False
        self._show_toast(
            f"추출 중에는 {action_label}을 할 수 없습니다. 먼저 중지하세요.",
            "warning",
            3000,
        )
        return True

    def _sync_runtime_action_state(self) -> None:
        controls = self.__dict__.get("_runtime_sensitive_controls", [])
        should_enable = not self.is_running
        for control in controls:
            if control is None:
                continue
            try:
                control.setEnabled(should_enable)
            except Exception:
                continue
        db_actions = [
            self.__dict__.get("db_history_action"),
            self.__dict__.get("db_search_action"),
            self.__dict__.get("db_stats_action"),
        ]
        db_enabled = should_enable and bool(self.__dict__.get("db_available", False))
        db_tooltip = self._get_db_degraded_message()
        for action in db_actions:
            if action is None:
                continue
            try:
                default_tooltip = action.property("_db_default_tooltip")
                if default_tooltip is None:
                    action.setProperty("_db_default_tooltip", action.toolTip())
                    default_tooltip = action.toolTip()
                action.setEnabled(db_enabled)
                if db_enabled:
                    action.setToolTip(str(default_tooltip or ""))
                elif db_tooltip:
                    action.setToolTip(db_tooltip)
            except Exception:
                continue
        self._update_db_status_indicator()
        self._update_destructive_undo_action_state()

    def _set_capture_source_metadata(
        self,
        url: str,
        committee_name: str = "",
        *,
        headless: bool = False,
        realtime: bool = False,
    ) -> None:
        self._capture_source_url = str(url or "").strip()
        self._capture_source_committee = str(committee_name or "").strip()
        self._capture_source_headless = bool(headless)
        self._capture_source_realtime = bool(realtime)

    def _get_capture_source_url(self, fallback_to_current: bool = True) -> str:
        source_url = str(self.__dict__.get("_capture_source_url", "") or "").strip()
        if source_url:
            return source_url
        if not fallback_to_current:
            return ""
        return self._get_current_url().strip()

    def _get_capture_source_committee(self, fallback_to_url: bool = True) -> str:
        committee_name = str(
            self.__dict__.get("_capture_source_committee", "") or ""
        ).strip()
        if committee_name:
            return committee_name
        if not fallback_to_url:
            return ""
        source_url = self._get_capture_source_url(fallback_to_current=True)
        return self._autodetect_tag(source_url) or ""

    def _ensure_session_revision_state(self) -> None:
        if "_session_revision" in self.__dict__:
            return
        if bool(self.__dict__.get("_session_dirty", False)):
            self._session_revision = 1
            self._session_saved_revision = 0
        else:
            self._session_revision = 0
            self._session_saved_revision = 0

    def _get_session_revision(self) -> int:
        self._ensure_session_revision_state()
        return int(self.__dict__["_session_revision"])

    def _mark_session_dirty(self) -> int:
        self._ensure_session_revision_state()
        self._session_revision = int(self.__dict__["_session_revision"]) + 1
        self._session_dirty = True
        return self._session_revision

    def _clear_session_dirty(self, saved_revision: int | None = None) -> bool:
        self._ensure_session_revision_state()
        current_revision = int(self.__dict__["_session_revision"])
        target_revision = current_revision if saved_revision is None else int(saved_revision)
        if target_revision != current_revision:
            self._session_dirty = True
            return False
        self._session_saved_revision = current_revision
        self._session_dirty = False
        return True

    def _reset_session_revision(self, *, dirty: bool = False) -> None:
        self._session_revision = 1 if dirty else 0
        self._session_saved_revision = 0
        self._session_dirty = bool(dirty)

    def _has_dirty_session(self) -> bool:
        self._ensure_session_revision_state()
        return bool(self.__dict__.get("_session_dirty", False))

    def _coerce_highlight_sequence(self, value: object) -> int:
        if value is None:
            return -1
        if isinstance(value, str) and not value.strip():
            return -1
        try:
            return int(cast(Any, value))
        except Exception:
            return -1

    def _handle_escape_shortcut(self) -> None:
        search_frame = self.__dict__.get("search_frame")
        if search_frame is not None and search_frame.isVisible():
            self._hide_search()
            return
        if not self.is_running:
            return
        # 장시간 수집을 Esc 오입력으로 끊지 않도록 기본적으로 확인을 받는다.
        if bool(self.__dict__.get("confirm_escape_stop", True)):
            if not self._confirm_escape_stop():
                return
            # 확인 창이 떠 있는 동안 수집이 이미 끝났을 수 있다.
            if not self.is_running:
                return
        self._stop()

    def _confirm_escape_stop(self) -> bool:
        """Esc 중지 확인 창. '계속 수집'이 기본 버튼이다."""
        summary = ""
        builder = getattr(self, "_build_capture_summary_text", None)
        if callable(builder):
            try:
                summary = str(builder() or "")
            except Exception:
                summary = ""
        body = "자막 수집을 중지할까요?"
        if summary:
            body += f"\n\n현재까지: {summary}"
        box = QMessageBox(self)
        box.setWindowTitle("수집 중지 확인")
        box.setIcon(QMessageBox.Icon.Question)
        box.setText(body)
        stop_button = box.addButton("⏹ 중지", QMessageBox.ButtonRole.AcceptRole)
        continue_button = box.addButton("계속 수집", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(continue_button)
        box.setEscapeButton(continue_button)
        dont_ask = QCheckBox("다시 묻지 않기 (보기 메뉴에서 다시 켤 수 있음)")
        box.setCheckBox(dont_ask)
        box.exec()
        confirmed = box.clickedButton() is stop_button
        if confirmed and dont_ask.isChecked():
            setter = getattr(self, "_set_confirm_escape_stop", None)
            if callable(setter):
                setter(False)
        return confirmed

    def _normalize_subtitle_text_for_option(self, text: object) -> str:
        raw = "" if text is None else str(text)
        if self._is_auto_clean_newlines_enabled():
            return utils.flatten_subtitle_text(raw)
        return utils.clean_text_display(raw)

    def _toggle_auto_clean_newlines_option(self) -> None:
        enabled = self._is_auto_clean_newlines_enabled()
        self.auto_clean_newlines_enabled = enabled
        self._save_setting_value(
            "auto_clean_newlines",
            enabled,
            context="자동 줄넘김 설정 저장",
        )
        self._refresh_text(force_full=True)

    def _get_timestamp_block_interval(self) -> int:
        return normalize_block_interval(
            self.__dict__.get(
                "timestamp_block_interval",
                Config.TIMESTAMP_BLOCK_INTERVAL_DEFAULT,
            )
        )

    def _get_display_layout(self) -> DisplayLayout:
        """화면/텍스트 export 공통 표시 옵션 스냅샷 (UI 스레드에서 호출)."""
        return DisplayLayout(
            merge_blocks=self._is_auto_clean_newlines_enabled(),
            interval_seconds=self._get_timestamp_block_interval(),
        )

    def _set_timestamp_block_interval(self, seconds: object) -> None:
        interval = normalize_block_interval(seconds)
        if interval == self._get_timestamp_block_interval():
            return
        self.timestamp_block_interval = interval
        self._save_setting_value(
            "timestamp_block_interval",
            interval,
            context="타임스탬프 간격 저장",
        )
        self._refresh_text(force_full=True)
        self._show_toast(
            f"타임스탬프 간격: {format_interval_label(interval)}", "info", 1500
        )

    def _on_timestamp_interval_combo_changed(self, index: int) -> None:
        combo = self.__dict__.get("timestamp_interval_combo")
        if combo is None or index < 0:
            return
        self._set_timestamp_block_interval(combo.itemData(index))

    def _next_capture_run_id(self) -> int:
        next_run_id = int(self.__dict__.get("_capture_run_sequence", 0)) + 1
        self._capture_run_sequence = next_run_id
        return next_run_id

    def _activate_capture_run(self) -> int:
        run_id = self._next_capture_run_id()
        self._active_capture_run_id = run_id
        return run_id

    def _ensure_active_capture_run(self) -> int:
        active_run_id = self.__dict__.get("_active_capture_run_id")
        if active_run_id is None:
            active_run_id = self._activate_capture_run()
        return int(active_run_id)

    def _retire_capture_run(self, run_id: int | None = None) -> None:
        target_run_id = (
            self.__dict__.get("_active_capture_run_id")
            if run_id is None
            else int(run_id)
        )
        if target_run_id is None:
            return
        if self.__dict__.get("_active_capture_run_id") == target_run_id:
            self._active_capture_run_id = None
        lock = self.__dict__.get("_worker_message_lock")
        if lock is None:
            return
        with lock:
            pending = getattr(self, "_coalesced_worker_messages", {})
            stale_keys = [
                key
                for key in pending.keys()
                if isinstance(key, tuple) and key[0] == target_run_id
            ]
            for key in stale_keys:
                pending.pop(key, None)
            for state_name in (
                "_preview_sequence_by_run",
                "_preview_last_received_sequence_by_run",
            ):
                mapping = dict(self.__dict__.get(state_name, {}))
                mapping.pop(int(target_run_id), None)
                setattr(self, state_name, mapping)
            for state_name in (
                "_preview_resync_requested_runs",
                "_preview_awaiting_full_snapshot_runs",
            ):
                values = set(self.__dict__.get(state_name, set()))
                values.discard(int(target_run_id))
                setattr(self, state_name, values)
            held = self.__dict__.get("_preview_held_by_run")
            if isinstance(held, dict):
                held.pop(int(target_run_id), None)

    def _is_active_capture_run(self, run_id: int | None) -> bool:
        return run_id is not None and self.__dict__.get("_active_capture_run_id") == int(run_id)

    @contextmanager
    def _bind_worker_stop_event(self, stop_event: Any) -> Iterator[None]:
        """현재 스레드가 쓸 중지 신호를 고정한다.

        `self.stop_event`는 새 run이 시작되면 교체된다. 늦게 끝나는 이전 worker가
        새 run의 신호를 보고 되살아나지 않도록 자기 신호만 보게 한다.
        """
        previous = getattr(_WORKER_STOP_BINDING, "event", None)
        _WORKER_STOP_BINDING.event = stop_event
        try:
            yield
        finally:
            _WORKER_STOP_BINDING.event = previous

    def _worker_stop_event(self) -> Any:
        """현재 worker 스레드의 중지 신호. 묶인 신호가 없으면 활성 run의 신호."""
        bound = getattr(_WORKER_STOP_BINDING, "event", None)
        return bound if bound is not None else self.stop_event

    def _is_worker_stop_requested(self) -> bool:
        is_set = getattr(self._worker_stop_event(), "is_set", None)
        return bool(is_set()) if callable(is_set) else False

    def _register_worker_driver(self, driver: Any) -> bool:
        """중지되지 않은 worker의 driver만 현재 driver로 등록한다.

        `_stop`은 신호를 켠 뒤 같은 lock 안에서 driver를 가져간다. 따라서 등록된
        driver는 `_stop`이 회수하고, 거부된 driver는 worker가 직접 정리한다.
        """
        lock = self.__dict__.get("_driver_lock")
        if lock is None:
            if self._is_worker_stop_requested():
                return False
            self._set_current_driver(driver)
            return True
        with lock:
            if self._is_worker_stop_requested():
                return False
            self.driver = driver
            return True

    def _set_current_driver(self, driver: Any | None) -> Any | None:
        lock = self.__dict__.get("_driver_lock")
        if lock is None:
            self.driver = driver
            return self.__dict__.get("driver")
        with lock:
            self.driver = driver
            return self.driver

    def _get_current_driver(self) -> Any | None:
        lock = self.__dict__.get("_driver_lock")
        if lock is None:
            return self.__dict__.get("driver")
        with lock:
            return self.driver

    def _take_current_driver(self) -> Any | None:
        lock = self.__dict__.get("_driver_lock")
        if lock is None:
            driver = self.__dict__.get("driver")
            self.driver = None
            return driver
        with lock:
            driver = self.driver
            self.driver = None
            return driver

    def _clear_current_driver_if(self, driver: Any | None) -> bool:
        if driver is None:
            return False
        lock = self.__dict__.get("_driver_lock")
        if lock is None:
            if self.__dict__.get("driver") is driver:
                self.driver = None
                return True
            return False
        with lock:
            if self.driver is driver:
                self.driver = None
                return True
        return False
