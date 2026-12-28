# AI Context: 국회 의사중계 자막 추출기

이 문서는 AI 에이전트(Codex)가 `국회 의사중계 자막 추출기` 프로젝트를 이해하고 코드를 수정할 때 참고해야 할 핵심 정보를 담고 있습니다.

## 1. 프로젝트 개요

- **목표**: 국회 의사중계 웹사이트에서 AI 자막을 실시간으로 추출하고 저장
- **버전**: v16.16.0
- **핵심 가치**:
  - **실시간 스트리밍 자막** (stable row 즉시, 일반 자막 fallback 은 안정 관측 400ms·최대 2초 안 commit)
  - 안정적인 멀티스레딩 아키텍처
  - 모던 UI/UX (다크/라이트 테마)
  - 다양한 출력 형식 지원
  - **SQLite 데이터베이스 기반 세션 관리**

### 관련 문서 (운영·형제 제품)

| 문서 | 내용 |
|------|------|
| [`docs/CHROME_EXTENSION_PARITY.md`](docs/CHROME_EXTENSION_PARITY.md) | Chrome 확장(`korea-assembly-cc-chrome`)과 사이트/수집 계약 정합·이식 정책 |
| [`parity/README.md`](parity/README.md) | Chrome 확장과 같은 내용으로 유지하는 수집 공유 계약·테스트 벡터 (`tests/test_parity_contract.py`) |
| [`docs/HWPX_EXPORT_ANALYSIS.md`](docs/HWPX_EXPORT_ANALYSIS.md) | HWPX 최소 패키지 설계, **스키마 전면 개편 불필요** 판정 |
| [`PROJECT_AUDIT.md`](PROJECT_AUDIT.md) | 기능 감사·리스크·후속 조치 현황 |
| [`docs/UI_UX_PLAN_20261223.md`](docs/UI_UX_PLAN_20261223.md) | UI/UX 점검 결과, 화면 구성·용어·색 규칙, 보류 항목 |
| [`PIPELINE_LOCK.md`](PIPELINE_LOCK.md) | 자막 파이프라인 코어 의미론 고정 |
| [`docs/RELEASE_CHECKLIST.md`](docs/RELEASE_CHECKLIST.md) | 릴리스·빌드·CI 체크리스트 |
| [`docs/BUILD_TROUBLESHOOTING.md`](docs/BUILD_TROUBLESHOOTING.md) | PyInstaller 빌드 문제 기록 (python3t.dll, UPX, GUI EXE smoke 판정) |

## 2. 기술 스택

| 구성요소 | 기술 |
|---------|------|
| **언어** | Python 3.10+ |
| **GUI 프레임워크** | PySide6 (Qt6) |
| **웹 자동화** | Selenium + Chrome WebDriver |
| **동시성** | threading, bounded `queue.Queue` wrapper (`MainWindowMessageQueue`) |
| **설정 저장** | QSettings, JSON |
| **데이터베이스** | SQLite3 (세션/자막 히스토리) |
| **문서 출력** | python-docx (DOCX), 내장 HWPX, pywin32 (HWP), 내장 (TXT/SRT/VTT/RTF) |
| **로깅** | logging (파일 + 콘솔) |

## 3. 아키텍처 구조

```
┌─────────────────────────────────────────────────────────────┐
│                       MainWindow (Qt6)                       │
│  ┌──────────────────────────────────────────────────────┐   │
│  │                  UI Thread (Main)                     │   │
│  │  - 사용자 입력 처리                                    │   │
│  │  - 자막 렌더링 (QTextEdit)                            │   │
│  │  - 통계 업데이트 (QTimer)                             │   │
│  │  - 연결 상태 모니터링 (#30)                           │   │
│  │  - 토스트 알림 (ToastWidget)                          │   │
│  └──────────────────────────────────────────────────────┘   │
│                            ▲                                 │
│              ┌─────────────┴─────────────┐                   │
│              │ message_queue (capture)   │                   │
│              │ app_control_queue (UI)    │                   │
│              └─────────────┬─────────────┘                   │
│                            ▼                                 │
│  ┌──────────────────────────────────────────────────────┐   │
│  │              Worker Thread (Background)               │   │
│  │  - Selenium WebDriver 구동                            │   │
│  │  - MutationObserver + structured probe hybrid        │   │
│  │  - 자동 재연결 (지수 백오프, #31)                     │   │
│  │  - stop_event 기반 안전 종료                          │   │
│  └──────────────────────────────────────────────────────┘   │
│                            │                                 │
│  ┌──────────────────────────▼───────────────────────────┐   │
│  │          DatabaseManager (core/database_manager.py)   │   │
│  │  - SQLite 세션/자막 저장                              │   │
│  │  - 통합 검색 기능                                     │   │
│  └──────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

## 4. 핵심 규칙

### 4.1 스레드 안전성
1. **Queue 통신**: capture worker 메시지는 `MainWindowMessageQueue(maxsize=500)`, 세션/DB/저장 등 control-plane 메시지는 `AppControlMessageQueue(maxsize=200)`로 분리. `_clear_message_queue()`는 worker 큐만 비우고 control 큐는 기본 유지
2. **stop_event**: 스레드 종료는 `threading.Event()` 사용 (빠른 응답성 보장). run마다 새 event를 만들며 `clear()`로 재사용하지 않는다. worker 경로에서는 `self.stop_event` 대신 `_worker_stop_event()`를 쓰고, driver는 `_register_worker_driver()`로 등록한다
3. **타이머 기반 업데이트**: 통계 및 상태 업데이트는 `QTimer` 사용 (자막 처리는 실시간)
4. **driver lifecycle**: `self.driver` 접근은 `_driver_lock`과 identity helper를 통해서만 수행
5. **subtitle_lock**: 자막 리스트 접근 시 `threading.Lock()` 사용, 단 파일 I/O/토스트/UI refresh는 락 밖에서 처리
6. **스마트 스크롤**: 사용자가 스크롤하면 자동 스크롤 일시 중지 및 위치 유지

### 4.2 자막 처리 흐름
```
Raw Text(Observer/폴링) → preview 메시지 → _prepare_preview_raw(정규화/게이트)
                              ↓
                     _process_raw_text(GlobalHistory+Suffix)
                              ↓
                    후단 정제(get_word_diff/tail check)
                              ↓
                       SubtitleEntry 반영 (fallback 은 안정 관측/최대 대기 게이트 뒤)
