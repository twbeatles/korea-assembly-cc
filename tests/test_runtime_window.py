# -*- coding: utf-8 -*-
"""runtime_window 순수 함수 벡터 테스트 (Qt·파일 불필요)."""

from __future__ import annotations

from pathlib import Path

import pytest

from core.runtime_window import (
    compute_global_entries_window,
    iter_full_session_entries,
    iter_window_segment_positions,
    normalize_locator_items,
    resolve_runtime_relative_path,
    slice_loaded_segment,
)


def test_locator_sorts_and_fills_missing_keys() -> None:
    starts, ends, items = normalize_locator_items(
        [
            {"path": "b.json", "start_index": 10, "entry_count": 5},
            {"path": "a.json", "start_index": 0, "entry_count": 10},
            {"path": "c.json", "start_index": 15, "end_index": 20, "entry_count": 5},
        ]
    )
    assert starts == [0, 10, 15]
    assert ends == [10, 15, 20]
    assert [item["path"] for item in items] == ["a.json", "b.json", "c.json"]
    assert items[0]["end_index"] == 10


def test_locator_tolerates_damaged_items_without_raising() -> None:
    starts, ends, items = normalize_locator_items(
        [
            {"path": "ok.json", "start_index": 5, "entry_count": 5},
            "손상",
            {"path": "bad.json", "start_index": "NaN", "entry_count": "xx"},
            None,
        ]
    )
    assert starts[0] == 0  # 손상 항목은 0으로 정규화되어 앞으로 정렬
    assert len(items) == 4
    assert all(isinstance(item, dict) for item in items)
    assert ends[0] >= 0


def test_locator_keeps_stable_order_on_ties() -> None:
    _starts, _ends, items = normalize_locator_items(
        [
            {"path": "first.json", "start_index": 0, "entry_count": 2},
            {"path": "second.json", "start_index": 0, "entry_count": 3},
        ]
    )
    assert [item["path"] for item in items] == ["first.json", "second.json"]


def test_window_positions_cover_overlaps_and_skip_gaps() -> None:
    starts = [0, 10, 30]
    ends = [10, 20, 40]
    assert iter_window_segment_positions(starts, ends, 5, 35) == [0, 1, 2]
    assert iter_window_segment_positions(starts, ends, 20, 30) == []
    assert iter_window_segment_positions(starts, ends, 10, 11) == [1]


def test_window_positions_reject_empty_or_inverted_windows() -> None:
    assert iter_window_segment_positions([0], [10], 5, 5) == []
    assert iter_window_segment_positions([0], [10], 7, 3) == []
    assert iter_window_segment_positions([], [], 0, 10) == []
    assert iter_window_segment_positions([0], [10], -5, 3) == [0]


def test_slice_loaded_segment_matches_legacy_math() -> None:
    assert slice_loaded_segment(10, 5, 12, 20) == (2, 5)
    assert slice_loaded_segment(10, 5, 0, 30) == (0, 5)
    assert slice_loaded_segment(10, 3, 12, 20) == (2, 3)  # 로드분이 짧으면 잘림
    # 창 밖 segment는 호출자(_iter_runtime_segments_for_window)가 걸러내므로
    # 이 값은 레거시 수식 그대로 전달됨을 고정한다.
    assert slice_loaded_segment(10, 5, 0, 8) == (0, -2)


def test_resolve_accepts_nested_path_inside_root(tmp_path: Path) -> None:
    resolved, safe = resolve_runtime_relative_path(
        tmp_path, "sub/../segment_000001.json"
    )
    assert safe == "sub/../segment_000001.json"
    assert str(resolved).startswith(str(tmp_path.resolve()))


