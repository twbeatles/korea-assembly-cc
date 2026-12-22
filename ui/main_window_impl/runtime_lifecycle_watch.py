# -*- coding: utf-8 -*-
from __future__ import annotations

import time
from typing import Any

from PySide6.QtWidgets import QSystemTrayIcon

from core.config import Config
from core.live_list import normalize_live_xcgcd
from core.logging_utils import logger
from ui.main_window_impl.runtime_lifecycle_common import RuntimeLifecycleBase


class MainWindowRuntimeLifecycleWatchMixin(RuntimeLifecycleBase):
    """수집 중 무자막 감시. 알리기만 하고 수집을 멈추지 않는다."""

    def _caption_idle_seconds(self) -> float:
        """화면의 자막 내용이 마지막으로 바뀐 뒤 지난 시간(초).

        keepalive는 같은 문장이 화면에 남아 있어도 계속 들어오므로 이벤트 시각이 아니라
        내용으로 판단한다. 새 run은 시작 시각부터 센다.
        """
        now = time.time()
        run_id = self.__dict__.get("_active_capture_run_id")
        content = (
            self._get_global_subtitle_count(),
            self._get_global_total_chars(),
            str(self.capture_state.preview_text or ""),
        )
        watch = self.__dict__.get("_caption_idle_watch")
        if not isinstance(watch, dict) or watch.get("run_id") != run_id:
            watch = {
                "run_id": run_id,
                "content": content,
                "changed_at": float(self.start_time or now),
                "next_check_at": 0.0,
                "notified": None,
            }
            self._caption_idle_watch = watch
        elif watch["content"] != content:
            watch.update(
                content=content, changed_at=now, next_check_at=0.0, notified=None
            )
        return max(0.0, now - float(watch["changed_at"]))

    def _check_caption_idle(self) -> None:
        """자막이 오래 없으면 방송 상태를 조회한다(통계 타이머에서 호출)."""
        if not self.is_running or self._is_stopping:
            return
        idle_seconds = self._caption_idle_seconds()
        interval = float(Config.CAPTION_IDLE_NOTICE_SECONDS)
        if self.connection_status != "connected" or idle_seconds < interval:
            return
        watch = self._caption_idle_watch
        now = time.time()
        if now < watch["next_check_at"] or watch["notified"] == "ended":
            return
        watch["next_check_at"] = now + interval
        run_id = watch["run_id"]
        source_url = self._get_capture_source_url(fallback_to_current=False)

        def query() -> None:
            state = self._resolve_broadcast_state(source_url)
            self._emit_control_message(
                "caption_idle_result",
                {"run_id": run_id, "state": state, "idle_seconds": idle_seconds},
            )

        self._start_background_thread(query, "CaptionIdleCheck")

    def _resolve_broadcast_state(self, source_url: str) -> str:
        """현재 방송의 상태: live / ended / unknown."""
        xcgcd = normalize_live_xcgcd(self._get_query_param(source_url, "xcgcd"))
        if not xcgcd:
            return "unknown"
        payload = self._fetch_live_list()
        if not isinstance(payload, dict) or not payload.get("ok"):
            return "unknown"
        rows = payload.get("result")
        if not isinstance(rows, list):
            return "unknown"
        for row in rows:
            if isinstance(row, dict) and str(row.get("xcgcd", "")).strip() == xcgcd:
                return "live" if str(row.get("xstat", "")).strip() == "1" else "ended"
        return "ended"

    def _handle_caption_idle_result(self, data: Any) -> None:
        if not isinstance(data, dict) or not self.is_running:
            return
        if data.get("run_id") != self.__dict__.get("_active_capture_run_id"):
            return
        idle_seconds = self._caption_idle_seconds()
        if idle_seconds < float(Config.CAPTION_IDLE_NOTICE_SECONDS):
            return  # 조회하는 동안 자막이 다시 들어왔다.
        state = str(data.get("state", "unknown"))
        watch = self._caption_idle_watch
        # 같은 구간에서는 한 번만 알리고, 방송이 끝난 것이 확인될 때만 다시 알린다.
        if watch["notified"] is not None and (
            state != "ended" or watch["notified"] == "ended"
        ):
            return
        watch["notified"] = state
        prefix = f"{int(idle_seconds // 60)}분 동안 새 자막이 없습니다. "
        if state == "live":
            message = prefix + "방송은 진행 중입니다. 정회 중인지 확인하세요."
        elif state == "ended":
            message = prefix + "방송이 종료된 것으로 보입니다. 필요하면 수집을 중지하세요."
        else:
            message = prefix + "방송 상태를 확인하지 못했습니다."
        logger.info("무자막 알림: %s", message)
        self._set_status(message, "warning")
        self._show_toast(message, "warning", 8000)
        if self.isVisible() and not self.isMinimized():
            return
        try:
            if self.tray_icon.isVisible():
                self.tray_icon.showMessage(
                    Config.APP_NAME,
                    message,
                    QSystemTrayIcon.MessageIcon.Information,
                    5000,
                )
        except Exception:
            logger.debug("무자막 트레이 알림 실패", exc_info=True)
