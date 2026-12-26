# -*- coding: utf-8 -*-

from __future__ import annotations

from datetime import datetime
from importlib import import_module
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QTimer

from core import utils
from core.config import Config
from core.live_capture import (
    build_live_row_key,
    clear_live_capture_ledger,
    create_empty_live_capture_ledger,
    drop_reused_live_rows,
    get_live_row,
    mark_live_row_committed,
    normalize_capture_event,
    reconcile_live_capture,
    set_live_row_baseline,
)
from core.fallback_commit import (
    FallbackGateCandidate,
    FallbackGateSettings,
    decide_fallback_commit,
)
from core.logging_utils import logger
from core.subtitle_pipeline_impl.entry_policy import find_reobserved_row_entry
from core.models import CaptureSessionState, ObservedSubtitleRow, SubtitleEntry
from core.subtitle_pipeline import (
    LiveRowCommitMeta,
    PipelineSourceMeta,
    PipelineResult,
    apply_preview,
    apply_reset,
    commit_live_row,
    create_empty_capture_state,
    flush_pending_previews,
)
from ui.main_window_common import _ResetTimerShim
from ui.main_window_impl.contracts import PipelineStateHost


def _pipeline_public() -> Any:
    return import_module("ui.main_window_pipeline")


PipelineStateBase = PipelineStateHost if TYPE_CHECKING else object


