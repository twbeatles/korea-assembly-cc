# -*- coding: utf-8 -*-
"""큐 관련 회귀 테스트용 MainWindow bare-host 팩토리.

`MainWindow.__new__` 위에 메시지 큐·run 식별·backpressure 카운터 등
큐 경로 테스트에 필요한 최소 상태를 올린다. 실제 `_is_active_capture_run`
(순수 `__dict__` 판독)을 그대로 쓰므로 run 판별 의미론은 제품 코드와 같다.
"""

from __future__ import annotations

import queue as queue_module
import threading
from typing import Any

from ui.main_window import MainWindow
from ui.main_window_common import MainWindowMessageQueue


def build_queue_window(
    *,
    queue_kind: str = "none",
    maxsize: int = 1,
    run_id: int = 7,
) -> MainWindow:
    """bare-host 윈도우를 만든다.

    queue_kind: "none"(큐 없음) | "plain"(무제한 queue.Queue)
    | "bounded"(실제 MainWindowMessageQueue, 포화 경로 테스트용).
    """
    win = MainWindow.__new__(MainWindow)
    if queue_kind == "plain":
        win.message_queue = queue_module.Queue()
    elif queue_kind == "bounded":
        win.message_queue = MainWindowMessageQueue(win, maxsize=maxsize)
    elif queue_kind != "none":
        raise ValueError(f"unknown queue_kind: {queue_kind!r}")
    win._worker_message_lock = threading.Lock()
    win._coalesced_worker_messages = {}
    win._active_capture_run_id = int(run_id)
    win._overflow_passthrough_lock = threading.Lock()
    win._overflow_passthrough_messages = []
    win._overflow_drop_total = 0
    win._worker_message_coalesce_total = 0
    win._queue_backpressure_notice_at = {}
    win._is_stopping = False
    win._set_status = lambda *_args, **_kwargs: None
    win._show_toast = lambda *_args, **_kwargs: None
    return win


def record_handler(recorded: list) -> Any:
    """`_drain_held_previews(handler=...)`에 넘길 기록용 핸들러를 만든다."""

    def _handle(msg_type: str, payload: Any) -> bool:
        recorded.append((msg_type, payload))
        return True

    return _handle
