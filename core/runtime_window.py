# -*- coding: utf-8 -*-
"""Runtime segment 조회용 순수 함수 (Qt·스레드·파일 상태 불필요).

UI mixin(`persistence_runtime_readers.py`, `persistence_runtime_segments.py`,
`persistence_runtime_archive.py`)은 상태를 들고 호출 순서만 담당하고,
계산은 여기 함수에 위임한다. 손상 입력 벡터는
`tests/test_runtime_window.py`에서 직접 검증한다.
"""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from typing import Any


def normalize_locator_items(
    manifest: object,
) -> tuple[list[int], list[int], list[dict[str, Any]]]:
    """manifest 목록을 시작 인덱스 순으로 정렬하고 구간을 정규화한다.

    손상 항목(non-dict, 숫자 아님)은 건너뛰지 않고 0으로 정규화한다.
    호출자는 빈 결과를 그대로(빈 창) 다루면 된다.
    """
    items = list(manifest) if isinstance(manifest, list) else []
    starts: list[int] = []
    ends: list[int] = []
    normalized_items: list[dict[str, Any]] = []
    sortable: list[tuple[int, dict[str, Any]]] = []
    for item in items:
        if not isinstance(item, dict):
            sortable.append((0, {}))
            continue
        try:
            start_index = int(item.get("start_index", 0) or 0)
        except (TypeError, ValueError):
            start_index = 0
        try:
            entry_count = int(item.get("entry_count", 0) or 0)
        except (TypeError, ValueError):
            entry_count = 0
        try:
            end_index = int(
                item.get("end_index", start_index + entry_count)
                or (start_index + entry_count)
            )
        except (TypeError, ValueError):
            end_index = start_index + entry_count
        normalized = dict(item)
        normalized["start_index"] = start_index
        normalized["entry_count"] = entry_count
        normalized["end_index"] = end_index
        sortable.append((start_index, normalized))
    # 원본(list.sort(key=start_index))과 같은 안정 정렬: 동점 순서를 유지한다.
    sortable.sort(key=lambda pair: pair[0])
    for start_index, normalized in sortable:
        starts.append(start_index)
        ends.append(int(normalized.get("end_index", start_index)))
        normalized_items.append(normalized)
    return starts, ends, normalized_items


def iter_window_segment_positions(
    starts: list[int],
    ends: list[int],
    start: int,
    end: int,
) -> list[int]:
    """[start, end) 구간과 겹치는 segment 위치 목록을 manifest 순서대로 돌려준다."""
    if not starts or not ends or end <= start:
        return []
    start = max(0, int(start))
    end = max(start, int(end))
    positions: list[int] = []
    pos = max(0, bisect_right(starts, start) - 1)
    while pos < len(starts):
        seg_start = starts[pos]
        seg_end = ends[pos] if pos < len(ends) else seg_start
        if seg_end <= start:
            pos += 1
            continue
        if seg_start >= end:
            break
        positions.append(pos)
        pos += 1
    return positions


def slice_loaded_segment(
    seg_start: int,
    seg_len: int,
    start: int,
    end: int,
) -> tuple[int, int]:
    """로드된 segment에서 [start, end) 창에 해당하는 슬라이스 범위를 돌려준다."""
    local_start = max(0, int(start) - int(seg_start))
    local_end = min(max(0, int(seg_len)), int(end) - int(seg_start))
    return local_start, local_end


def compute_global_entries_window(
    *,
    starts: list[int],
    ends: list[int],
    items: list[dict[str, Any]],
    archived_count: int,
    start: int,
    end: int,
    load_segment: Callable[[dict[str, Any]], list[Any]],
    live_entries: list[Any],
    lock: Any | None,
    clone_entries: bool,
) -> list[Any]:
    """전역 인덱스 창 [start, end)의 엔트리를 archive+live에서 모아 돌려준다.

    `load_segment`은 segment 1건을 로드한다(관대/엄격은 호출자가 결정).
    live tail은 `lock` 안에서 잘라낸다. 호출자 캐시·상태는 다루지 않는다.
    """
    results: list[Any] = []
    if start < archived_count:
        for pos in iter_window_segment_positions(starts, ends, start, end):
            segment_info = items[pos]
            seg_start = int(segment_info.get("start_index", 0) or 0)
            segment_entries = load_segment(segment_info)
            local_start, local_end = slice_loaded_segment(
                seg_start, len(segment_entries), start, end
            )
            slice_entries = segment_entries[local_start:local_end]
            if clone_entries:
                results.extend(entry.clone() for entry in slice_entries)
            else:
                results.extend(slice_entries)
    if end > archived_count:
        local_start = max(0, start - archived_count)
        local_end = max(local_start, end - archived_count)
        if lock is not None:
            with lock:
                slice_entries = list(live_entries[local_start:local_end])
        else:
            slice_entries = list(live_entries[local_start:local_end])
        if clone_entries:
            results.extend(entry.clone() for entry in slice_entries)
        else:
            results.extend(slice_entries)
    return results


def iter_full_session_entries(
    manifest_items: Iterable[dict[str, Any]] | None,
    load_segment: Callable[..., Iterable[Any]],
    tail_entries: Iterable[Any] | None,
    *,
    runtime_root: Any | None = None,
) -> Iterator[Any]:
    """manifest archive 구간 + live tail 전체를 순서대로 yields한다.

    `load_segment(segment_info, runtime_root=runtime_root)` 형태로 호출한다.
    실패 허용 여부는 `load_segment`이 결정한다(내보내기는 엄격 유지).
    """
    for segment_info in list(manifest_items or []):
        for entry in load_segment(segment_info, runtime_root=runtime_root):
            yield entry
    for entry in tail_entries or []:
        yield entry


def resolve_runtime_relative_path(
    runtime_root: Path,
    relative_path: object,
    *,
    source: str = "runtime segment",
) -> tuple[Path, str]:
    """runtime root 안의 상대 경로를 해석한다. 밖을 가리키면 ValueError."""
    raw_path = str(relative_path or "").strip()
    if not raw_path:
        raise ValueError(f"{source} path가 비어 있습니다.")
    candidate = Path(raw_path)
    if candidate.is_absolute() or candidate.drive:
        raise ValueError(f"{source} path가 runtime root 밖을 가리킵니다: {raw_path}")
    runtime_root_resolved = runtime_root.resolve()
    resolved_path = (runtime_root / candidate).resolve()
    try:
        resolved_path.relative_to(runtime_root_resolved)
    except ValueError as exc:
        raise ValueError(
            f"{source} path가 runtime root 밖을 가리킵니다: {raw_path}"
        ) from exc
    return resolved_path, raw_path
