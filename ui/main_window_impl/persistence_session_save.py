# -*- coding: utf-8 -*-

import uuid
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

from core.file_io import canonical_path_key, next_available_path
from core.recovery_candidates import (
    discover_recovery_candidates,
    inspect_recovery_candidate,
)
from ui.dialogs import RecoveryCandidateDialog
from ui.main_window_common import (
    Any,
    Callable,
    Config,
    Path,
    QFileDialog,
    QMessageBox,
    SubtitleEntry,
    datetime,
    logger,
    utils,
)
from ui.main_window_types import MainWindowHost


@dataclass(frozen=True)
class SessionSaveSnapshot:
    """Detached entries and read-only context, captured without yielding to Qt.

    Entries are owned clones; workers must treat them as read-only. Runtime
    segments are immutable files pinned by this snapshot's root and manifest.
    """

    entries: tuple[SubtitleEntry, ...]
    revision: int
    runtime_root: Path | None
    manifest: tuple[Mapping[str, Any], ...]
    url: str
    committee: str
    duration: int
    created_at: str
    lineage_id: str
    parent_session_id: int | None
    capture_quality: Mapping[str, int]
    operation_id: str
    version: str

    @classmethod
    def capture(
        cls, host: Any, entries: list[SubtitleEntry], *,
        runtime_root: Path | None = None,
        runtime_manifest: list[dict[str, Any]] | None = None,
        operation_id: str | None = None,
    ) -> "SessionSaveSnapshot":
        url, committee, duration = host._build_session_save_context()
        manifest = runtime_manifest if runtime_manifest is not None else list(
            host.__dict__.get("_runtime_segment_manifest", [])
        )
        return cls(
            entries=tuple(entry.clone() for entry in entries),
            revision=host._get_session_revision(),
            runtime_root=runtime_root if runtime_root is not None else host.__dict__.get("_runtime_session_root"),
            manifest=tuple(MappingProxyType(dict(item)) for item in manifest),
            url=url, committee=committee, duration=duration,
            created_at=datetime.now().isoformat(),
            lineage_id=host._ensure_session_lineage_id(),
            parent_session_id=host.__dict__.get("current_db_session_id"),
            capture_quality=MappingProxyType(dict(host._get_capture_quality_payload())),
            operation_id=str(operation_id or "").strip() or uuid.uuid4().hex,
            version=Config.VERSION,
        )


def _auto_save_ledger_path() -> Path:
    """자동 저장 원장 경로 (호출 시점에 `Config.SESSION_DIR`에서 계산).

    `Config.AUTO_SAVE_LEDGER_FILE`은 클래스 정의 시점에 고정되므로 테스트
    monkeypatch나 `--smoke-storage-dir` 재지정을 따라가지 않는다. 원장
    읽고 쓰기는 항상 이 helper를 사용하고, 상수는 하위 호환용으로만 둔다.
    """
    return Path(Config.SESSION_DIR) / "auto_save_ledger.json"