```
- Worker는 선택자 후보를 우선순위(`.smi_word:last-child` 우선)로 정렬하고, 기본 문서 + 중첩 iframe/frame 경로를 순회한다.
- `.smi_word` 선택자는 단일 노드에만 의존하지 않고 목록 전체를 수집해 최근 창(window) 텍스트를 조합한다.
- 시작/재연결 시 URL에 `xcgcd`가 없으면 Worker에서 `xcode` 기준 자동 감지를 1회 수행하고, 재연결에서는 직전 확정 URL을 우선 재사용한다.
- Observer 주입은 타겟 기반 우선 시도 후 실패 시 JS 폴링 브리지(`allow_poll_fallback`)로 전환한다.
- Worker는 Observer 버퍼를 우선 읽고, 미수집 시 structured probe fallback으로 자막을 읽는다.
- Worker preview는 dict payload 계약을 유지하고, 내부 큐에서는 `run_id` envelope로 stale run을 구분한다.
- 길이/간격 제한에 따라 기존 엔트리에 병합 또는 분리
- 중지 시 `preview` 큐를 먼저 소진하고 마지막 버퍼를 확정해 누락 방지
- 동일 자막이 유지되면 마지막 엔트리의 `end_time`을 주기적으로 갱신 (SRT/VTT 정확도)
- `subtitle_segments`/`_drain_pending_previews` 경로도 동일 게이트를 거쳐 코어 알고리즘과 동기화
- `capture_state.entries`가 단일 source of truth이고 `self.subtitles`는 alias로 유지된다.
- append/tail update는 `PipelineResult` delta 기반으로 UI 통계/카운트/렌더링을 증분 반영하며, 마지막 visible row 수정은 tail patch를 사용한다.
- 세션 저장/자동 백업은 `snapshot_clone()` + streaming JSON writer를 사용하고, recovery state 파일에 최신 복구 가능 스냅샷을 기록한다.
- DB 세션 저장은 `SubtitleEntry`의 `entry_id`/`source_*`/`speaker_*`/timing 메타데이터까지 포함하는 lossless round-trip을 목표로 유지한다.
- `_finalize_subtitle()`는 호환용 entry point로 유지되며, 실제 append/update는 `_add_text_to_subtitles()`와 shared helper를 사용한다.
- 렌더링은 live `SubtitleEntry` 대신 immutable snapshot clone을 사용한다.

### 4.3 예외 처리
- 파일 I/O는 모두 `try-except`로 보호
- 수집 루프의 WebDriver 단절과 최초 접속의 recoverable 오류(일시적 `net::ERR_*`·페이지 로드 시간 초과 포함)는 **지수 백오프로 자동 재연결** (최대 5회). 비중계·자막 요소 없음은 재시도하지 않고 안내 후 종료
- 자막 요소 없을 경우 여러 선택자를 순차 시도. 비중계(alert/메인 복귀)면 selector 대기를 건너뛴다

### 4.4 설정 영속성
- 저장소 루트는 `development=repo root`, `portable=EXE dir(옆에 portable.flag 존재)`, `frozen default=%LOCALAPPDATA%\AssemblySubtitle\Extractor` 3가지 모드로 고정한다. 비-Windows에서는 XDG 캐시(`$XDG_CACHE_HOME`, 없으면 `~/.cache`)를 사용한다.
- `QSettings`: 기본 Windows 경로를 사용하되, portable 모드에서는 storage root의 `settings.ini`를 사용한다.
- `url_history.json`, `committee_presets.json`, `subtitle_history.db`, `session_recovery.json`, `logs/`, `sessions/`, `backups/`, `realtime_output/`는 모두 storage root 아래에 생성된다.

### 4.5 신규 기능 추가 체크리스트 (PROJECT_AUDIT 2026-12-05 후속)
- **파일 쓰기**: `core/file_io.py` 원자 저장(`tempfile` + `fsync` + `os.replace`)을 사용하고, 같은 path 동시 저장은 `canonical_path_key` 기반 중복 가드로 막는다.
- **DB 쓰기**: `operation_id` 멱등 저장을 유지하고, 스키마 변경은 additive migration + 기존 private 메서드 표면을 유지한다.
- **큐·스레딩**: capture 메시지는 worker 큐, 저장/DB/UI는 control 큐. `run_id` envelope와 sequence 순서를 깨지 않는다. 포화 시 drop·병합은 `queue_drops` 카운터와 토스트로 알린다(병합된 스트림 메시지도 계수에 포함). 큐 콜백 안에서는 모달을 열지 않고 `QTimer.singleShot(0, …)`으로 넘기며, 백그라운드 스레드에서는 Qt 위젯을 직접 건드리지 않고 control 큐(`queue_backpressure_notice`)로 넘긴다.
- **파이프라인 의미론**: `parity/` 계약·벡터를 먼저 고치고 `tests/test_parity_contract.py`를 통과시킨다. Rust 포트가 닿는 함수는 `tests/test_rust_python_parity.py` 차등 테스트도 통과해야 한다(x64 필수, ARM64 skip 허용).
- **네이티브 확장**: `.pyd` 재빌드 시 `python scripts/record_rust_port_hashes.py`로 manifest를 갱신하고 함께 커밋한다. 릴리스는 frozen smoke `rust_ports` 전 true가 조건이다(`--require-rust-ports`, ARM64 릴리스는 조건 분리).
- **UI**: 색은 팔레트 토큰만 쓰고(글자 대비 4.5:1 테스트), 아이콘은 `ui/icons.py`에 추가한다. 자막 본문·미리보기 QSS에 `font-size`를 넣지 않는다(글자 크기 설정이 무효가 된다).
- **문서**: `README.md` 첫 줄 버전(= `Config.VERSION` 원천), `AGENTS.md` §6 요약, `CHANGELOG.md` 항목을 함께 갱신한다. `CLAUDE.md`·`GEMINI.md`는 포인터 파일이라 버전 갱신이 필요 없다.

## 5. 주요 클래스 및 파일 구조

### 5.1 파일 구조
```
korea-assembly-cc/
  국회의사중계 자막.py       # 메인 엔트리포인트
  core/                         # 공통 로직/설정
    config.py                   # facade (구현은 config_impl/)
    config_impl/              # version/storage/app_config 내부 구현
    database_manager.py
    database_impl/             # DatabaseManager 내부 connection/schema/FTS/session/search 구현
    file_io.py
    live_capture.py
    live_capture_impl/          # ledger/model/reconcile 내부 구현
    live_list.py                # live_list.asp 공유 fetch/parse/selection helper
    committee_catalog.py        # 위원회 명칭/약칭/레거시 xcode 식별 매칭
    logging_utils.py
    models.py
    reflow.py
    subtitle_pipeline.py
    subtitle_pipeline_impl/     # pipeline type/history/incremental/entry helper 내부 구현
    text_utils.py
    url_policy.py               # 시작 URL/프리셋/URL 히스토리 sanitize 공통 정책
    process_wait.py             # Windows SYNCHRONIZE / POSIX 프로세스 대기
    runtime_archive_owner.py    # runtime archive owner.json lease
    export_text.py              # export 공통 sanitize / SRT·VTT 상대 타임코드
    subtitle_row_split.py       # multi-speaker 분할 규칙 순수 미러 (probe JS 정합)
    fallback_commit.py          # fallback 안정 관측/최대 대기 commit 게이트 순수 함수 (parity fallbackCommitGate)
    unconfirmed_fallback.py     # 인식 중 자막의 container fallback 허용 게이트 순수 함수 (parity unconfirmedFallbackGate)
    hwpx_export.py              # 기본 HWPX 내보내기
    utils.py                    # 호환용 re-export shim
  scripts/
    check_before_push.py        # 푸시 전 pyright (CI fail-fast 와 동일 진입점)
    install_git_hooks.py        # pre-push 훅 설치
    git-hooks/pre-push
    run_release_verification.py
  ui/                           # UI 구성요소
    dialogs.py
    main_window_capture.py
    main_window_common.py
    main_window_database.py
    main_window_persistence.py
    main_window_pipeline.py
    main_window_types.py
    main_window_ui.py          # 공개 UI facade
    main_window_view.py
    main_window_impl/           # capture/pipeline/view/runtime/ui 내부 구현
      persistence_runtime_*.py  # runtime hydrate/archive/segment/reader/manifest 세부 mixin
      runtime_lifecycle_*.py    # extraction/stop/detached/background/shutdown + common (퍼사드: runtime_lifecycle.py)
      persistence_session_*.py  # deferred/save/load/recovery/backup (퍼사드: persistence_session.py)
      persistence_exports_*.py  # dispatch/text/documents/session (퍼사드: persistence_exports.py)
      database_dialogs_*.py     # base/history/search/stats_merge (퍼사드: database_dialogs.py)
      ui/                       # tray/menu/layout/theme/history/preset/help UI mixin
    themes.py                   # facade (구현은 themes_impl/ 팔레트/템플릿/API)
    themes_impl/              # palettes/template/api 내부 구현
    icons.py                  # 선 아이콘 (QPainterPath, QtSvg 미사용)
    qt_translation.py         # Qt 표준 버튼 한국어
    widgets.py                # CaptionView/OverlayAnchor/ToastWidget
    main_window.py              # MainWindow 파사드
  database.py                   # SQLite DB 호환 shim
  subtitle_extractor.spec   # PyInstaller 빌드 설정
  tests/
    test_encoding_hygiene.py
    test_feature_plan_20260325.py
    test_pyright_regression.py
    test_review_20260323_regressions.py
    test_session_resilience.py
    test_url_policy.py
  README.md                 # 문서
  AGENTS.md                 # AI 컨텍스트
  GEMINI.md                 # AI 컨텍스트
  PIPELINE_LOCK.md          # 파이프라인 고정 문서
  ALGORITHM_ANALYSIS.md     # 알고리즘 분석 문서
  portable.flag             # portable 모드 sentinel (선택적, 커밋 금지)
  storage_root/             # development=repo root, portable=EXE dir, frozen default=%LOCALAPPDATA%\AssemblySubtitle\Extractor
    settings.ini            # portable 모드에서만 사용
    subtitle_history.db     # SQLite DB (자동 생성)
    url_history.json        # URL 히스토리 (자동 생성)
    committee_presets.json  # 상임위 프리셋 (자동 생성)
    session_recovery.json   # 복구 포인터/state (자동 생성)
    logs/
      subtitle_YYYYMMDD.log
    sessions/
    backups/
    realtime_output/
