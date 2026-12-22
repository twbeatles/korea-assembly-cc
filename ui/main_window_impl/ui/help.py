# -*- coding: utf-8 -*-

from __future__ import annotations

import os
import sys
import webbrowser
from pathlib import Path
from uuid import uuid4

from core.update_installer import (
    cleanup_update_helper_copies,
    consume_update_result,
    launch_update_helper,
    prepare_staged_update,
    resolve_update_staging_root,
    stream_update_artifact,
    update_result_path,
)
from core.update_manifest import (
    NoUpdateAvailableError,
    ReleaseManifest,
    download_release_manifest,
    verify_release_manifest,
)
from PySide6.QtWidgets import QTextBrowser

from ui.main_window_common import (
    Config,
    QApplication,
    QDialog,
    QDialogButtonBox,
    QMessageBox,
    QVBoxLayout,
    logger,
)
from ui.main_window_types import MainWindowHost
from ui.themes import get_palette


class MainWindowUIHelpMixin(MainWindowHost):
    def _open_latest_release_page(self) -> None:
        webbrowser.open(Config.UPDATE_RELEASES_URL)

    def _set_update_state(self, state: str) -> None:
        self._update_state = str(state or "idle")
        self._update_operation_in_progress = self._update_state in {
            "checking",
            "downloading",
            "awaiting_confirmation",
            "applying",
        }

    def _discard_staged_update(self, staged: Path) -> None:
        try:
            staged.unlink(missing_ok=True)
        except OSError as exc:
            logger.warning("Could not remove staged update %s: %s", staged, exc)

    def _notify_pending_update_result(self) -> None:
        target = Path(sys.executable).resolve()
        staging_root = resolve_update_staging_root(
            storage_root=Config.STORAGE_DIR,
            install_dir=target.parent,
            storage_mode=Config.STORAGE_MODE,
        )
        if bool(getattr(sys, "frozen", False)):
            try:
                removed = cleanup_update_helper_copies(
                    staging_root,
                    target.parent,
                    exclude=(target,),
                )
                if removed:
                    logger.info("이전 업데이트 helper/임시 파일 %s개 정리", removed)
            except Exception as exc:
                logger.debug("업데이트 helper 정리 실패: %s", exc)
        result = consume_update_result(update_result_path(staging_root))
        if not result:
            return
        status = str(result.get("status", "failed"))
        error = str(result.get("error", "") or "")
        if status == "applied":
            self._set_status("이전 실행에서 업데이트를 완료했습니다.", "success")
            self._show_toast("업데이트가 완료되었습니다.", "success", 3500)
            return
        message = "업데이트 후 원래 버전으로 복원했습니다." if status == "rolled_back" else "업데이트를 적용하지 못했습니다."
        if error:
            message = f"{message}\n\n오류: {error}"
        self._set_status("업데이트 적용 실패", "warning")
        dialog = QMessageBox(self)
        dialog.setWindowTitle("업데이트 결과")
        dialog.setIcon(QMessageBox.Icon.Warning)
        dialog.setText(f"{message}\n\n최신 버전은 릴리스 페이지에서 직접 받을 수 있습니다.")
        release_button = dialog.addButton("릴리스 페이지 열기", QMessageBox.ButtonRole.ActionRole)
        dialog.addButton("닫기", QMessageBox.ButtonRole.RejectRole)
        dialog.exec()
        if dialog.clickedButton() is release_button:
            self._open_latest_release_page()

    def _check_for_updates(self, interactive: bool = True) -> None:
        if interactive and self._is_runtime_mutation_blocked("업데이트 확인"):
            return
        if bool(getattr(self, "_update_operation_in_progress", False)):
            if interactive:
                self._set_status("업데이트 작업이 이미 진행 중입니다.", "info")
            return
        manifest_url = str(Config.UPDATE_MANIFEST_URL or "").strip()
        public_key = str(Config.UPDATE_PUBLIC_KEY_B64 or "").strip()
        if not manifest_url or not public_key:
            if interactive:
                QMessageBox.information(
                    self,
                    "업데이트",
                    "서명된 업데이트 채널이 이 빌드에 설정되지 않았습니다.",
                )
            else:
                logger.info("Startup update check skipped: update channel is not configured")
            return
        if interactive:
            self._set_status("업데이트 확인 중...", "running")
        self._set_update_state("checking")

        def check_worker() -> None:
            try:
                document = download_release_manifest(manifest_url)
                manifest = verify_release_manifest(
                    document,
                    public_key=public_key,
                    current_version=Config.VERSION,
                )
                self._emit_control_message(
                    "update_manifest_ready",
                    {"manifest": manifest, "interactive": interactive},
                )
            except NoUpdateAvailableError:
                self._emit_control_message(
                    "update_not_available", {"interactive": interactive}
                )
            except Exception as exc:
                self._emit_control_message(
                    "update_check_failed",
                    {"error": str(exc), "interactive": interactive},
                )

        if not self._start_background_thread(check_worker, "UpdateCheckWorker"):
            self._set_update_state("idle")
            if interactive:
                self._set_status("업데이트 확인 시작 실패", "warning")
            else:
                logger.warning("Startup update check could not start")

    def _handle_update_manifest_ready(
        self, manifest: ReleaseManifest, *, interactive: bool = True
    ) -> None:
        if not isinstance(manifest, ReleaseManifest):
            self._set_update_state("idle")
            self._handle_update_failure("업데이트 응답 형식이 올바르지 않습니다.", interactive)
            return
        if not bool(getattr(sys, "frozen", False)):
            self._set_update_state("idle")
            if interactive:
                QMessageBox.information(
                    self,
                    "업데이트",
                    "개발 실행에서는 자동 설치를 사용할 수 없습니다.",
                )
            return
        if not interactive and (
            str(getattr(self, "_last_notified_update_version", "")) == manifest.version
        ):
            self._set_update_state("idle")
            return
        if self._is_runtime_mutation_blocked("업데이트 설치"):
            self._set_update_state("deferred")
            self._set_status("추출 중인 동안 업데이트 설치를 보류합니다.", "info")
            return
        self._last_notified_update_version = manifest.version

        message = (
            f"새 버전 {manifest.version}이 있습니다.\n\n"
            f"현재 버전: {Config.VERSION}\n"
            f"최신 버전: {manifest.version}"
        )
        dialog = QMessageBox(self)
        dialog.setWindowTitle("업데이트 발견")
        dialog.setIcon(QMessageBox.Icon.Information)
        dialog.setText(message)
        update_button = dialog.addButton("업데이트", QMessageBox.ButtonRole.AcceptRole)
        release_button = dialog.addButton(
            "릴리스 페이지 보기", QMessageBox.ButtonRole.ActionRole
        )
        dialog.addButton("나중에", QMessageBox.ButtonRole.RejectRole)
        dialog.exec()
        if dialog.clickedButton() is release_button:
            self._open_latest_release_page()
            self._set_update_state("idle")
            self._set_status("릴리스 페이지를 열었습니다.", "info")
            return
        if dialog.clickedButton() is not update_button:
            self._set_update_state("idle")
            self._set_status("업데이트 다운로드를 나중에 진행합니다.", "info")
            return

        def start_download() -> None:
            if self._is_runtime_mutation_blocked("업데이트 설치"):
                self._set_update_state("deferred")
                self._set_status("추출 중인 동안 업데이트 설치를 보류합니다.", "info")
                return
            self._set_update_state("downloading")
            self._set_status(f"업데이트 {manifest.version} 다운로드 중...", "running")

            def download_worker() -> None:
                try:
                    target = Path(sys.executable).resolve()
                    staging_root = resolve_update_staging_root(
                        storage_root=Config.STORAGE_DIR,
                        install_dir=target.parent,
                        storage_mode=Config.STORAGE_MODE,
                    )
                    staged = prepare_staged_update(
                        manifest,
                        chunks=stream_update_artifact(manifest),
                        staging_root=staging_root,
                        approve=lambda _manifest, _path: True,
                    )
                    if staged is None:
                        return
                    backup = target.with_name(
                        f"{target.name}.v{Config.VERSION}.{uuid4().hex[:8]}.bak"
                    )
                    result_file = update_result_path(staging_root)
                    self._emit_control_message(
                        "update_install_ready",
                        {
                            "target": str(target),
                            "staged": str(staged),
                            "backup": str(backup),
                            "version": manifest.version,
                            "sha256": manifest.artifact_sha256,
                            "size": manifest.artifact_size,
                            "interactive": interactive,
                            "result_file": str(result_file),
                        },
                    )
                except Exception as exc:
                    self._emit_control_message(
                        "update_install_failed", {"error": str(exc), "interactive": interactive}
                    )

            if not self._start_background_thread(
                download_worker, "UpdateDownloadWorker"
            ):
                self._set_update_state("idle")
                self._set_status("업데이트 다운로드 시작 실패", "warning")

        if not self._run_after_dirty_session_action("업데이트 설치", start_download):
            self._set_update_state("idle")

    def _handle_update_not_available(self, interactive: bool) -> None:
        self._set_update_state("idle")
        if not interactive:
            logger.info("Update check completed: current version is latest")
            return
        self._set_status("현재 최신 버전을 사용 중입니다.", "success")
        QMessageBox.information(self, "업데이트", "현재 최신 버전을 사용 중입니다.")

    def _handle_update_failure(self, error: str, interactive: bool) -> None:
        self._set_update_state("idle")
        if not interactive:
            logger.info("Startup update check failed: %s", error)
            return
        self._set_status(f"업데이트 실패: {error}", "error")
        dialog = QMessageBox(self)
        dialog.setWindowTitle("업데이트 실패")
        dialog.setIcon(QMessageBox.Icon.Warning)
        dialog.setText(
            "자동 업데이트를 완료하지 못했습니다.\n\n"
            f"오류: {error}\n\n"
            "최신 버전은 GitHub 릴리스 페이지에서 직접 받을 수 있습니다."
        )
        release_button = dialog.addButton(
            "릴리스 페이지 열기", QMessageBox.ButtonRole.ActionRole
        )
        dialog.addButton("닫기", QMessageBox.ButtonRole.RejectRole)
        dialog.exec()
        if dialog.clickedButton() is release_button:
            self._open_latest_release_page()

    def _handle_update_install_ready(self, payload: dict[str, object]) -> None:
        staged_value = payload.get("staged")
        target_value = payload.get("target")
        backup_value = payload.get("backup")
        sha256_value = payload.get("sha256")
        size_value = payload.get("size")
        result_file_value = payload.get("result_file")
        interactive = bool(payload.get("interactive", True))
        if (
            not isinstance(staged_value, str)
            or not staged_value
            or not isinstance(target_value, str)
            or not target_value
            or not isinstance(backup_value, str)
            or not backup_value
            or not isinstance(sha256_value, str)
            or len(sha256_value) != 64
            or not isinstance(size_value, int)
            or size_value <= 0
            or not isinstance(result_file_value, str)
            or not result_file_value
        ):
            self._handle_update_failure("업데이트 설치 정보가 올바르지 않습니다.", interactive)
            return
        staged = Path(staged_value).resolve()
        if self._is_runtime_mutation_blocked("업데이트 설치"):
            self._discard_staged_update(staged)
            self._set_update_state("deferred")
            self._set_status("추출 중이라 다운로드한 업데이트 설치를 보류했습니다. 중지 후 다시 확인하세요.", "info")
            return
        self._set_update_state("awaiting_confirmation")
        reply = QMessageBox.question(
            self,
            "업데이트 검증 완료",
            f"업데이트 {payload.get('version', '')}의 서명과 파일 무결성을 "
            "확인했습니다. 지금 설치하시겠습니까?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            self._discard_staged_update(staged)
            self._set_update_state("idle")
            self._set_status("업데이트 설치 취소", "info")
            return

        def launch_and_quit() -> None:
            self._force_quit_for_update = True
            try:
                launch_update_helper(
                    target=target_value,
                    staged=staged,
                    backup=backup_value,
                    parent_pid=os.getpid(),
                    expected_sha256=sha256_value,
                    expected_size=size_value,
                    result_file=result_file_value,
                )
            except Exception as exc:
                self._force_quit_for_update = False
                self._discard_staged_update(staged)
                self._handle_update_failure(f"업데이트 설치 시작 실패: {exc}", interactive)
                return
            self._set_update_state("applying")
            self._set_status(
                f"업데이트 {payload.get('version', '')} 설치를 위해 종료합니다.",
                "success",
            )
            QApplication.quit()

        if not self._run_after_dirty_session_action("업데이트 설치", launch_and_quit):
            self._discard_staged_update(staged)
            self._set_update_state("idle")
            self._set_status("업데이트 설치 취소", "info")
            return

    def _show_rich_dialog(self, title: str, body: str, *, width: int = 520) -> None:
            """긴 도움말을 화면 높이를 넘지 않는 스크롤 창으로 표시한다."""
            palette = get_palette(self.is_dark_theme)
            dialog = QDialog(self)
            dialog.setWindowTitle(title)
            layout = QVBoxLayout(dialog)
            browser = QTextBrowser()
            browser.document().setDefaultStyleSheet(
                f"h3 {{ color: {palette['text']}; margin-top: 14px; }}"
                f"td, li, p {{ color: {palette['text']}; }}"
                f".key {{ color: {palette['accent']}; font-weight: 600; }}"
            )
            browser.setHtml(body)
            layout.addWidget(browser)
            buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
            buttons.rejected.connect(dialog.reject)
            layout.addWidget(buttons)
            dialog.resize(width, min(600, max(360, self.height() - 40)))
            dialog.exec()

    @staticmethod
    def _shortcut_table(rows: tuple[tuple[str, str], ...]) -> str:
            cells = "".join(
                f'<tr><td class="key" width="150">{key}</td><td>{name}</td></tr>'
                for key, name in rows
            )
            return f'<table cellpadding="4" cellspacing="0">{cells}</table>'

    def _show_guide(self):
            """사용법 가이드 표시"""
            self._show_rich_dialog(
                "사용법 가이드",
                """
    <h3>자막 수집하기</h3>
    <ol>
    <li><b>중계 고르기</b>: '생중계 목록'이나 '상임위'에서 고르거나 주소를 붙여 넣습니다.</li>
    <li><b>수집 시작</b>(F5): Chrome이 열리고 자막이 본문에 쌓입니다.
        '인식 중' 칸은 아직 확정되지 않은 자막입니다.</li>
    <li><b>중지</b>(Esc): 세션이 자동으로 저장됩니다. 설정 메뉴에서 끌 수 있습니다.</li>
    <li><b>저장</b>(Ctrl+S): TXT로 저장합니다. 옆의 화살표에서 한글·Word·자막 파일을 고릅니다.</li>
    </ol>

    <h3>알아두면 좋은 설정</h3>
    <ul>
    <li><b>문단으로 이어 보기</b>: 정한 간격마다 문단을 나눠 읽기 좋게 보여줍니다.</li>
    <li><b>실시간 저장</b>: 자막이 확정될 때마다 파일에 저장합니다. 수집 전에 켭니다.</li>
    <li><b>Chrome 창 숨기기</b>: 창을 띄우지 않고 수집합니다. 수집 전에 켭니다.</li>
    <li><b>자막 선택자 (고급)</b>: 자막이 잡히지 않을 때만 바꿉니다.</li>
    </ul>

    <h3>크게 읽기</h3>
    <p>F11을 누르면 자막만 남습니다. 글자 크기는 Ctrl++ / Ctrl+-로 바꿉니다.</p>
    """,
            )

    def _show_shortcuts(self):
            """키보드 단축키 목록 표시"""
            groups = (
                ("수집", (
                    ("F5", "수집 시작"),
                    ("Esc", "검색 닫기 / 수집 중지 (확인 후)"),
                    ("Ctrl+Q", "프로그램 종료"),
                )),
                ("찾기·편집", (
                    ("Ctrl+F", "현재 자막에서 찾기"),
                    ("F3 / Shift+F3", "다음 / 이전 결과"),
                    ("Ctrl+E", "자막 편집"),
                    ("Delete", "자막 골라 삭제"),
                    ("Ctrl+Z", "마지막 삭제·정리·병합 되돌리기"),
                    ("Ctrl+Shift+L", "문장 정리"),
                    ("Ctrl+Shift+C", "전체 자막 복사"),
                    ("Ctrl+C", "선택한 텍스트 복사"),
                )),
                ("저장", (
                    ("Ctrl+S", "TXT 저장"),
                    ("Ctrl+Shift+S", "세션 저장"),
                    ("Ctrl+O", "세션 불러오기"),
                    ("Ctrl+Shift+M", "세션 파일 병합"),
                )),
                ("보기", (
                    ("F11", "자막만 보기"),
                    ("Ctrl+T", "테마 전환"),
                    ("Ctrl++ / Ctrl+-", "글자 크기 키우기 / 줄이기"),
                    ("F1", "사용법 가이드"),
                )),
            )
            self._show_rich_dialog(
                "키보드 단축키",
                "".join(
                    f"<h3>{title}</h3>{self._shortcut_table(rows)}"
                    for title, rows in groups
                ),
                width=460,
            )

    def _show_features(self):
            """기능 소개 표시"""
            self._show_rich_dialog(
                "기능 소개",
                """
    <h3>실시간 자막 수집</h3>
    <p>국회 의사중계 사이트의 AI 자막을 실시간으로 모읍니다. 사이트가 확정한 줄은 바로,
    그 밖의 자막은 내용이 안정되면(최대 2초) 저장합니다.</p>

    <h3>저장 형식</h3>
    <ul>
    <li><b>TXT · HWPX · HWP · DOCX · RTF</b>: 문서로 읽고 편집할 때</li>
    <li><b>SRT · VTT</b>: 영상 자막으로 쓸 때</li>
    <li><b>CSV</b>: 표 계산·분석 도구로 옮길 때</li>
    </ul>

    <h3>찾기와 강조</h3>
    <ul>
    <li><b>현재 자막에서 찾기</b> (Ctrl+F)</li>
    <li><b>저장된 자막 검색</b>: 지난 세션 전체에서 위원회·날짜로 좁혀 찾습니다.</li>
    <li><b>강조 키워드 / 알림 키워드</b>: 노란색 강조와 알림을 따로 정합니다.</li>
    </ul>

    <h3>통계</h3>
    <p>수집 시간과 문장·글자·단어 수, 분당 글자 수를 표시합니다.</p>
    """,
            )

    def _show_about(self):
            """프로그램 정보 표시"""
            QMessageBox.about(
                self,
                "정보",
                f"""
    <h3>{Config.APP_NAME}</h3>
    <p>버전 {Config.VERSION}</p>
    <p>국회 의사중계 웹사이트의 실시간 AI 자막을 모아 저장하는 프로그램입니다.</p>
    <p>© 2024-2026</p>
    """,
            )
