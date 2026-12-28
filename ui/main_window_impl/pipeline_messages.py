# -*- coding: utf-8 -*-

from __future__ import annotations

import os
import queue
import time
from datetime import datetime
from importlib import import_module
from typing import TYPE_CHECKING, Any, cast

from PySide6.QtCore import QTimer

from core.config import Config
from core.logging_utils import logger
from core.subtitle_pipeline import finalize_session
from ui.main_window_impl.contracts import PipelineMessagesHost


def _pipeline_public():
    return import_module("ui.main_window_pipeline")


PipelineMessagesBase = PipelineMessagesHost if TYPE_CHECKING else object

def _version_core(value: object) -> tuple[int, ...]:
    """버전 문자열에서 숫자 블록을 꺼낸다(비교용)."""
    import re as _re

    parts = _re.findall(r"\d+", str(value or ""))
    try:
        return tuple(int(part) for part in parts[:3])
    except Exception:
        return ()


def _is_compatible_session_version(session_version: object, current: object) -> bool:
    """major.minor가 같으면 패치 차이는 확인 창 없이 불러온다."""
    session_core = _version_core(session_version)
    current_core = _version_core(current)
    if len(session_core) < 2 or len(current_core) < 2:
        return False
    return session_core[:2] == current_core[:2]


# worker status 메시지의 선행 이모지로 상태 색상을 고른다.
_STATUS_PREFIX_TYPES = (
    ("⚠", "warning"),
    ("❌", "error"),
    ("✅", "success"),
)


def _infer_worker_status_type(text: str, default: str) -> str:
    for prefix, status_type in _STATUS_PREFIX_TYPES:
        if text.startswith(prefix):
            return status_type
    return default