```

### 5.2 주요 클래스
| 클래스 | 파일 | 역할 |
|--------|------|------|
| `Config` | core/config.py (facade, 구현은 core/config_impl/) | 상수 및 기본 설정 값 |
| `ToastWidget` | ui/widgets.py | 비차단 토스트 알림 UI |
| `SubtitleEntry` | core/models.py | 자막 데이터 모델 (타임스탬프 포함) |
| `MainWindow` | ui/main_window.py | 메인 윈도우 파사드 및 lifecycle 조립 |
| `MainWindowHost` | ui/main_window_types.py | 분할된 MainWindow mixin의 공통 `self` 타입 계약 |
| `MainWindowCaptureMixin` | ui/main_window_capture.py | Selenium 수집/재연결/observer 처리 |
| `MainWindowPipelineMixin` | ui/main_window_pipeline.py | live row ledger + subtitle pipeline 연동 |
| `MainWindowPersistenceMixin` | ui/main_window_persistence.py | 공개 facade, 실제 구현은 `ui/main_window_impl/persistence_*`로 분리 |
| `DatabaseManager` | core/database_manager.py | SQLite CRUD 작업 (#26) |

추가 메모
- 공개 import 경로는 유지하지만 capture/pipeline/view/runtime의 실제 구현은 `ui/main_window_impl/`로 이동했습니다.
- `core/live_capture.py`는 facade이고 실제 ledger/model/reconcile 구현은 `core/live_capture_impl/`에 있습니다.
- 내부 모듈은 `ui.main_window_impl.contracts`의 좁은 Protocol을 사용하고, 공개 호환 계약은 `ui.main_window_types.MainWindowHost`로 유지합니다.
- 코드 분할 시 `core/config.py`, `ui/themes.py`, `runtime_lifecycle.py`, `persistence_session.py`, `persistence_exports.py`, `database_dialogs.py`를 책임 단위 mixin으로 나누고 원본은 얇은 퍼사드로 유지합니다. 테스트의 모듈 속성 monkeypatch 계약(`core.config._probe_*`, `persistence_session.datetime`, `runtime_lifecycle.QApplication`)은 late-binding으로 보존됩니다.

### 5.3 핵심 메서드
| 메서드 | 설명 |
|--------|------|
| `_start()` / `_stop()` | 추출 시작/중지 |
| `_extraction_worker()` | 백그라운드 스레드 메인 루프 |
| `_activate_subtitle()` | AI 자막 레이어 활성화 |
| `_process_message_queue()` | bounded queue + stale run filtering 처리 (100ms 주기) |
| `_prepare_preview_raw()` | preview 입력 정규화/게이팅/재동기화 |
| `_extract_stream_delta()` | 직전 raw 대비 증분 추출 fallback |
| `_slice_incremental_part()` | anchor/suffix 기반 증분 추출 fallback |
| `_process_raw_text()` | 스트리밍 자막 Diff/Append 처리 |
| `_build_subtitle_selector_candidates()` | 자막 CSS 선택자 후보 생성/우선순위 정렬 |
| `_read_subtitle_text_by_selectors()` | 선택자 + 프레임 경로 순회 기반 자막 읽기 |
| `_inject_mutation_observer()` | Observer 주입 + 프레임 경로/폴링 브리지 fallback |
| `_join_stream_text()` | 웹 형태에 맞춘 공백/문장부호 보존 결합 |
| `_finalize_subtitle()` | 중지 시 마지막 버퍼 확정 |
| `_drain_pending_previews()` | 종료 직전 preview 큐 소진 |
| `_render_subtitles()` | 자막 화면 렌더링 + 키워드 하이라이트 |
| `_save_in_background()` | 파일 저장 백그라운드 처리 (TXT/SRT/VTT/DOCX/HWPX/HWP/RTF/통계 내보내기, 스레드 추적/종료 대기 연동) |
| `_start_background_thread()` | 공통 백그라운드 스레드 등록/시작 (종료 단계 차단 포함) |
| `_wait_active_background_threads()` | 종료 시 백그라운드 작업(파일/세션/DB) 제한시간 대기 |
| `_wait_active_save_threads()` | 종료 시 저장 스레드 제한시간 대기 |
| `_update_connection_status()` | **연결 상태 UI 업데이트 (#30)** |
| `_generate_smart_filename()` | **자동 파일명 생성 (#28)** |
| `_show_merge_dialog()` | **자막 병합 다이얼로그 (#20, dedupe 모드 포함)** |
| `_show_db_history()` | **세션 히스토리 조회 (#26)** |
| `_show_db_search()` | **자막 통합 검색 (#26)** |

## 6. 최신 변경 요약 (v16.16.1 기준)

**버전**: v16.16.1

### 감사 후속 수정 (v16.16.1, 2026-12-28, PROJECT_AUDIT 2026-12-28)
- **ISSUE-001·002** 큐 콜백 안 모달을 `QTimer.singleShot(0, …)`으로 넘긴다(`_defer_after_queue_drain`). 결과·실패·업데이트 분기 전체가 대상이며, 직접 호출한 기존 테스트는 동기로 그대로 동작한다. 작업 중에도 닫기 버튼은 활성화 유지
- **ISSUE-002 보완** 큐 병합으로 덮어쓴 스트림 메시지도 `queue_drops`에 기록한다. **ISSUE-004** 백그라운드 스레드에서는 Qt 위젯을 직접 건드리지 않고 control 큐(`queue_backpressure_notice`)로 넘겨 GUI 스레드에서 안내한다
- **ISSUE-003** 마지막 줄 수정과 새 줄 추가가 한 번에 오면 직전 마지막 항목이 바뀌었는지 확인하고 그 항목부터 다시 그린다. **H-2** 렌더 패치 위치를 UTF-16 단위로 계산해 이모지 포함 줄의 어긋남을 막는다
- **ISSUE-005** 문장 정리 뒤 원본 구간을 문장 길이 비율로 나눠 각 조각에 시작·끝 시각을 준다(SRT/VTT 겹침 해소, 기존 `test_reflow.py` 기대값 갱신)
- **ISSUE-006** 파일 → 종료(Ctrl+Q)를 트레이 완전 종료와 같은 경로(`_quit_from_tray`)에 연결한다. **ISSUE-007** 자막 삭제 뒤 검색 상태·카운트를 비운다. **ISSUE-008** URL 태그 기본값을 `None`으로 바꿔 빈 문자열(삭제)과 지정 안 함을 구분한다. **ISSUE-009** 검색 날짜를 해석한 날짜로 비교하고 `YYYY-MM-DD`로 통일해 DB에 넘긴다
- **공백** 프리셋 가져오기가 `presets` 키(앱 저장본)도 읽고, 같은 이름 덮어쓰기 전에 한 번만 확인한다. 세션 버전 확인은 major.minor가 같으면 패치 차이를 묻지 않는다
- **회귀**: `tests/test_audit_followup_20261228.py` 16건. 전체 pytest 939 passed·22 skipped, pyright 0 errors
- 이전 버전 메모는 [`CHANGELOG.md`](CHANGELOG.md)를 본다. 버전 변경 시 수정 파일은 `README.md` 첫 줄 + `CHANGELOG.md` + `AGENTS.md`(§6) 3개다.

### UI/UX 전면 점검 (v16.16.0, 2026-12-23)
- 화면 재배치, 수집 중에도 도구 줄 유지, `F11` 자막만 보기, 선 아이콘(`ui/icons.py`), 기본 글자 크기 12pt(`caption_font_size`)
- 상세: [`docs/UI_UX_PLAN_20261223.md`](docs/UI_UX_PLAN_20261223.md), 회귀: `tests/test_ui_ux_refresh_20261223.py`

### 감사 후속 수정 (v16.15.4, 2026-12-22, PROJECT_AUDIT 2026-12-22)
- **ISSUE-001** run별 `stop_event`와 worker 스레드 바인딩, driver 등록 거부. **ISSUE-002** 최초 접속의 일시적 네트워크 오류 재시도(`_navigate_driver`)
- **ISSUE-003** 1회성 종료 의사(`_quit_requested`), **ISSUE-004** 저장 확인 창의 전체 자막 수, **ISSUE-005** HWP 재시도는 앱 종료일 때만 중단
- **G-1** 무자막 알림(`runtime_lifecycle_watch.py`, 자동 중지 없음), **H-1** 재연결 뒤 행 번호 재사용 방어, **H-2** 복구 탐색 부분 결과, **H-3** DB 자막 읽기 잠금 분할
- 회귀: `tests/test_audit_followup_20261222.py`

### 감사 후속 수정 (v16.15.3, 2026-12-14, PROJECT_AUDIT 2026-12-14)
- **ISSUE-001** undo 복원은 스냅샷 이후 저장이 있었으면 dirty로 둔다(스냅샷 `saved_revision` 비교)
- **ISSUE-002** worker 자체 종료(error/finished/subtitle_not_found)에서도 자동 저장(`_auto_save_after_terminal_capture`)
- **ISSUE-003** DB 히스토리·검색 시각 KST 표시(`format_db_timestamp_kst`), **ISSUE-004** 자동 저장 보존 정리는 저장 성공 뒤, 수동 저장 경로는 원장 제외
- **ISSUE-005** INI 키워드 list 값 정규화
- **CI** `site-drift.yml`은 수동 실행 전용(업무시간 외 중계 없음 → schedule 제거)
- **TEST-HANG** 공용 real-Qt fixture(`qt_window`)에서 E-4 자동 저장을 끈다(전용 테스트가 커버). teardown `close()`가 낡은 revision 완료 메시지로 dirty를 되살려 종료 모달에서 멈추던 hang 해소, 전체 868 passed·22 skipped(29.39s)
- **회귀**: `tests/test_audit_followup_20261214.py` 14건
- 이전 버전 메모는 [`CHANGELOG.md`](CHANGELOG.md)를 본다. 버전 변경 시 수정 파일은 `README.md` 첫 줄 + `CHANGELOG.md` + `AGENTS.md`(§6) 3개다.

### 핸드오프 잔여 정리 (v16.15.2, 2026-12-13, REMAINING_WORK_HANDOFF B-1·P-1~P-3·A-1~A-3)
- **B-1** 자동 저장 원장 경로가 `SESSION_DIR` 호출 시점 계산으로 저장소 재지정을 따라감(회귀: `tests/test_auto_save_ledger_path.py`)
- **P-2** `slice_from_compact_index` 끝에서 세는 하이브리드(동등성 1만 건 고정, R3 약 1.9배)
- **P-1** 행 확정마다 50KB 중복 압축 해소(내부 함수 분리, 50KB 호출 3회→1회, 구 구현 대비 102,114건 차등 불일치 0건, ISSUE-S01 해소)
- **P-3** 철회 포트 잔재 정리(spec 번들·manifest·주 차등에서 제외, 보관 `.pyd` 직접 import 비교로 착시 해소)
- **A-1** `ui/` 파사드 `__all__` 확립 + 계약 테스트, **A-2** x64 단가 보고 CI 편입, **A-3** 렌더 측정 스크립트(기준: full 약 30ms·tail patch 약 0.1ms)
- **회귀**: 신규 테스트 8건 포함 전체 pytest 853 passed + pyright 0 errors
- 이전 버전 메모는 [`CHANGELOG.md`](CHANGELOG.md)를 본다. 버전 변경 시 수정 파일은 `README.md` 첫 줄 + `CHANGELOG.md` + `AGENTS.md`(§6) 3개다.

### 감사 후속 수정 (v16.15.1, 2026-12-13, PROJECT_AUDIT 8건)
- **ISSUE-001·004** 알림 이력 archive 이동·인라인 대체, 교체·병합·hydrate·리플로우 초기화 일원화(undo 제외)
- **ISSUE-002** 위원회 목록 백그라운드 캐시 + 저장 완료·시작 시 갱신
- **ISSUE-003** 자동 저장 30개 보존(원장 관리, DB 행 유지), 날짜 필터 KST 통일
- **ISSUE-005·006** 저장 완료 상태에 중지 요약 병합, 스마트 파일명
- **ISSUE-007·008** drift/smoke job 분리, README CSV 반영
- **회귀**: `tests/test_audit_followup_20261212.py` 16건, 전체 pytest + pyright 0 errors
- 이전 버전 메모는 [`CHANGELOG.md`](CHANGELOG.md)를 본다. 버전 변경 시 수정 파일은 `README.md` 첫 줄 + `CHANGELOG.md` + `AGENTS.md`(§6) 3개다.

### 기능 개선 배치 (v16.15.0, 2026-12-12, PROJECT_ENHANCEMENT_PLAN Phase 1+2)
- **E-1** 트레이·최소화 알림: 창이 숨겨졌거나 최소화되면 트레이 풍선(키워드별 30초 쿨다운), 활성 창이 아니면 작업 표시줄 깜빡임. 트레이 풍선 클릭 시 창 복원.
- **E-2** DB 검색 스니펫: 일치 위치 중심 앞뒤 40자 + `…`, 전체 텍스트는 항목 툴팁. `latest_only=True` 기본값으로 계보별 최신 저장본만 검색.
- **E-3** 알림 적중 이력: 상태바 `🔔 n` 칩 + 이력 다이얼로그 + 해당 자막으로 이동. 세션 교체·삭제 시 초기화, 저장 계약에 포함하지 않음.
- **E-4** 수집 종료 시 세션 자동 저장(기본 ON, 보기 메뉴 토글, 앱 종료 중 제외, dirty일 때만 run당 1회).
- **E-5** DB 검색 조건: 위원회 콤보·기간(YYYY-MM-DD)·이전 저장본 포함 체크. `committee_name`·`date_from`·`date_to` additive 인자.
- **N-3** CSV 내보내기(파일 메뉴, `utf-8-sig`, `= + - @` 시작 셀 `'` 방어, 문단화 미적용 원자료 형식).
- **M-1** 사이트 드리프트 워크플로(`.github/workflows/site-drift.yml`, 도입 시 주 1회 → v16.15.3부터 수동 실행 전용), **M-2** 파이프라인 타이밍 CI 게이트(`measure_pipeline_timing.py --check`).
- **M-3** AI 컨텍스트 단일화: `AGENTS.md`를 원본으로, `CLAUDE.md`·`GEMINI.md`는 포인터로 축소, 버전별 메모는 `CHANGELOG.md`로 이전.
- **회귀**: `tests/test_enhancement_phase12.py` 신규, 전체 pytest + pyright 0 errors.
- 이전 버전 메모는 [`CHANGELOG.md`](CHANGELOG.md)를 본다. 버전 변경 시 수정 파일은 `README.md` 첫 줄 + `CHANGELOG.md` + `AGENTS.md`(§6) 3개다.

