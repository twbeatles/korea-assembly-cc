# -*- coding: utf-8 -*-
import logging
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Union

from core.database_impl.contracts import DatabaseMixinHost

logger = logging.getLogger("SubtitleExtractor")

# 검색 날짜 입력은 한국 날짜(KST) 기준이다. created_at은 UTC이므로 UTC 범위로 환산한다.
_KST = timezone(timedelta(hours=9))


def format_db_timestamp_kst(value: object, *, date_only: bool = False) -> str:
    """DB `created_at`(SQLite CURRENT_TIMESTAMP, UTC)을 KST 표시 문자열로 바꾼다.

    저장 형식은 UTC로 유지하고 표시 계층에서만 변환한다. 해석할 수 없는 값은
    원문을 같은 길이로 잘라 그대로 돌려준다(기존 표시와 호환).
    """
    text = str(value or "").strip()
    if not text:
        return ""
    limit = 10 if date_only else 19
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return text[:limit]
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    local = parsed.astimezone(_KST)
    return local.strftime("%Y-%m-%d" if date_only else "%Y-%m-%d %H:%M:%S")


def _kst_day_start_utc(day: str, *, offset_days: int = 0) -> str | None:
    try:
        local = datetime.strptime(day.strip()[:10], "%Y-%m-%d").replace(tzinfo=_KST)
    except (TypeError, ValueError):
        return None
    return (local + timedelta(days=offset_days)).astimezone(timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S"
    )


class DatabaseSearchStatsMixin(DatabaseMixinHost):

    def search_subtitles(
        self,
        query: str,
        limit: int = 100,
        offset: int = 0,
        syntax: str = "literal",
        latest_only: bool = True,
        committee_name: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> List[Dict[str, Any]]:
        """자막 텍스트 검색

        Args:
            query: 검색 키워드
            limit: 최대 반환 개수
            offset: 시작 위치
            latest_only: True면 계보별 최신 저장본만 검색한다.
            committee_name: 위원회명 정확 일치 필터 (선택)
            date_from: "YYYY-MM-DD" (KST 날짜, 그날 00:00부터 포함)
            date_to: "YYYY-MM-DD" (KST 날짜, 그날 24:00까지 포함)

        Returns:
            List[dict]: 검색 결과 (세션 정보 포함)
        """
        safe_query = self._sanitize_query(query)
        if not safe_query:
            return []
        safe_limit = self._sanitize_limit(limit, default=100)
        safe_offset = self._sanitize_offset(offset)
        safe_committee = str(committee_name or "").strip() or None

        extra_conditions: list[str] = []
        extra_params: list[Any] = []
        if bool(latest_only):
            extra_conditions.append("sess.is_latest_in_lineage = 1")
        if safe_committee:
            extra_conditions.append("sess.committee_name = ?")
            extra_params.append(safe_committee)
        # 날짜 입력(KST 하루)을 UTC 하한/상한으로 환산한다. upper bound는 다음 날
        # 00:00 exclusive라 인덱스 친화적인 범위 비교가 된다.
        if date_from:
            from_utc = _kst_day_start_utc(str(date_from))
            if from_utc is not None:
                extra_conditions.append("sess.created_at >= ?")
                extra_params.append(from_utc)
        if date_to:
            to_utc = _kst_day_start_utc(str(date_to), offset_days=1)
            if to_utc is not None:
                extra_conditions.append("sess.created_at < ?")
                extra_params.append(to_utc)
        extra_sql = "".join(f" AND {cond}" for cond in extra_conditions)

        with self.lock:
            conn = self._get_connection()
            try:
                cursor = conn.cursor()

                if str(syntax or "literal").strip().lower() == "fts":
                    if not bool(self.fts_available):
                        logger.debug("FTS 비활성 상태라 literal LIKE로 fallback")
                    else:
                        try:
                            cursor.execute(f"""
                                SELECT s.id as subtitle_id, s.text, s.timestamp, s.sequence,
                                       sess.id as session_id, sess.created_at, sess.committee_name
                                FROM subtitles s
                                JOIN sessions sess ON s.session_id = sess.id
                                WHERE s.id IN (
                                    SELECT rowid FROM subtitles_fts WHERE text MATCH ? ORDER BY rank
                                ){extra_sql}
                                ORDER BY sess.created_at DESC, s.sequence
                                LIMIT ? OFFSET ?
                            """, (safe_query, *extra_params, safe_limit, safe_offset))
                            return [dict(row) for row in cursor.fetchall()]
                        except sqlite3.OperationalError as fts_error:
                            logger.debug(f"FTS 검색 실패, literal LIKE로 fallback: {fts_error}")

                like_query = f"%{self._escape_like_query(safe_query)}%"
                cursor.execute(f"""
                    SELECT s.id as subtitle_id, s.text, s.timestamp, s.sequence,
                           sess.id as session_id, sess.created_at, sess.committee_name
                    FROM subtitles s
                    JOIN sessions sess ON s.session_id = sess.id
                    WHERE s.text LIKE ? ESCAPE '\\'{extra_sql}
                    ORDER BY sess.created_at DESC, s.sequence
                    LIMIT ? OFFSET ?
                """, (like_query, *extra_params, safe_limit, safe_offset))

                return [dict(row) for row in cursor.fetchall()]

            except Exception:
                logger.exception("자막 검색 오류")
                raise

    def get_statistics(self) -> Dict[str, Union[int, float]]:
        """전체 통계 조회

        Returns:
            dict: 전체 통계 정보
        """
        with self.lock:
            conn = self._get_connection()
            try:
                cursor = conn.cursor()

                cursor.execute("""
                    SELECT
                        COUNT(*) as total_sessions,
                        SUM(total_subtitles) as total_subtitles,
                        SUM(total_characters) as total_characters,
                        SUM(duration_seconds) as total_duration
                    FROM sessions
                """)

                row = cursor.fetchone()
                return {
                    "total_sessions": row["total_sessions"] or 0,
                    "total_subtitles": row["total_subtitles"] or 0,
                    "total_characters": row["total_characters"] or 0,
                    "total_duration_hours": (row["total_duration"] or 0) / 3600
                }

            except Exception:
                logger.exception("통계 조회 오류")
                raise
