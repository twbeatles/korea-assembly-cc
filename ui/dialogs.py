# -*- coding: utf-8 -*-
from typing import Any

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QCloseEvent
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from core.config import Config
from core.live_list import build_live_list_url, parse_live_list_payload
from core.recovery_candidates import RecoveryCandidate
from ui.themes import get_palette

__all__ = [
    "LiveBroadcastDialog",
    "RecoveryCandidateDialog",
]


def _parse_live_list_payload(payload: bytes) -> dict[str, object]:
    return parse_live_list_payload(payload)


class RecoveryCandidateDialog(QDialog):
    def __init__(self, candidates: list[RecoveryCandidate], parent=None):
        super().__init__(parent)
        self.setWindowTitle("세션 복구본 선택")
        self.resize(850, 420)
        self.candidates = list(candidates)
        self.selected_candidate: RecoveryCandidate | None = None

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("복구할 후보를 선택하세요. 손상 후보는 선택할 수 없습니다."))
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(
            ["종류", "생성 시각", "자막 수", "무결성", "소스", "파일"]
        )
        self.tree.setColumnWidth(0, 120)
        self.tree.setColumnWidth(1, 160)
        self.tree.setColumnWidth(2, 90)
        self.tree.setColumnWidth(3, 90)
        self.tree.setColumnWidth(4, 220)
        for index, candidate in enumerate(self.candidates):
            item = QTreeWidgetItem(
                [
                    candidate.snapshot_type,
                    candidate.created_at,
                    f"{candidate.entry_count:,}",
                    candidate.integrity,
                    candidate.source_url,
                    str(candidate.path),
                ]
            )
            item.setData(0, Qt.ItemDataRole.UserRole, index)
            if candidate.warnings:
                item.setToolTip(3, "\n".join(candidate.warnings))
            if candidate.integrity == "invalid":
                item.setDisabled(True)
            self.tree.addTopLevelItem(item)
        self.tree.itemDoubleClicked.connect(self.accept_selection)
        layout.addWidget(self.tree)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept_selection)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        for index, candidate in enumerate(self.candidates):
            if candidate.integrity != "invalid":
                self.tree.setCurrentItem(self.tree.topLevelItem(index))
                break

    def accept_selection(self, *_args: object) -> None:
        item = self.tree.currentItem()
        if item is None or item.isDisabled():
            return
        try:
            index = int(item.data(0, Qt.ItemDataRole.UserRole))
            candidate = self.candidates[index]
        except (TypeError, ValueError, IndexError):
            return
        if candidate.integrity == "invalid":
            return
        self.selected_candidate = candidate
        self.accept()