## 7. 저장 형식

| 형식 | 파일 확장자 | 특징 |
|------|-------------|------|
| TXT | `.txt` | 수집 시각(벽시계) 타임스탬프 + 텍스트 |
| SRT | `.srt` | SubRip — **세션 첫 자막 기준 상대 타임코드** |
| VTT | `.vtt` | WebVTT — **세션 첫 자막 기준 상대 타임코드** |
| DOCX | `.docx` | Word 문서 (python-docx 필요, frozen 빌드 env 포함 권장) |
| HWPX | `.hwpx` | 한글 문서 기본 포맷 (추가 외부 프로그램 불필요) |
| HWP | `.hwp` | 한글 COM (pywin32/한컴; 미설치·실패 시 HWPX 등 대체) |
| RTF | `.rtf` | 리치 텍스트 형식 |
| JSON (세션) | `.json` | 전체 세션 복원용 |
| SQLite | `.db` | 데이터베이스 히스토리 |

## 8. 개발 관련 주의사항

### 8.1 의존성 설치
```bash
pip install -r requirements-dev.txt
```

- `requirements-dev.txt`에는 DOCX(`python-docx`)와 HWP(`pywin32`) 저장용 optional 패키지가 함께 정리되어 있음
- HWPX 저장은 기본 내장 기능이며 별도 외부 프로그램이 필요하지 않음