class MainWindowPipelineStateMixin(PipelineStateBase):
    def _publish_capture_commit(self, result: PipelineResult) -> None:
        """Publish text changes after commit, outside the subtitle lock.

        Appends are timestamped, extensions contain only their suffix, and AI
        corrections are explicit replacement records. Timing-only updates do
        not write or alert again.
        """
        entry = result.appended_entry or result.updated_entry
        if entry is None or entry.text == result.previous_text:
            return
        text = entry.text
        previous = result.previous_text
        if result.appended_entry is not None:
            line = f"[{entry.timestamp.strftime('%H:%M:%S')}] {text}\n"
        elif text.startswith(previous):
            line = f"+ {text[len(previous):].strip()}\n"
        else:
            line = f"[정정 {entry.entry_id}] {text}\n"
        self._write_realtime_line(line)
        if not previous:
            matched = self._check_keyword_alert(text)
            if matched is not None:
                self._record_alert_hit(entry.entry_id, matched, text)
        else:
            # Corrected text can introduce a keyword across the changed span.
            # Alert only for keywords absent from the prior committed version.
            keywords = self.__dict__.get("_alert_keywords_cache", [])
            introduced = [original for original, lowered in keywords
                          if lowered in text.lower() and lowered not in previous.lower()]
            if introduced:
                matched = self._check_keyword_alert(" ".join(introduced))
                if matched is not None:
                    self._record_alert_hit(entry.entry_id, matched, text)

    def _bind_subtitles_to_capture_state(self) -> None:
        state = self.__dict__.get("capture_state")
        if not isinstance(state, CaptureSessionState):
            return
        with self.subtitle_lock:
            if self.__dict__.get("subtitles") is not state.entries:
                self.subtitles = state.entries

    def _ensure_capture_runtime_state(self) -> None:
        pipeline_mod = _pipeline_public()
        capture_state = self.__dict__.get("capture_state")
        if not isinstance(capture_state, CaptureSessionState):
            state = create_empty_capture_state()
            existing_entries = self.__dict__.get("subtitles", [])
            if isinstance(existing_entries, list):
                state.entries = existing_entries
            else:
                state.entries = list(existing_entries)
            if state.entries:
                pipeline_mod.rebuild_confirmed_history(state)
            self.capture_state = state
        self._bind_subtitles_to_capture_state()
        state_dict = self.__dict__
        if "live_capture_ledger" not in state_dict:
            self.live_capture_ledger = create_empty_live_capture_ledger()
        if "_pending_subtitle_reset_source" not in state_dict:
            self._pending_subtitle_reset_source = ""
        if "_pending_subtitle_reset_timer" not in state_dict:
            try:
                timer = QTimer(self)
                timer.setSingleShot(True)
                timer.timeout.connect(self._commit_scheduled_subtitle_reset)
            except Exception:
                timer = _ResetTimerShim()
            self._pending_subtitle_reset_timer = timer
        if "_fallback_commit_candidate" not in state_dict:
            self._fallback_commit_candidate = None
        if "_fallback_commit_token" not in state_dict:
            self._fallback_commit_token = 0
        if "_fallback_commit_timer" not in state_dict:
            try:
                fallback_timer = QTimer(self)
                fallback_timer.setSingleShot(True)
                fallback_timer.timeout.connect(self._commit_scheduled_fallback_candidate)
            except Exception:
                fallback_timer = _ResetTimerShim()
            self._fallback_commit_timer = fallback_timer

    def _clear_fallback_commit_candidate(self) -> None:
        timer = self.__dict__.get("_fallback_commit_timer")
        if timer is not None:
            try:
                if timer.isActive():
                    timer.stop()
            except Exception:
                pass
        self._fallback_commit_candidate = None

    def _observe_fallback_commit_candidate(
        self,
        raw: str,
        now: datetime,
        *,
        selector: str = "",
        frame_path: tuple[int, ...] = (),
        source_mode: str = "",
    ) -> bool:
        """container/unstable fallback 텍스트는 안정 관측 뒤에만 commit 한다.

        Chrome `observeFallbackCommitCandidate` 정합: 같은 normalized raw 가
        `FALLBACK_COMMIT_OBSERVATION_THRESHOLD`회 관측되거나
        `FALLBACK_COMMIT_STABLE_MS` 이상 유지되면 commit 한다.
        """
        self._ensure_capture_runtime_state()
        normalized_raw = utils.strip_subtitle_whitespace(raw)
        if not normalized_raw:
            self._clear_fallback_commit_candidate()
            return False

        previous = self.__dict__.get("_fallback_commit_candidate")
        previous_gate: FallbackGateCandidate | None = None
        if isinstance(previous, dict):
            first_seen_at = previous.get("first_seen_at")
            pending_since_at = previous.get("pending_since_at", first_seen_at)
            if isinstance(first_seen_at, datetime) and isinstance(pending_since_at, datetime):
                previous_gate = FallbackGateCandidate(
                    raw=str(previous.get("raw", "")),
                    first_seen_ms=first_seen_at.timestamp() * 1000,
                    pending_since_ms=pending_since_at.timestamp() * 1000,
                    observation_count=int(previous.get("observation_count", 1) or 1),
                )

        decision = decide_fallback_commit(
            previous_gate,
            normalized_raw,
            now.timestamp() * 1000,
            FallbackGateSettings(
                observation_threshold=int(Config.FALLBACK_COMMIT_OBSERVATION_THRESHOLD),
                stable_ms=int(Config.FALLBACK_COMMIT_STABLE_MS),
                max_wait_ms=int(Config.FALLBACK_COMMIT_MAX_WAIT_MS),
            ),
        )
        if isinstance(previous, dict) and not decision.replaced and previous_gate is not None:
            candidate = previous
            candidate["observation_count"] = decision.candidate.observation_count
            candidate["selector"] = selector
            candidate["frame_path"] = tuple(frame_path)
            candidate["source_mode"] = source_mode or candidate.get("source_mode", "")
        else:
            self._fallback_commit_token = int(self.__dict__.get("_fallback_commit_token", 0)) + 1
            pending_since_at = (
                previous.get("pending_since_at", previous.get("first_seen_at"))
                if isinstance(previous, dict) and previous_gate is not None
                else now
            )
            candidate = {
                "raw": normalized_raw,
                "selector": selector,
                "frame_path": tuple(frame_path),
                "source_mode": source_mode,
                "first_seen_at": now,
                "pending_since_at": pending_since_at,
                "observation_count": 1,
                "token": self._fallback_commit_token,
            }
            self._fallback_commit_candidate = candidate

        if decision.commit_now:
            return self._commit_fallback_candidate(int(candidate["token"]), now)

        timer = self.__dict__.get("_fallback_commit_timer")
        if timer is not None:
            try:
                if timer.isActive():
                    timer.stop()
                timer.start(int(decision.delay_ms))
            except Exception:
                pass
        return False

    def _record_fallback_quality(self, name: str) -> None:
        increment = getattr(self, "_increment_capture_quality", None)
        if not callable(increment):
            return
        try:
            increment(name)
        except Exception:
            logger.debug("fallback quality counter 갱신 실패: %s", name, exc_info=True)

    def _flush_fallback_commit_candidate(self, now: datetime | None = None) -> bool:
        """대기 중인 fallback 후보를 즉시 commit 한다 (reset 직전 유실 방지)."""
        candidate = self.__dict__.get("_fallback_commit_candidate")
        if not isinstance(candidate, dict):
            return False
        committed = self._commit_fallback_candidate(
            int(candidate.get("token", 0)),
            now or datetime.now(),
            count_max_wait=False,
        )
        if committed:
            self._record_fallback_quality("fallback_reset_flushes")
        return committed

    def _commit_scheduled_fallback_candidate(self) -> None:
        candidate = self.__dict__.get("_fallback_commit_candidate")
        if not isinstance(candidate, dict):
            return
        self._commit_fallback_candidate(int(candidate.get("token", 0)), datetime.now())

    def _is_fallback_max_wait_commit(self, candidate: dict[str, Any], now: datetime) -> bool:
        """안정 조건이 아니라 최대 대기 상한 때문에 commit 하는지 판정한다."""
        first_seen_at = candidate.get("first_seen_at")
        pending_since_at = candidate.get("pending_since_at", first_seen_at)
        if not isinstance(first_seen_at, datetime) or not isinstance(pending_since_at, datetime):
            return False
        stable_elapsed_ms = (now - first_seen_at).total_seconds() * 1000
        pending_elapsed_ms = (now - pending_since_at).total_seconds() * 1000
        return (
            int(candidate.get("observation_count", 1) or 1)
            < int(Config.FALLBACK_COMMIT_OBSERVATION_THRESHOLD)
            and stable_elapsed_ms < int(Config.FALLBACK_COMMIT_STABLE_MS)
            and pending_elapsed_ms >= int(Config.FALLBACK_COMMIT_MAX_WAIT_MS)
        )

    def _commit_fallback_candidate(
        self,
        token: int,
        now: datetime,
        *,
        count_max_wait: bool = True,
    ) -> bool:
        candidate = self.__dict__.get("_fallback_commit_candidate")
        if not isinstance(candidate, dict) or int(candidate.get("token", -1)) != token:
            return False
        max_wait_commit = count_max_wait and self._is_fallback_max_wait_commit(candidate, now)
        self._clear_fallback_commit_candidate()
        if not bool(getattr(self, "is_running", False)):
            return False

        committed = self._commit_fallback_preview(
            str(candidate.get("raw", "")), now,
            PipelineSourceMeta(
                selector=str(candidate.get("selector", "") or ""),
                frame_path=tuple(candidate.get("frame_path", ()) or ()),
                source_mode=str(candidate.get("source_mode", "") or "fallback"),
            ),
        )
        if committed and max_wait_commit:
            self._record_fallback_quality("fallback_max_wait_commits")
        return committed

    def _commit_fallback_preview(
        self, raw: str, now: datetime, meta: PipelineSourceMeta,
    ) -> bool:
        """Commit live fallback text, including final text after stop_event."""
        preview_result = apply_preview(
            self.capture_state,
            raw,
            now,
            self._current_capture_settings(),
            meta=meta,
        )
        self._publish_capture_commit(preview_result)
        appended_entries = (
            [preview_result.appended_entry] if preview_result.appended_entry else []
        )
        updated_existing = bool(
            not preview_result.appended_entry and preview_result.updated_entry
        )
        self._apply_capture_pipeline_refresh(
            preview_text=utils.format_fallback_preview_text(
                self.capture_state.preview_text,
                int(Config.FALLBACK_PREVIEW_MAX_CHARS),
            ),
            appended_entries=appended_entries,
            updated_existing=updated_existing,
        )
        if appended_entries or updated_existing:
            self._mark_session_dirty()
            self._invalidate_destructive_undo()
            self._schedule_initial_recovery_snapshot_if_needed(
                self._build_prepared_entries_snapshot()
            )
        return bool(appended_entries or updated_existing)

    def _current_capture_settings(self) -> dict[str, int | bool]:
        return {
            "merge_gap_seconds": int(Config.ENTRY_MERGE_MAX_GAP),
            "merge_max_chars": int(Config.ENTRY_MERGE_MAX_CHARS),
            "confirmed_compact_max_len": int(Config.CONFIRMED_COMPACT_MAX_LEN),
            "auto_clean_newlines": bool(self._is_auto_clean_newlines_enabled()),
        }

    def _sync_capture_state_entries(self, force_refresh: bool = False) -> None:
        self._ensure_capture_runtime_state()
        self._bind_subtitles_to_capture_state()
        self._rebuild_stats_cache()
        self._schedule_ui_refresh(
            count=True,
            render=True,
            force_full=force_refresh,
        )
        preview_text = (
            getattr(self.live_capture_ledger, "preview_text", "")
            or self.capture_state.preview_text
        )
        self._set_preview_text(preview_text)

    def _apply_capture_pipeline_refresh(
        self,
        *,
        preview_text: str,
        appended_entries: list[SubtitleEntry] | None = None,
        updated_existing: bool = False,
        force_refresh: bool = False,
    ) -> None:
        self._ensure_capture_runtime_state()
        self._bind_subtitles_to_capture_state()

        for entry in appended_entries or []:
            self._cached_total_chars += entry.char_count
            self._cached_total_words += entry.word_count

        if updated_existing:
            self._rebuild_stats_cache()

        if appended_entries or updated_existing:
            self._mark_runtime_tail_dirty()
            self._schedule_ui_refresh(
                count=True,
                render=True,
                force_full=force_refresh,
            )
            if appended_entries:
                self._maybe_schedule_runtime_segment_flush()

        self._set_preview_text(preview_text)

    def _cancel_scheduled_subtitle_reset(self) -> None:
        self._ensure_capture_runtime_state()
        if self._pending_subtitle_reset_timer.isActive():
            self._pending_subtitle_reset_timer.stop()
        self._pending_subtitle_reset_source = ""
        self._clear_fallback_commit_candidate()

    def _schedule_deferred_subtitle_reset(self, source: str) -> None:
        self._ensure_capture_runtime_state()
        # 화면이 비워지기 직전 텍스트가 대기 후보에만 있으면 reset 과 함께 사라진다.
        # parity `commitPendingFallbackOnReset`: reset 수신 즉시 후보를 확정한다.
        if bool(Config.COMMIT_PENDING_FALLBACK_ON_RESET):
            self._flush_fallback_commit_candidate()
        if self._pending_subtitle_reset_timer.isActive():
            return
        self._pending_subtitle_reset_source = str(source or "")
        self._pending_subtitle_reset_timer.start(int(Config.SUBTITLE_RESET_GRACE_MS))

    def _commit_scheduled_subtitle_reset(self) -> None:
        self._ensure_capture_runtime_state()
        reset_timer = self._pending_subtitle_reset_timer
        timer_was_active = bool(reset_timer.isActive())
        if timer_was_active:
            reset_timer.stop()
        source = self._pending_subtitle_reset_source
        self._pending_subtitle_reset_source = ""
        if not source and not timer_was_active:
            return
        if not self.is_running:
            return
        if bool(Config.COMMIT_PENDING_FALLBACK_ON_RESET):
            self._flush_fallback_commit_candidate()
        apply_reset(
            self.capture_state,
            datetime.now(),
            self._current_capture_settings(),
        )
        self._clear_fallback_commit_candidate()
        self.live_capture_ledger = clear_live_capture_ledger()
        self._sync_capture_state_entries(force_refresh=False)
        if source:
            logger.info("subtitle_reset 적용: %s", source)

    def _commit_scheduled_subtitle_reset_before_preview(self) -> None:
        self._ensure_capture_runtime_state()
        reset_timer = self.__dict__.get("_pending_subtitle_reset_timer")
        if reset_timer is None:
            return
        try:
            is_active = bool(reset_timer.isActive())
        except Exception:
            is_active = False
        if not is_active:
            return
        self._commit_scheduled_subtitle_reset()

    def _format_subtitle_reset_source(
        self,
        data: object,
        default: str = "subtitle_reset",
    ) -> str:
        if not isinstance(data, dict):
            return str(data or default)
        source = str(data.get("source") or data.get("kind") or default)
        selector = str(data.get("selector") or "").strip()
        frame_path = data.get("frame_path", data.get("framePath", ""))
        previous_length = data.get("previous_length", data.get("previousLength", ""))
        parts = [source]
        if selector:
            parts.append(f"selector={selector}")
        if frame_path not in ("", None):
            parts.append(f"frame_path={frame_path}")
        if previous_length not in ("", None):
            parts.append(f"previous_length={previous_length}")
        return " ".join(parts)

    def _build_prepared_capture_state(self) -> CaptureSessionState:
        self._ensure_capture_runtime_state()
        # A structured preview is display text for rows already committed by
        # identity. Replaying it through suffix fallback can duplicate a row.
        if self.live_capture_ledger.capture_mode == "structured":
            return self.capture_state.snapshot_clone()
        return flush_pending_previews(
            self.capture_state,
            datetime.now(),
            self._current_capture_settings(),
        )

    def _materialize_pending_preview(self) -> None:
        self._ensure_capture_runtime_state()
        self._clear_fallback_commit_candidate()
        state = self.capture_state
        if self.live_capture_ledger.capture_mode == "structured":
            return
        changed = self._commit_fallback_preview(
            state.preview_text, datetime.now(),
            PipelineSourceMeta(
                selector=state.current_selector,
                frame_path=state.current_frame_path,
            ),
        )
        if changed and not self.is_running:
            self._start_backup_snapshot_write(
                self._build_persistent_entries_snapshot(),
                worker_name="FinalRecoverySnapshotWorker",
            )

    def _build_prepared_entries_snapshot(self) -> list[SubtitleEntry]:
        return self._build_prepared_capture_state().entries

    def _build_persistent_entries_snapshot(self) -> list[SubtitleEntry]:
        return [entry.clone() for entry in self._build_prepared_entries_snapshot()]

    def _coerce_frame_path(self, value: object) -> tuple[int, ...]:
        if isinstance(value, tuple):
            raw_items = value
        elif isinstance(value, list):
            raw_items = tuple(value)
        else:
            return ()

        frame_path: list[int] = []
        for item in raw_items:
            try:
                frame_path.append(int(item))
            except Exception:
                continue
        return tuple(frame_path)

    def _coerce_observed_rows(self, rows: object) -> list[ObservedSubtitleRow]:
        observed: list[ObservedSubtitleRow] = []
        if not isinstance(rows, list):
            return observed

        for row in rows:
            if isinstance(row, ObservedSubtitleRow):
                text = self._normalize_subtitle_text_for_option(row.text).strip()
                if not utils.compact_subtitle_text(text):
                    continue
                observed.append(
                    ObservedSubtitleRow(
                        node_key=str(row.node_key or "").strip(),
                        text=text,
                        speaker_color=str(row.speaker_color or ""),
                        speaker_channel=row.speaker_channel,
                        unstable_key=bool(row.unstable_key),
                    )
                )
                continue

            if not isinstance(row, dict):
                continue

            node_key = str(row.get("node_key") or row.get("nodeKey") or "").strip()
            text = self._normalize_subtitle_text_for_option(
                row.get("text", "")
            ).strip()
            if not node_key or not utils.compact_subtitle_text(text):
                continue

            speaker_channel = str(
                row.get("speaker_channel") or row.get("speakerChannel") or "unknown"
            )
            if speaker_channel not in ("primary", "secondary", "unknown"):
                speaker_channel = "unknown"

            observed.append(
                ObservedSubtitleRow(
                    node_key=node_key,
                    text=text,
                    speaker_color=str(
                        row.get("speaker_color") or row.get("speakerColor") or ""
                    ),
                    speaker_channel=speaker_channel,
                    unstable_key=bool(
                        row.get("unstable_key") or row.get("unstableKey") or False
                    ),
                )
            )

        return observed

    def _build_preview_payload_from_probe(
        self,
        probe_result: dict[str, Any],
    ) -> dict[str, Any]:
        rows = [
            {
                "nodeKey": row.node_key,
                "text": row.text,
                "speakerColor": row.speaker_color,
                "speakerChannel": row.speaker_channel,
                "unstableKey": row.unstable_key,
            }
            for row in self._coerce_observed_rows(probe_result.get("rows", []))
        ]
        return {
            "raw": self._normalize_subtitle_text_for_option(
                probe_result.get("text", "")
            ).strip(),
            "rows": rows,
            "selector": str(
                probe_result.get("matched_selector") or probe_result.get("selector") or ""
            ),
            "frame_path": self._coerce_frame_path(
                probe_result.get("frame_path") or probe_result.get("framePath")
            ),
            "source_mode": str(
                probe_result.get("source_mode") or probe_result.get("sourceMode") or ""
            ),
        }

    def _apply_structured_preview_payload(
        self,
        payload: object,
        now: datetime | None = None,
    ) -> bool:
        if not isinstance(payload, dict):
            return False

        selector = str(
            payload.get("selector") or payload.get("matched_selector") or ""
        ).strip()
        frame_path = self._coerce_frame_path(
            payload.get("frame_path") or payload.get("framePath")
        )
        observed_rows = self._coerce_observed_rows(payload.get("rows", []))
        raw = self._normalize_subtitle_text_for_option(
            payload.get("raw") or payload.get("text") or ""
        ).strip()
        if len(raw) > int(Config.FALLBACK_INTERNAL_RAW_MAX_CHARS):
            # 본회의 preserveFullRaw처럼 내부 창을 넘는 원본이 얼마나 오는지 측정한다.
            self._record_fallback_quality("oversized_raw_inputs")
        source_mode = str(
            payload.get("source_mode") or payload.get("sourceMode") or ""
        ).strip()

        self._ensure_capture_runtime_state()
        now = now or datetime.now()
        self._commit_scheduled_subtitle_reset_before_preview()

        # Chrome analyzeCaptureCommit 정합: stable key row 만 commit 하고,
        # unstable row(일반 자막 `p.smi_word` 처럼 stable class/id 없음)는 preview-only 로
        # 두어 안정 관측 fallback 경로로 내려보낸다.
        full_event = normalize_capture_event(
            raw=raw,
            rows=observed_rows,
            selector=selector,
            frame_path=frame_path,
            timestamp=now.timestamp(),
        )
        stable_rows = [row for row in full_event.rows if not row.unstable_key]
        event = normalize_capture_event(
            raw=full_event.preview_text,
            rows=stable_rows,
            selector=selector,
            frame_path=frame_path,
            timestamp=now.timestamp(),
        )
        was_structured = self.live_capture_ledger.capture_mode == "structured"
        initial_baseline = self.capture_state.confirmed_compact
        # 재연결 뒤 첫 행 묶음은 화면에 남은 문장이 다시 들어온 것일 수 있어
        # 전체 히스토리와 비교한다. 이후 새 행은 별도 발언으로 취급한다.
        replay_possible = bool(event.rows) and bool(
            self.__dict__.get("_reconnect_first_rows_pending", False)
        )
        if replay_possible:
            self._reconnect_first_rows_pending = False
        unverified_keys = self.__dict__.get("_reconnect_unverified_row_keys")
        if event.rows and unverified_keys:
            drop_reused_live_rows(
                self.live_capture_ledger,
                {
                    build_live_row_key(row.node_key, event.frame_path): row.text
                    for row in event.rows
                },
                unverified_keys,
            )
        reconciliation = reconcile_live_capture(self.live_capture_ledger, event)
        self.live_capture_ledger = reconciliation.ledger
        settings = self._current_capture_settings()
        changed = reconciliation.changed
        appended_entries: list[SubtitleEntry] = []
        updated_existing = False
        force_refresh = False

        if event.rows:
            if isinstance(self.__dict__.get("_fallback_commit_candidate"), dict):
                # stable row와 대기 중 fallback 후보가 겹친 횟수를 측정한다.
                self._record_fallback_quality("stable_row_pending_fallback_drops")
            self._clear_fallback_commit_candidate()
            for row_change in reconciliation.row_changes:
                live_row = get_live_row(self.live_capture_ledger, row_change.key)
                if not live_row:
                    continue

                baseline_compact = live_row.baseline_compact
                if baseline_compact is None:
                    # A new stable identity is a distinct utterance, even if it
                    # repeats the previous row verbatim. Initial/fallback handoff
                    # still uses the captured global baseline to avoid replay.
                    baseline_compact = (
                        ""
                        if was_structured and row_change.is_new and not replay_possible
                        else initial_baseline
                    )
                    # 화면이 잠깐 비었다가 같은 줄이 다시 그려지면 ledger 와 이력이
                    # 모두 비어 있으므로, 저장한 entry 를 key·본문으로 찾는다.
                    reobserved = (
                        None
                        if was_structured
                        else find_reobserved_row_entry(
                            self.capture_state.entries,
                            row_change.key,
                            live_row.text,
                        )
                    )
                    if reobserved and reobserved.entry_id:
                        baseline_compact = ""
                        self.live_capture_ledger = mark_live_row_committed(
                            set_live_row_baseline(
                                self.live_capture_ledger, row_change.key, ""
                            ),
                            row_change.key,
                            reobserved.entry_id,
                        )
                        if reobserved.compact_text == utils.compact_subtitle_text(
                            live_row.text
                        ):
                            continue
                        live_row = get_live_row(
                            self.live_capture_ledger, row_change.key
                        )
                        if not live_row:
                            continue

                meta = LiveRowCommitMeta(
                    selector=live_row.selector or selector,
                    frame_path=live_row.frame_path or frame_path,
                    source_node_key=live_row.key,
                    source_entry_id=live_row.committed_entry_id or "",
                    speaker_color=live_row.speaker_color,
                    speaker_channel=live_row.speaker_channel,
                    source_mode=source_mode or event.capture_mode,
                    baseline_compact=baseline_compact,
                )
                result = commit_live_row(
                    self.capture_state,
                    live_row.text,
                    event.preview_text,
                    now,
                    settings,
                    meta=meta,
                )
                if result.reason == "row_entry_missing" and meta.source_entry_id:
                    result = commit_live_row(
                        self.capture_state,
                        live_row.text,
                        event.preview_text,
                        now,
                        settings,
                        meta=LiveRowCommitMeta(
                            selector=meta.selector,
                            frame_path=meta.frame_path,
                            source_node_key=meta.source_node_key,
                            speaker_color=meta.speaker_color,
                            speaker_channel=meta.speaker_channel,
                            source_mode=meta.source_mode,
                            baseline_compact=meta.baseline_compact,
                        ),
                    )

                self._publish_capture_commit(result)
                changed = changed or result.changed
                if result.appended_entry:
                    appended_entries.append(result.appended_entry)
                elif result.updated_entry:
                    updated_existing = True
                committed_entry = result.updated_entry or result.appended_entry
                if committed_entry and committed_entry.entry_id:
                    self.live_capture_ledger = set_live_row_baseline(
                        self.live_capture_ledger,
                        row_change.key,
                        baseline_compact,
                    )
                    self.live_capture_ledger = mark_live_row_committed(
                        self.live_capture_ledger,
                        row_change.key,
                        committed_entry.entry_id,
                    )
                if (
                    result.updated_entry
                    and self.capture_state.entries
                    and result.updated_entry is not self.capture_state.entries[-1]
                ):
                    force_refresh = True

            self.capture_state.preview_text = event.preview_text
            self.capture_state.last_observed_raw = event.preview_text
            self.capture_state.last_processed_raw = event.preview_text
            self.capture_state.last_observer_event_at = now.timestamp()
            self.capture_state.last_committed_reset_at = None
            if selector:
                self.capture_state.current_selector = selector
            self.capture_state.current_frame_path = frame_path
        else:
            fallback_source_mode = (
                source_mode if source_mode == "container" else "fallback"
            )
            preview_changed = self.capture_state.preview_text != event.preview_text
            self.capture_state.preview_text = event.preview_text
            self.capture_state.last_observed_raw = event.preview_text
            self.capture_state.last_observer_event_at = now.timestamp()
            if selector:
                self.capture_state.current_selector = selector
            if frame_path:
                self.capture_state.current_frame_path = frame_path
            changed = changed or preview_changed
            # 실제 commit/refresh 는 안정 관측 뒤 `_commit_fallback_candidate` 가 담당한다.
            if self._observe_fallback_commit_candidate(
                event.preview_text,
                now,
                selector=selector,
                frame_path=frame_path,
                source_mode=fallback_source_mode,
            ):
                return True
            self._set_preview_text(
                utils.format_fallback_preview_text(
                    event.preview_text,
                    int(Config.FALLBACK_PREVIEW_MAX_CHARS),
                )
            )
            return changed

        self._apply_capture_pipeline_refresh(
            preview_text=event.preview_text,
            appended_entries=appended_entries,
            updated_existing=updated_existing,
            force_refresh=force_refresh,
        )
        if appended_entries or updated_existing:
            self._mark_session_dirty()
            self._invalidate_destructive_undo()
            self._schedule_initial_recovery_snapshot_if_needed(
                self._build_prepared_entries_snapshot()
            )
        return changed
