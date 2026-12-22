# -*- coding: utf-8 -*-
from collections.abc import Iterable
import json
import logging
import sqlite3
from typing import Any, Dict, List, Optional
from uuid import uuid4

from core.database_impl.contracts import DatabaseMixinHost

logger = logging.getLogger("SubtitleExtractor")


class DatabaseSessionMixin(DatabaseMixinHost):

    def _session_row_to_dict(self, row: Any) -> Dict[str, Any]:
        return {
            "id": row["id"],
            "created_at": row["created_at"],
            "url": row["url"],
            "committee_name": row["committee_name"],
            "total_subtitles": row["total_subtitles"],
            "total_characters": row["total_characters"],
            "duration_seconds": row["duration_seconds"],
            "version": row["version"],
            "notes": row["notes"],
            "lineage_id": row["lineage_id"],
            "parent_session_id": row["parent_session_id"],
            "is_latest_in_lineage": int(row["is_latest_in_lineage"] or 0),
            "save_operation_id": str(row["save_operation_id"] or ""),
            "capture_quality": self._deserialize_capture_quality(
                row["capture_quality_json"]
            ),
        }

    @staticmethod
    def _deserialize_capture_quality(value: object) -> dict[str, int]:
        try:
            loaded = json.loads(str(value or "{}"))
        except (TypeError, ValueError, json.JSONDecodeError):
            loaded = {}
        from core.models import CaptureQualityState

        return CaptureQualityState.from_mapping(loaded).to_dict()

    def _subtitle_row_to_dict(self, row: Any) -> Dict[str, Any]:
        return {
            "text": row["text"],
            "timestamp": row["timestamp"],
            "start_time": row["start_time"],
            "end_time": row["end_time"],
            "entry_id": row["entry_id"],
            "source_selector": row["source_selector"],
            "source_frame_path": self._deserialize_frame_path(row["source_frame_path"]),
            "source_node_key": row["source_node_key"],
            "speaker_color": row["speaker_color"],
            "speaker_channel": row["speaker_channel"],
            "speaker_changed": bool(row["speaker_changed"]),
        }

    def list_committee_names(self) -> List[str]:
        """저장된 세션의 위원회명 목록 (검색 필터용, 가나다순)."""
        with self.lock:
            cursor = self._get_connection().cursor()
            cursor.execute("""
                SELECT DISTINCT committee_name FROM sessions
                WHERE committee_name IS NOT NULL AND TRIM(committee_name) <> ''
                ORDER BY committee_name
            """)
            return [str(row["committee_name"]) for row in cursor.fetchall()]

    def get_session_metadata(self, session_id: int) -> Optional[Dict[str, Any]]:
        safe_session_id = self._sanitize_positive_id(session_id)
        if safe_session_id is None:
            return None
        with self.lock:
            cursor = self._get_connection().cursor()
            cursor.execute("SELECT * FROM sessions WHERE id = ?", (safe_session_id,))
            row = cursor.fetchone()
            return self._session_row_to_dict(row) if row is not None else None

    def iter_session_subtitles(
        self,
        session_id: int,
        *,
        batch_size: int = 500,
    ) -> Iterable[Dict[str, Any]]:
        safe_session_id = self._sanitize_positive_id(session_id)
        if safe_session_id is None:
            return
        safe_batch_size = int(batch_size)
        if safe_batch_size <= 0:
            raise ValueError("batch_size는 1 이상이어야 합니다.")
        # 소비자가 처리하는 동안 다른 DB 작업이 기다리지 않도록 묶음마다 잠금을 푼다.
        # 마지막으로 읽은 (sequence, id) 다음부터 이어 읽으므로 순서가 유지된다.
        # sequence는 NULL일 수 있고 SQLite는 NULL을 맨 앞에 정렬한다.
        last: tuple[int | None, int] | None = None
        while True:
            if last is None:
                condition, params = "", ()
            elif last[0] is None:
                condition = "AND (sequence IS NOT NULL OR id > ?)"
                params = (last[1],)
            else:
                condition = "AND sequence >= ? AND (sequence > ? OR id > ?)"
                params = (last[0], last[0], last[1])
            with self.lock:
                cursor = self._get_connection().cursor()
                cursor.execute(
                    f"""
                    SELECT * FROM subtitles
                    WHERE session_id = ? {condition}
                    ORDER BY sequence, id
                    LIMIT ?
                    """,
                    (safe_session_id, *params, safe_batch_size),
                )
                rows = cursor.fetchmany(safe_batch_size)
                if not rows:
                    if last is None:
                        return
                    cursor.execute(
                        "SELECT 1 FROM sessions WHERE id = ?", (safe_session_id,)
                    )
                    if cursor.fetchone() is None:
                        raise RuntimeError("세션을 읽는 동안 세션이 삭제되었습니다.")
                    return
            last = (rows[-1]["sequence"], int(rows[-1]["id"]))
            for row in rows:
                yield self._subtitle_row_to_dict(row)

    def save_session(self, session_data: object) -> int:
        """세션 저장

        Args:
            session_data: 세션 데이터
                - url: 소스 URL
                - committee_name: 위원회명
                - subtitles: 자막 리스트 [{"text": str, "timestamp": str, ...}, ...]
                - version: 앱 버전
                - duration_seconds: 녹화 시간 (초)
                - notes: 메모 (선택)

        Returns:
            int: 생성된 session_id
        """
        if not isinstance(session_data, dict):
            raise ValueError("session_data는 dict여야 합니다.")

        with self.lock:
            conn = self._get_connection()
            save_operation_id = ""
            try:
                cursor = conn.cursor()

                subtitles_raw = session_data.get("subtitles", [])
                subtitles = (
                    subtitles_raw
                    if isinstance(subtitles_raw, Iterable)
                    and not isinstance(subtitles_raw, (str, bytes, dict))
                    else ()
                )
                duration_seconds = self._sanitize_duration(
                    session_data.get("duration_seconds", 0)
                )
                lineage_id = str(session_data.get("lineage_id", "") or "").strip()
                if not lineage_id:
                    lineage_id = f"session-{uuid4().hex}"
                parent_session_id = self._sanitize_positive_id(
                    session_data.get("parent_session_id")
                )
                save_operation_id = str(
                    session_data.get("save_operation_id", "") or ""
                ).strip()
                capture_quality_json = json.dumps(
                    session_data.get("capture_quality", {}),
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
                if save_operation_id:
                    cursor.execute(
                        "SELECT id FROM sessions WHERE save_operation_id = ? LIMIT 1",
                        (save_operation_id,),
                    )
                    existing_row = cursor.fetchone()
                    if existing_row is not None:
                        return int(existing_row["id"])
                cursor.execute(
                    """
                    UPDATE sessions
                    SET is_latest_in_lineage = 0
                    WHERE lineage_id = ?
                    """,
                    (lineage_id,),
                )

                # 세션 삽입
                cursor.execute("""
                    INSERT INTO sessions
                    (url, committee_name, total_subtitles, total_characters,
                     duration_seconds, version, notes, lineage_id, parent_session_id,
                     is_latest_in_lineage, save_operation_id, capture_quality_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                """, (
                    session_data.get("url", ""),
                    session_data.get("committee_name", ""),
                    0,
                    0,
                    duration_seconds,
                    session_data.get("version", ""),
                    session_data.get("notes", ""),
                    lineage_id,
                    parent_session_id,
                    save_operation_id or None,
                    capture_quality_json,
                ))

                session_id = cursor.lastrowid
                if session_id is None:
                    raise RuntimeError("세션 저장 후 session_id를 확인할 수 없습니다.")

                total_subtitles = 0
                total_chars = 0
                batch: list[tuple[Any, ...]] = []

                def flush_batch() -> None:
                    if not batch:
                        return
                    cursor.executemany("""
                        INSERT INTO subtitles
                        (
                            session_id,
                            text,
                            timestamp,
                            start_time,
                            end_time,
                            sequence,
                            entry_id,
                            source_selector,
                            source_frame_path,
                            source_node_key,
                            speaker_color,
                            speaker_channel,
                            speaker_changed
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, batch)
                    batch.clear()

                for row in self._iter_subtitle_rows(session_id, subtitles):
                    total_subtitles += 1
                    total_chars += len(str(row[1] or ""))
                    batch.append(row)
                    if len(batch) >= self.INSERT_BATCH_SIZE:
                        flush_batch()
                flush_batch()

                cursor.execute(
                    """
                    UPDATE sessions
                    SET total_subtitles = ?, total_characters = ?
                    WHERE id = ?
                    """,
                    (total_subtitles, total_chars, session_id),
                )

                conn.commit()
                logger.info(f"세션 저장 완료: ID={session_id}, 자막={total_subtitles}개")
                return session_id

            except Exception as e:
                conn.rollback()
                # Different app instances have different locks. If both saw
                # no operation before writing, the unique index picks a winner.
                # Return that committed operation after rolling our changes back.
                if isinstance(e, sqlite3.IntegrityError) and save_operation_id:
                    existing = conn.execute(
                        "SELECT id FROM sessions WHERE save_operation_id = ? LIMIT 1",
                        (save_operation_id,),
                    ).fetchone()
                    if existing is not None:
                        return int(existing["id"])
                logger.error(f"세션 저장 오류: {e}")
                raise

    def load_session(self, session_id: int) -> Optional[Dict[str, Any]]:
        """세션 로드

        Args:
            session_id: 세션 ID

        Returns:
            dict: 세션 데이터 또는 None
        """
        safe_session_id = self._sanitize_positive_id(session_id)
        if safe_session_id is None:
            return None

        try:
            metadata = self.get_session_metadata(safe_session_id)
            if metadata is None:
                return None
            metadata["subtitles"] = list(
                self.iter_session_subtitles(safe_session_id, batch_size=500)
            )
            return metadata
        except Exception:
            logger.exception("세션 로드 오류")
            raise

    def list_sessions(self, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        """세션 목록 조회

        Args:
            limit: 최대 반환 개수
            offset: 시작 위치

        Returns:
            List[dict]: 세션 요약 리스트
        """
        safe_limit = self._sanitize_limit(limit, default=50)
        safe_offset = self._sanitize_offset(offset)

        with self.lock:
            conn = self._get_connection()
            try:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT id, created_at, url, committee_name,
                           total_subtitles, total_characters, duration_seconds, notes,
                           lineage_id, parent_session_id, is_latest_in_lineage,
                           (
                               SELECT COUNT(*)
                               FROM sessions same_lineage
                               WHERE same_lineage.lineage_id = sessions.lineage_id
                           ) AS lineage_total,
                           (
                               SELECT COUNT(*)
                               FROM sessions newer
                               WHERE newer.lineage_id = sessions.lineage_id
                                 AND (
                                     newer.created_at > sessions.created_at
                                     OR (
                                         newer.created_at = sessions.created_at
                                         AND newer.id > sessions.id
                                     )
                                 )
                           ) AS newer_versions
                    FROM sessions
                    ORDER BY created_at DESC, id DESC
                    LIMIT ? OFFSET ?
                """, (safe_limit, safe_offset))

                return [dict(row) for row in cursor.fetchall()]

            except Exception:
                logger.exception("세션 목록 조회 오류")
                raise

    def delete_session(self, session_id: int) -> bool:
        """세션 삭제

        Args:
            session_id: 삭제할 세션 ID

        Returns:
            bool: 삭제 성공 여부
        """
        safe_session_id = self._sanitize_positive_id(session_id)
        if safe_session_id is None:
            return False

        with self.lock:
            conn = self._get_connection()
            try:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    SELECT lineage_id, is_latest_in_lineage
                    FROM sessions
                    WHERE id = ?
                    """,
                    (safe_session_id,),
                )
                session_row = cursor.fetchone()
                if not session_row:
                    return False

                lineage_id = str(session_row["lineage_id"] or "").strip()
                was_latest = bool(session_row["is_latest_in_lineage"] or 0)
                cursor.execute("DELETE FROM sessions WHERE id = ?", (safe_session_id,))
                deleted = cursor.rowcount > 0
                if deleted and lineage_id and was_latest:
                    cursor.execute(
                        """
                        SELECT 1
                        FROM sessions
                        WHERE lineage_id = ?
                          AND is_latest_in_lineage = 1
                        LIMIT 1
                        """,
                        (lineage_id,),
                    )
                    has_latest = cursor.fetchone() is not None
                    if not has_latest:
                        cursor.execute(
                            """
                            UPDATE sessions
                            SET is_latest_in_lineage = 1
                            WHERE id = (
                                SELECT id
                                FROM sessions
                                WHERE lineage_id = ?
                                ORDER BY created_at DESC, id DESC
                                LIMIT 1
                            )
                            """,
                            (lineage_id,),
                        )

                conn.commit()
                if deleted:
                    logger.info(f"세션 삭제 완료: ID={safe_session_id}")
                return deleted

            except Exception:
                conn.rollback()
                logger.exception("세션 삭제 오류")
                raise