### 8.2 Chrome WebDriver
- Selenium 4.x는 자동으로 WebDriver를 관리합니다
- 별도 chromedriver 설치 불필요

### 8.3 HiDPI 지원
```python
os.environ['QT_ENABLE_HIGHDPI_SCALING'] = '1'
os.environ['QT_AUTO_SCREEN_SCALE_FACTOR'] = '1'
```

### 8.4 헤드리스 모드
- `--headless=new` 옵션으로 백그라운드 실행 지원
- `--remote-debugging-port=0`으로 동적 포트 할당 (다중 인스턴스 충돌 방지)

### 8.5 개발 품질 게이트
- 정적 분석 기준: 루트 `pyrightconfig.json` 기준으로 `pyright` 실행 시 `0 errors` (`requirements-dev.txt` 핀 사용)
- **푸시 전 (필수 권장)**:
  - `python scripts/install_git_hooks.py` (1회) → `git push` 시 pre-push 가 pyright 실행
  - 수동: `python scripts/check_before_push.py --pyright-only`
- **GitHub CI** (`.github/workflows/ci.yml`): **pyright fail-fast → pytest** 순서 (Windows, Python 3.15)
- 테스트 기준: 루트에서 `pytest -q` 전체 통과 (기본 in-process smoke·pyright fallback 포함, `*_subprocess` 테스트는 환경에 따라 skip)
- pyright 회귀 게이트: `tests/test_pyright_regression.py`가 워크스페이스 전체 `pyright --outputjson` 결과가 `0 errors`인지 확인
- pyright suppression policy: `tests/test_pyright_suppression_policy.py`가 파일 단위 `# pyright:` directive 재도입을 차단
- Import smoke check: `python -c "import ui.main_window as m; print(m.MainWindow.__name__)"`
- Source smoke check: `python "국회의사중계 자막.py" --smoke --smoke-storage-dir .pytest_tmp/smoke-storage`
- Constructor smoke check: `python "국회의사중계 자막.py" --smoke --smoke-instantiate-window --smoke-storage-dir .pytest_tmp/smoke-window`
- Storage smoke check: `python "국회의사중계 자막.py" --smoke-storage-preflight --smoke-storage-dir .pytest_tmp/smoke-storage`
- Release verification: `python scripts/run_release_verification.py`
- Parity differential (Chrome 형제 저장소·npx 필요): `python scripts/parity_differential.py`
- 빌드 Python: CI·릴리스(`release.yml`)·로컬 모두 3.15. 빌드 문제 기록은 `docs/BUILD_TROUBLESHOOTING.md`
- Source-only release verification: `python scripts/run_release_verification.py --offline --skip-build --instantiate-window`
- Live-list drift report: `python scripts/check_live_list_drift.py` (`--fail-on-drift`, `--fail-on-name-drift`로 strict mode)
- 인코딩 정책: 소스/문서/`subtitle_extractor.spec`는 UTF-8 without BOM 유지
- 예외: 사용자 TXT 저장/실시간 저장은 Windows 메모장 호환을 위해 `utf-8-sig`를 사용할 수 있음
- VS Code/Pylance는 루트 `pyrightconfig.json`과 `.vscode/settings.json`을 기준으로 동일하게 해석
- `pyrightconfig.json`은 `stubPath=typings`, `executionEnvironments[].extraPaths=["typings"]`, `.pytest_tmp` exclude, `reportMissingModuleSource=none`를 공통 기준으로 사용
- `tests/test_encoding_hygiene.py`는 repo tracked 파일만 검사하고, BOM이 허용되는 `.pytest_tmp` workspace temp 산출물은 제외한다
- `.Codex/`는 로컬 Codex scratch/worktree 전용 경로로 `.gitignore`와 `pytest.ini norecursedirs`에 포함해 테스트 수집과 publish scope에서 제외한다
- Windows PowerShell 5.x 콘솔에서는 UTF-8 without BOM이 깨져 보일 수 있으나 파일 자체는 UTF-8 유지

