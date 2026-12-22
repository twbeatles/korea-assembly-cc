# -*- coding: utf-8 -*-

"""메인 화면 구성 (SRP: 위젯 생성·배치).

위에서부터 중계 선택·수집 → 도구 모음 → 설정(접기) → 자막 본문·통계 → 상태 표시줄.
세로 공간은 자막 본문이 가장 많이 갖는다.
"""

from __future__ import annotations

from PySide6.QtWidgets import QToolButton

from core.timestamp_blocks import format_interval_label
from ui.icons import set_button_icon
from ui.main_window_common import (
    CAPTURE_START_BUTTON_TEXT,
    Config,
    OverlayAnchor,
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QSplitter,
    Qt,
    QVBoxLayout,
    QWidget,
)
from ui.main_window_types import MainWindowHost
from ui.themes import get_palette
from ui.widgets import CaptionView

_STATS_PANEL_WIDTH = 190


class MainWindowUILayoutMixin(MainWindowHost):
    def _create_ui(self):
            central = QWidget()
            self.setCentralWidget(central)

            layout = QVBoxLayout(central)
            layout.setContentsMargins(16, 12, 16, 12)
            layout.setSpacing(8)

            # "자막만 보기"에서 통째로 숨기는 영역
            self.top_header_container = QWidget()
            top_layout = QVBoxLayout(self.top_header_container)
            top_layout.setContentsMargins(0, 0, 0, 0)
            top_layout.setSpacing(8)
            top_layout.addLayout(self._create_source_row())
            top_layout.addLayout(self._create_toolbar_row())
            top_layout.addWidget(self._create_settings_panel())
            layout.addWidget(self.top_header_container)

            # 접속/재연결 중에만 보이는 얇은 진행 바. 숨겨도 자리를 유지해 화면이 흔들리지 않는다.
            self.progress = QProgressBar()
            self.progress.setObjectName("captureProgress")
            self.progress.setMaximum(0)
            self.progress.setTextVisible(False)
            self.progress.setFixedHeight(3)
            progress_policy = self.progress.sizePolicy()
            progress_policy.setRetainSizeWhenHidden(True)
            self.progress.setSizePolicy(progress_policy)
            self.progress.hide()
            layout.addWidget(self.progress)

            self.main_splitter = QSplitter(Qt.Orientation.Horizontal)
            self.main_splitter.setChildrenCollapsible(False)
            self.main_splitter.setHandleWidth(8)
            self.main_splitter.addWidget(self._create_caption_area())
            self.main_splitter.addWidget(self._create_stats_panel())
            self.main_splitter.setStretchFactor(0, 1)
            self.main_splitter.setStretchFactor(1, 0)
            layout.addWidget(self.main_splitter, 1)

            layout.addWidget(self._create_status_bar())

            # 검색 상태
            self.search_matches = []
            self.search_idx = 0
            self._runtime_sensitive_controls.extend(
                [
                    self.load_session_action,
                    self.edit_subtitle_action,
                    self.delete_subtitle_action,
                    self.clear_action,
                    self.merge_action,
                    self.clean_newlines_action,
                    self.clean_btn,
                    self.clear_btn,
                    self.preset_btn,
                    self.live_btn,
                    self.tag_btn,
                    self.realtime_save_check,
                    self.headless_check,
                    self.keep_browser_action,
                ]
            )

            # 저장된 글자 크기와 패널 표시 상태 적용
            self._set_font_size(self.font_size)
            self._set_settings_panel_visible(
                self.settings.value("settings_panel_visible", True, type=bool)
            )
            stats_visible = self.settings.value("stats_panel_visible", True, type=bool)
            self.stats_group.setVisible(stats_visible)
            self.toggle_stats_btn.setChecked(stats_visible)
            self._sync_caption_empty_state()

    # ------------------------------------------------------------
    # 중계 선택 + 수집 시작/중지
    # ------------------------------------------------------------
    def _create_source_row(self) -> QHBoxLayout:
            palette = get_palette(self.is_dark_theme)
            row = QHBoxLayout()
            row.setSpacing(6)

            self.url_combo = QComboBox()
            self.url_combo.setEditable(True)
            self.url_combo.setAccessibleName("중계 주소")
            self.url_combo.setSizePolicy(
                QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
            )
            self.url_combo.setMinimumContentsLength(12)
            self.url_combo.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            self.url_combo.setToolTip(
                "국회 의사중계 주소입니다. 최근에 쓴 주소는 목록에 남고, "
                "태그를 붙이면 [태그]로 표시됩니다."
            )
            for url, tag in self.url_history.items():
                if tag:
                    self.url_combo.addItem(f"[{tag}] {url}", url)
                else:
                    self.url_combo.addItem(url, url)
            if not self.url_history:
                self.url_combo.addItem(Config.DEFAULT_URL)

            url_label = QLabel("중계 주소")
            url_label.setObjectName("fieldLabel")
            url_label.setBuddy(self.url_combo)

            self.live_btn = QPushButton("생중계 목록")
            self.live_btn.setToolTip(
                "지금 진행 중인 중계를 골라 주소를 채웁니다. 수집 중에는 바꿀 수 없습니다."
            )
            self.live_btn.clicked.connect(self._show_live_dialog)
            set_button_icon(self.live_btn, "broadcast", palette)

            self.preset_btn = QPushButton("상임위")
            self.preset_btn.setObjectName("presetButton")
            self.preset_btn.setToolTip(
                "상임위원회를 골라 주소를 채웁니다. 자주 쓰는 주소도 추가할 수 있습니다."
            )
            set_button_icon(self.preset_btn, "committee", palette)
            self.preset_menu = QMenu(self)
            self._load_committee_presets()
            self._build_preset_menu()
            self.preset_btn.setMenu(self.preset_menu)

            self.tag_btn = QPushButton("태그")
            self.tag_btn.setToolTip(
                "현재 주소에 알아보기 쉬운 이름을 붙입니다. 예: 본회의, 법사위"
            )
            self.tag_btn.clicked.connect(self._edit_url_tag)
            set_button_icon(self.tag_btn, "tag", palette)

            self.start_btn = QPushButton(CAPTURE_START_BUTTON_TEXT)
            self.start_btn.setObjectName("startBtn")
            self.start_btn.setToolTip("자막 수집 시작 (F5)")
            self.start_btn.clicked.connect(self._start)
            set_button_icon(self.start_btn, "play", palette, role="on_solid")

            self.stop_btn = QPushButton("중지")
            self.stop_btn.setObjectName("stopBtn")
            self.stop_btn.setToolTip("자막 수집 중지 (Esc)")
            self.stop_btn.setEnabled(False)
            self.stop_btn.clicked.connect(self._stop)
            set_button_icon(self.stop_btn, "stop", palette, role="on_solid")

            row.addWidget(url_label)
            row.addWidget(self.url_combo, 1)
            row.addWidget(self.live_btn)
            row.addWidget(self.preset_btn)
            row.addWidget(self.tag_btn)
            row.addSpacing(10)
            row.addWidget(self.start_btn)
            row.addWidget(self.stop_btn)
            return row

    # ------------------------------------------------------------
    # 도구 모음
    # ------------------------------------------------------------
    def _create_toolbar_button(
        self, text: str, icon: str, tooltip: str, *, checkable: bool = False
    ) -> QPushButton:
            button = QPushButton(text)
            button.setObjectName("toolbarButton")
            button.setToolTip(tooltip)
            button.setCheckable(checkable)
            set_button_icon(button, icon, get_palette(self.is_dark_theme))
            return button

    def _create_toolbar_row(self) -> QHBoxLayout:
            palette = get_palette(self.is_dark_theme)
            row = QHBoxLayout()
            row.setSpacing(2)

            save_btn = QToolButton()
            save_btn.setObjectName("saveButton")
            save_btn.setText("저장")
            save_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            save_btn.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
            save_btn.setToolTip(
                "TXT로 저장합니다 (Ctrl+S). 화살표를 누르면 한글·Word 등 다른 형식을 고를 수 있습니다."
            )
            save_btn.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            save_btn.clicked.connect(self._save_txt)
            save_menu = QMenu(save_btn)
            save_menu.addActions(self._export_actions)
            save_btn.setMenu(save_menu)
            set_button_icon(save_btn, "save", palette)

            search_btn = self._create_toolbar_button(
                "검색", "search", "지금 화면의 자막에서 찾기 (Ctrl+F)"
            )
            search_btn.clicked.connect(self._show_search)

            copy_btn = self._create_toolbar_button(
                "복사", "copy", "전체 자막을 클립보드에 복사 (Ctrl+Shift+C)"
            )
            copy_btn.clicked.connect(self._copy_to_clipboard)

            self.clean_btn = self._create_toolbar_button(
                "문장 정리",
                "reflow",
                "수집한 자막 데이터를 문장 부호 기준으로 다시 나눕니다 (Ctrl+Shift+L).\n"
                "직후에는 Ctrl+Z로 되돌릴 수 있습니다.\n"
                "보기만 바꾸려면 설정의 '문단으로 이어 보기'를 쓰세요.",
            )
            self.clean_btn.clicked.connect(self._clean_newlines)

            self.clear_btn = self._create_toolbar_button(
                "모두 지우기", "trash", "현재 자막을 모두 지웁니다. 직후에는 Ctrl+Z로 되돌릴 수 있습니다."
            )
            self.clear_btn.clicked.connect(self._clear_subtitles)

            self.settings_btn = self._create_toolbar_button(
                "설정", "settings", "수집·표시 설정 펼치기/접기", checkable=True
            )
            self.settings_btn.clicked.connect(self._toggle_settings_panel)

            self.toggle_stats_btn = self._create_toolbar_button(
                "통계", "stats", "통계 패널 보이기/숨기기", checkable=True
            )
            self.toggle_stats_btn.clicked.connect(self._toggle_stats_panel)

            self.theme_toggle_btn = QPushButton()
            self.theme_toggle_btn.setObjectName("iconButton")
            self.theme_toggle_btn.clicked.connect(self._toggle_theme)

            for button in (save_btn, search_btn, copy_btn, self.clean_btn, self.clear_btn):
                row.addWidget(button)
            row.addStretch()
            for button in (self.settings_btn, self.toggle_stats_btn, self.theme_toggle_btn):
                row.addWidget(button)
            return row

    # ------------------------------------------------------------
    # 설정 패널
    # ------------------------------------------------------------
    def _create_settings_panel(self) -> QFrame:
            self.settings_group = QFrame()
            self.settings_group.setObjectName("settingsPanel")
            panel_layout = QVBoxLayout(self.settings_group)
            panel_layout.setContentsMargins(12, 8, 12, 10)
            panel_layout.setSpacing(8)

            options = QHBoxLayout()
            options.setSpacing(12)

            self.auto_scroll_check = QCheckBox("새 자막 따라가기")
            self.auto_scroll_check.setChecked(True)
            self.auto_scroll_check.setToolTip(
                "새 자막이 들어오면 맨 아래로 자동 스크롤합니다. "
                "위로 스크롤해 읽는 동안에는 잠시 멈춥니다."
            )

            self.auto_clean_newlines_check = QCheckBox("문단으로 이어 보기")
            self.auto_clean_newlines_check.setChecked(
                bool(getattr(self, "auto_clean_newlines_enabled", True))
            )
            self.auto_clean_newlines_check.setToolTip(
                "<b>문단으로 이어 보기 (자동 줄넘김 정리)</b><br>"
                "정한 간격마다 문단을 나누고, 그 사이의 자막은 "
                "<b>한 문단으로 이어 붙여</b> 보여줍니다.<br><br>"
                "<b>켜짐</b><br>"
                "<code>[14:02:05] 위원장님, 질의하겠습니다. 이번 예산안에 대해…</code><br>"
                "<code>[14:03:12] 답변드리겠습니다. 해당 사업은…</code><br><br>"
                "<b>꺼짐</b>: 수집된 자막 조각마다 한 줄씩 표시합니다.<br><br>"
                "• 적용 범위: 자막 화면, TXT·DOCX·HWPX·HWP·RTF 저장, 클립보드 복사<br>"
                "• SRT/VTT 타이밍, 세션 JSON, DB의 원본 자막은 바뀌지 않습니다.<br>"
                "• 수집 중에도 바꿀 수 있습니다."
            )
            self.auto_clean_newlines_check.toggled.connect(
                self._toggle_auto_clean_newlines_option
            )

            interval_tooltip = (
                "직전 시각 표시로부터 이 시간이 지나면 새 문단과 "
                "<code>[HH:MM:SS]</code>를 시작합니다."
            )
            self.timestamp_interval_combo = QComboBox()
            self.timestamp_interval_combo.setToolTip(interval_tooltip)
            self.timestamp_interval_combo.setAccessibleName("시각 표시 간격")
            current_interval = self._get_timestamp_block_interval()
            for seconds in Config.TIMESTAMP_BLOCK_INTERVAL_CHOICES:
                self.timestamp_interval_combo.addItem(
                    format_interval_label(seconds), int(seconds)
                )
                if int(seconds) == current_interval:
                    self.timestamp_interval_combo.setCurrentIndex(
                        self.timestamp_interval_combo.count() - 1
                    )
            self.timestamp_interval_combo.currentIndexChanged.connect(
                self._on_timestamp_interval_combo_changed
            )
            interval_label = QLabel("시각 간격")
            interval_label.setObjectName("fieldLabel")
            interval_label.setToolTip(interval_tooltip)
            interval_label.setBuddy(self.timestamp_interval_combo)
            interval_layout = QHBoxLayout()
            interval_layout.setSpacing(6)
            interval_layout.addWidget(interval_label)
            interval_layout.addWidget(self.timestamp_interval_combo)

            self.realtime_save_check = QCheckBox("실시간 저장")
            self.realtime_save_check.setChecked(False)
            self.realtime_save_check.setToolTip(
                "자막이 확정될 때마다 realtime_output 폴더의 파일에 저장합니다.\n"
                "수집을 시작하기 전에만 바꿀 수 있습니다."
            )

            self.headless_check = QCheckBox("Chrome 창 숨기기")
            self.headless_check.setChecked(False)
            self.headless_check.setToolTip(
                "Chrome 창을 띄우지 않고 백그라운드에서 수집합니다 (헤드리스 모드).\n"
                "수집을 시작하기 전에만 바꿀 수 있습니다."
            )

            options.addWidget(self.auto_scroll_check)
            options.addWidget(self.auto_clean_newlines_check)
            options.addLayout(interval_layout)
            options.addSpacing(8)
            options.addWidget(self.realtime_save_check)
            options.addWidget(self.headless_check)
            options.addStretch()
            panel_layout.addLayout(options)

            fields = QHBoxLayout()
            fields.setSpacing(6)

            self.keyword_input = QLineEdit()
            self.keyword_input.setPlaceholderText("예: 예산, 경제 (쉼표로 구분)")
            self.keyword_input.setAccessibleName("강조 키워드")
            self.keyword_input.setToolTip(
                "자막에 나오면 노란색으로 강조합니다. 여러 개는 쉼표로 구분하세요.\n"
                "트레이 알림은 편집 > 알림 키워드 설정에서 따로 정합니다."
            )
            # 키워드 변경 시 캐시 업데이트 (디바운싱 적용)
            self.keyword_input.textChanged.connect(self._update_keyword_cache)
            saved_keywords = self.settings.value("highlight_keywords", "", type=str)
            self.keyword_input.setText(saved_keywords)
            self._perform_keyword_cache_update()  # 초기 캐시 빌드
            keyword_label = QLabel("강조 키워드")
            keyword_label.setObjectName("fieldLabel")
            keyword_label.setBuddy(self.keyword_input)

            self.selector_combo = QComboBox()
            self.selector_combo.setEditable(True)
            self.selector_combo.addItems(list(Config.DEFAULT_SELECTORS))
            self.selector_combo.setAccessibleName("자막 선택자 (고급)")
            self.selector_combo.setMinimumContentsLength(10)
            self.selector_combo.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            self.selector_combo.setToolTip(
                "중계 페이지에서 자막을 찾는 CSS 선택자입니다.\n"
                "평소에는 기본값을 그대로 두세요. 자막이 잡히지 않을 때만 바꿉니다."
            )
            selector_label = QLabel("자막 선택자 (고급)")
            selector_label.setObjectName("fieldLabel")
            selector_label.setBuddy(self.selector_combo)

            fields.addWidget(keyword_label)
            fields.addWidget(self.keyword_input, 3)
            fields.addSpacing(12)
            fields.addWidget(selector_label)
            fields.addWidget(self.selector_combo, 2)
            panel_layout.addLayout(fields)
            return self.settings_group

    # ------------------------------------------------------------
    # 자막 본문
    # ------------------------------------------------------------
    def _create_caption_area(self) -> QWidget:
            container = QWidget()
            layout = QVBoxLayout(container)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(8)
            layout.addWidget(self._create_search_bar())

            caption_view = CaptionView()
            caption_view.setAccessibleName("수집한 자막")
            caption_view.emptyActionRequested.connect(self._show_live_dialog)
            self.subtitle_text = caption_view

            # 스마트 스크롤: 스크롤바 값 변경 시 사용자 스크롤 감지
            subtitle_scrollbar = self.subtitle_text.verticalScrollBar()
            assert subtitle_scrollbar is not None
            subtitle_scrollbar.valueChanged.connect(self._on_scroll_changed)
            layout.addWidget(self.subtitle_text, 1)

            # 레이아웃에 넣지 않고 자막 뷰 위에 띄워 표시/숨김 시 화면이 흔들리지 않게 한다.
            self.scroll_to_bottom_btn = QPushButton("최신 자막으로", self.subtitle_text)
            self.scroll_to_bottom_btn.setObjectName("scrollToBottom")
            self.scroll_to_bottom_btn.setToolTip("최신 자막으로 이동하고 자동 스크롤을 다시 켭니다")
            self.scroll_to_bottom_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self.scroll_to_bottom_btn.clicked.connect(self._scroll_to_bottom)
            set_button_icon(
                self.scroll_to_bottom_btn,
                "arrow_down",
                get_palette(self.is_dark_theme),
                role="accent_fg",
            )
            self.scroll_to_bottom_btn.hide()
            self._scroll_to_bottom_anchor = OverlayAnchor(
                self.subtitle_text, self.scroll_to_bottom_btn
            )

            # 인식 중(미확정) 자막. 수집 중에는 비어 있어도 자리를 유지한다.
            self.preview_frame = QFrame()
            self.preview_frame.setObjectName("previewFrame")
            self.preview_frame.setToolTip(
                "사이트가 아직 다듬고 있는 자막입니다. 확정되면 위 본문에 추가됩니다."
            )
            preview_layout = QHBoxLayout(self.preview_frame)
            preview_layout.setContentsMargins(16, 8, 16, 8)
            preview_layout.setSpacing(12)
            preview_title = QLabel("인식 중")
            preview_title.setObjectName("previewTitle")
            self.preview_label = QLabel("")
            self.preview_label.setObjectName("previewText")
            self.preview_label.setWordWrap(True)
            preview_layout.addWidget(preview_title)
            preview_layout.addWidget(self.preview_label, 1)
            self.preview_frame.hide()
            layout.addWidget(self.preview_frame)
            return container

    def _create_search_bar(self) -> QFrame:
            palette = get_palette(self.is_dark_theme)
            self.search_frame = QFrame()
            self.search_frame.setObjectName("searchBar")
            layout = QHBoxLayout(self.search_frame)
            layout.setContentsMargins(8, 6, 8, 6)
            layout.setSpacing(4)

            self.search_input = QLineEdit()
            self.search_input.setObjectName("searchInput")
            self.search_input.setAccessibleName("자막에서 찾기")
            self.search_input.setPlaceholderText("자막에서 찾기")
            self.search_input.textChanged.connect(self._schedule_search)
            self.search_input.returnPressed.connect(self._trigger_search_now)
            layout.addWidget(self.search_input, 1)

            self.search_count = QLabel("")
            self.search_count.setObjectName("searchCount")
            layout.addWidget(self.search_count)

            for icon, name, handler in (
                ("chevron_up", "이전 결과 (Shift+F3)", lambda: self._nav_search(-1)),
                ("chevron_down", "다음 결과 (F3)", lambda: self._nav_search(1)),
                ("close", "검색 닫기 (Esc)", self._hide_search),
            ):
                button = QPushButton()
                button.setObjectName("iconButton")
                button.setToolTip(name)
                button.setAccessibleName(name)
                button.clicked.connect(handler)
                set_button_icon(button, icon, palette)
                layout.addWidget(button)

            self.search_frame.hide()
            return self.search_frame

    # ------------------------------------------------------------
    # 통계 / 상태 표시줄
    # ------------------------------------------------------------
    def _create_stats_panel(self) -> QFrame:
            self.stats_group = QFrame()
            self.stats_group.setObjectName("statsPanel")
            self.stats_group.setFixedWidth(_STATS_PANEL_WIDTH)
            grid = QGridLayout(self.stats_group)
            grid.setContentsMargins(14, 12, 14, 12)
            grid.setVerticalSpacing(1)

            title = QLabel("통계")
            title.setObjectName("panelTitle")
            grid.addWidget(title, 0, 0)

            self.stat_time = QLabel("00:00:00")
            self.stat_sents = QLabel("0")
            self.stat_chars = QLabel("0")
            self.stat_words = QLabel("0")
            self.stat_cpm = QLabel("0")
            row = 1
            for name, value in (
                ("수집 시간", self.stat_time),
                ("문장", self.stat_sents),
                ("글자", self.stat_chars),
                ("단어 (공백 기준)", self.stat_words),
                ("분당 글자", self.stat_cpm),
            ):
                name_label = QLabel(name)
                name_label.setObjectName("statName")
                value.setObjectName("statValue")
                value.setAccessibleName(name)
                grid.setRowMinimumHeight(row, 24)
                grid.addWidget(name_label, row, 0, Qt.AlignmentFlag.AlignBottom)
                grid.addWidget(value, row + 1, 0)
                row += 2
            grid.setRowStretch(row, 1)
            return self.stats_group

    def _create_status_bar(self) -> QFrame:
            palette = get_palette(self.is_dark_theme)
            status_frame = QFrame()
            status_frame.setObjectName("statusBar")
            layout = QHBoxLayout(status_frame)
            layout.setContentsMargins(12, 4, 6, 4)
            layout.setSpacing(10)

            # 색상은 themes의 QLabel#statusLabel[statusType=...] 규칙이 담당한다.
            self.status_label = QLabel("⚪ 대기 중")
            self.status_label.setObjectName("statusLabel")
            # 긴 메시지가 창 폭을 밀어내지 않도록 가로 크기는 레이아웃에 맡긴다.
            self.status_label.setSizePolicy(
                QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
            )

            self.alert_history_chip = QPushButton("0")
            self.alert_history_chip.setObjectName("toolbarButton")
            self.alert_history_chip.setToolTip("알림 키워드가 나온 자막 보기")
            self.alert_history_chip.setAccessibleName("알림 키워드 적중 이력")
            self.alert_history_chip.setVisible(False)
            self.alert_history_chip.clicked.connect(self._show_alert_history)
            set_button_icon(self.alert_history_chip, "bell", palette, role="state_warning")

            # 연결 상태 칩 (#30) - 색상은 connState 동적 속성 QSS 규칙이 담당한다.
            self.connection_indicator = QLabel("⚪ 대기")
            self.connection_indicator.setObjectName("connectionIndicator")
            self.connection_indicator.setToolTip("연결 상태: 대기 중")

            self.realtime_status_label = QLabel("")
            self.realtime_status_label.setObjectName("statusNote")
            self.realtime_status_label.hide()
            self.db_status_label = QLabel("")
            self.db_status_label.setObjectName("statusNote")
            self.db_status_label.hide()

            self.count_label = QLabel("0문장 · 0자")
            self.count_label.setObjectName("countLabel")

            self.toggle_header_btn = self._create_toolbar_button(
                "자막만 보기", "expand", "주소·도구·설정·통계를 숨기고 자막만 크게 봅니다 (F11)"
            )
            self.toggle_header_btn.clicked.connect(self._toggle_top_header)

            layout.addWidget(self.status_label, 1)
            layout.addWidget(self.alert_history_chip)
            layout.addWidget(self.realtime_status_label)
            layout.addWidget(self.db_status_label)
            layout.addWidget(self.connection_indicator)
            layout.addWidget(self.count_label)
            layout.addWidget(self.toggle_header_btn)
            return status_frame