class MainWindowPersistenceSessionSaveMixin(MainWindowHost):
    """세션 스냅샷 저장 (SRP: JSON+DB 동기/비동기 저장)."""

    def _choose_session_snapshot_path(
            self,
            *,
            dialog_title: str = "세션 저장",
        ) -> str | None:
            filename = (
                f"{Config.SESSION_DIR}/세션_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
            )
            path, _ = QFileDialog.getSaveFileName(
                self,
                dialog_title,
                filename,
                "JSON (*.json)",
            )
            if not path:
                return None
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            return path

    def _start_async_session_snapshot_save(
            self,
            path: str,
            prepared_entries: list[SubtitleEntry],
            *,
            runtime_root: Path | None = None,
            runtime_manifest: list[dict[str, Any]] | None = None,
            on_success: Callable[[], None] | None = None,
            action_name: str = "",
        ) -> bool:
            if self._session_save_in_progress:
                self._show_toast("이미 세션 저장이 진행 중입니다.", "info")
                return False

            if on_success is not None:
                self._set_pending_deferred_action(action_name, on_success)

            snapshot = SessionSaveSnapshot.capture(
                self, prepared_entries, runtime_root=runtime_root,
                runtime_manifest=runtime_manifest,
            )
            snapshot_entries = list(snapshot.entries)
            snapshot_revision = snapshot.revision
            save_operation_id = snapshot.operation_id
            self._session_save_in_progress = True
            self._set_status("세션 저장 중...", "running")

            def background_save() -> None:
                try:
                    info = self._write_session_snapshot(
                        path,
                        snapshot_entries,
                        include_db=True,
                        runtime_root=runtime_root,
                        runtime_manifest=runtime_manifest,
                        save_operation_id=save_operation_id,
                        save_snapshot=snapshot,
                    )
                    info["snapshot_revision"] = snapshot_revision
                    info["save_operation_id"] = save_operation_id
                    self._emit_control_message("session_save_done", info)
                except Exception as e:
                    logger.error(f"세션 저장 오류: {e}")
                    self._emit_control_message(
                        "session_save_failed",
                        {
                            "path": path,
                            "error": str(e),
                            "snapshot_revision": snapshot_revision,
                            "save_operation_id": save_operation_id,
                        },
                    )

            started = self._start_background_thread(background_save, "SessionSaveWorker")
            if started:
                self._show_toast(f"💾 세션 저장 시작: {Path(path).name}", "info", 1500)
                return True

            self._session_save_in_progress = False
            self._clear_pending_deferred_action()
            self._set_status("세션 저장 시작 거부 (종료 중)", "warning")
            self._show_toast("종료 중이라 세션 저장을 시작할 수 없습니다.", "warning")
            return False

    def _read_auto_save_ledger(self) -> list[str]:
            """자동 저장본 원장 읽기 (없거나 깨졌으면 빈 목록)."""
            ledger_path = _auto_save_ledger_path()
            try:
                if not ledger_path.is_file():
                    return []
                import json as _json

                data = _json.loads(ledger_path.read_text(encoding="utf-8"))
            except Exception:
                logger.debug("자동 저장 원장 읽기 실패", exc_info=True)
                return []
            if not isinstance(data, list):
                return []
            return [str(item) for item in data if str(item or "").strip()]

    def _write_auto_save_ledger(self, paths: list[str]) -> None:
            try:
                utils.atomic_write_json(str(_auto_save_ledger_path()), list(paths))
            except Exception:
                logger.debug("자동 저장 원장 기록 실패", exc_info=True)

    def _prune_old_auto_saved_sessions(self, new_path: str) -> None:
            """보존 상한을 초과하는 오래된 자동 저장본 JSON을 삭제한다 (DB 행은 유지).

            원장에 적힌 경로만 대상으로 하고, 저장소 폴더 밖은 절대 건드리지 않는다.
            """
            try:
                keep = max(1, int(Config.AUTO_SAVED_SESSION_KEEP_COUNT or 30))
            except Exception:
                keep = 30
            try:
                session_dir = Path(Config.SESSION_DIR).resolve()
            except Exception:
                return

            def _in_scope(path_str: str) -> bool:
                try:
                    return Path(path_str).resolve().parent == session_dir
                except Exception:
                    return False

            ledger = [p for p in self._read_auto_save_ledger() if p != new_path]
            in_scope = [p for p in ledger if _in_scope(p) and Path(p).is_file()]
            overflow = in_scope[: max(0, len(in_scope) - (keep - 1))]
            for old in overflow:
                try:
                    Path(old).unlink()
                except Exception:
                    logger.debug("자동 저장본 정리 실패: %s", old, exc_info=True)
            self._write_auto_save_ledger(in_scope[len(overflow):] + [new_path])

    def _record_auto_saved_session(self, path: str) -> None:
            """자동 저장이 성공한 뒤에만 원장에 올리고 보존 상한을 적용한다."""
            try:
                self._prune_old_auto_saved_sessions(str(path))
            except Exception:
                logger.debug("자동 저장 원장 갱신 실패", exc_info=True)

    def _forget_auto_save_ledger_path(self, path: str) -> None:
            """사용자가 직접 저장한 경로는 자동 정리 대상에서 뺀다(소유권 이전)."""
            try:
                target_key = canonical_path_key(path)
            except Exception:
                return
            ledger = self._read_auto_save_ledger()
            kept = []
            for item in ledger:
                try:
                    if canonical_path_key(item) == target_key:
                        continue
                except Exception:
                    pass
                kept.append(item)
            if len(kept) != len(ledger):
                self._write_auto_save_ledger(kept)

    def _maybe_auto_save_session_on_stop(self, for_app_exit: bool) -> None:
        """수집 종료 시 세션 자동 저장 (E-4, 옵션·기본 ON).

        종료 drain/finalize가 끝난 뒤 스냅샷을 잡아야 마지막 발언이 빠지지
        않으므로 `_stop`의 `_reset_ui` 이후에 호출한다. 앱 종료 중에는
        기존 dirty 프롬프트 흐름에 맡기고 호출하지 않는다.
        """
        if for_app_exit:
            return
        if not bool(getattr(self, "auto_save_session_on_stop", False)):
            return
        if bool(self.__dict__.get("_session_save_in_progress", False)):
            self._show_toast(
                "세션 저장이 진행 중이라 자동 저장을 건너뜁니다.", "warning"
            )
            return
        try:
            has_dirty = bool(self._has_dirty_session())
        except Exception:
            has_dirty = False
        if not has_dirty:
            return
        try:
            prepared_entries = self._build_persistent_entries_snapshot()
            runtime_root, runtime_manifest = self._snapshot_runtime_stream_context()
        except Exception:
            logger.debug("자동 저장 스냅샷 준비 실패", exc_info=True)
            return
        if not prepared_entries and not runtime_manifest:
            return
        try:
            base_name = self._generate_smart_filename("json")
            target = Path(Config.SESSION_DIR) / base_name
            target.parent.mkdir(parents=True, exist_ok=True)
            path = str(next_available_path(target))
        except Exception:
            logger.debug("자동 저장 경로 준비 실패", exc_info=True)
            return
        try:
            summary = str(self._build_capture_summary_text() or "")
        except Exception:
            summary = ""
        if summary:
            self._auto_save_status_note = summary
        else:
            self._auto_save_status_note = ""
        # 보존 정리(오래된 자동 저장본 삭제)는 저장이 성공한 뒤
        # session_save_done에서 `_record_auto_saved_session`으로 수행한다.
        self._pending_auto_save_path = path
        started = self._start_async_session_snapshot_save(
            path,
            prepared_entries,
            runtime_root=runtime_root,
            runtime_manifest=runtime_manifest,
        )
        if not started:
            self._auto_save_status_note = ""
            self._pending_auto_save_path = ""

    def _write_session_snapshot(
            self,
            path: str,
            prepared_entries: list[SubtitleEntry],
            *,
            include_db: bool = True,
            runtime_root: Path | None = None,
            runtime_manifest: list[dict[str, Any]] | None = None,
            save_operation_id: str | None = None,
            save_snapshot: SessionSaveSnapshot | None = None,
        ) -> dict[str, Any]:
            """현재 세션 스냅샷을 JSON(+선택적 DB)으로 동기 저장한다."""
            snapshot = save_snapshot or SessionSaveSnapshot.capture(
                self, prepared_entries, runtime_root=runtime_root,
                runtime_manifest=runtime_manifest, operation_id=save_operation_id,
            )
            snapshot_entries = list(snapshot.entries)
            runtime_root = snapshot.runtime_root
            current_url, committee_name, duration = snapshot.url, snapshot.committee, snapshot.duration
            created_at, operation_id = snapshot.created_at, snapshot.operation_id
            capture_quality = dict(snapshot.capture_quality)
            lineage_id = snapshot.lineage_id
            manifest_items = [dict(item) for item in snapshot.manifest]
            saved_count = sum(
                int(item.get("entry_count", 0) or 0)
                for item in manifest_items
            ) + len(snapshot_entries)
            def checked_serialized_items():
                actual_count = 0
                for item in self._iter_full_session_serialized_items(
                    snapshot_entries, runtime_root=runtime_root, runtime_manifest=manifest_items,
                ):
                    actual_count += 1
                    yield item
                if actual_count != saved_count:
                    raise ValueError(
                        f"세션 자막 수 불일치: expected={saved_count}, actual={actual_count}"
                    )
            utils.atomic_write_json_stream(
                path,
                head_items=[
                    ("version", snapshot.version),
                    ("created", created_at),
                    ("url", current_url),
                    ("committee_name", committee_name),
                    ("lineage_id", lineage_id),
                    ("save_operation_id", operation_id),
                    ("snapshot_revision", snapshot.revision),
                    ("capture_quality", capture_quality),
                ],
                sequence_key="subtitles",
                sequence_items=checked_serialized_items(),
                ensure_ascii=False,
            )
            self._record_recovery_snapshot(
                path,
                "session",
                created_at=created_at,
                url=current_url,
                committee_name=committee_name,
                lineage_id=lineage_id,
            )

            db_saved = False
            db_error = ""
            db_session_id = None
            if include_db:
                db = self.db
                if db is None or not bool(self.__dict__.get("db_available", False)):
                    db_error = self._get_db_degraded_message()
                else:
                    try:
                        db_data = {
                            "url": current_url,
                            "committee_name": committee_name,
                            "prepared_entries": snapshot_entries,
                            "runtime_root": runtime_root,
                            "runtime_manifest": [dict(item) for item in manifest_items],
                            "version": snapshot.version,
                            "duration_seconds": duration,
                            "lineage_id": lineage_id,
                            "parent_session_id": snapshot.parent_session_id,
                            "save_operation_id": operation_id,
                            "capture_quality": capture_quality,
                        }
                        db_session_id = self._run_db_task_sync(
                            "db_session_save",
                            lambda data=dict(db_data): db.save_session(
                                {
                                    "url": data["url"],
                                    "committee_name": data["committee_name"],
                                    "subtitles": self._iter_full_session_entries(
                                        data["prepared_entries"],
                                        runtime_root=data["runtime_root"],
                                        runtime_manifest=data["runtime_manifest"],
                                    ),
                                    "version": data["version"],
                                    "duration_seconds": data["duration_seconds"],
                                    "lineage_id": data["lineage_id"],
                                    "parent_session_id": data["parent_session_id"],
                                    "save_operation_id": data["save_operation_id"],
                                    "capture_quality": data["capture_quality"],
                                }
                            ),
                            write_task=True,
                            timeout=None,
                        )
                        db_saved = True
                    except Exception as db_exc:
                        db_error = str(db_exc)

            return {
                "path": path,
                "saved_count": saved_count,
                "db_saved": db_saved,
                "db_error": db_error,
                "save_operation_id": operation_id,
                "db_session_id": db_session_id,
                "lineage_id": lineage_id,
                "url": current_url,
                "committee_name": committee_name,
                "created_at": created_at,
            }

    def _prompt_write_session_snapshot(
            self,
            prepared_entries: list[SubtitleEntry],
            *,
            dialog_title: str = "세션 저장",
        ) -> dict[str, Any] | None:
            """준비된 세션 스냅샷을 사용자 선택 경로에 동기 저장한다."""
            runtime_root, runtime_manifest = self._snapshot_runtime_stream_context()
            snapshot_revision = self._get_session_revision()
            snapshot = SessionSaveSnapshot.capture(
                self, prepared_entries, runtime_root=runtime_root,
                runtime_manifest=runtime_manifest,
            )
            if not prepared_entries and not runtime_manifest:
                QMessageBox.warning(self, "알림", "저장할 내용이 없습니다.")
                return None

            filename = (
                f"{Config.SESSION_DIR}/세션_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
            )
            path, _ = QFileDialog.getSaveFileName(
                self, dialog_title, filename, "JSON (*.json)"
            )
            if not path:
                return None

            try:
                Path(path).parent.mkdir(parents=True, exist_ok=True)
                try:
                    info = self._write_session_snapshot(
                        path,
                        prepared_entries,
                        include_db=True,
                        runtime_root=runtime_root,
                        runtime_manifest=runtime_manifest,
                        save_snapshot=snapshot,
                    )
                except TypeError as exc:
                    err_text = str(exc)
                    if not any(key in err_text for key in ("runtime_root", "runtime_manifest", "save_snapshot")):
                        raise
                    info = self._write_session_snapshot(
                        path,
                        prepared_entries,
                        include_db=True,
                    )
                try:
                    save_is_current = (
                        self._clear_session_dirty(saved_revision=snapshot_revision)
                        is not False
                    )
                except TypeError as exc:
                    if "saved_revision" not in str(exc):
                        raise
                    save_is_current = self._clear_session_dirty() is not False
                if save_is_current:
                    self._clear_recovery_state()
                self._forget_auto_save_ledger_path(path)
                self._apply_saved_session_db_identity(info)
                db_error = str(info.get("db_error", "") or "").strip()
                if db_error:
                    QMessageBox.warning(
                        self,
                        "DB 저장 경고",
                        "세션 JSON 저장은 완료되었지만 DB 저장은 실패했습니다.\n"
                        f"위치: {path}\n오류: {db_error}",
                    )
                return info
            except Exception as e:
                QMessageBox.critical(self, "오류", f"세션 저장 실패: {e}")
                return None