### 8.6 저장소 기준 파일
- `pyrightconfig.json`: 저장소 공통 타입 체크 기준
- `.vscode/settings.json`: 워크스페이스 Pylance/UTF-8 설정
- `.editorconfig`, `.gitattributes`: 텍스트 파일 인코딩/라인엔딩 기준
- `typings/`: 글로벌 인터프리터 편차를 흡수하는 로컬 PySide6/selenium/pytest stub
- `pytest.ini`: 워크스페이스 내부 basetemp(`.pytest_tmp`) 강제
- `requirements-dev.txt`: 개발/검증 및 optional export 의존성 기준선
- `ui/main_window_types.py`: 분할된 `MainWindow` mixin의 공통 `self` 타입 계약(`MainWindowHost`)
- `tests/test_encoding_hygiene.py`: UTF-8 without BOM, U+FFFD 금지, 핵심 한글 문자열 round-trip 검증
- `tests/test_hwpx_export.py`: HWPX 패키지 구조, preview 텍스트, XML escape/줄바꿈 회귀 검증
- `tests/test_pyright_regression.py`: 워크스페이스 전체 `pyright --outputjson` 결과가 `0 errors`인지 회귀 검증
- `tests/test_pyright_suppression_policy.py`: 파일 단위 pyright directive 금지 정책 검증
- `tests/test_url_policy.py`: URL policy/default URL/history sanitize 회귀 검증

