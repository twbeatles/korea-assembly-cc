# -*- coding: utf-8 -*-

from __future__ import annotations

from difflib import SequenceMatcher

from core import utils
from core.live_capture_impl.models import LiveCaptureLedger, LiveCaptureRow, LivePanelRow


LIVE_LEDGER_MAX_ROWS = 300


def create_empty_live_capture_ledger() -> LiveCaptureLedger:
    return LiveCaptureLedger()


def clear_live_capture_ledger() -> LiveCaptureLedger:
    return create_empty_live_capture_ledger()


def _same_key_order(left: list[str], right: list[str]) -> bool:
    return len(left) == len(right) and all(
        left_item == right_item for left_item, right_item in zip(left, right)
    )


def prune_live_capture_rows(
    rows: dict[str, LiveCaptureRow],
    order: list[str],
    active_row_keys: list[str],
    max_rows: int = LIVE_LEDGER_MAX_ROWS,
) -> tuple[dict[str, LiveCaptureRow], list[str]]:
    if len(order) <= max_rows:
        return rows, order

    keep_keys = set(active_row_keys)
    for index in range(len(order) - 1, -1, -1):
        if len(keep_keys) >= max_rows:
            break
        key = order[index]
        if key in rows:
            keep_keys.add(key)

    next_order = [key for key in order if key in keep_keys]
    next_rows = {key: rows[key] for key in next_order if key in rows}
    return next_rows, next_order


def set_fallback_capture_preview(
    ledger: LiveCaptureLedger,
    preview_text: str,
) -> LiveCaptureLedger:
    pruned_rows, pruned_order = prune_live_capture_rows(
        ledger.rows,
        ledger.order,
        [],
    )
    ledger.rows = pruned_rows
    ledger.order = pruned_order
    ledger.active_row_keys = []
    ledger.preview_text = preview_text
    ledger.capture_mode = "fallback" if preview_text else "idle"
    return ledger


def get_live_row(ledger: LiveCaptureLedger, key: str) -> LiveCaptureRow | None:
    row = ledger.rows.get(key)
    return row.clone() if row else None


def list_live_panel_rows(ledger: LiveCaptureLedger) -> list[LivePanelRow]:
    results: list[LivePanelRow] = []
    for key in ledger.order:
        row = ledger.rows.get(key)
        if not row:
            continue
        results.append(
            LivePanelRow(
                key=row.key,
                text=row.text,
                node_key=row.node_key,
                speaker_color=row.speaker_color,
                speaker_channel=row.speaker_channel,
                updated_at=row.updated_at,
            )
        )
    return results


def is_same_live_row_text(previous: str, current: str) -> bool:
    """같은 행이 이어서 인식된 텍스트인지 판단한다(증분·부분 정정 허용)."""
    left = utils.compact_subtitle_text(previous)
    right = utils.compact_subtitle_text(current)
    if not left or not right:
        return False
    if left.startswith(right) or right.startswith(left):
        return True
    return SequenceMatcher(None, left, right, autojunk=False).ratio() >= 0.6


def drop_reused_live_rows(
    ledger: LiveCaptureLedger,
    observed: dict[str, str],
    unverified_keys: set[str],
) -> set[str]:
    """재연결 전 행과 key만 같고 내용이 다른 행을 ledger에서 뺀다.

    행 번호(`stxt{segment}`)는 자막 서버가 정한다. 재접속 뒤 번호가 다시 시작되면
    새 발언이 이미 저장한 자막을 덮어쓰므로, 처음 다시 보일 때 한 번만 확인한다.
    확인한 key는 `unverified_keys`에서 제거하고, 뺀 key를 돌려준다.
    """
    dropped: set[str] = set()
    for key, text in observed.items():
        if key not in unverified_keys:
            continue
        unverified_keys.discard(key)
        row = ledger.rows.get(key)
        if row is None or is_same_live_row_text(row.text, text):
            continue
        ledger.rows.pop(key, None)
        ledger.order = [item for item in ledger.order if item != key]
        dropped.add(key)
    return dropped


def set_live_row_baseline(
    ledger: LiveCaptureLedger,
    key: str,
    baseline_compact: str,
) -> LiveCaptureLedger:
    row = ledger.rows.get(key)
    if row:
        row.baseline_compact = baseline_compact
    return ledger


def mark_live_row_committed(
    ledger: LiveCaptureLedger,
    key: str,
    entry_id: str,
) -> LiveCaptureLedger:
    row = ledger.rows.get(key)
    if row:
        row.committed_entry_id = entry_id
    return ledger