class LiveBroadcastDialog(QDialog):
    """현재 생중계 중인 방송 목록을 보여주고 선택하는 다이얼로그"""

    sig_fetch_done = Signal(int, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("국회 생중계 목록")
        self.resize(700, 450)
        self.selected_broadcast = None
        self._is_closing = False
        self._fetch_request_token = 0
        self._network_manager = QNetworkAccessManager(self)
        self._active_reply: QNetworkReply | None = None
        self._active_timeout_timer: QTimer | None = None
        self._auto_refresh_timer: QTimer | None = None

        layout = QVBoxLayout(self)

        header_layout = QHBoxLayout()
        title_label = QLabel("수집할 중계를 고르세요")
        title_label.setObjectName("dialogTitle")
        header_layout.addWidget(title_label)
        header_layout.addStretch()

        self.refresh_btn = QPushButton("새로고침")
        self.refresh_btn.clicked.connect(self.load_broadcasts)
        header_layout.addWidget(self.refresh_btn)
        layout.addLayout(header_layout)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["상태", "위원회·회의", "시작", "xcode"])
        self.tree.setRootIsDecorated(False)
        self.tree.setColumnWidth(0, 100)
        self.tree.setColumnWidth(1, 400)
        self.tree.setColumnWidth(2, 100)
        self.tree.setColumnHidden(3, True)
        self.tree.itemDoubleClicked.connect(self.accept_selection)
        self.msg_label = QLabel("목록을 불러오는 중...")
        self.msg_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.msg_label)
        layout.addWidget(self.tree, 1)

        btn_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        ok_button = btn_box.button(QDialogButtonBox.StandardButton.Ok)
        ok_button.setText("이 중계 선택")
        ok_button.setProperty("role", "primary")
        ok_button.setEnabled(False)
        self.tree.currentItemChanged.connect(
            lambda current, _previous: ok_button.setEnabled(current is not None)
        )
        btn_box.accepted.connect(self.accept_selection)
        btn_box.rejected.connect(self.reject)
        layout.addWidget(btn_box)

        self._palette = get_palette(bool(getattr(parent, "is_dark_theme", True)))
        self.sig_fetch_done.connect(self._on_fetch_done)
        self._start_auto_refresh_timer()
        QTimer.singleShot(100, self.load_broadcasts)

    def _start_auto_refresh_timer(self) -> None:
        interval_ms = max(1, int(Config.LIVE_BROADCAST_REFRESH_INTERVAL)) * 1000
        timer = self._auto_refresh_timer
        if timer is None:
            timer = QTimer(self)
            timer.timeout.connect(self.load_broadcasts)
            self._auto_refresh_timer = timer
        timer.setInterval(interval_ms)
        timer.start()

    def _pause_auto_refresh_timer(self) -> None:
        timer = self._auto_refresh_timer
        if timer is not None and timer.isActive():
            timer.stop()

    def _stop_auto_refresh_timer(self) -> None:
        timer = self._auto_refresh_timer
        self._auto_refresh_timer = None
        if timer is None:
            return
        timer.stop()
        timer.deleteLater()

    def showEvent(self, a0: Any) -> None:
        # 다이얼로그가 다시 표시될 때 자동 새로고침 재개
        if not self._is_closing:
            self._start_auto_refresh_timer()
        handler = getattr(super(), "showEvent", None)
        if a0 is not None and callable(handler):
            handler(a0)

    def hideEvent(self, a0: Any) -> None:
        # 다이얼로그가 숨겨지면 자동 새로고침 일시정지 (외부 API 호출 절약)
        self._pause_auto_refresh_timer()
        handler = getattr(super(), "hideEvent", None)
        if a0 is not None and callable(handler):
            handler(a0)

    def _abort_active_reply(self) -> None:
        timeout_timer = self._active_timeout_timer
        self._active_timeout_timer = None
        if timeout_timer is not None:
            timeout_timer.stop()
            timeout_timer.deleteLater()
        reply = self._active_reply
        if reply is None:
            return
        self._active_reply = None
        try:
            reply.finished.disconnect()
        except Exception:
            pass
        if reply.isRunning():
            reply.abort()
        reply.deleteLater()

    def load_broadcasts(self):
        """API 호출 요청"""
        if self._is_closing:
            return
        if not self.refresh_btn.isEnabled():
            return

        self._abort_active_reply()
        # 자동 새로고침 때 보던 목록과 선택이 사라지지 않게 새 결과가 올 때까지 둔다.
        if self.tree.topLevelItemCount() == 0:
            self.msg_label.setText("목록을 불러오는 중...")
            self.msg_label.show()
        self.refresh_btn.setEnabled(False)
        self._fetch_request_token += 1
        request_token = self._fetch_request_token

        api_url = build_live_list_url()
        request = QNetworkRequest(QUrl(api_url))
        request.setRawHeader(b"User-Agent", b"Mozilla/5.0")
        reply = self._network_manager.get(request)
        self._active_reply = reply
        completion = {"done": False}

        timeout_timer = QTimer(self)
        timeout_timer.setSingleShot(True)
        self._active_timeout_timer = timeout_timer

        def finalize(payload: dict[str, object]) -> None:
            if completion["done"]:
                return
            completion["done"] = True
            if self._active_timeout_timer is timeout_timer:
                self._active_timeout_timer = None
            timeout_timer.stop()
            timeout_timer.deleteLater()
            if reply is self._active_reply:
                self._active_reply = None
            try:
                reply.finished.disconnect()
            except Exception:
                pass
            reply.deleteLater()
            self.sig_fetch_done.emit(request_token, payload)

        def handle_timeout() -> None:
            if self._is_closing or reply is not self._active_reply:
                return
            if reply.isRunning():
                reply.abort()
            finalize(
                {
                    "ok": False,
                    "error": f"{Config.LIVE_LIST_REQUEST_TIMEOUT_MS / 1000:g}초 동안 응답이 없습니다",
                    "error_type": "timeout",
                }
            )

        def handle_finished() -> None:
            if completion["done"]:
                return
            payload: dict[str, object]
            if self._is_closing or reply is not self._active_reply:
                finalize({"ok": False, "error": "stale reply", "error_type": "stale"})
                return
            if reply.error() != QNetworkReply.NetworkError.NoError:
                payload = {
                    "ok": False,
                    "error": reply.errorString(),
                    "error_type": "network",
                }
            else:
                payload = _parse_live_list_payload(bytes(reply.readAll()))
            finalize(payload)

        reply.finished.connect(handle_finished)
        timeout_timer.timeout.connect(handle_timeout)
        timeout_timer.start(Config.LIVE_LIST_REQUEST_TIMEOUT_MS)

    @staticmethod
    def _broadcast_key(data: object) -> tuple[str, str] | None:
        if not isinstance(data, dict):
            return None
        return str(data.get("xcode", "")), str(data.get("xcgcd", ""))

    def _on_fetch_done(self, request_token: int, payload):
        """live_list fetch 완료 콜백 (UI 스레드)."""
        if self._is_closing or request_token != self._fetch_request_token:
            return
        self.refresh_btn.setEnabled(True)

        if not isinstance(payload, dict) or not payload.get("ok"):
            err = (
                payload.get("error", "알 수 없는 오류")
                if isinstance(payload, dict)
                else "알 수 없는 오류"
            )
            error_type = (
                str(payload.get("error_type", "") or "")
                if isinstance(payload, dict)
                else ""
            )
            if error_type == "invalid_schema":
                self.msg_label.setText(f"응답 구조 오류: {err}")
            elif error_type == "timeout":
                self.msg_label.setText(f"조회 시간 초과: {err}")
            else:
                self.msg_label.setText(f"조회 실패: {err}")
            retry_hint = "새로고침을 눌러 다시 시도하세요."
            if self.tree.topLevelItemCount() > 0:
                retry_hint = "아래는 이전에 받은 목록입니다. " + retry_hint
            self.msg_label.setText(f"{self.msg_label.text()}\n{retry_hint}")
            self.msg_label.show()
            return

        previous = self.tree.currentItem()
        previous_data = (
            previous.data(0, Qt.ItemDataRole.UserRole) if previous is not None else None
        )
        previous_key = self._broadcast_key(previous_data)
        self.tree.clear()
        result = payload.get("result") or []
        dropped_rows = int(payload.get("dropped_rows", 0) or 0)
        if not result:
            if dropped_rows > 0:
                self.msg_label.setText(
                    f"표시할 생중계 항목이 없습니다. (손상 항목 {dropped_rows}개 제외)"
                )
            else:
                self.msg_label.setText("표시할 생중계 항목이 없습니다.")
            self.msg_label.show()
            return

        if dropped_rows > 0:
            self.msg_label.setText(f"일부 손상 항목 {dropped_rows}개를 제외했습니다.")
            self.msg_label.show()
        else:
            self.msg_label.hide()
        sorted_list = sorted(
            result,
            key=lambda x: (
                str(x.get("xstat", "")) != "1",
                not bool(str(x.get("xcgcd", "")).strip()),
                str(x.get("xname", "")),
            ),
        )

        added = 0
        for item in sorted_list:
            xstat = str(item.get("xstat", "")).strip()
            xcgcd = str(item.get("xcgcd", "")).strip()
            can_build_url = bool(xcgcd)

            status_text = "생중계" if xstat == "1" else "종료/예정"
            time_str = str(item.get("time", ""))
            if len(time_str) >= 12:
                time_fmt = f"{time_str[8:10]}:{time_str[10:12]}"
            else:
                time_fmt = time_str

            name = item.get("xname", "이름 없음")
            item_widget = QTreeWidgetItem(
                [status_text, name, time_fmt, item.get("xcode", "")]
            )
            item_widget.setData(0, Qt.ItemDataRole.UserRole, item)
            item_widget.setData(1, Qt.ItemDataRole.UserRole, can_build_url)

            if xstat == "1":
                font = item_widget.font(0)
                font.setBold(True)
                item_widget.setFont(0, font)
                item_widget.setForeground(0, QColor(self._palette["state_error"]))
                item_widget.setFont(1, font)
            else:
                for column in range(4):
                    item_widget.setForeground(column, QColor(self._palette["text_muted"]))
            if not can_build_url:
                item_widget.setToolTip(1, "현재 생중계 URL을 만들 수 없습니다.")
                for column in range(4):
                    item_widget.setForeground(column, QColor(self._palette["btn_disabled_text"]))

            self.tree.addTopLevelItem(item_widget)
            added += 1
            # 보던 항목을 유지하고, 처음 열 때는 첫 생중계를 골라 둔다.
            if self._broadcast_key(item) == previous_key or (
                previous_key is None
                and xstat == "1"
                and can_build_url
                and self.tree.currentItem() is None
            ):
                self.tree.setCurrentItem(item_widget)

        if added == 0:
            self.msg_label.setText("표시할 생중계 항목이 없습니다.")
            self.msg_label.show()
        else:
            self.tree.expandAll()

    def accept_selection(self):
        item = self.tree.currentItem()
        if not item:
            return
        data = item.data(0, Qt.ItemDataRole.UserRole)
        if data:
            can_build_url = bool(item.data(1, Qt.ItemDataRole.UserRole))
            if not can_build_url:
                QMessageBox.information(
                    self,
                    "URL 생성 불가",
                    "이 항목은 현재 생중계 URL을 만들 수 없습니다.",
                )
                return
            self.selected_broadcast = data
            self.accept()

    def done(self, a0: int) -> None:
        self._mark_closing()
        super().done(a0)

    def closeEvent(self, a0: QCloseEvent | None) -> None:
        self._mark_closing()
        if a0 is None:
            return
        super().closeEvent(a0)

    def _mark_closing(self):
        if self._is_closing:
            return
        self._is_closing = True
        self._fetch_request_token += 1
        self._stop_auto_refresh_timer()
        self._abort_active_reply()
