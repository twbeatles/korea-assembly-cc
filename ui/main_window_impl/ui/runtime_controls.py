# -*- coding: utf-8 -*-

from __future__ import annotations

import time

from ui.main_window_common import (
    CAPTURE_RUNNING_BUTTON_TEXT,
    CAPTURE_START_BUTTON_TEXT,
    Config,
    set_state_property,
)
from ui.icons import set_button_icon
from ui.main_window_types import MainWindowHost
from ui.themes import get_palette
from ui.widgets import CaptionView


class MainWindowUIRuntimeControlsMixin(MainWindowHost):
    def _apply_capture_controls_state(self, running: bool) -> None:
            """수집 시작/중지에 따라 컨트롤·창 제목·시작 버튼 라벨을 한 번에 맞춘다."""
            self.start_btn.setEnabled(not running)
            self.stop_btn.setEnabled(running)
            self.url_combo.setEnabled(not running)
            self.selector_combo.setEnabled(not running)
            self.start_btn.setText(
                CAPTURE_RUNNING_BUTTON_TEXT if running else CAPTURE_START_BUTTON_TEXT
            )
            set_state_property(self.start_btn, "capturing", "true" if running else "false")
            icon, role = ("record", "state_success") if running else ("play", "on_solid")
            set_button_icon(
                self.start_btn, icon, get_palette(self.is_dark_theme), role=role
            )
            self._update_capture_window_title(running)
            self._sync_caption_empty_state()

    def _sync_caption_empty_state(self) -> None:
            """자막이 없을 때 본문에 다음 할 일을 안내한다."""
            view = self.__dict__.get("subtitle_text")
            if not isinstance(view, CaptionView):
                return
            show = view.set_empty_state
            if self._get_global_subtitle_count() > 0:
                view.clear_empty_state()
            elif self.is_running:
                show(
                    "자막을 기다리고 있습니다",
                    "발언이 시작되면 여기에 표시됩니다. "
                    "진행 상황은 아래 표시줄에서 확인하세요.",
                )
            else:
                show(
                    "수집할 중계를 골라 주세요",
                    "중계를 고른 뒤 수집 시작(F5)을 누르면 자막이 여기에 쌓입니다.\n"
                    "저장해 둔 세션은 Ctrl+O로 불러올 수 있습니다.",
                    "생중계 목록 열기",
                )

    def _set_settings_panel_visible(self, visible: bool) -> None:
            self.settings_group.setVisible(visible)
            self.settings_btn.setChecked(visible)

    def _toggle_settings_panel(self) -> None:
            visible = self.settings_group.isHidden()
            self._set_settings_panel_visible(visible)
            self._save_setting_value(
                "settings_panel_visible", visible, context="설정 패널 표시 저장"
            )

    def _toggle_top_header(self) -> None:
            """자막만 보기: 주소·도구·설정·통계를 숨기거나 되돌린다."""
            focus = not self.top_header_container.isHidden()
            self.top_header_container.setHidden(focus)
            self.stats_group.setVisible(
                not focus and self.toggle_stats_btn.isChecked()
            )
            self.toggle_header_btn.setText("기본 화면으로" if focus else "자막만 보기")
            set_button_icon(
                self.toggle_header_btn,
                "collapse" if focus else "expand",
                get_palette(self.is_dark_theme),
            )
            self.focus_view_action.setChecked(focus)

    def _update_capture_window_title(self, running: bool) -> None:
            """작업 표시줄에서도 수집 중인지 알 수 있도록 창 제목에 상태를 표시한다."""
            base_title = f"{Config.APP_NAME} v{Config.VERSION}"
            title = base_title
            if running:
                committee = ""
                try:
                    committee = self._get_capture_source_committee(fallback_to_url=False)
                except Exception:
                    committee = ""
                label = f"● 수집 중 · {committee}" if committee else "● 수집 중"
                title = f"{label} — {base_title}"
            try:
                if self.windowTitle() != title:
                    self.setWindowTitle(title)
            except Exception:
                pass

    def _build_capture_summary_text(self) -> str:
            """중지/완료 상태 메시지용 수집 요약 (예: '12문장 · 3,456자 · 00:10:05')."""
            try:
                count = int(self._get_global_subtitle_count())
                chars = int(self._get_global_total_chars())
                elapsed = int(self._get_capture_elapsed_seconds())
            except Exception:
                return ""
            h, r = divmod(max(0, elapsed), 3600)
            m, sec = divmod(r, 60)
            summary = f"{count:,}문장 · {chars:,}자 · {h:02d}:{m:02d}:{sec:02d}"
            drops = self._get_capture_run_queue_drops()
            if drops > 0:
                summary += f" · ⚠ 내부 큐 포화로 메시지 {drops:,}건 드롭(일부 자막 누락 가능)"
            return summary

    def _get_capture_run_queue_drops(self) -> int:
            """이번 수집 run 동안 늘어난 queue_drops 수 (세션 누적값에서 시작 기준을 뺀다)."""
            try:
                total = int(
                    self._get_capture_quality_payload().get("queue_drops", 0) or 0
                )
            except Exception:
                return 0
            baseline = int(
                self.__dict__.get("_capture_run_queue_drops_baseline", total) or 0
            )
            return max(0, total - baseline)

    def _reset_ui(self):
            self.is_running = False
            self._close_realtime_save_file()
            self._reset_realtime_save_run_state()
            self._initial_recovery_snapshot_done = False
            # 중지 후에는 실행 시간이 계속 늘어나지 않도록 종료 시각을 고정한다.
            if self.__dict__.get("start_time") and not self.__dict__.get(
                "_capture_end_time"
            ):
                self._capture_end_time = time.time()
            self._apply_capture_controls_state(False)
            self.progress.hide()
            # 수집 중 접어 둔 설정 패널을 사용자가 정한 상태로 되돌린다.
            if self.__dict__.get("settings_group") is not None:
                self._set_settings_panel_visible(
                    self.settings.value("settings_panel_visible", True, type=bool)
                )
            preview_label = self.__dict__.get("preview_label")
            if preview_label is not None:
                self._set_preview_text(preview_label.text())
            self.stats_timer.stop()
            self.backup_timer.stop()
            scroll_btn = self.__dict__.get("scroll_to_bottom_btn")
            if scroll_btn is not None:
                scroll_btn.hide()
            self._sync_runtime_action_state()
            self._update_stats_now()