class MainWindowPipelineMessagesMixin(PipelineMessagesBase):
    def _has_pending_message_backlog(self) -> bool:
        try:
            if bool(self.__dict__.get("_terminal_worker_messages", [])):
                return True
            if bool(self.__dict__.get("_overflow_passthrough_messages", [])):
                return True
            if bool(self.__dict__.get("_coalesced_control_messages", {})):
                return True
            if bool(self.__dict__.get("_coalesced_worker_messages", {})):
                return True
            held = self.__dict__.get("_preview_held_by_run")
            if isinstance(held, dict) and any(bool(items) for items in held.values()):
                return True
            control_queue = self.__dict__.get("app_control_queue")
            control_qsize = getattr(control_queue, "qsize", None)
            if callable(control_qsize) and int(cast(Any, control_qsize)()) > 0:
                return True
            qsize = getattr(self.message_queue, "qsize", None)
            if callable(qsize):
                return int(cast(Any, qsize)()) > 0
        except Exception:
            return False
        return False

    def _schedule_followup_message_queue_drain(self) -> None:
        if not bool(self.__dict__.get("_use_async_queue_drain", False)):
            return
        if bool(self.__dict__.get("_queue_drain_scheduled", False)):
            return
        self._queue_drain_scheduled = True

        def drain_again() -> None:
            self._queue_drain_scheduled = False
            self._process_message_queue()

        try:
            QTimer.singleShot(0, drain_again)
        except Exception:
            self._queue_drain_scheduled = False

    def _complete_loaded_session(self, payload: dict[str, object]) -> bool:
        pipeline_mod = _pipeline_public()
        if not isinstance(payload, dict):
            return False

        session_version = str(payload.get("version", "unknown"))
        source_path = str(payload.get("path", "") or "")
        source_url = str(payload.get("url", "") or "")
        committee_name = str(payload.get("committee_name", "") or "")
        lineage_id = str(payload.get("lineage_id", "") or "").strip()
        db_session_id = payload.get("db_session_id")
        created_at = str(payload.get("created_at", "") or "")
        loaded_subtitles = payload.get("subtitles", [])
        try:
            skipped_items = int(cast(Any, payload.get("skipped", 0) or 0))
        except Exception:
            skipped_items = 0
        try:
            skipped_files = int(cast(Any, payload.get("skipped_files", 0) or 0))
        except Exception:
            skipped_files = 0
        mark_dirty = bool(payload.get("mark_dirty", False))
        recovery = bool(payload.get("recovery", False))
        highlight_sequence = self._coerce_highlight_sequence(
            payload.get("highlight_sequence")
        )
        highlight_query = str(payload.get("highlight_query", "") or "")
        recovery_warnings = payload.get("recovery_warnings", [])
        if not isinstance(recovery_warnings, list):
            recovery_warnings = []

        if not isinstance(loaded_subtitles, list):
            return False

        if session_version != Config.VERSION and not _is_compatible_session_version(
            session_version, Config.VERSION
        ):
            reply = pipeline_mod.QMessageBox.question(
                self,
                "버전 불일치",
                f"세션 버전({session_version})이 현재 버전({Config.VERSION})과 다릅니다.\n"
                "계속 불러오시겠습니까?",
                pipeline_mod.QMessageBox.StandardButton.Yes
                | pipeline_mod.QMessageBox.StandardButton.No,
            )
            if reply == pipeline_mod.QMessageBox.StandardButton.No:
                payload["_cancelled"] = True
                self._set_status("세션 불러오기 취소됨 (버전 불일치)", "warning")
                return False

        self._replace_subtitles_and_refresh(
            loaded_subtitles, keep_history_from_subtitles=bool(loaded_subtitles)
        )
        self._set_capture_quality_payload(payload.get("capture_quality", {}))
        self._cleanup_runtime_session_archive(remove_files=False)
        self._clear_destructive_undo_state()
        self._initial_recovery_snapshot_done = False
        self.current_session_lineage_id = lineage_id
        try:
            self.current_db_session_id = int(cast(Any, db_session_id))
        except Exception:
            self.current_db_session_id = None
        self._set_capture_source_metadata(
            source_url,
            committee_name,
            headless=bool(self.__dict__.get("_capture_source_headless", False)),
            realtime=bool(self.__dict__.get("_capture_source_realtime", False)),
        )
        if source_url:
            self.url_combo.setCurrentText(source_url)
            self._add_to_history(source_url, committee_name or None)
            self.current_url = source_url
        else:
            try:
                self.url_combo.setCurrentText("")
            except Exception:
                try:
                    self.url_combo.setEditText("")
                except Exception:
                    pass
            self.current_url = ""

        summary_prefix = "세션 복구 완료!" if recovery else "세션 불러오기 완료!"
        summary = f"{summary_prefix} {self._get_global_subtitle_count()}개 문장"
        exclusions: list[str] = []
        if skipped_items > 0:
            exclusions.append(f"손상 항목 {skipped_items}개 제외")
        if skipped_files > 0:
            exclusions.append(f"손상 파일 {skipped_files}개 제외")
        if exclusions:
            summary += f" ({', '.join(exclusions)})"
        self._set_status(summary, "success")
        self._show_toast(summary, "success")
        if recovery_warnings:
            logger.warning("세션 복구 경고: %s", " / ".join(str(item) for item in recovery_warnings))
        if mark_dirty:
            self._mark_session_dirty()
        else:
            self._clear_session_dirty()

        if highlight_sequence >= 0:
            self._focus_loaded_session_result(highlight_sequence, highlight_query)

        if source_path:
            logger.info("세션 불러오기 완료: %s", source_path)
        elif created_at:
            logger.info("세션 불러오기 완료: created_at=%s", created_at)
        return True

    def _auto_save_after_terminal_capture(self) -> None:
        """worker가 스스로 끝난 경우(error/finished/subtitle_not_found)에도 E-4 자동 저장.

        사용자 `_stop`과 같은 가드(옵션·dirty·저장 중·앱 종료 중)를 그대로 쓴다.
        모달 대화상자보다 먼저 호출해 사용자 응답을 기다리지 않게 한다.
        """
        try:
            for_app_exit = bool(self._is_exit_in_progress())
        except Exception:
            for_app_exit = False
        try:
            self._maybe_auto_save_session_on_stop(for_app_exit=for_app_exit)
        except Exception:
            logger.exception("수집 종료 후 자동 저장 실패")

    def _finalize_terminal_capture_state(self) -> None:
        """Shared worker-terminal finalize: pending fallback, timing, legacy buffer."""
        self._cancel_scheduled_subtitle_reset()
        self._materialize_pending_preview()
        finalize_session(
            self.capture_state,
            datetime.now(),
            self._current_capture_settings(),
        )
        self._sync_capture_state_entries(force_refresh=False)
        if self.last_subtitle:
            self._finalize_subtitle(self.last_subtitle)
            self.last_subtitle = ""
            self._stream_start_time = None

    def _in_queue_callback(self) -> bool:
        return bool(self.__dict__.get("_in_queue_drain", False))

    def _defer_after_queue_drain(self, fn) -> bool:
        """큐 콜백 안에서 모달을 열지 않기 위한 연기 실행.

        큐를 비우는 타이머 콜백 안에서 모달(`exec()`)을 열면 같은 타이머가
        다시 돌지 않아 자막·DB 결과가 멈춘다(ISSUE-001·002). 큐 처리 중이면
        이벤트 루프 다음 차례로 넘기고, 그 외(테스트의 직접 호출 등)에는
        그대로 실행해 기존 동작을 유지한다.
        """
        if not self._in_queue_callback():
            return False
        def _run() -> None:
            try:
                fn()
            except Exception:
                logger.exception("지연 모달 처리 오류")
        try:
            QTimer.singleShot(0, _run)
        except Exception:
            logger.debug("지연 모달 예약 실패", exc_info=True)
            return False
        return True

    def _process_message_queue(self):
        """메시지 큐 처리 (100ms마다 호출) - 예외 처리 강화"""
        self._in_queue_drain = True
        try:
            self._queue_drain_scheduled = False
            deadline = time.perf_counter() + 0.008
            processed = 0
            if time.perf_counter() <= deadline:
                processed += self._drain_terminal_worker_messages(
                    max_items=50,
                )
            # Order: worker queue → overflow → coalesced → held. Overflow and
            # coalesced items were stashed while the queue was full, so they
            # are newer than what is still queued; draining them first would
            # let a reset overtake older previews (ordered by shared sequence).
            worker_queue_exhausted = False
            while processed < 50 and time.perf_counter() <= deadline:
                drained_control = False
                control_queue = self.__dict__.get("app_control_queue")
                if control_queue is not None:
                    try:
                        msg_type, data = control_queue.get_nowait()
                        self._handle_message(str(msg_type), data)
                        processed += 1
                        drained_control = True
                    except queue.Empty:
                        pass
                if drained_control:
                    continue
                try:
                    raw_item = self.message_queue.get_nowait()
                    decoded = self._unwrap_message_item(raw_item)
                    if decoded is None:
                        processed += 1
                        continue
                    msg_type, data = decoded
                    self._handle_message(msg_type, data)
                    processed += 1
                except queue.Empty:
                    worker_queue_exhausted = True
                    break
            if not worker_queue_exhausted:
                worker_queue_exhausted = self._is_worker_queue_empty()
            if (
                worker_queue_exhausted
                and processed < 50
                and time.perf_counter() <= deadline
            ):
                processed += self._drain_overflow_passthrough_items(
                    max_items=50 - processed,
                )
            remaining_budget = max(0, 50 - processed)
            if remaining_budget > 0 and time.perf_counter() <= deadline:
                processed += self._drain_coalesced_control_messages(
                    max_items=remaining_budget,
                )
            stream_backlog_clear = (
                worker_queue_exhausted and not self._has_overflow_stream_messages()
            )
            remaining_budget = max(0, 50 - processed)
            if (
                stream_backlog_clear
                and remaining_budget > 0
                and time.perf_counter() <= deadline
            ):
                processed += self._drain_coalesced_worker_messages(
                    max_items=remaining_budget,
                )
            # Out-of-order stream messages are held for ordered replay. Apply
            # them once nothing older can still be waiting in queue/overflow.
            if stream_backlog_clear:
                self._drain_held_previews()
            if self._has_pending_message_backlog():
                self._schedule_followup_message_queue_drain()
        except Exception as e:
            logger.error(f"큐 처리 오류: {e}")
        finally:
            self._in_queue_drain = False

    def _handle_message(self, msg_type, data):
        pipeline_mod = _pipeline_public()
        try:
            # Terminal delivery is a barrier for the active run's data, even
            # when it bypassed the full worker queue. Keep the run alive until
            # normal, overflow and coalesced previews have reached the state.
            if msg_type in {"finished", "error", "subtitle_not_found"} and (
                self.__dict__.get("message_queue") is not None
            ):
                was_stopping = self._is_stopping
                self._is_stopping = True
                try:
                    self._drain_pending_previews(requeue_others=True)
                finally:
                    self._is_stopping = was_stopping
            # stop 중에도 finished/error는 멱등 흡수한다(큐에서 dequeue 후 유실 방지).
            if self._is_stopping and msg_type not in (
                "db_task_result",
                "db_task_error",
                "error",
                "finished",
                "hydrate_cancelled",
                "hydrate_done",
                "hydrate_failed",
                "hydrate_progress",
                "session_save_done",
                "session_save_failed",
                "session_load_done",
                "session_load_cancelled",
                "session_load_progress",
                "session_load_failed",
                "session_load_json_error",
                "recovery_scan_done",
                "recovery_scan_progress",
            ):
                return
            if msg_type == "preview" and isinstance(data, dict):
                self._apply_structured_preview_payload(data)
                return
            if msg_type == "subtitle_reset":
                reset_source = self._format_subtitle_reset_source(data)
                logger.info("subtitle_reset 감지: %s", reset_source)
                self._schedule_deferred_subtitle_reset(reset_source)
                return
            if msg_type == "keepalive":
                self._handle_keepalive(str(data or ""))
                return
            if msg_type == "status":
                status_text = str(data)[:200]
                if status_text != self._last_status_message:
                    default_type = (
                        "running" if bool(self.__dict__.get("is_running", False)) else "info"
                    )
                    self._schedule_status_update(
                        status_text,
                        _infer_worker_status_type(status_text, default_type),
                    )

            elif msg_type == "resolved_url":
                resolved_url = str(data or "").strip()
                if resolved_url:
                    resolved_tag = self._autodetect_tag(
                        resolved_url
                    ) or self._get_capture_source_committee(fallback_to_url=False)
                    self._set_capture_source_metadata(
                        resolved_url,
                        resolved_tag,
                        headless=bool(
                            self.__dict__.get("_capture_source_headless", False)
                        ),
                        realtime=bool(
                            self.__dict__.get("_capture_source_realtime", False)
                        ),
                    )
                    self.current_url = resolved_url
                    self._add_to_history(resolved_url, resolved_tag or None)
                    idx = self.url_combo.findData(resolved_url)
                    if idx >= 0:
                        self.url_combo.setCurrentIndex(idx)
                    else:
                        self.url_combo.setEditText(resolved_url)

            elif msg_type == "toast":
                if isinstance(data, dict):
                    message = data.get("message", "")
                    toast_type = data.get("toast_type", "info")
                    duration = data.get("duration", 3000)
                else:
                    message = data
                    toast_type = "info"
                    duration = 3000
                try:
                    duration = int(duration) if duration is not None else 3000
                except Exception:
                    duration = 3000
                self._show_toast(str(message), str(toast_type), duration)

            elif msg_type == "queue_backpressure_notice":
                notice = data.get("message", "") if isinstance(data, dict) else data
                self._set_status(str(notice), "warning")
                self._show_toast(str(notice), "warning", 3000)

            elif msg_type == "error":
                if bool(self.__dict__.get("_is_stopping", False)):
                    logger.info(
                        "stop 진행 중 error 수신(멱등 흡수): %s",
                        str(data)[:200],
                    )
                    self._retire_capture_run()
                    self.worker = None
                    return
                self._finalize_terminal_capture_state()
                self._retire_capture_run()
                self.worker = None
                self.progress.hide()
                self._reset_ui()
                self._auto_save_after_terminal_capture()
                self._update_tray_status("⚪ 대기 중")
                self._update_connection_status("disconnected")
                self._clear_preview()
                self._schedule_status_update(f"수집 중단: {data}", "error")
                error_text = str(data)
                if not self._defer_after_queue_drain(
                    lambda: pipeline_mod.QMessageBox.critical(self, "오류", error_text)
                ):
                    pipeline_mod.QMessageBox.critical(self, "오류", error_text)

            elif msg_type == "finished":
                if isinstance(data, dict):
                    success = bool(data.get("success", True))
                    error_message = str(data.get("error", "") or "").strip()
                    finalize_preview = bool(data.get("finalize_preview", True))
                else:
                    success = True
                    error_message = ""
                    finalize_preview = True
                if bool(self.__dict__.get("_is_stopping", False)):
                    logger.info(
                        "stop 진행 중 finished 수신(멱등 흡수): success=%s error=%s",
                        success,
                        error_message[:200] if error_message else "",
                    )
                    self._retire_capture_run()
                    self.worker = None
                    return
                self._retire_capture_run()
                self.worker = None
                if finalize_preview:
                    self._finalize_terminal_capture_state()
                self._clear_preview()
                self._reset_ui()
                self._auto_save_after_terminal_capture()
                self._update_tray_status("⚪ 대기 중")
                if not success:
                    self._update_connection_status("disconnected")
                    rendered_error = error_message or "자막 수집이 실패했습니다."
                    self._schedule_status_update(rendered_error, "error")
                    if not self._defer_after_queue_drain(
                        lambda: pipeline_mod.QMessageBox.critical(
                            self, "오류", rendered_error
                        )
                    ):
                        pipeline_mod.QMessageBox.critical(self, "오류", rendered_error)
                    return
                self._update_connection_status("idle")
                summary = self._build_capture_summary_text()
                self._schedule_status_update(
                    f"수집 완료 — {summary}" if summary else "수집 완료",
                    "success",
                )

            elif msg_type == "caption_idle_result":
                self._handle_caption_idle_result(data)

            elif msg_type == "recovery_scan_done":
                self._handle_recovery_scan_done(data)

            elif msg_type == "recovery_scan_progress":
                self._handle_recovery_scan_progress(data)

            elif msg_type == "session_save_done":
                self._session_save_in_progress = False
                info = data if isinstance(data, dict) else {}
                saved_count = int(info.get("saved_count", 0) or 0)
                db_saved = bool(info.get("db_saved", False))
                db_error = str(info.get("db_error", "") or "").strip()
                snapshot_revision_value = info.get("snapshot_revision")
                if snapshot_revision_value is None:
                    save_is_current = self._clear_session_dirty() is not False
                else:
                    try:
                        snapshot_revision = int(snapshot_revision_value)
                    except (TypeError, ValueError):
                        save_is_current = False
                    else:
                        save_is_current = (
                            self._clear_session_dirty(saved_revision=snapshot_revision)
                            is not False
                        )
                if save_is_current:
                    self._clear_recovery_state()
                # 자동 저장이 성공했을 때만 원장에 올리고 보존 상한을 적용한다.
                # 같은 경로를 사용자가 직접 저장했다면 자동 정리 대상에서 뺀다.
                saved_path = str(info.get("path", "") or "")
                pending_auto_path = str(self.__dict__.get("_pending_auto_save_path", "") or "")
                self._pending_auto_save_path = ""
                try:
                    if saved_path and pending_auto_path and saved_path == pending_auto_path:
                        self._record_auto_saved_session(saved_path)
                    elif saved_path:
                        self._forget_auto_save_ledger_path(saved_path)
                except Exception:
                    logger.debug("자동 저장 원장 갱신 실패", exc_info=True)
                # 세션 저장으로 위원회 집합이 바뀌었을 수 있어 캐시를 갱신한다.
                try:
                    self._refresh_db_committee_cache()
                except Exception:
                    logger.debug("위원회 캐시 갱신 실패", exc_info=True)
                auto_note = self.__dict__.get("_auto_save_status_note")
                self._auto_save_status_note = ""
                auto_suffix = (
                    f" · {auto_note}"
                    if save_is_current and str(auto_note or "").strip()
                    else ""
                )
                if db_saved:
                    self._set_status(
                        f"세션 저장 완료 ({saved_count}개, DB 저장 포함){auto_suffix}",
                        "success",
                    )
                    self._show_toast("세션 저장 완료! (JSON + DB)", "success")
                else:
                    self._set_status(
                        f"세션 저장 완료 ({saved_count}개){auto_suffix}", "success"
                    )
                    if db_error:
                        self._show_toast("세션 저장 완료 (DB 저장은 실패)", "warning", 3500)
                        logger.warning("세션 저장: DB 저장 실패 - %s", db_error)
                    else:
                        self._show_toast("세션 저장 완료!", "success")
                self._apply_saved_session_db_identity(info)
                if save_is_current:
                    self._resume_pending_deferred_action()
                else:
                    self._clear_pending_deferred_action()
                    self._update_operation_in_progress = False
                    self._set_status(
                        "저장 후 새 변경 사항이 있어 세션을 다시 저장해야 합니다.",
                        "warning",
                    )
                    self._show_toast(
                        "저장 도중 변경된 내용은 아직 저장되지 않았습니다.",
                        "warning",
                        3500,
                    )

            elif msg_type == "session_save_failed":
                self._session_save_in_progress = False
                self._auto_save_status_note = ""
                self._pending_auto_save_path = ""
                self._clear_pending_deferred_action()
                self._update_operation_in_progress = False
                err = data.get("error") if isinstance(data, dict) else str(data)
                self._set_status(f"세션 저장 실패: {err}", "error")
                save_fail_text = f"세션 저장 실패: {err}"
                if not self._defer_after_queue_drain(
                    lambda: pipeline_mod.QMessageBox.critical(
                        self, "오류", save_fail_text
                    )
                ):
                    pipeline_mod.QMessageBox.critical(self, "오류", save_fail_text)

            elif msg_type == "session_load_done":
                load_payload = data if isinstance(data, dict) else {}

                def _continue_session_load_done() -> None:
                    if self._finish_session_load():
                        self._set_status("세션 불러오기를 취소했습니다.", "warning")
                        return
                    if not self._complete_loaded_session(load_payload):
                        if not load_payload.get("_cancelled"):
                            self._set_status("세션 불러오기 실패", "error")

                if not self._defer_after_queue_drain(_continue_session_load_done):
                    _continue_session_load_done()

            elif msg_type == "session_load_json_error":
                json_info = data if isinstance(data, dict) else {}

                def _continue_session_load_json_error() -> None:
                    if self._finish_session_load():
                        return
                    path = str(json_info.get("path", ""))
                    err = str(json_info.get("error", "JSON 파싱 오류"))
                    reply = pipeline_mod.QMessageBox.question(
                        self,
                        "파일 손상",
                        f"세션 파일이 손상되었습니다 (JSON 오류).\n위치: {path}\n오류: {err}\n\n"
                        "백업 폴더를 열어 복구를 시도하시겠습니까?",
                        pipeline_mod.QMessageBox.StandardButton.Yes
                        | pipeline_mod.QMessageBox.StandardButton.No,
                    )
                    if reply == pipeline_mod.QMessageBox.StandardButton.Yes:
                        backup_path = os.path.abspath(Config.BACKUP_DIR)
                        opened = False
                        if os.name == "nt":
                            try:
                                os.startfile(backup_path)  # type: ignore[attr-defined]
                                opened = True
                            except Exception:
                                logger.debug("백업 폴더 열기 실패 (startfile)", exc_info=True)
                        if not opened:
                            try:
                                import webbrowser

                                webbrowser.open(f"file://{backup_path}")
                                opened = True
                            except Exception:
                                logger.debug("백업 폴더 열기 fallback 실패", exc_info=True)
                        if not opened:
                            self._show_toast(
                                f"백업 폴더 자동 열기 실패. 경로: {backup_path}",
                                "warning",
                                5000,
                            )
                    self._set_status("세션 불러오기 실패 (JSON 오류)", "error")

                if not self._defer_after_queue_drain(_continue_session_load_json_error):
                    _continue_session_load_json_error()

            elif msg_type == "session_load_failed":
                if self._finish_session_load():
                    return
                err = data.get("error") if isinstance(data, dict) else str(data)
                self._set_status(f"세션 불러오기 실패: {err}", "error")
                load_fail_text = f"불러오기 실패: {err}"
                if not self._defer_after_queue_drain(
                    lambda: pipeline_mod.QMessageBox.critical(
                        self, "오류", load_fail_text
                    )
                ):
                    pipeline_mod.QMessageBox.critical(self, "오류", load_fail_text)

            elif msg_type == "session_load_progress":
                self._handle_session_load_progress(data if isinstance(data, dict) else {})

            elif msg_type == "session_load_cancelled":
                self._finish_session_load()
                self._set_status("세션 불러오기를 취소했습니다.", "warning")

            elif msg_type == "reflow_done":
                self._reflow_in_progress = False
                payload = data if isinstance(data, dict) else {}
                source_entries = self.__dict__.get("_reflow_source_entries")
                self._reflow_source_entries = None
                if "snapshot_revision" in payload and (
                    self.is_running
                    or source_entries is not self.__dict__.get("subtitles")
                    or int(payload["snapshot_revision"]) != self._get_session_revision()
                ):
                    self._set_status("자막이 변경되어 이전 문장 정리 결과를 적용하지 않았습니다.", "warning")
                    self._show_toast("자막이 변경되었습니다. 문장 정리를 다시 실행하세요.", "warning")
                    return
                new_subtitles = payload.get("subtitles", [])
                old_count = int(payload.get("old_count", len(self.subtitles)) or 0)
                if not isinstance(new_subtitles, list) or not new_subtitles:
                    self._set_status("문장 정리 결과가 비어 있어 적용하지 않았습니다.", "warning")
                    self._show_toast("문장 정리 결과가 비어 있습니다.", "warning")
                    return
                logger.info(f"스마트 리플로우: {old_count} -> {len(new_subtitles)}")
                self._store_destructive_undo_snapshot()
                self._replace_subtitles_and_refresh(new_subtitles)
                self._mark_session_dirty()
                self._notify_destructive_undo_available()
                self._set_status(
                    f"문장 정리 완료 ({old_count}개 → {len(new_subtitles)}개)",
                    "success",
                )
                self._show_toast(f"정리 완료! ({len(new_subtitles)}개 문장)", "success")

            elif msg_type == "reflow_failed":
                self._reflow_in_progress = False
                self._reflow_source_entries = None
                err = data.get("error") if isinstance(data, dict) else str(data)
                self._set_status(f"문장 정리 실패: {err}", "error")
                self._show_toast(f"문장 정리 실패: {err}", "error", 4000)

            elif msg_type == "subtitle_not_found":
                if bool(self.__dict__.get("_is_stopping", False)):
                    self._retire_capture_run()
                    self.worker = None
                    return
                self._finalize_terminal_capture_state()
                self._retire_capture_run()
                self.worker = None
                self.progress.hide()
                self._reset_ui()
                self._auto_save_after_terminal_capture()
                self._update_tray_status("⚪ 대기 중")
                self._update_connection_status("idle")
                self._clear_preview()
                self._schedule_status_update(
                    "자막을 찾지 못해 수집을 종료했습니다", "warning"
                )
                subtitle_notice = str(data)

                def _show_subtitle_notice() -> None:
                    notice_box = pipeline_mod.QMessageBox(self)
                    notice_box.setWindowTitle("자막을 찾을 수 없습니다")
                    notice_box.setIcon(pipeline_mod.QMessageBox.Icon.Warning)
                    notice_box.setText(subtitle_notice)
                    notice_box.setStandardButtons(
                        pipeline_mod.QMessageBox.StandardButton.Open
                        | pipeline_mod.QMessageBox.StandardButton.Ok
                    )
                    open_btn = notice_box.button(
                        pipeline_mod.QMessageBox.StandardButton.Open
                    )
                    if open_btn is not None:
                        open_btn.setText("🌐 사이트 열기")
                    ok_btn = notice_box.button(
                        pipeline_mod.QMessageBox.StandardButton.Ok
                    )
                    if ok_btn is not None:
                        ok_btn.setText("확인")
                    if (
                        notice_box.exec()
                        == pipeline_mod.QMessageBox.StandardButton.Open
                    ):
                        import webbrowser

                        webbrowser.open("https://assembly.webcast.go.kr")

                if not self._defer_after_queue_drain(_show_subtitle_notice):
                    _show_subtitle_notice()

            elif msg_type == "connection_status":
                status = data.get("status", "disconnected")
                latency = data.get("latency")
                self._update_connection_status(status, latency)
                # 접속이 확인되면 진행 바는 역할을 다했으므로 숨긴다.
                progress = self.__dict__.get("progress")
                if status == "connected" and progress is not None:
                    progress.hide()

            elif msg_type == "reconnecting":
                self.reconnect_attempts = data.get("attempt", 0)
                self._update_connection_status("reconnecting")
                progress = self.__dict__.get("progress")
                if progress is not None and bool(self.__dict__.get("is_running", False)):
                    progress.show()
                delay = data.get("delay")
                delay_text = ""
                try:
                    if delay is not None:
                        delay_text = f", {float(delay):.0f}초 후 재시도"
                except (TypeError, ValueError):
                    delay_text = ""
                self._schedule_status_update(
                    f"연결이 끊겨 재연결 대기 중 "
                    f"({self.reconnect_attempts}/{Config.MAX_RECONNECT_ATTEMPTS}{delay_text})",
                    "warning",
                )
                self._show_toast(
                    f"재연결 시도 중... ({self.reconnect_attempts}/{Config.MAX_RECONNECT_ATTEMPTS})",
                    "warning",
                    2000,
                )

            elif msg_type == "reconnected":
                self.reconnect_attempts = 0
                self._update_connection_status("connected")
                progress = self.__dict__.get("progress")
                if progress is not None:
                    progress.hide()
                self._on_capture_reconnected(data)
                self._show_toast("재연결 성공!", "success", 2000)

            elif msg_type == "hwp_save_failed":
                hwp_error = data.get("error") if isinstance(data, dict) else data

                def _continue_hwp_save_failed() -> None:
                    self._handle_hwp_save_failure(hwp_error)

                if not self._defer_after_queue_drain(_continue_hwp_save_failed):
                    _continue_hwp_save_failed()

            elif msg_type == "db_task_result":
                task_name = data.get("task") if isinstance(data, dict) else None
                result = data.get("result") if isinstance(data, dict) else None
                context = data.get("context") if isinstance(data, dict) else {}
                if task_name:
                    self._db_tasks_inflight.discard(task_name)

                    def _continue_db_task_result() -> None:
                        self._handle_db_task_result(
                            task_name, result, context or {}
                        )

                    if not self._defer_after_queue_drain(_continue_db_task_result):
                        _continue_db_task_result()

            elif msg_type == "db_session_load_progress":
                info = data if isinstance(data, dict) else {}
                current = int(info.get("current", 0) or 0)
                total = int(info.get("total", 0) or 0)
                suffix = f" / {total:,}" if total > 0 else ""
                self._set_status(
                    f"DB 세션 불러오는 중... {current:,}{suffix}",
                    "running",
                )

            elif msg_type == "update_manifest_ready":
                update_info = data if isinstance(data, dict) else {}

                def _continue_update_manifest_ready() -> None:
                    self._handle_update_manifest_ready(
                        update_info.get("manifest"),
                        interactive=bool(update_info.get("interactive", True)),
                    )

                if not self._defer_after_queue_drain(_continue_update_manifest_ready):
                    _continue_update_manifest_ready()

            elif msg_type == "update_install_ready":
                install_info = data if isinstance(data, dict) else {}

                def _continue_update_install_ready() -> None:
                    self._handle_update_install_ready(install_info)

                if not self._defer_after_queue_drain(_continue_update_install_ready):
                    _continue_update_install_ready()

            elif msg_type == "update_not_available":
                no_update_info = data if isinstance(data, dict) else {}

                def _continue_update_not_available() -> None:
                    self._handle_update_not_available(
                        interactive=bool(no_update_info.get("interactive", True))
                    )

                if not self._defer_after_queue_drain(_continue_update_not_available):
                    _continue_update_not_available()
                return

            elif msg_type in ("update_check_failed", "update_install_failed"):
                update_fail_info = data if isinstance(data, dict) else {}

                def _continue_update_failure() -> None:
                    self._handle_update_failure(
                        str(update_fail_info.get("error", "unknown update error")),
                        interactive=bool(update_fail_info.get("interactive", True)),
                    )

                if not self._defer_after_queue_drain(_continue_update_failure):
                    _continue_update_failure()
                return

            elif msg_type == "db_task_error":
                task_name = (
                    str(data.get("task") or "db_unknown")
                    if isinstance(data, dict)
                    else "db_unknown"
                )
                error = (
                    str(data.get("error") or "")
                    if isinstance(data, dict)
                    else str(data)
                )
                context = data.get("context") if isinstance(data, dict) else {}
                self._db_tasks_inflight.discard(task_name)

                def _continue_db_task_error() -> None:
                    self._handle_db_task_error(task_name, error, context or {})

                if not self._defer_after_queue_drain(_continue_db_task_error):
                    _continue_db_task_error()

            elif msg_type == "runtime_segment_flush_done":
                payload = data if isinstance(data, dict) else {}
                self._handle_runtime_segment_flush_done(payload)

            elif msg_type == "runtime_segment_flush_failed":
                payload = data if isinstance(data, dict) else {}
                self._handle_runtime_segment_flush_failed(payload)

            elif msg_type == "runtime_search_done":
                payload = data if isinstance(data, dict) else {}
                self._handle_runtime_search_done(payload)

            elif msg_type == "runtime_search_failed":
                payload = data if isinstance(data, dict) else {}
                self._handle_runtime_search_failed(payload)

            elif msg_type == "hydrate_progress":
                payload = data if isinstance(data, dict) else {}
                self._handle_hydrate_progress(payload)

            elif msg_type == "hydrate_done":
                payload = data if isinstance(data, dict) else {}
                self._handle_hydrate_done(payload)

            elif msg_type == "hydrate_failed":
                payload = data if isinstance(data, dict) else {}
                self._handle_hydrate_failed(payload)

            elif msg_type == "hydrate_cancelled":
                payload = data if isinstance(data, dict) else {}
                self._handle_hydrate_cancelled(payload)

        except Exception as e:
            logger.error(f"메시지 처리 오류 ({msg_type}): {e}")
