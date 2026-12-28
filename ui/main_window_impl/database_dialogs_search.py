# -*- coding: utf-8 -*-

from collections.abc import Iterable
from typing import cast

from core.database_impl.search_stats import format_db_timestamp_kst
from core.resource_budget import ResourceBudget, ResourceBudgetLimits
from ui.main_window_common import (
    Any,
    Config,
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    datetime,
)
from ui.main_window_types import MainWindowHost
from ui.widgets import set_state_property


class MainWindowDatabaseDialogsSearchMixin(MainWindowHost):
    """자막 검색 다이얼로그 (SRP: 검색 목록/표시)."""

    def _build_db_search_snippet(self, text: str, query: str) -> str:
            body = str(text or "")
            needle = str(query or "").strip()
            radius = int(getattr(Config, "DB_SEARCH_SNIPPET_RADIUS", 40) or 40)
            if not needle:
                return body[:100]
            found_at = body.casefold().find(needle.casefold())
            if found_at < 0:
                return body[:100]
            start = max(0, found_at - radius)
            end = min(len(body), found_at + len(needle) + radius)
            prefix = "…" if start > 0 else ""
            suffix = "…" if end < len(body) else ""
            return f"{prefix}{body[start:end]}{suffix}"

    def _format_db_search_item(self, row: dict[str, Any], query: str = "") -> str:
            # DB created_at은 UTC라 KST 날짜로 표시한다(날짜 필터와 같은 기준).
            created = format_db_timestamp_kst(row.get("created_at"), date_only=True)
            committee = row.get("committee_name") or ""
            snippet = self._build_db_search_snippet(str(row.get("text", "")), query)
            return f"[{created}] {committee}: {snippet}"

    def _update_db_search_loaded_label(self) -> None:
            state = self.__dict__.get("_db_search_dialog_state") or {}
            loaded_label = state.get("loaded_label")
            results = state.get("results")
            if loaded_label is None or not isinstance(results, list):
                return
            loaded_label.setText(f"현재 {len(results)}개 로드됨")

    def _append_db_search_results(self, results: list[dict[str, Any]]) -> None:
            state = self.__dict__.get("_db_search_dialog_state") or {}
            current_results = state.get("results")
            list_widget = state.get("list_widget")
            if not isinstance(current_results, list) or list_widget is None:
                return

            dialog_query = str(state.get("query", ""))
            rendered_items = [
                self._format_db_search_item(row, dialog_query) for row in results
            ]
            full_texts = [str(row.get("text", "")) for row in results]
            current_results.extend(results)
            set_updates_enabled = getattr(list_widget, "setUpdatesEnabled", None)
            if callable(set_updates_enabled):
                set_updates_enabled(False)
            try:
                for item_text, full_text in zip(rendered_items, full_texts):
                    list_widget.addItem(item_text)
                    try:
                        row_item = list_widget.item(list_widget.count() - 1)
                        if row_item is not None:
                            row_item.setToolTip(full_text)
                    except Exception:
                        pass
            finally:
                if callable(set_updates_enabled):
                    set_updates_enabled(True)

            state["offset"] = len(current_results)
            state["has_more"] = len(results) >= int(
                state.get("page_size", Config.DB_SEARCH_PAGE_SIZE)
                or Config.DB_SEARCH_PAGE_SIZE
            )
            state["loading"] = False
            more_btn = state.get("more_btn")
            if more_btn is not None:
                more_btn.setEnabled(bool(state["has_more"]))
            self._update_db_search_loaded_label()

    @staticmethod
    def _parse_search_date(value: str):
            """`YYYY-MM-DD` (월·일 1~2자리 허용)를 date로 해석한다."""
            text = str(value or "").strip()
            if not text:
                return None
            parts = text.split("-")
            if len(parts) != 3:
                return None
            try:
                year, month, day = (int(part) for part in parts)
                return datetime(year, month, day).date()
            except Exception:
                return None

    @staticmethod
    def _is_valid_search_date(value: str) -> bool:
            return MainWindowDatabaseDialogsSearchMixin._parse_search_date(value) is not None

    def _format_search_filter_summary(self, filters: dict[str, Any]) -> str:
            parts: list[str] = []
            committee = str(filters.get("committee_name", "") or "")
            if committee:
                parts.append(committee)
            date_from = str(filters.get("date_from", "") or "")
            date_to = str(filters.get("date_to", "") or "")
            if date_from or date_to:
                parts.append(f"{date_from or '…'}~{date_to or '…'}")
            if not bool(filters.get("latest_only", True)):
                parts.append("이전 저장본 포함")
            return " · ".join(parts)

    def _refresh_db_committee_cache(self) -> None:
            """위원회 목록 캐시를 백그라운드로 갱신한다 (UI 스레드 블로킹 없음)."""
            db = self.db
            if db is None or not bool(self.__dict__.get("db_available", False)):
                return
            try:
                if bool(self._is_background_shutdown_active()):
                    return
            except Exception:
                pass
            if "db_committee_list" in (self.__dict__.get("_db_tasks_inflight") or set()):
                return
            self._run_db_task(
                "db_committee_list",
                worker=lambda: list(db.list_committee_names() or []),
                context={},
            )

    def _populate_db_search_committee_combo(self, names: list[str]) -> None:
            """열려 있는 검색 폼의 위원회 콤보를 캐시 값으로 채운다."""
            state = self.__dict__.get("_db_search_form_state") or {}
            combo = state.get("combo")
            if combo is None:
                return
            try:
                current = combo.currentData()
            except Exception:
                current = ""
            try:
                combo.blockSignals(True)
                combo.clear()
                combo.addItem("전체 위원회", "")
                for name in names:
                    combo.addItem(str(name), str(name))
                if current:
                    index = combo.findData(current)
                    if index >= 0:
                        combo.setCurrentIndex(index)
            except Exception:
                pass
            finally:
                try:
                    combo.blockSignals(False)
                except Exception:
                    pass

    def _collect_db_search_filters(self) -> tuple[str, dict[str, Any]] | None:
            """검색 폼 다이얼로그를 띄워 (검색어, 필터)를 돌려준다. 취소 시 None."""
            cached = self.__dict__.get("_db_committee_name_cache")
            committees = list(cached) if isinstance(cached, list) else []
            if not isinstance(cached, list):
                # 첫 진입이면 캐시를 비동기로 채운다. 콤보는 결과가 오면 갱신된다.
                self._refresh_db_committee_cache()

            dialog = QDialog(self)
            dialog.setWindowTitle("저장된 자막 검색")
            dialog.setMinimumWidth(420)
            layout = QVBoxLayout(dialog)

            layout.addWidget(QLabel("검색어"))
            query_edit = QLineEdit()
            query_edit.setPlaceholderText("예: 추가경정예산")
            layout.addWidget(query_edit)

            layout.addWidget(QLabel("위원회"))
            committee_combo = QComboBox()
            committee_combo.addItem("전체 위원회", "")
            for name in committees:
                committee_combo.addItem(str(name), str(name))
            layout.addWidget(committee_combo)

            layout.addWidget(QLabel("저장한 날짜 (선택)"))
            date_row = QHBoxLayout()
            date_from_edit = QLineEdit()
            date_from_edit.setPlaceholderText("시작일 2026-01-01")
            date_to_edit = QLineEdit()
            date_to_edit.setPlaceholderText("종료일 2026-12-31")
            date_row.addWidget(date_from_edit)
            date_row.addWidget(QLabel("~"))
            date_row.addWidget(date_to_edit)
            layout.addLayout(date_row)

            include_previous_check = QCheckBox("이전 저장본 포함")
            include_previous_check.setToolTip(
                "끄면(기본) 계보별 최신 저장본만 검색하고, 켜면 이전 저장본까지 검색합니다."
            )
            layout.addWidget(include_previous_check)

            error_label = QLabel("")
            error_label.setObjectName("formError")
            error_label.setWordWrap(True)
            error_label.hide()
            layout.addWidget(error_label)

            def submit() -> None:
                """잘못된 값이 있으면 창을 닫지 않고 고칠 칸을 알려 준다."""
                checks = (
                    (query_edit, "검색어를 입력하세요.", bool(query_edit.text().strip())),
                    *(
                        (
                            edit,
                            f"{label}은 2026-01-31처럼 입력하세요.",
                            not edit.text().strip()
                            or self._is_valid_search_date(edit.text().strip()),
                        )
                        for label, edit in (
                            ("시작일", date_from_edit),
                            ("종료일", date_to_edit),
                        )
                    ),
                )
                first_error = ""
                for edit, message, valid in checks:
                    set_state_property(edit, "invalid", "false" if valid else "true")
                    if not valid and not first_error:
                        first_error = message
                        edit.setFocus()
                start = date_from_edit.text().strip()
                end = date_to_edit.text().strip()
                start_date = self._parse_search_date(start) if start else None
                end_date = self._parse_search_date(end) if end else None
                if not first_error and start_date is not None and end_date is not None:
                    if end_date < start_date:
                        first_error = "종료일이 시작일보다 빠릅니다."
                        set_state_property(date_to_edit, "invalid", "true")
                        date_to_edit.setFocus()
                error_label.setText(first_error)
                error_label.setVisible(bool(first_error))
                if not first_error:
                    if start_date is not None:
                        date_from_edit.setText(start_date.isoformat())
                    if end_date is not None:
                        date_to_edit.setText(end_date.isoformat())
                    dialog.accept()

            button_row = QHBoxLayout()
            button_row.addStretch()
            search_btn = QPushButton("검색")
            search_btn.setDefault(True)
            search_btn.setProperty("role", "primary")
            cancel_btn = QPushButton("취소")
            button_row.addWidget(search_btn)
            button_row.addWidget(cancel_btn)
            layout.addLayout(button_row)

            search_btn.clicked.connect(submit)
            cancel_btn.clicked.connect(dialog.reject)

            # 비동기 위원회 목록이 도착하면 콤보를 채운다.
            self._db_search_form_state = {"combo": committee_combo}

            def clear_form_state(*_args: object) -> None:
                state = self.__dict__.get("_db_search_form_state") or {}
                if state.get("combo") is committee_combo:
                    self._db_search_form_state = None

            try:
                dialog.finished.connect(clear_form_state)
            except Exception:
                pass
            try:
                accepted = dialog.exec() == QDialog.DialogCode.Accepted
            finally:
                clear_form_state()
            if not accepted:
                return None
            query = query_edit.text().strip()
            if not query:
                return None
            committee = committee_combo.currentData() or ""
            date_from = date_from_edit.text().strip()
            date_to = date_to_edit.text().strip()
            return query, {
                "committee_name": str(committee),
                "date_from": date_from,
                "date_to": date_to,
                "latest_only": not include_previous_check.isChecked(),
            }

    def _show_db_search(self):
            """자막 통합 검색 다이얼로그 (검색어 + 위원회/기간/이전본 조건)"""
            db = self.db
            if db is None or not bool(self.__dict__.get("db_available", False)):
                QMessageBox.warning(self, "알림", self._get_db_degraded_message())
                return
            collected = self._collect_db_search_filters()
            if collected is None:
                return
            query, filters = collected
            self._execute_db_search(
                query,
                committee_name=str(filters.get("committee_name") or "") or None,
                date_from=str(filters.get("date_from") or "") or None,
                date_to=str(filters.get("date_to") or "") or None,
                latest_only=bool(filters.get("latest_only", True)),
            )

    def _execute_db_search(
            self,
            query: str,
            *,
            committee_name: str | None = None,
            date_from: str | None = None,
            date_to: str | None = None,
            latest_only: bool = True,
        ) -> None:
            """조건부 DB 검색 실행 (E-5)."""
            db = self.db
            if db is None or not bool(self.__dict__.get("db_available", False)):
                QMessageBox.warning(self, "알림", self._get_db_degraded_message())
                return
            request_token = int(self.__dict__.get("_db_search_request_token", 0)) + 1
            self._db_search_request_token = request_token
            filters = {
                "committee_name": committee_name or "",
                "date_from": date_from or "",
                "date_to": date_to or "",
                "latest_only": bool(latest_only),
            }
            self._run_db_task(
                "db_search",
                worker=lambda q=query, f=dict(filters): db.search_subtitles(
                    q,
                    limit=Config.DB_SEARCH_PAGE_SIZE,
                    offset=0,
                    syntax="literal",
                    latest_only=f["latest_only"],
                    committee_name=f["committee_name"] or None,
                    date_from=f["date_from"] or None,
                    date_to=f["date_to"] or None,
                ),
                context={
                    "query": query,
                    "offset": 0,
                    "limit": Config.DB_SEARCH_PAGE_SIZE,
                    "request_token": request_token,
                    "filters": filters,
                },
                loading_text=f"DB 자막 검색 중... ({query[:15]})",
            )

    def _show_db_search_results(
            self,
            query: str,
            results: list[dict],
            page_size: int = Config.DB_SEARCH_PAGE_SIZE,
            request_token: int | None = None,
            filters: dict[str, Any] | None = None,
        ) -> None:
            dialog = QDialog(self)
            active_filters = dict(filters or {})
            summary = self._format_search_filter_summary(active_filters)
            title = f"검색 결과 - '{query}'"
            if summary:
                title += f" ({summary})"
            dialog.setWindowTitle(title)
            dialog.setMinimumSize(700, 500)

            layout = QVBoxLayout(dialog)

            loaded_label = QLabel("")
            layout.addWidget(loaded_label)
            if summary:
                filter_label = QLabel(f"조건: {summary}")
                layout.addWidget(filter_label)

            list_widget = QListWidget()
            layout.addWidget(list_widget)

            status_label = QLabel("")
            status_label.hide()
            layout.addWidget(status_label)

            button_layout = QHBoxLayout()
            load_btn = QPushButton("세션만 불러오기")
            focus_btn = QPushButton("이 자막으로 이동")
            focus_btn.setProperty("role", "primary")

            def load_selected(highlight: bool) -> None:
                if self._is_runtime_mutation_blocked(
                    "세션 불러오기" if not highlight else "검색 결과 이동"
                ):
                    return
                idx = list_widget.currentRow()
                if idx < 0 or idx >= len(results):
                    return

                selected = results[idx]
                session_id = selected.get("session_id")
                highlight_sequence = (
                    self._coerce_highlight_sequence(selected.get("sequence"))
                    if highlight
                    else -1
                )
                self._start_db_session_load(
                    session_id=session_id,
                    task_name="db_search_load_selected",
                    action_name="검색 결과 이동" if highlight else "세션 불러오기",
                    loading_text="DB 검색 결과 세션 불러오는 중...",
                    busy_message="검색 결과 세션을 불러오는 중입니다...",
                    source_tag="db_search_session",
                    set_busy=self._set_db_search_dialog_busy,
                    dialog=dialog,
                    highlight_sequence=highlight_sequence,
                    highlight_query=query,
                )

            load_btn.clicked.connect(lambda: load_selected(False))
            focus_btn.clicked.connect(lambda: load_selected(True))
            load_btn.setEnabled(not self.is_running)
            focus_btn.setEnabled(not self.is_running)
            list_widget.itemDoubleClicked.connect(lambda _item: load_selected(True))

            more_btn = QPushButton("더 보기")

            def load_more():
                state = self.__dict__.get("_db_search_dialog_state") or {}
                if state.get("loading"):
                    return
                if not state.get("has_more", False):
                    return

                db = self.db
                if db is None:
                    self._show_toast("데이터베이스가 초기화되지 않았습니다.", "error")
                    return
                offset = int(state.get("offset", len(state.get("results", []))) or 0)
                request_token = int(state.get("request_token", 0)) + 1
                state["request_token"] = request_token
                more_filters = dict(state.get("filters", {}) or {})
                started = self._run_db_task(
                    "db_search_more",
                    worker=lambda q=query, off=offset, f=more_filters: db.search_subtitles(
                        q,
                        limit=page_size,
                        offset=off,
                        syntax="literal",
                        latest_only=f.get("latest_only", True),
                        committee_name=f.get("committee_name") or None,
                        date_from=f.get("date_from") or None,
                        date_to=f.get("date_to") or None,
                    ),
                    context={
                        "query": query,
                        "offset": offset,
                        "limit": page_size,
                        "request_token": request_token,
                    },
                    loading_text=f"DB 자막 검색 추가 조회 중... ({query[:15]})",
                )
                if started:
                    state["loading"] = True
                    self._set_db_search_dialog_busy(True, "검색 결과를 더 불러오는 중입니다...")

            more_btn.clicked.connect(load_more)
            button_layout.addWidget(more_btn)
            button_layout.addStretch()
            button_layout.addWidget(load_btn)
            button_layout.addWidget(focus_btn)

            close_btn = QPushButton("닫기")
            close_btn.clicked.connect(dialog.reject)
            button_layout.addWidget(close_btn)
            layout.addLayout(button_layout)

            self._db_search_dialog_state = {
                "dialog": dialog,
                "query": query,
                "filters": active_filters,
                "results": results,
                "list_widget": list_widget,
                "status_label": status_label,
                "loaded_label": loaded_label,
                "load_btn": load_btn,
                "focus_btn": focus_btn,
                "close_btn": close_btn,
                "more_btn": more_btn,
                "offset": len(results),
                "page_size": page_size,
                "has_more": len(results) >= page_size,
                "loading": False,
                "request_token": int(
                    request_token
                    if request_token is not None
                    else self.__dict__.get("_db_search_request_token", 0)
                ),
            }
            for row in results:
                list_widget.addItem(self._format_db_search_item(row, query))
                try:
                    row_item = list_widget.item(list_widget.count() - 1)
                    if row_item is not None:
                        row_item.setToolTip(str(row.get("text", "")))
                except Exception:
                    pass
            self._update_db_search_loaded_label()
            more_btn.setEnabled(len(results) >= page_size)
            if list_widget.count() > 0:
                list_widget.setCurrentRow(0)
            dialog.finished.connect(lambda *_: self._clear_db_search_dialog_state())

            dialog.exec()