## 9. 성능 최적화 (v16.8)

### 9.1 정규식 캐싱
- `Config.RE_YEAR`, `RE_ZERO_WIDTH`, `RE_MULTI_SPACE`: 사전 컴파일된 패턴
- `_clean_text()`, `_extraction_worker()`에서 사용

### 9.2 QTextCharFormat 캐싱
- `_highlight_fmt`, `_normal_fmt`: 키워드 하이라이트용
- `_timestamp_fmt`, `_preview_fmt`: 렌더링용

### 9.3 통계 캐싱
- `_cached_total_chars`, `_cached_total_words`: 누적 통계
- `SubtitleEntry.char_count`, `word_count`: 캐시 프로퍼티
- `_update_stats()`에서 캐시된 값 사용

## 10. 향후 개선 가능 영역

1. **모듈 분리**: core/, ui/ 분리 완료 (필요 시 utils/ 추가)
2. **검증 범위 확장**: `pytest` 회귀 시나리오와 UI/패키징 smoke test를 계속 보강
3. **타입 품질 유지**: 새 코드 추가 시 `pyright 0 errors` 기준 유지
4. **다국어 지원**: i18n 프레임워크 도입
5. ~~설정 UI~~: 메뉴에서 대부분 설정 가능
6. **PyInstaller 패키징**: 릴리스 전 `pyinstaller --clean subtitle_extractor.spec` clean build와 frozen 실행 smoke 확인
   - 생성된 EXE는 기본 `--smoke` exit code 0을 확인하고, 필요 시 `--smoke-instantiate-window`로 `MainWindow()` 생성 smoke를 추가한다. EXE 옆 `portable.flag` 생성 후 `--smoke-storage-preflight` exit code 0을 확인한다.

## 10-1. v16.12.1 안정화 패치 (2026-02-25)

- **짧은 발화 게이트 보강**: 한글/영문 포함 1~2글자 발화를 수집하고, 기호-only/숫자-only 노이즈를 차단한다.
- **세션 내결함성 강화**: 세션 로드/DB 히스토리 로드/병합에서 손상 항목만 건너뛰고 유효 항목을 유지한다.
- **로그 경로 일관화**: `core/logging_utils.py`가 `Config.LOG_DIR`를 사용하도록 통일했다.

## 10-2. 2026-08-11 기능 감사 개선 계약

- **revision 저장**: 모든 세션 mutation은 `_session_revision`을 증가시킨다. undo 복원은 스냅샷 시점의 clean 상태를 그 사이 저장이 없었을 때만 되살리고, 저장이 있었으면 dirty로 둔다. 비동기 저장 완료는 시작 revision과 현재 revision이 같을 때만 dirty를 해제하며, 다르면 후속 종료/로드 action을 자동 실행하지 않는다.
- **DB 저장 멱등성**: JSON snapshot header의 `save_operation_id`를 SQLite에도 전달한다. 동일 operation 재시도는 같은 DB 세션을 반환하며 persistence save는 임의 timeout으로 성공/실패를 오판하지 않는다.
- **resource budget**: 일반 JSON, runtime manifest/segment/tail, salvage, DB hydrate는 `core/resource_budget.py`의 byte/entry 한도를 공유한다. DB row는 `fetchmany()` 기반으로 progress/cancel을 지원한다.
- **입력·Windows 계약**: 저장 중복 가드는 Windows case-insensitive canonical path key를 사용한다. 시작 URL/프리셋/히스토리는 HTTP/HTTPS와 각 기본 포트를 허용하고, 허용 player path·token·전체 길이를 검사한다. 업데이트 artifact URL은 HTTPS만 허용한다. history/preset/live payload도 크기를 제한한다.
- **preview 복구·진단**: worker sequence gap 발생 시 최신 full DOM snapshot을 적용한다. drop/gap/salvage/reconnect 진단은 `CaptureQualityState`로 JSON/runtime/DB에 보존한다.
- **복구 UX**: 자동 복구는 단일 최신 파일을 강제하지 않고 유효 후보를 정렬해 사용자 선택을 받는다. 취소와 로드 실패는 현재 세션을 변경하지 않는다.
- **업데이트 신뢰 경계**: 개발 실행은 자동 설치를 금지한다. 배포 빌드는 내장 공개키로 Ed25519 manifest 서명, HTTPS, 만료, version, artifact size/SHA-256을 검증하고 검증 후 사용자 승인을 다시 받은 다음 helper가 EXE를 교체한다. 새 EXE `--smoke` 실패 시 백업을 복원하고 다음 시작에서 결과를 알린다.
- **배포 서명**: `scripts/sign_release.ps1`은 인증서 지문만 입력받고 개인 키는 Windows 인증서 저장소에 둔다. `run_release_verification.py --sign-thumbprint ...`로 빌드 후 서명·검증한다.
- **명시적 제외 범위**: 자막/DB 암호화, 보존 기간 정책, 일괄 삭제 기능은 이번 구현 범위가 아니다.

회귀 파일: `test_session_revision.py`, `test_database_save_idempotency.py`, `test_resource_budget.py`, `test_runtime_resource_limits.py`, `test_database_stream_load.py`, `test_url_policy.py`, `test_preview_gap_recovery.py`, `test_capture_quality.py`, `test_recovery_candidates.py`, `test_update_manifest.py`, `test_update_installer.py`.

## 11. 자막 수집 알고리즘

> [!IMPORTANT]
> 글로벌 히스토리 Suffix 매칭의 **핵심 의미론**은 수많은 시행착오 끝에 완성되었습니다.
> 수정 시 `PIPELINE_LOCK.md`의 §2 수정 이력에 반드시 기록하세요.