def test_resolve_rejects_outside_root(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        resolve_runtime_relative_path(tmp_path, "../outside.json")
    with pytest.raises(ValueError):
        resolve_runtime_relative_path(tmp_path, "/absolute.json")
    with pytest.raises(ValueError):
        resolve_runtime_relative_path(tmp_path, "")
    with pytest.raises(ValueError):
        resolve_runtime_relative_path(tmp_path, "C:/windows/evil.json")


class _FakeEntry:
    def __init__(self, text: str) -> None:
        self.text = text

    def clone(self) -> _FakeEntry:
        return _FakeEntry(self.text)


def _archived_loader(mapping: dict[str, list[_FakeEntry]]):
    def load(segment_info: dict) -> list[_FakeEntry]:
        path = str(segment_info.get("path", ""))
        if path == "missing.json":
            raise FileNotFoundError(f"runtime segment가 없습니다: {path}")
        return list(mapping.get(path, []))

    return load


def _locator(manifest: list) -> tuple[list, list, list]:
    return normalize_locator_items(manifest)


def test_compute_window_mixes_archived_and_live() -> None:
    import threading

    starts, ends, items = _locator(
        [
            {"path": "a.json", "start_index": 0, "entry_count": 2},
            {"path": "b.json", "start_index": 2, "entry_count": 2},
        ]
    )
    mapping = {
        "a.json": [_FakeEntry("a0"), _FakeEntry("a1")],
        "b.json": [_FakeEntry("b0"), _FakeEntry("b1")],
    }
    live = [_FakeEntry("live0")]
    results = compute_global_entries_window(
        starts=starts,
        ends=ends,
        items=items,
        archived_count=4,
        start=1,
        end=5,
        load_segment=_archived_loader(mapping),
        live_entries=live,
        lock=threading.Lock(),
        clone_entries=True,
    )
    assert [entry.text for entry in results] == ["a1", "b0", "b1", "live0"]
    # clone 모드에서는 원본과 다른 객체를 돌려준다.
    assert all(entry is not original for entry, original in zip(results, mapping["a.json"][1:] + mapping["b.json"] + live))


def test_compute_window_skips_missing_segment_like_mixin() -> None:
    starts, ends, items = _locator(
        [
            {"path": "missing.json", "start_index": 0, "entry_count": 1},
            {"path": "b.json", "start_index": 1, "entry_count": 1},
        ]
    )

    def tolerant_loader(segment_info: dict) -> list:
        try:
            return _archived_loader({"b.json": [_FakeEntry("b0")]})(
                segment_info
            )
        except (OSError, ValueError):
            return []

    results = compute_global_entries_window(
        starts=starts,
        ends=ends,
        items=items,
        archived_count=2,
        start=0,
        end=2,
        load_segment=tolerant_loader,
        live_entries=[],
        lock=None,
        clone_entries=False,
    )
    assert [entry.text for entry in results] == ["b0"]


def test_compute_window_empty_manifest_returns_live_only() -> None:
    live = [_FakeEntry("live0"), _FakeEntry("live1")]
    results = compute_global_entries_window(
        starts=[],
        ends=[],
        items=[],
        archived_count=0,
        start=0,
        end=2,
        load_segment=_archived_loader({}),
        live_entries=live,
        lock=None,
        clone_entries=False,
    )
    assert results == live


def test_compute_window_strict_loader_propagates() -> None:
    starts, ends, items = _locator(
        [{"path": "missing.json", "start_index": 0, "entry_count": 1}]
    )
    with pytest.raises(FileNotFoundError):
        compute_global_entries_window(
            starts=starts,
            ends=ends,
            items=items,
            archived_count=1,
            start=0,
            end=1,
            load_segment=_archived_loader({}),
            live_entries=[],
            lock=None,
            clone_entries=True,
        )


def test_iter_full_session_entries_preserves_order_and_root() -> None:
    seen: list = []

    def load(segment_info: dict, runtime_root: object = None) -> list:
        seen.append((segment_info["path"], runtime_root))
        return [_FakeEntry(str(segment_info["path"]))]

    entries = list(
        iter_full_session_entries(
            [{"path": "a.json"}, {"path": "b.json"}],
            load,
            [_FakeEntry("tail")],
            runtime_root="ROOT",
        )
    )
    assert [entry.text for entry in entries] == ["a.json", "b.json", "tail"]
    assert seen == [("a.json", "ROOT"), ("b.json", "ROOT")]


def test_iter_full_session_entries_empty_manifest_yields_tail() -> None:
    assert [entry.text for entry in iter_full_session_entries([], lambda info, **_: [], [_FakeEntry("t")])] == ["t"]
    assert list(iter_full_session_entries(None, lambda info, **_: [], None)) == []
