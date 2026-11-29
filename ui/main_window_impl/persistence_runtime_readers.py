# -*- coding: utf-8 -*-

import bisect
import hashlib
import shutil
from typing import Any, Iterable, cast
from uuid import uuid4

from PySide6 import QtWidgets
from PySide6.QtCore import Qt, QTimer

from core.runtime_window import (
    compute_global_entries_window,
    iter_full_session_entries,
)
from core.timestamp_blocks import DisplayLayout, iter_display_rows
from ui.main_window_common import (
    Path,
    SubtitleEntry,
)
from ui.main_window_types import MainWindowHost

QProgressDialog = cast(Any, getattr(QtWidgets, "QProgressDialog"))


class MainWindowRuntimeReadersMixin(MainWindowHost):

    def _snapshot_runtime_stream_context(
            self,
        ) -> tuple[Path | None, list[dict[str, Any]]]:
            runtime_root = self.__dict__.get("_runtime_session_root")
            runtime_manifest = [
                dict(item)
                for item in list(self.__dict__.get("_runtime_segment_manifest", []))
            ]
            return runtime_root, runtime_manifest

    def _iter_full_session_entries(
            self,
            prepared_entries: list[SubtitleEntry] | None = None,
            *,
            runtime_root: Path | None = None,
            runtime_manifest: list[dict[str, Any]] | None = None,
        ):
            manifest_items = (
                runtime_manifest
                if runtime_manifest is not None
                else list(self.__dict__.get("_runtime_segment_manifest", []))
            )
            tail_entries = (
                prepared_entries
                if prepared_entries is not None
                else list(getattr(self, "subtitles", []))
            )
            yield from iter_full_session_entries(
                manifest_items,
                self._load_runtime_segment_entries,
                tail_entries,
                runtime_root=runtime_root,
            )

    def _iter_full_session_serialized_items(
            self,
            prepared_entries: list[SubtitleEntry] | None = None,
            *,
            runtime_root: Path | None = None,
            runtime_manifest: list[dict[str, Any]] | None = None,
        ):
            for entry in self._iter_full_session_entries(
                prepared_entries,
                runtime_root=runtime_root,
                runtime_manifest=runtime_manifest,
            ):
                yield entry.to_dict()

    def _iter_full_session_text_rows(
            self,
            prepared_entries: list[SubtitleEntry] | None = None,
            *,
            runtime_root: Path | None = None,
            runtime_manifest: list[dict[str, Any]] | None = None,
        ):
            for entry in self._iter_full_session_entries(
                prepared_entries,
                runtime_root=runtime_root,
                runtime_manifest=runtime_manifest,
            ):
                yield entry.timestamp, entry.text

    def _iter_full_session_timed_rows(
            self,
            prepared_entries: list[SubtitleEntry] | None = None,
            *,
            runtime_root: Path | None = None,
            runtime_manifest: list[dict[str, Any]] | None = None,
        ):
            for entry in self._iter_full_session_entries(
                prepared_entries,
                runtime_root=runtime_root,
                runtime_manifest=runtime_manifest,
            ):
                yield entry.start_time, entry.end_time, entry.timestamp, entry.text

    def _iter_display_session_rows(
            self,
            prepared_entries: list[SubtitleEntry] | None = None,
            *,
            runtime_root: Path | None = None,
            runtime_manifest: list[dict[str, Any]] | None = None,
            layout: DisplayLayout | None = None,
        ):
            """표시용 행(DisplayRow)을 스트리밍한다.

            ``layout``은 UI 스레드에서 ``_get_display_layout()``으로 스냅샷해 넘긴다.
            자동 줄넘김 정리가 켜져 있으면 타임스탬프 블록 단위로 이어 붙인 행을 낸다.
            """
            yield from iter_display_rows(
                self._iter_full_session_text_rows(
                    prepared_entries,
                    runtime_root=runtime_root,
                    runtime_manifest=runtime_manifest,
                ),
                layout,
            )

    def _build_complete_session_entries_snapshot(
            self,
            prepared_entries: list[SubtitleEntry] | None = None,
            *,
            runtime_root: Path | None = None,
            runtime_manifest: list[dict[str, Any]] | None = None,
        ) -> list[SubtitleEntry]:
            return [
                entry.clone()
                for entry in self._iter_full_session_entries(
                    prepared_entries,
                    runtime_root=runtime_root,
                    runtime_manifest=runtime_manifest,
                )
            ]

    def _get_global_subtitle_count(self) -> int:
            subtitles = getattr(self, "subtitles", [])
            subtitle_lock = self.__dict__.get("subtitle_lock")
            if subtitle_lock is not None:
                with subtitle_lock:
                    active_count = len(subtitles)
            else:
                active_count = len(subtitles)
            return int(self.__dict__.get("_runtime_archived_count", 0) or 0) + active_count

    def _get_global_total_chars(self) -> int:
            return int(self.__dict__.get("_runtime_archived_chars", 0) or 0) + int(
                self.__dict__.get("_cached_total_chars", 0) or 0
            )

    def _get_global_total_words(self) -> int:
            return int(self.__dict__.get("_runtime_archived_words", 0) or 0) + int(
                self.__dict__.get("_cached_total_words", 0) or 0
            )

    def _read_global_entries_window(
            self,
            start_index: int,
            end_index: int,
            *,
            clone_entries: bool = True,
        ) -> list[SubtitleEntry]:
            start = max(0, int(start_index))
            end = max(start, int(end_index))
            if end <= start:
                return []

            archived_count = int(self.__dict__.get("_runtime_archived_count", 0) or 0)
            tail_revision = int(self.__dict__.get("_runtime_tail_revision", 0) or 0)
            cache_key = (start, end, archived_count, tail_revision)
            if not clone_entries and cache_key == self.__dict__.get("_runtime_render_window_cache_key"):
                return list(self.__dict__.get("_runtime_render_window_cache_entries", []))

            starts = list(self.__dict__.get("_runtime_segment_locator_starts", []))
            ends = list(self.__dict__.get("_runtime_segment_locator_ends", []))
            items = list(self.__dict__.get("_runtime_segment_locator_items", []))
            if not starts or not items:
                self._rebuild_runtime_segment_locator()
                starts = list(self.__dict__.get("_runtime_segment_locator_starts", []))
                ends = list(self.__dict__.get("_runtime_segment_locator_ends", []))
                items = list(self.__dict__.get("_runtime_segment_locator_items", []))
            results: list[SubtitleEntry] = compute_global_entries_window(
                starts=starts,
                ends=ends,
                items=items,
                archived_count=archived_count,
                start=start,
                end=end,
                load_segment=self._load_runtime_segment_entries_or_skip,
                live_entries=getattr(self, "subtitles", []),
                lock=self.__dict__.get("subtitle_lock"),
                clone_entries=clone_entries,
            )
            if not clone_entries:
                self._runtime_render_window_cache_key = cache_key
                self._runtime_render_window_cache_entries = list(results)
            return results

    def _get_global_entry_text(self, entry_index: int) -> str:
            entries = self._read_global_entries_window(
                entry_index,
                entry_index + 1,
                clone_entries=False,
            )
            if not entries:
                return ""
            return self._normalize_subtitle_text_for_option(entries[0].text)