### 핵심 개념: 글로벌 히스토리 + Suffix 매칭

```python
# 상태 변수
self._confirmed_compact = ""   # 확정된 모든 텍스트 (공백 제거)
self._trailing_suffix = ""     # 마지막 50자

# 처리 흐름
def _process_raw_text(self, raw):
    raw_compact = compact(raw)

    # suffix가 raw에 있으면 그 이후만 추출 (rfind: 마지막 위치 기준)
    pos = raw_compact.rfind(self._trailing_suffix)
    if pos >= 0:
        new_part = raw[pos + len(suffix):]

    # 새 내용을 히스토리에 추가
    self._confirmed_compact += new_part
    self._confirmed_compact = self._confirmed_compact[-Config.CONFIRMED_COMPACT_MAX_LEN:]
    self._trailing_suffix = self._confirmed_compact[-50:]

    # 자막에 추가
    add_to_subtitles(new_part)
```

### v16.12 코어 개선
- **`rfind()` 전환**: suffix가 raw에 여러 번 나타날 때 마지막 위치 기준 추출 (과잉 추출 방지)
- **소프트 리셋 `_soft_resync()`**: desync 시 전체 리셋 대신 최근 5개 자막에서 히스토리 재구성 (대량 중복 방지)
- **MutationObserver 하이브리드**: `_inject_mutation_observer`로 이벤트 기반 캡처 우선, 타겟 미탐색 시 폴링 브리지 fallback 유지

### v16.13 운영 안정화
- **keepalive 메시지 실발행**: 동일 자막 구간의 end_time 갱신 누락 방지
- **짧은 발화 정책 개선**: `is_meaningful_subtitle_text` 기반 의미 텍스트 허용
- **저장 안전성 강화**: `atomic_write_text` + 저장 스레드 종료 대기

### 운영 고정 규칙
- `_process_raw_text`, `_extract_new_part`의 핵심 의미론(글로벌 히스토리 + suffix)은 유지한다.
- `_confirmed_compact`는 상한(`Config.CONFIRMED_COMPACT_MAX_LEN`) 내에서 tail 유지 정책을 따른다.
- 코어 수정 시 `PIPELINE_LOCK.md` §2를 함께 갱신한다.
- 반복/누락 이슈 대응은 아래 레이어에서 우선 수행한다.
  1. Worker 입력 정규화 및 compact 기준 전송 억제
  2. 셀렉터 우선순위/프레임 탐색 경로
  3. `_prepare_preview_raw`의 게이트 임계값/재동기화 정책
  4. `_extract_stream_delta`, `_slice_incremental_part` fallback 조건
  5. `_drain_pending_previews`의 종료 직전 강제 플러시
- 로그 키워드(`preview suffix desync reset`, `소프트 리셋: suffix=`, `MutationObserver 주입 성공`, `MutationObserver 폴링 브리지 활성화`)를 기준으로 동작을 확인한다.

### 과거 시도 및 실패 기록 (참고용)
| 접근법 | 실패 이유 |
|--------|-----------|
| 앵커 기반 | 확정 전까지 앵커가 없어 모든 raw가 delta로 처리됨 |
| 버퍼 비교 (startswith) | 공백/줄바꿈 차이로 매칭 실패 |
| 문장 해시 | 문장이 섞여 들어오면 다른 해시가 됨 |

---

*이 문서는 AI 에이전트의 코드 이해를 돕기 위한 것입니다. 새 세션에서도 이 파일을 참조하면 프로젝트 맥락을 빠르게 파악할 수 있습니다.*

---

## 공통 작업 규칙

이 저장소의 개발 작업에서는 다음 규칙을 따른다.

1. 적용되는 AGENTS.md(단일 원본) 및 README.md, 관련 설계·빌드 문서와 설정을 읽고 프로젝트 목적과 현재 상태를 파악한다. CLAUDE.md·GEMINI.md는 AGENTS.md를 가리키는 포인터다. 문서가 실제 코드와 충돌하면 코드·설정의 근거를 확인하고 불일치를 기록한다.
2. CodeGraph MCP가 사용 가능하고 인덱스가 최신이면 구조/호출 관계/영향 범위 분석에 우선 사용한다. 실제 소스·테스트로 교차 검증하고, 미설치·미지원·오래된 인덱스이면 일반 검색과 직접 열람으로 대체한다.
3. 기존 사용자 변경사항과 정상 동작하는 기능을 보존한다. 변경 전 git status와 diff를 확인하고, 큰 변경은 사용자 변경을 덮어쓰지 않는 복구 지점과 단계별 계획을 마련한다.
4. 실제 코드 근거를 바탕으로 판단하며, 확인된 사실과 추정을 구분한다. 범위 밖의 기능 변경, 불필요한 리팩토링, 무분별한 의존성 추가는 피하고 작업 목적에 맞는 최소 충분한 변경을 한다.
5. 구현 요청이라면 계획에서 멈추지 말고 가능한 범위의 구현과 회귀 테스트, 정적 검사, 필요 시 빌드까지 진행한다. 분석 전용 요청이라면 제품 코드를 변경하지 않는다.
6. 테스트 결과를 통과시키기 위해 검증을 삭제하거나 오류를 숨기지 않는다. 실패 원인을 분석하고, 기존 실패와 변경으로 새로 발생한 실패를 구분한다. 실행하지 못한 검증은 이유와 함께 남긴다.
7. 기존 API, 사용자 데이터, 환경 설정 및 플랫폼 호환성을 보존한다. 비밀정보·개인정보를 로그·문서·커밋에 노출하지 말고, 외부 서비스와 운영 데이터에 부작용을 일으키는 테스트는 피한다.
8. 커밋·푸시·릴리즈·외부 배포는 명시된 범위에서만 수행한다. 기록 재작성, 강제 푸시, 원격 브랜치·태그·릴리즈 삭제, 사용자 데이터 삭제는 대상과 영향을 제시하고 승인받은 뒤 진행한다.
9. 작업 완료 후 실제 변경사항, 검증 명령과 결과, 제한사항, 남은 문제를 간결하게 보고한다. 필요한 문서와 인수인계 정보도 현재 상태에 맞게 업데이트한다.
