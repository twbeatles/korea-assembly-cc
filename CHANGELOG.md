# 변경 이력 (Changelog)

이 파일이 버전별 변경 메모의 단일 원본이다. `AGENTS.md` §6은 최신 항목 요약만 두고, `README.md` 변경 이력은 최신 항목 + 이 파일 링크만 둔다. `README.md` 첫 줄 버전이 `Config.VERSION`의 원천이다.

## 미배포
- **버그** 자막 화면이 잠깐 비었다가 같은 줄이 다시 나타나면 같은 문장이 한 번 더 저장되던 문제를 고쳤다. Chrome 확장과 같은 규칙이며 버전은 올리지 않았다.

## v16.16.1 (2026-12-28) — PROJECT_AUDIT(2026-12-28) 후속
- **ISSUE-001·002** 큐 콜백 안에서 모달을 열지 않는다. `_handle_message`의 결과·실패·업데이트 분기와 `_handle_db_task_result`·`_handle_db_task_error`를 `QTimer.singleShot(0, …)`(`_defer_after_queue_drain`)으로 넘긴다. 직접 호출한 기존 테스트는 동기로 그대로 동작한다. DB 다이얼로그는 작업 중에도 닫기 버튼을 쓸 수 있다
- **ISSUE-002 보완** 큐 포화로 병합된 스트림 메시지도 `queue_drops` 품질 기록에 남긴다. **ISSUE-004** 백그라운드 스레드의 포화 안내는 Qt 위젯을 직접 건드리지 않고 control 큐(`queue_backpressure_notice`)로 넘겨 GUI 스레드에서 표시한다
- **ISSUE-003** 증분 렌더에서 마지막 줄 수정+새 줄 추가가 한 번에 오면 직전 마지막 항목부터 다시 그린다. **H-2** 렌더 패치 위치를 UTF-16 단위로 계산한다
- **ISSUE-005** 문장 정리 분할이 원본 구간을 문장 길이 비율로 나눠 각 조각에 시작·끝 시각을 준다(SRT/VTT 겹침 해소)
- **ISSUE-006** 파일 → 종료(Ctrl+Q)를 트레이 완전 종료와 같은 경로에 연결한다. **ISSUE-007** 자막 삭제 뒤 검색 상태·카운트를 비운다. **ISSUE-008** URL 태그 인자 기본값을 `None`으로 바꿔 빈 문자열(삭제)과 지정 안 함을 구분한다(태그 없는 시작·불러오기는 기존 태그 유지). **ISSUE-009** DB 검색 날짜를 해석한 날짜로 비교하고 `YYYY-MM-DD`로 통일해 DB에 넘긴다(`2026-9-1` 허용)
- **공백** 프리셋 가져오기가 앱 저장본의 `presets` 키를 읽고, 같은 이름 덮어쓰기 전에 한 번만 확인한다. 세션 버전 확인 창은 major.minor가 같으면 패치 차이에 뜨지 않는다
- **H-1** 확인 결과 코드 동작이 감사 가설과 일치한다(저장된 `presets` 스냅샷이 기본값을 덮는다). 파일 형식을 바꾸지 않았으므로 기존 파일과 호환된다
- **회귀**: `tests/test_audit_followup_20261228.py` 16건(모달 연기·스레드·렌더·시각·날짜·태그·종료·프리셋·버전·닫기). 기존 `test_reflow.py`의 None 시각 기대값과 `test_feature_plan_20260325.py` 프리셋 round-trip을 새 계약에 맞게 갱신하고, 큐 timing이 바뀐 HWP 실패·세션 로드 취소 테스트에 이벤트 펌프를 추가했다. 전체 pytest 939 passed·22 skipped, pyright 0 errors, release verification(offline) 통과

## v16.16.0 (2026-12-23) — UI/UX 전면 점검
상세 점검 결과와 화면 규칙은 [`docs/UI_UX_PLAN_20261223.md`](docs/UI_UX_PLAN_20261223.md)를 본다.
- **버그** 저장된 자막 검색이 조건 입력 뒤 예외로 끝나던 문제, 글자 크기 설정이 적용되지 않던 문제, 기본 창 크기에서 입력칸이 눌려 사라지던 문제, 검색을 다시 열면 결과가 없던 문제를 고쳤다.
- **화면** 중계 줄 → 도구 줄 → 설정 패널 → 자막 본문 → 상태 표시줄로 다시 배치했다. 필요한 높이 915px → 589px, 최소 창 1100×750 → 880×600.
- **수집 중** 설정 패널만 접고 저장·검색 버튼은 그대로 둔다. 끝나면 사용자가 정한 상태로 되돌린다. `F11` 자막만 보기를 추가했다("상단 접기" 대체).
- **읽기** 줄 길이 상한(약 56자)과 줄·문단 간격, 빈 화면 안내, 수집 중 "인식 중" 칸 유지.
- **다이얼로그** 날짜 오류를 창 안에서 안내, 생중계 목록 새로고침 때 선택 유지, 도움말 스크롤 창, Qt 표준 버튼 한국어.
- **구성** `ui/icons.py`(선 아이콘), `ui/qt_translation.py`, `assets/ui`(체크·화살표, `scripts/build_ui_assets.py`로 생성, spec datas 포함). `CollapsibleGroupBox`와 `_toggle_theme_from_button`은 쓰는 곳이 없어 제거했다.
- **글자 크기** 기본값 14pt → 12pt. 저장 키를 `caption_font_size`로 바꿨다. 이전 `font_size` 값은 화면에 반영되지 않던 값이라 읽지 않는다.
- **설정 키 추가** `caption_font_size`, `settings_panel_visible`, `stats_panel_visible`.
- **회귀**: `tests/test_ui_ux_refresh_20261223.py`. 전체 pytest 통과, pyright 0 errors. 실제 중계 수집은 실행하지 않았다.

## v16.15.4 (2026-12-22) — PROJECT_AUDIT(2026-12-22) 후속
- **ISSUE-001** 중지 신호(`stop_event`)를 run마다 새로 만들고 worker 스레드에 묶는다. Chrome 시작 중에 중지하고 다시 시작해도 이전 worker가 되살아나지 않는다. 중지된 worker의 driver는 등록하지 않고 바로 정리한다(`_register_worker_driver`). 이전 Chrome 정리가 남아 있으면 안내한다(G-3).
- **ISSUE-002** 페이지 이동의 일시적 네트워크 오류(DNS·연결 거부·시간 초과 등)와 renderer 시간 초과를 재시도한다(`_navigate_driver`). 인증서 오류와 잘못된 요청은 재시도하지 않는다.
- **ISSUE-003** 종료 의사를 1회성 `_quit_requested`로 구분한다. 트레이 옵션을 켠 채 "저장 후 종료"를 골라도 앱이 끝나고, 취소해도 트레이 설정이 바뀌지 않는다.
- **ISSUE-004** 저장 확인 창과 DB 병합 안내가 파일로 옮겨진 자막까지 포함한 전체 수를 표시한다.
- **ISSUE-005** HWP 저장 재시도는 수집 중지가 아니라 앱 종료일 때만 그만둔다.
- **G-1** 10분(`Config.CAPTION_IDLE_NOTICE_SECONDS`) 동안 새 자막이 없으면 생중계 목록으로 방송 상태를 확인해 알린다. 자동으로 중지하지 않는다.
- **H-1** 재연결 뒤 같은 행 번호에 다른 문장이 오면 기존 자막을 덮어쓰지 않고 새 발언으로 저장한다. 재연결 뒤 첫 행 묶음은 전체 히스토리와 비교해 중복을 막는다.
- **H-2** 복구 후보 탐색이 한도를 넘으면 전체 실패 대신 최근 후보 일부를 보여 주고 알린다.
- **H-3** DB 세션 자막을 읽을 때 묶음마다 잠금을 푼다. 읽는 도중 세션이 삭제되면 일부만 돌려주지 않고 실패한다.
- **수집** 인식 중인 자막 줄이 있으면 container fallback을 최대 60초 미루어, 시작 직후 미완성 문장이 저장되지 않게 한다(`75958c5`, Chrome 정합).
- **회귀**: `tests/test_audit_followup_20261222.py` 30건. 전체 pytest 923 passed·2 skipped·1 xfailed, pyright 0 errors.
- **의존성** PySide6 6.12.1, selenium 4.55.0, pytest 9.2.0, cryptography 51.0.1(ARM64는 46.0.3 유지).

## v16.15.3 (2026-12-14) — PROJECT_AUDIT(2026-12-14) 후속
- **ISSUE-001** undo 스냅샷에 저장 기준 revision(`saved_revision`)을 기록하고, 스냅샷 이후 저장이 있었으면 복원 후 dirty로 둔다. 저장 후 되돌린 내용이 저장 확인 없이 버려지던 경로를 막는다.
- **ISSUE-002** worker 자체 종료(`error`·`finished`·`subtitle_not_found`)에서도 E-4 자동 저장을 모달보다 먼저 호출한다(`_auto_save_after_terminal_capture`, 기존 가드 재사용, 중지 중 메시지는 제외).
- **ISSUE-003** DB 히스토리·검색 결과의 `created_at`(UTC)을 KST로 표시한다(`format_db_timestamp_kst`, 저장 형식은 UTC 유지).
- **ISSUE-004** 자동 저장 보존 정리를 `session_save_done` 성공 뒤로 옮기고, 사용자가 직접 저장한 경로는 원장에서 뺀다.
- **ISSUE-005** portable INI에서 따옴표 없이 쓴 키워드 값(Qt가 list로 반환)을 문자열로 정규화해 시작 실패를 막는다.
- **CI** `site-drift.yml` 정기 실행(schedule)을 제거하고 업무시간 수동 실행(`workflow_dispatch`)만 남긴다. 중계가 없는 시간대의 오탐 실패 방지.
- **회귀**: `tests/test_audit_followup_20261214.py` 14건.
- **테스트 hang 수정**: 공용 real-Qt fixture(`qt_window`)에서 E-4 자동 저장을 끈다(전용 테스트가 커버). 종료 분기 자동 저장이 시작한 뒤 teardown `close()`가 낡은 revision의 `session_save_done`을 처리해 dirty를 되살려 종료 확인 모달에서 영원히 멈추던 문제를 해소한다. 전체 pytest 868 passed·22 skipped(29.39s).

## v16.15.2 (2026-12-13) — 핸드오프 잔여 정리 (B-1·P-1~P-3·A-1~A-3)
- **B-1** 자동 저장 원장 경로가 `SESSION_DIR` 호출 시점 계산(`_auto_save_ledger_path`)으로 저장소 재지정·테스트 격리를 따라간다. `Config.AUTO_SAVE_LEDGER_FILE`은 하위 호환용으로 유지.
- **P-2** `slice_from_compact_index` 하이브리드: 앞쪽 인덱스는 기존 루프, 뒤쪽(증분 추출 분포)은 C 속도 정규식+끝에서 세기. 1만 건 동등성 회귀(`tests/test_text_utils_slice_equivalence.py`).
- **P-1** 행 확정마다 50KB 히스토리 중복 압축 해소: `_extract_from_compact_history` 내부 함수 분리, `commit_live_row`는 baseline 1회 압축+`_histories_are_compact`로 재압축 생략. 구 구현 대비 102,114건 차등 불일치 0건, 연산량 회귀(`tests/test_incremental_compact_budget.py`). STRUCTURE_PERF_AUDIT ISSUE-S01 해소.
- **P-3** 철회 포트 잔재 정리: spec 번들 목록·SHA256SUMS·주 차등 코퍼스에서 제외하고 보관 `.pyd` 직접 import 비교 테스트(`strict xfail`)로 착시를 해소. R-1 재포트 시 복구.
- **A-1** `ui/` 파사드 11곳 `__all__` 확립 + 계약 테스트. **A-2** x64 Rust 단가 보고 CI 편입(`scripts/measure_rust_unit_cost.py`). **A-3** 렌더 측정 스크립트(`scripts/measure_render_cost.py`).
- pytest 스텁(`typings/pytest`)에 실제 API(`xfail` 마크, `skip`의 `NoReturn`)를 보정.
- **회귀**: 신규 테스트 8건 포함 전체 pytest 853 passed·22 skipped + pyright 0 errors.

## v16.15.1 (2026-12-13) — PROJECT_AUDIT 후속 8건
- 알림 이력이 archive 소속 엔트리로 이동하고 실패 시 인라인 검색으로 대체된다.
- 세션 교체·병합·hydrate·리플로우에서 적중 이력이 초기화되고 undo 복원은 유지된다.
- DB 검색 위원회 목록이 백그라운드 캐시로 채워져 대용량 저장 중에도 UI가 멈추지 않는다.
- 자동 저장본 JSON은 최근 30개만 유지되고(DB 행 유지) 파일명은 스마트 파일명을 쓴다.
- 자동 저장 완료 상태에 중지 요약이 함께 남고 수동 저장 문구는 그대로다.
- DB 날짜 필터가 KST 하루 단위로 동작한다(UTC 환산).
- 사이트 드리프트와 live smoke가 별도 job으로 실행된다.

## v16.15.0 (2026-12-12) — PROJECT_ENHANCEMENT_PLAN Phase 1+2
- **E-1** 트레이·최소화 알림: 창이 숨겨졌거나 최소화되면 트레이 풍선(키워드별 30초 쿨다운), 활성 창이 아니면 작업 표시줄 깜빡임. 트레이 풍선 클릭 시 창 복원.
- **E-2** DB 검색 스니펫: 일치 위치 중심 앞뒤 40자 + `…`, 전체 텍스트는 항목 툴팁. `latest_only=True` 기본값으로 계보별 최신 저장본만 검색.
- **E-3** 알림 적중 이력: 상태바 `🔔 n` 칩 + 이력 다이얼로그 + 해당 자막으로 이동. 세션 교체·삭제 시 초기화, 저장 계약에 포함하지 않음.
- **E-4** 수집 종료 시 세션 자동 저장(기본 ON, 보기 메뉴 토글, 앱 종료 중 제외, dirty일 때만 run당 1회).
- **E-5** DB 검색 조건: 위원회 콤보·기간(YYYY-MM-DD)·이전 저장본 포함 체크. `committee_name`·`date_from`·`date_to` additive 인자.
- **N-3** CSV 내보내기(파일 메뉴, `utf-8-sig`, `= + - @` 시작 셀 `'` 방어, 문단화 미적용 원자료 형식).
- **M-1** 주 1회 사이트 드리프트 워크플로(`.github/workflows/site-drift.yml`), **M-2** 파이프라인 타이밍 CI 게이트(`measure_pipeline_timing.py --check`).
- **M-3** AI 컨텍스트 단일화: `AGENTS.md`를 원본으로, `CLAUDE.md`·`GEMINI.md`는 포인터로 축소, 버전별 메모는 이 파일로 이전.
- **회귀**: `tests/test_enhancement_phase12.py` 신규, 전체 pytest + pyright 0 errors.

## v16.14.20 ~ v16.6 변경 메모 (2026-12-12에 AGENTS.md 항목 6에서 이전)

### 감사 후속 구조·릴리스 정리 (v16.14.20, 2026-12-05)
- **구조**: 분할 잔재 import 정리(`database_impl` 5종·파사드·core, `__all__`은 `core/utils.py`·`database.py`에 명시), 큐 테스트 하네스 통합, `RUST_FUNCTIONS` 단일 상수원, workload 경로·spacing 정리. 과삭제 2건은 전체 스위트가 포착·복구(§4.5 체크리스트에 원칙 기록).
- **차등이 포착한 포트 결함 철회**: x64 CI에서 `extract_incremental_text_from_history` 발산 10건(`\x1c-\x1f`) 확인, 스왑 철회·Python 고정. `get_word_diff`·`flatten_subtitle_text` 2종은 일치 확인 후 유지(상세 `docs/RUST_PORT_PLAN.md` §0). 릴리스 게이트는 활성 2종만 요구.
- **릴리스 게이트**: frozen smoke `rust_ports` 전 true 강제(`release.yml`, x64), `run_release_verification.py --require-rust-ports`, spec `.pyd` 부재 경고, 해시 manifest(`.fast/lib/SHA256SUMS.txt`).
- **회귀**: `tests/test_rust_python_parity.py`, `tests/test_queue_saturation_recovery.py`, `tests/test_long_session_lifecycle.py`, `tests/test_live_list_contract.py` 등. 전체 812 passed / 21 skipped, pyright 0 errors.

### 자막 파이프라인 Rust 포트 3종 (v16.14.19, 2026-12-02)
- **대상**: `get_word_diff`, `flatten_subtitle_text`(둘 다 `core/text_utils.py`), `extract_incremental_text_from_history`(`core/subtitle_pipeline_impl/incremental.py`). `abi3-py310` `.pyd` 3종을 `.fast/lib/`에 커밋하고 모듈 하단 fast-anything 스왑 블록이 로드한다. 로드 실패(`ImportError`)·`FAST_ANYTHING_DISABLE=1`이면 원래 Python 구현이 그대로 동작한다. 의미론 변경 없음이 전제이며, 상세 범위·주의사항(공백 집합·UTF-8 스칼라 기준)은 `docs/RUST_PORT_PLAN.md`, 절차·핸드오프는 `docs/AGENT_HANDOVER_RUST_PORT.md`를 따른다.
- **아키텍처 한계**: `.pyd`는 x64 전용이라 ARM64 Python에서는 로드되지 않고 조용히 폴백한다. 릴리스 게이트는 frozen smoke JSON의 `rust_ports` 3종 전 true를 강제한다(`release.yml`, x64 기준). `run_release_verification.py --require-rust-ports`로 같은 검사를 로컬에서 수행한다. ARM64 릴리스를 만들 때는 이 조건을 분리해야 한다.
- **동등성 회귀**: `tests/test_rust_python_parity.py`가 두 구현(자식 프로세스 ×2, Rust 시도/강제 Python)에 같은 결정적 코퍼스를 넣어 바이트 동일 출력을 요구한다. Rust 미지원 환경에서는 skip하고 폴백 정상성은 parity 테스트가 커버한다. smoke `rust_ports` 키 계약도 같은 파일에서 검증한다.
- **빌드**: `subtitle_extractor.spec`이 `.pyd` 3종을 목적 경로 `.fast/lib/`으로 수집하고, 파일이 없으면 빌드 로그에 경고를 남긴다. UPX 제외 목록에 3종 basename이 포함된다.
- **회귀**: `tests/test_rust_python_parity.py`, `tests/test_build_spec_contract.py`(수집·경고 계약), `tests/test_release_workflow.py`(게이트 계약), `tests/test_release_verification_script.py`(`--require-rust-ports` 전달·판정).

### PROJECT_AUDIT 후속: 손상 archive 격리·진단 카운터·읽기 경로 분리 (v16.14.18, 2026-11-29)
- **손상 segment 격리**: 렌더·검색 경로가 manifest에 적힌 파일이 없어도 예외로 멈추지 않고 건너뛴다(경고 1회 + `runtime_segment_skips`). 내보내기·세션 저장·hydrate는 원본 보존과 함께 실패를 알린다.
- **진단 카운터**: `stable_row_pending_fallback_drops`(stable 수신 시 대기 후보 존재), `oversized_raw_inputs`(4KB 초과 원본). 실사이트 빈도 측정용.
- **읽기 경로 분리**: `core/runtime_window.py` 신설. locator·창 구간·슬라이스·경로·세션 순회를 순수 함수로 옮기고 mixin은 상태·캐시·I/O만 담당(메서드명·시그니처 유지).
- **측정 스크립트**: `scripts/measure_pipeline_timing.py`에 `--live-url/--live-seconds` 실측 모드 추가(URL 정책 검증·임시 저장소 격리·bounded 종료).
- **회귀**: `tests/test_audit_followup_20261129.py`, `tests/test_runtime_segment_policy.py`, `tests/test_runtime_window.py`. 전체 790 passed / 20 skipped, pyright 0 errors.

### PROJECT_AUDIT 후속: fallback commit 게이트·내보내기·업데이트 정리 (v16.14.17, 2026-11-16)
- **reset 직전 유실 수정**: `subtitle_reset` 수신 즉시(그리고 reset 적용 직전) 대기 중인 fallback 후보를 commit 한다(`Config.COMMIT_PENDING_FALLBACK_ON_RESET`, parity `commitPendingFallbackOnReset`). 화면 clear 직전 400ms 안에 갱신된 마지막 어절이 후보째 버려지던 문제.
- **최대 대기 상한**: raw 가 계속 바뀌어도 첫 미확정 관측(`pending_since_at`)부터 `FALLBACK_COMMIT_MAX_WAIT_MS=2000` 이 지나면 commit 한다. 판정은 순수 함수 `core/fallback_commit.decide_fallback_commit` 이고 Chrome `fallback-commit-gate.ts` 와 `parity/pipeline-vectors.json` `fallbackCommitGate` 벡터로 함께 검증한다. Chrome 확장도 같은 결함이 있어 같이 고쳤다.
- **진단**: `CaptureQualityState` 에 `fallback_reset_flushes`, `fallback_max_wait_commits` 카운터 추가(JSON/runtime/DB `capture_quality` 로 보존).
- **시간 역순 내보내기**: `timestamp_blocks.starts_new_block` 은 시각 역행도 새 블록으로 본다. SRT/VTT 는 `core.export_text.RelativeCueTimeline` 으로 큐 시작이 단조 증가하도록 배치한다(역행 큐는 직전 큐 끝에 이어 붙임).
- **업데이트 정리**: 다음 시작 시 `cleanup_update_helper_copies` 가 staging 의 `update-helper-*.exe` 와 설치 폴더의 `.update-apply-*.exe` 를 지운다(frozen 실행만).
- **동일성 차등 검증**: `scripts/parity_differential.py` 가 같은 무작위 입력을 데스크톱·Chrome 구현에 넣어 10개 함수 결과를 비교한다(Chrome 쪽 `tests/parity-differential.test.ts`, 환경 변수 없으면 no-op). 첫 실행에서 찾은 공백 문자 집합 차이(Python 은 U+001C–U+001F·U+0085 를 공백으로, JS 는 U+FEFF 를 trim)를 합집합으로 통일해 계약 `capture-contract.json` `whitespace` 에 고정했다. 데스크톱은 `text_utils.strip_subtitle_whitespace` 계열을 결합·fallback 게이트에 쓴다. 시드 3개 약 12만 건 일치. `check_before_push.py --with-parity-differential` 로도 실행한다.
- **빌드·릴리스 (상세 `docs/BUILD_TROUBLESHOOTING.md`)**: 로컬 3.15 빌드 EXE가 `DLL load failed while importing _rust` 로 죽던 원인은 PATH 의 `C:/Python314/python3t.dll`(3.14t) 번들이었다. spec 은 빌드 인터프리터의 python3t.dll(`abi3t-compat` 또는 prefix 루트)로 교체하고 다른 free-threaded 런타임(`python3XXt.dll`)을 빼며, 사본이 없으면 빌드를 실패시킨다. UPX 는 `_rust.pyd`·Python/VC 런타임을 제외한다. `release.yml` 은 Python 3.15 로 빌드하고, GUI EXE 를 `&` 로 실행해 종료를 기다리지 않던 smoke 게이트를 `Start-Process -Wait` + JSON `ok` 판정으로 고쳤다.
- **회귀**: `tests/test_project_audit_20261116.py`, `tests/test_parity_contract.py`, `tests/test_build_spec_contract.py`, `tests/test_release_workflow.py`, Chrome `tests/fallback-commit-reset.test.ts`

### Chrome 확장 수집 알고리즘 정합 2차 + 공유 계약 `parity/` (2026-10-22)
- **연결 방식**: 코드 공유 없이 `parity/capture-contract.json`(사이트·DOM·상수·의도적 차이)과 `parity/pipeline-vectors.json`(순수 함수 벡터)을 Chrome 확장 저장소와 같은 내용으로 둔다. `tests/test_parity_contract.py` 가 구현을 대조하고, `python scripts/check_parity_sync.py`(pre-push `check_before_push.py` 포함, 형제 저장소 없으면 skip)가 사본 일치를 검사한다. 수집 의미론을 바꾸면 `parity/` 를 먼저 고치고 양쪽을 맞춘 뒤 `--write` 로 복사한다.
- **데이터 손실 수정**: `clean_text_display`/`clean_text` 가 `\d{4}년`(예: `2026년`)을 자막 본문에서 지우던 `RE_YEAR` 적용을 제거했다. `Config.RE_YEAR` 상수는 호환용으로 남는다.
- **placeholder 차단**: 사이트 `#viewSubtit > #smiLoading .loadingmsg` 의 `로딩중..`/`Loading...` 은 `is_meaningful_subtitle_text` 에서 거부된다.
- **병합/keepalive 정책**: `core/subtitle_pipeline_impl/entry_policy.py` 가 확장 `entry-policy.ts` 와 같은 규칙을 가진다(알려진 channel 만 화자 경계, structured/화자 entry 뒤 fallback 은 새 entry, fallback gap ×0.4, 새 entry `speaker_changed`, keepalive 접미 규칙).
- **probe/파이프라인**: 미확정 판정에 배경 이미지·텍스트 노드 우선 96개 샘플, container 차단 확장 + 연속 6회 허용, 내부 raw 4KB tail(본회의 전체)·UI preview 400자, 기본 셀렉터 순서 확장과 동일. stable key row 만 commit 하고 unstable/container fallback 은 같은 raw 2회 또는 400ms 안정 관측 뒤 commit 한다(일반 자막 `p.smi_word` 는 stable key 가 없음).
- **문서**: `docs/CHROME_EXTENSION_PARITY.md` §4.1, `PIPELINE_LOCK.md` §2.1/§7, 확장 저장소 `DESKTOP_PARITY.md`.

### 업데이터 rename 스왑 교체 (v16.14.15, 2026-10-21)
- **교체**: 실행 중 exe 덮어쓰기(WinError 5) 대신 설치본→백업 rename 후 staging된 새 파일을 빈 목표 경로로 이동. 첫 이동 실패 시 설치본 유지, 낡은 백업 덮어쓰기, 두 이동 사이 중단 시 다음 실행에서 백업 복원.
- **클린 환경**: helper·재시작·`--smoke` 자식은 `_MEIPASS2`·`_PYI_*` 제거 + `*_ORIG` 라이브러리 경로 원복 환경으로 실행(`sanitized_frozen_child_env`). 성공 시 설치된 버전 자동 재시작(`--no-relaunch` 제외).
- **회귀**: `tests/test_update_installer.py`(잠금 시뮬레이션·중단 복구·클린 환경), `tests/test_apply_update_script.py`(재시작·상태 매핑). 기존 cross-volume 재시도 계약 유지.

### 자동 줄넘김 정리 = 타임스탬프 블록 문단화 (v16.14.14, 2026-10-18)
- **원인**: 기존 옵션은 엔트리 *내부* 개행만 평탄화(`flatten_subtitle_text`)해 실질 효과가 없었고, 화면의 줄바꿈은 `_build_render_chunk`가 엔트리마다 넣는 `\n`이었다.
- **새 의미**: `core/timestamp_blocks.py`가 공통 규칙을 가진다. 직전 블록 시작으로부터 간격(`timestamp_block_interval`, 30초/1분/2분/5분, 기본 1분, QSettings 저장) 이상 지나면 새 문단 + `[HH:MM:SS]`, 그 안의 엔트리는 화자 무관 공백/문장부호 규칙으로 이어 붙인다. 타임스탬프 표시가 꺼져도 문단 경계는 같다.
- **적용 범위**: 화면 렌더, TXT/DOCX/HWPX/HWP/RTF export, 클립보드 복사. `SubtitleEntry` 데이터·SRT/VTT·JSON·DB는 변경하지 않는다. export는 UI 스레드에서 `_get_display_layout()` 스냅샷을 넘긴다. 실시간 저장은 엔트리 단위 그대로.
- **렌더**: 엔트리별 span(검색/포커스)과 tail patch는 유지, `(merge, interval)` 변경 시 full render. 옵션 OFF면 기존 엔트리별 줄 + 간격 기준 타임스탬프.
- **UI**: 체크박스 옆 `⏱️ 간격` 콤보, 예시 포함 리치 툴팁. 툴바 `✨ 줄넘김 정리`(1회 데이터 리플로우)와의 차이를 툴팁에 명시.
- **회귀**: `tests/test_timestamp_blocks.py`

### 의존성 전면 업그레이드 + CI Python 3.15 (2026-10-13)
- **`requirements-dev.txt` 전면 상향**: PyQt6 6.11.0, selenium 4.51.0, pytest 9.1.1, pyright 1.1.414, pyinstaller 6.22.3, pywin32 312, cryptography 50.0.2. python-docx 1.2.0은 이미 최신이라 유지한다. (Qt 바인딩은 이후 v16.14.13에서 PySide6 6.12.0으로 통일)
- **cryptography ARM64 조건 핀**: 47+에 Windows ARM64 휠이 없어 ARM64에서 `pip install` 전체가 깨지므로 `platform_machine` 조건으로 ARM64만 46.0.3을 쓴다. x64 CI는 50.0.2 휠로 설치된다.
- **CI 단일 버전 전환**: `.github/workflows/ci.yml`을 Python 3.15로 바꾸고 README/Codex/GEMINI의 버전 표기를 맞췄다. 검증은 프로젝트 루트 `.venv` 격리 환경이 기준이다.
- **`.venv` 스캔 제외**: 신규 `.venv`가 인코딩 위생 테스트에 걸려 `EXCLUDED_DIRS`와 `pytest.ini norecursedirs`에 venv 계열을 추가했다(의도는 그대로).
- **회귀 기준선**: `pytest -q` 486 pass / 2 skipped, `pyright` 0 errors / 0 warnings, `--smoke` 정상.

### 자막 수집 UI/UX 다듬기 (2026-09-30)
- **캡처 컨트롤 단일화**: `_apply_capture_controls_state(running)`가 시작/중지/URL/선택자 활성 상태, 시작 버튼 라벨(`▶ 시작`/`⏺ 수집 중`), 창 제목(`● 수집 중 · 위원회 — 앱`)을 함께 맞춘다. `_begin_extraction_run`/`_reset_ui`가 공유한다.
- **상태 라벨/연결 칩 테마화**: 인라인 `setStyleSheet` 대신 `statusType`/`connState` 동적 속성 + `QLabel#statusLabel`/`QLabel#connectionIndicator` QSS 규칙(팔레트 `state_*` 토큰). 이모지로 시작하는 메시지는 아이콘 중복 없음, 100자 초과 시 `…` + 전체 툴팁. 연결 칩은 `idle/connecting/connected/reconnecting/disconnected` 텍스트 표시(지연 ms는 툴팁)
- **수집 흐름 피드백**: 진행 바는 접속~`connected`까지만(재연결 중 재표시, 4px 슬림). 재연결 시 `(n/N, x초 후 재시도)` 상태, worker status는 선행 이모지로 warning/success/error, 그 외 실행 중이면 running 색상. 수동 중지 시 중지 버튼 즉시 비활성 + `⏹ 중지됨 — N문장 · M자 · HH:MM:SS`, 성공 완료 `수집 완료 — …`, 중지/완료/자막 없음 → 연결 칩 `idle`
- **실행 시간 고정**: `_reset_ui`가 `_capture_end_time`을 기록하고 `_get_capture_elapsed_seconds()`를 통계와 세션 저장 duration이 공유한다(중지 후 저장 시 duration이 늘어나던 문제 수정).
- **레이아웃 폴리싱**: `⬇️ 최신 자막` 버튼은 `OverlayAnchor`로 자막 뷰 하단 중앙에 떠 있어 표시/숨김 시 레이아웃이 흔들리지 않는다. `previewFrame` objectName 누락 수정, 비활성 시작/중지 버튼 전용 `:disabled` 스타일(중지 버튼이 비활성인데 활성처럼 보이던 문제), 통계 칩 최소 높이·패널 폭 250px, 시작/중지 툴팁에 F5/Esc
- **Esc 중지 확인**: 수집 중 Esc는 `_confirm_escape_stop()` 확인 창(기본 버튼 `계속 수집`, 현재까지 요약, `다시 묻지 않기`)을 거친 뒤 `_stop()`한다. QSettings `confirm_escape_stop`(기본 True)과 보기 메뉴 `Esc로 중지 전 확인`으로 끌 수 있고, 확인 창 동안 수집이 끝났으면 중지하지 않는다. 중지 버튼 클릭은 확인 없이 즉시 중지
- **회귀**: `tests/test_capture_ui_ux_20260930.py`

### 코드 분할 리팩토링 SOLID 후속 (2026-09-20)
- **분할**: `core/config_impl/`(version/storage/app_config), `ui/themes_impl/`(palettes/template/api), `runtime_lifecycle_*`(extraction/stop/detached/background/shutdown/common), `persistence_session_*`(deferred/save/load/recovery/backup), `persistence_exports_*`(dispatch/text/documents/session), `database_dialogs_*`(base/history/search/stats_merge). 원본 파일은 공개 import/테스트 패치 계약을 유지하는 퍼사드
- **동작 보존**: 이동 83개 메서드 전수 표면 검증, `pytest -q` 465 pass / 2 skipped, `pyright` 0 errors / 0 warnings
- **빌드**: `subtitle_extractor.spec` hidden import에 신규 모듈 반영

### v16.14.11 의사중계 사이트 계약 동기화 (2026-09-17)
- **청문회/공청회 xcode**: live_list 기준 `99` → `97`. 구 `99`는 `LEGACY_COMMITTEE_XCODES`로 유지해 저장된 URL도 식별한다.
- **기후노동위 공식명**: 프리셋을 `기후에너지환경노동위원회`(xcode 62)로 맞추고, `기후환경노동위원회`/`기후노동위`/`환노위`는 약칭으로 유지한다.
- **유연 매칭**: `core/committee_catalog.py`가 명칭·약칭·레거시 xcode를 같은 위원회로 묶고, `select_live_broadcast_row`는 정확 xcode가 없을 때 식별자로 1건만 보정한다. `target_xcode` 없는 자동 선택은 기존처럼 하지 않는다.
- **호스트**: 허용 호스트는 `assembly.webcast.go.kr` 계열. `webcast.assembly.go.kr`은 2026-09 기준 DNS 실패.
- **회귀**: `tests/test_committee_catalog.py`

### v16.14.10 PROJECT_AUDIT 후속 (2026-09-07)
- **Windows 업데이트 helper**: `os.kill(pid, 0)` 제거. SYNCHRONIZE wait + dirty handshake. timeout 시 EXE 교체 없음
- **runtime generation commit**: 불변 `tail_checkpoint_{N}.json`을 먼저 쓰고 manifest가 가리킨다. 혼합 세대는 `entry_id` 경계만 보정하고 경고한다
- **다중 인스턴스 소유권**: `run_{time}_{pid}_{token}` exclusive mkdir, `owner.json` lease, live-owner GC/복구 제외, 실시간 TXT exclusive create
- **cross-volume 업데이트**: EXDEV 시 대상 디렉터리로 복사 후 교체
- **비중계 UX**: `잘못된 요청`/메인 복귀를 “현재 중계 없음”으로 구분. 위원회 정식명 `기후에너지환경노동위원회`
- **JSON 계약**: 세션 JSON header에 `save_operation_id`, 일반 backup에 `capture_quality`
- **회귀**: `tests/test_project_audit_20260907.py`

### v16.14.9 업데이트 운영 안정화 (2026-08-16)
- **업데이트 신뢰 경계**: release workflow가 GitHub Secret 공개키와 frozen 기본 공개키, 개인키의 Ed25519 짝을 모두 검증한다.
- **적용 결과**: helper는 성공·rollback·실패 결과를 원자적 JSON으로 남기며, 다음 시작에서 사용자에게 결과와 수동 릴리스 fallback을 알린다.
- **동시성**: 자동 검사도 설치 전 활성 수집을 재검사하며, 수집 중에는 다운로드/설치를 보류한다.
- **회귀**: key pair, helper 실패 result, result consume, backup 보존 상한을 테스트한다.

### v16.14.8 수집 정합·export·CI 게이트 (2026-08-10)
- **Chrome 확장 수집 P1**: AI 자막 버튼 우선 + **active(ON) 재클릭 방지**, multi-speaker span 분할 (`capture_dom` probe / `capture_observer`)
- **export 견고화**: `core/export_text.py` (XML·cue sanitize), SRT/VTT **세션 첫 큐 기준 상대 타임코드**, DOCX 원자 저장, HWP smart filename·GetDefault·Visible 우선 숨김·실패 단일 통지·대용량 HWPX 권장, 동일 path 저장 중 중복 거부
- **품질 게이트**: `scripts/check_before_push.py` + git `pre-push` 훅, GitHub CI **pyright fail-fast → pytest**, `requirements-dev.txt` pyright 핀 공유
- **문서**: `docs/CHROME_EXTENSION_PARITY.md`, `docs/HWPX_EXPORT_ANALYSIS.md`, `PROJECT_AUDIT.md` 갱신
- **회귀**: `tests/test_capture_chrome_parity_p1.py`, `test_export_hardening.py`, `test_subtitle_row_split.py` 등 / 로컬 `pytest` 360 pass 수준, `pyright` 0 errors

### v16.14.8 PROJECT_AUDIT / EXTENDED 후속 개선 메모 (2026-07-29)
- **시작 세션 보호**: dirty 세션은 저장/버리기/취소, clean이지만 자막이 있으면 교체 확인 후 `_begin_extraction_run`
- **soft_resync**: 기존 compact와 최근 엔트리가 정합하면 긴 히스토리 유지(archive tail 완화). 코어 suffix 의미론 유지 — `PIPELINE_LOCK.md` 이력 참고
- **runtime archive GC**: `RUNTIME_ARCHIVE_MAX_AGE_DAYS` + `RUNTIME_ARCHIVE_KEEP_RECENT`, recovery 보존
- **orphan segment**: fingerprint 불일치 시 manifest 미등록 파일 best-effort 삭제
- **로그 정책**: 파일/콘솔 기본 INFO, `safe_log_text`, `SUBTITLE_LOG_LEVEL` env
- **종료 가드**: `_exit_in_progress`로 종료 중 start/파괴적 액션 차단
- **hydrate**: `HYDRATE_MAX_ENTRIES` 상한, 엔트리 단위 cancel, result_token 슬롯 전달
- **검색 UI**: 결과 절단 시 `상위 N건+` 표시
- **CI/문서**: `.github/workflows/ci.yml`, `docs/RELEASE_CHECKLIST.md`, `PROJECT_AUDIT_EXTENDED.md`
- **회귀 기준선**: `pytest -q` 332 pass / 2 skipped, `pyright` 0 errors
- **회귀 파일**: `tests/test_project_audit_20260729.py`, `tests/test_project_audit_extended_20260729.py`

### v16.14.8 PROJECT_AUDIT 후속 개선 메모 (2026-07-22)
- **finished terminal 전달**: ExtractionWorker `finally`에서 `clear_worker_run_id` 전에 `_emit_worker_message("finished", ..., run_id=)`로 terminal overflow stash 보호
- **stop 중 finished/error 멱등 흡수**: `_is_stopping` 화이트리스트에 포함하고 UI 이중 finalize/다이얼로그를 피함
- **Observer 짧은 발화**: JS `isLikelySubtitleText`를 파이프라인과 같이 한글/영문 1자 허용(길이 하한 제거)
- **문서 버전**: Codex/GEMINI를 v16.14.8로 동기화
- **회귀**: `tests/test_project_audit_20260722.py` (finished 포화 큐, stop 멱등, observer 정책, soft_resync, DBWorker)

### v16.14.7 브라우저 자동 복구 + 내부 구조 분리 정합화 메모
- **Chrome 세션 헬스체크**: Worker가 `window_handles`, `current_url`, script ping 기준으로 브라우저 생존을 확인하고 연속 실패 시 recoverable WebDriver 오류로 승격
- **예외 승격 정리**: observer/probe/frame 순회 경로에서 `invalid session`, `target closed`, `no such window`, `chrome not reachable` 계열 오류를 내부에서 삼키지 않고 재기동 루프로 전달
- **재기동 일관성**: 같은 headless/visible 모드와 마지막 확정 live URL을 우선 재사용하고, 성공 시 `reconnected` 메시지로 UI 상태를 갱신
- **내부 구조 분리**: `ui/main_window_impl/`에 capture/browser/dom/observer, pipeline/state/queue/stream/messages, runtime/state/lifecycle/driver, view/render/search/editing 구현을 분리
- **코어 분리 고도화**: `core/live_capture.py`는 호환 facade로 유지하고, ledger/model/reconcile 구현은 `core/live_capture_impl/`로 이동
- **빌드/문서 동기화**: `subtitle_extractor.spec` hidden import를 내부 모듈 구조에 맞게 확장하고, `.gitignore`는 루트 `*.manifest`, `*.pyz` 산출물까지 무시
- **UI facade 분리**: `ui/main_window_ui.py`는 공개 import와 monkeypatch 표면만 유지하고, tray/menu/layout/theme/status/history/preset/help 책임은 `ui/main_window_impl/ui/` 하위 mixin으로 분리

### v16.14.7 장시간 세션 안정성 후속 보강 메모 (2026-04-05)
- **runtime segmented session**: 장시간 캡처는 `backups/runtime_sessions/<run_id>/manifest.json` + `segment_*.json` + `tail_checkpoint.json`으로 내부 보관하고, 메모리에는 최근 tail만 유지한다.
- **full-session search/render**: inline search와 render는 archived segment + active tail 전체 세션을 기준으로 동작하며, 실행 중 복사는 active tail만 허용하고 중지 후 편집/복사/리플로우는 1회 hydrate 후 기존 경로를 사용한다.
- **single DB worker**: DB history/search/stats/session-save DB write는 요청마다 임시 스레드를 만들지 않고 앱 런타임 전용 `DBWorker`가 직렬 처리하며, 검색/더보기는 request token으로 stale-drop 한다.
- **shutdown diagnostics**: `closeEvent` 장기 대기 시 `계속 기다리기 / 진단 저장 / 강제 종료` modal로 escalation 하고, 진단은 `logs/shutdown_diagnostic_<timestamp>.json`에 background thread/DB worker/runtime archive/message queue/driver/session state를 기록한다.
- **coalesced UI refresh**: `render/count/stats/status/search-count` 요청은 단일 scheduler에 모아 같은 event-loop tick 안에서 한 번만 반영한다.
- **segment locator/cache**: runtime archive는 bisect 가능한 segment locator, render window cache, small segment LRU cache를 사용해 장시간 세션의 archived 접근 비용을 줄인다.
- **debounced full-session search**: inline search는 debounce + revision stale-drop으로 최신 query만 반영하고, segment-local normalized text cache를 재사용한다.
- **streaming save/export**: 세션 저장과 TXT/SRT/VTT/DOCX/HWPX/HWP/RTF/통계 export는 archived segment + active tail iterator를 직접 사용해 full hydrate를 피한다.
- **export path cleanup**: `persistence_exports.py`의 TXT/SRT/VTT/통계 export는 현재 스트리밍 구현만 runtime 경로로 유지하고, 함수 내부 dead legacy branch는 제거해 단일 동작 경로로 맞춘다.
- **LiveBroadcastDialog 네트워크 경로**: daemon fetch thread를 제거하고 `QNetworkAccessManager` + single active reply 구조로 전환했으며, frozen build에서는 `PyQt6.QtNetwork`를 포함하도록 `subtitle_extractor.spec`를 갱신했다.
- **회귀 기준선**: `pytest -q` 146 pass, `pyright` 0 errors.

### v16.14.7 코드 분할 리팩토링 정합화 메모 (2026-04-05)
- **Database facade 슬림화**: `ui/main_window_database.py`는 공개 facade만 남기고 실제 DB worker/task/result 처리 책임은 `ui/main_window_impl/database_worker.py`, dialog/UI 책임은 `ui/main_window_impl/database_dialogs.py`로 이동했다.
- **Persistence facade 슬림화**: `ui/main_window_persistence.py`는 공개 facade만 유지하고 runtime archive는 `persistence_runtime.py`, 세션/복구는 `persistence_session.py`, export는 `persistence_exports.py`, 유틸은 `persistence_tools.py`로 재분리했다.
- **패키징 정합화**: `subtitle_extractor.spec` hidden import에 `ui.main_window_impl.database_*`, `ui.main_window_impl.persistence_*`를 반영해 frozen 빌드에서도 facade 뒤 구현이 누락되지 않도록 맞췄다.
- **빌드 재검증**: `pyinstaller --clean subtitle_extractor.spec`로 `dist/국회의사중계자막추출기 v16.14.7.exe` 빌드를 다시 확인했다.

### v16.14.7 보존형 책임 분리 후속 정합화 메모 (2026-05-11)
- **Runtime persistence facade 유지**: `ui/main_window_impl/persistence_runtime.py`는 `MainWindowPersistenceRuntimeMixin` 조합 facade로 유지하고, hydrate/progress, archive lifecycle/manifest/checkpoint, segment flush/cache/load, full-session reader, manifest salvage loader는 `persistence_runtime_*.py`로 나눴다.
- **DatabaseManager facade 유지**: `core/database_manager.py`와 root `database.py` import 경로는 유지하고, connection/schema/FTS/session/search-stat 구현은 `core/database_impl/` mixin으로 분리했다. 기존 테스트가 호출하는 private/static 메서드 표면은 그대로 유지한다.
- **Subtitle pipeline export 유지**: `core/subtitle_pipeline.py`는 dataclass/상수/함수 export를 유지하고, 내부 helper만 `core/subtitle_pipeline_impl/`의 types/history/incremental/entries로 나눴다.
- **패키징/ignore 정합화**: `subtitle_extractor.spec` hidden import에 `core.database_impl.*`, `core.subtitle_pipeline_impl.*`, `ui.main_window_impl.persistence_runtime_*`를 추가했고, `.gitignore`/`pytest.ini`는 `.Codex/` scratch worktree가 publish/test scope에 섞이지 않도록 명시한다.
- **회귀 기준선**: `pytest -q` 217 pass / 1 skipped, source smoke 2종 통과.

### v16.14.7 세션 안정성 / 도구 체인 정합화 메모 (2026-04-06)
- **runtime archive lifetime 고정**: 실행 중 수동 `세션 저장`은 runtime archive를 끊지 않고 snapshot-only로 처리한다. 이후 segment flush/search/render/export는 같은 archive를 계속 사용한다.
- **run-scoped background isolation**: runtime flush/checkpoint/recovery write는 `archive_token` + `run_id` + captured path context를 함께 들고 가며, stale completion은 no-op으로 버린다.
- **best-effort recovery salvage**: runtime manifest JSON이 손상돼도 sibling `segment_*.json` + `tail_checkpoint.json`를 스캔해 salvage를 시도하고, 제외된 손상 파일/항목 수를 payload와 UI 요약에 함께 노출한다.
- **metadata / recovery hygiene**: 빈 URL 세션 로드 시 stale `current_url`을 비우고, recovery pointer는 복구 거절/복구 성공 시 즉시 삭제하지 않으며 성공한 JSON 저장 또는 정상 종료에서만 정리한다.
- **Pylance/Pyright 고정**: `pyrightconfig.json`은 `stubPath=typings`, `executionEnvironments[].extraPaths=["typings"]`, `.pytest_tmp` exclude, `reportMissingModuleSource=none`를 사용하고, `.vscode/settings.json`도 같은 기준으로 맞췄다.
- **로컬 stub 보강**: `typings/PyQt6/QtNetwork.pyi`를 추가해 `LiveBroadcastDialog`의 `QNetworkAccessManager` 경로까지 CLI `pyright`와 Pylance가 같은 결과를 낸다.
- **회귀 기준선**: `pytest -q` 158 pass, `pyright --outputjson` 0 errors / 0 warnings.

### v16.14.7 저장소 / 세션 안전성 보강 메모 (2026-04-08)
- **storage root 분리**: frozen 기본 저장소는 `%LOCALAPPDATA%\AssemblySubtitle\Extractor`로 이동하고, EXE 옆 `portable.flag`가 있으면 로그/세션/DB/설정(`settings.ini`)을 EXE 폴더에 저장한다.
- **startup preflight**: 앱 시작 전 storage preflight로 `logs/`, `sessions/`, `backups/`, `runtime_sessions/`, DB 경로 생성/쓰기 가능 여부를 검증하고 실패 시 UI 조립 전에 중단한다.
- **dirty-save deferred action**: `종료`, `세션 불러오기`, `DB 세션 로드`, `세션 병합`은 `저장 후 원래 액션 재개` 흐름을 공유하고, DB sync save는 timeout 실패를 명시적으로 처리한다.
- **background hydrate**: archived session 편집/삭제/복사/리플로우/병합은 UI 스레드 동기 clone 대신 modal progress/cancel 기반 hydrate worker를 사용한다.
- **live list hardening**: `LiveBroadcastDialog`와 `capture_live`는 `10초` timeout, invalid JSON/schema 구분, malformed row drop, stale reply 무시를 공통 적용한다.
- **live list auto-refresh**: `LiveBroadcastDialog`는 열려 있는 동안 `Config.LIVE_BROADCAST_REFRESH_INTERVAL` 기준 반복 갱신을 유지하고, 종료 시 auto-refresh timer와 active reply를 함께 정리한다.
- **DB lineage**: `sessions`는 `lineage_id`, `parent_session_id`, `is_latest_in_lineage`를 저장하고, 히스토리 다이얼로그에서 `[최신]`, `[이전 저장본 n/N]` 배지로 계보를 노출하며 latest 저장본 삭제 후 남은 계보의 latest를 자동 복구한다.
- **회귀 기준선**: `pytest -q` 179 pass, `pyright --outputjson` 0 errors / 0 warnings.

### v16.14.7 기능 구현 정합성 보강 메모 (2026-04-14)
- **storage preflight v2**: startup preflight는 디렉터리 probe만이 아니라 `subtitle_history.db`, `committee_presets.json`, `url_history.json`, `session_recovery.json`의 실제 파일 surface와 SQLite `PRAGMA journal_mode=WAL`까지 검증한다.
- **shared live list service**: `core/live_list.py`가 `live_list.asp` URL 생성, payload 파싱, row 정규화, 오류 분류, 자동 선택 정책을 담당하고, `LiveBroadcastDialog`와 `capture_live`가 이를 함께 사용한다.
- **안전 우선 자동 선택**: `xcode`가 없으면 진행 중인 생중계 후보가 한 개뿐이어도 자동 선택하지 않고 원래 URL을 유지한다. 상태바/토스트는 위원회 프리셋 또는 `생중계 목록`에서 직접 선택하라고 안내한다.
- **DB degraded mode**: `DatabaseManager`는 base schema와 FTS 초기화를 분리하고, `db_available` / `fts_available` / `db_degraded_reason`를 UI에 노출한다. FTS를 쓸 수 없으면 검색은 literal `LIKE`로 fallback하고 DB 액션은 제한 상태에 맞게 비활성화된다.
- **사용자 경고 정합화**: URL 히스토리/프리셋 load-save 실패는 status/toast에도 노출되고, `persistence_exports.py` / `pipeline_messages.py`의 dead branch는 제거되었다.
- **패키징/문서 동기화**: `subtitle_extractor.spec` hidden import에 `core.live_list`를 추가했고, `.gitignore`는 `.storage_probe`를 저장소 전체에서 무시하도록 맞췄다.
- **회귀 기준선**: `pytest -q` 210 pass, `pyright --outputjson` 0 errors / 0 warnings, import smoke 통과, `pyinstaller --clean subtitle_extractor.spec` 빌드 성공.

### v16.14.7 기능 구현 정합성 추가 반영 메모 (2026-04-27)
- **terminal worker event**: fatal worker failure는 `error` 뒤 success `finished`를 중복 발행하지 않고, `finished` payload의 `success/error/finalize_preview`로 단일 종료 상태를 전달한다.
- **Chrome stop policy**: `keep_browser_on_stop` QSettings 옵션은 보기 메뉴 `중지 시 Chrome 창 유지`로 노출한다. 기본값은 `False`이며 수동 중지에만 적용하고 앱 종료/다음 시작 전에는 driver를 종료한다.
- **bounded DB session save**: `DatabaseManager.save_session()`은 subtitle generator를 `tuple()`로 펼치지 않고 chunk insert 후 totals를 update한다. 세션 저장 worker의 DB sync save는 timeout 없이 DB worker 완료를 기다린다.
- **runtime search cancellation**: inline full-session search는 새 query마다 이전 cancel token을 set하고 segment/tail batch 단위로 cancel/revision을 확인한다.
- **settings durability**: portable preflight는 `settings.ini` 파일 surface까지 검증하고, 주요 QSettings 저장은 `setValue -> sync -> status` helper를 통해 실패를 status/toast로 노출한다.
- **stale xcgcd recovery**: 기존 `xcode+xcgcd` URL은 일반 시작에서 자동 감지를 건너뛰되, 재연결 후 selector를 찾지 못한 경우에만 `force_refresh=True`로 live list를 재해결한다.
- **DB history/search policy**: 히스토리는 `ORDER BY created_at DESC, id DESC`, 삭제 후 열린 다이얼로그는 DB 재조회로 badge를 갱신한다. UI DB 검색은 `syntax="literal"`을 명시한다.
- **UI responsibility split**: `ui/main_window_impl/ui/` 패키지에 tray, menus, layout, theme_status, history_presets, runtime_controls, help mixin을 두고 `main_window_ui.py`는 facade로만 유지한다.
- **회귀 기준선**: `pytest -q` 210 pass, `pyright --outputjson` 0 errors / 0 warnings, import smoke 통과, `pyinstaller --clean subtitle_extractor.spec` 빌드 성공.

### v16.14.7 기능 리스크 hardening 메모 (2026-04-29)
- **reset boundary**: `subtitle_reset` grace는 유지하지만 다음 structured preview 처리 전 pending reset을 먼저 커밋해 새 발언자가 이전 entry와 merge되지 않도록 한다.
- **merge suppression**: `source_node_key` mismatch 외에 speaker color/channel mismatch와 container fallback `source_mode`를 merge boundary로 사용한다.
- **observer reset trust**: Observer clear는 구조화 payload를 사용하고 legacy sentinel을 유지한다. `.smi_word` clear만 reset으로 신뢰하며 broad container clear는 probe 재확인으로 제한한다.
- **runtime archive integrity**: segment flush 완료 시 entry fingerprint가 현재 active prefix와 일치할 때만 prefix를 삭제하고, runtime manifest path는 runtime root 내부 relative path만 허용한다.
- **tooling/docs**: `DatabaseManager.checkpoint()` mode whitelist, mojibake docstring 정리, `subtitle_extractor.spec` hidden import와 `.gitignore` build/runtime ignore 규칙 재점검을 반영했다.
- **회귀 기준선**: `pytest -q` 210 pass, `pyright --outputjson` 0 errors / 0 warnings, import/version smoke 통과, `pyinstaller --clean subtitle_extractor.spec` 빌드 성공.

### v16.14.7 기능 구현 리스크 개선 전체 배치 메모 (2026-05-06)
- **persistent snapshot**: 저장/export/자동백업/리플로우 background 경로는 `_build_persistent_entries_snapshot()`으로 active tail entry를 clone해 worker 시작 후 원본 변경이 저장물에 섞이지 않도록 한다.
- **terminal queue priority**: `finished`, `error`, `subtitle_not_found`는 bounded queue 포화 시 `_terminal_worker_messages` priority passthrough에 보존하고 일반 overflow보다 먼저 drain한다. nonterminal non-coalesced 메시지는 두 번째 `queue.Full`에서도 worker 밖으로 예외를 흘리지 않는다.
- **conditional FTS rebuild**: FTS5 table/trigger는 매 시작 보장하되, `rebuild`는 최초 생성, FTS 접근 오류, 최근 sample probe 누락 등 인덱스 drift가 의심될 때만 실행한다.
- **smoke CLI**: `국회의사중계 자막.py --smoke`, `--smoke-storage-preflight`, `--smoke-storage-dir`를 추가해 GUI 없이 source/frozen/portable storage 검증을 수행한다.
- **live contract smoke**: `RUN_LIVE_SMOKE=1 pytest tests/test_live_contract_smoke.py`는 실제 `live_list.asp` schema를 opt-in으로 확인하며 기본 회귀에서는 skip된다.
- **typing hygiene**: 수정한 `pipeline_queue`, `pipeline_state`, `pipeline_messages`, `runtime_driver`는 `TYPE_CHECKING` Host base를 사용해 파일 단위 blanket pyright suppression을 제거했다.
- **회귀 기준선**: `pytest -q` 217 pass / 1 skipped, `pyright --outputjson` 0 errors / 0 warnings, import smoke 및 source smoke 2종 통과, `pyinstaller --clean subtitle_extractor.spec` 빌드 성공, frozen EXE 기본 `--smoke`와 `portable.flag` `--smoke-storage-preflight` exit code 0.

### v16.14.7 기능 리스크 개선 전체 반영 메모 (2026-05-18)
- **live xcode policy**: 기본 URL/본회의 프리셋은 `xcode=10`으로 고정하고, `특별위원회(91)`, `청문회/공청회(99)` 프리셋과 약칭을 추가했다. stale `IO` 기본 프리셋은 제거하되 사용자 저장 프리셋 JSON은 강제 삭제하지 않는다.
- **safe live selection**: `target_xcode`가 없으면 단일 live row도 자동 선택하지 않는다. `resolved_url` 메시지는 `current_url`/history와 함께 `_capture_source_url`, `_capture_source_committee`도 resolved URL 기준으로 갱신한다.
- **live list dialog**: `LiveBroadcastDialog`는 `생중계`와 `종료/예정` row를 모두 표시한다. `xcgcd`가 없는 row는 회색 안내 row로 남기고 URL 적용을 차단하며, `xcgcd`가 있는 non-live row는 기존 확인 prompt 뒤 URL만 입력한다.
- **runtime archive integrity**: segment/tail load는 `entry_count`, `first_entry_id`, `last_entry_id`, `entries_digest`를 실제 entries fingerprint와 대조한다. strict load는 실패, salvage는 해당 파일 제외와 `무결성 불일치` 경고로 처리한다.
- **release verification**: `scripts/check_live_list_drift.py`는 live-list xcode drift를 JSON으로 보고하고, `scripts/run_release_verification.py`는 pytest/pyright/source smoke/live smoke/drift report/PyInstaller/frozen smoke/portable preflight를 순서대로 실행한다.
- **typing policy**: 파일 단위 `# pyright:` directive는 금지한다. 남은 mixin 계약은 `ui/main_window_impl/contracts.py`, `ui/main_window_types.py`, `core/database_impl/contracts.py`와 `tests/test_pyright_suppression_policy.py`로 관리한다.
- **회귀 기준선**: `python scripts/run_release_verification.py` 통과. `pytest` 228 pass / 1 skipped, `pyright --outputjson` 0 errors / 0 warnings, live-list drift 없음, clean build 및 frozen/portable smoke exit code 0.

### v16.14.7 리스크 리뷰 후속 검증 자동화 메모 (2026-05-21)
- **constructor smoke opt-in**: `국회의사중계 자막.py --smoke-instantiate-window`는 기본 `--smoke`의 import/resource/storage 검증을 유지하면서 `QApplication` + `MainWindow()` 생성/정리까지 확인한다. 실패 시 JSON에 `window_instantiated=false`, `error_type=window_instantiation`을 담고 exit code 2로 종료한다.
- **live-list name drift**: `scripts/check_live_list_drift.py`는 기존 xcode set drift를 `drift`로 유지하고, API name/description과 Config 이름/약칭 매칭 결과를 `name_mismatch`, `name_drift`로 별도 보고한다. strict 옵션은 `--fail-on-drift`, `--fail-on-name-drift`다.
- **live-list failure surfacing**: 자동 URL 보완 중 `live_list` fetch/schema/network 실패 payload는 selection issue로 보존하고, 최종 fallback 실패 시 status/toast에 `live_list 조회 실패(<error_type>): <error>`를 노출한다.
- **backup/session path collision guard**: `core.file_io.next_available_path()`를 추가했고 `core.utils`에서 재수출한다. 세션/백업 기본명은 microsecond timestamp를 사용하며 자동 백업은 같은 tick 충돌 시 `_001`, `_002` suffix로 기존 파일을 보존한다.
- **release verifier options**: `scripts/run_release_verification.py`는 `--offline`, `--skip-live`, `--skip-build`, `--instantiate-window`, drift strict 옵션을 제공한다. 기본 실행은 pytest/pyright/source smoke/live smoke/drift/PyInstaller/frozen smoke/portable preflight 전체 경로를 유지한다.
- **회귀 기준선**: `python scripts/run_release_verification.py` 통과. `pytest` 243 pass / 1 skipped, `pyright --outputjson` 0 errors / 0 warnings, live-list `drift=false`, `name_drift=false`, clean build 및 frozen/portable smoke exit code 0.

### v16.14.7 UI/UX 테마 일원화 리팩토링 메모 (2026-06-18)
- **토큰 기반 테마 생성**: `ui/themes.py`는 `_DARK_PALETTE`/`_LIGHT_PALETTE` 시맨틱 팔레트에서 `string.Template` 기반 `_build_theme()`로 `DARK_THEME`/`LIGHT_THEME`를 생성한다. 공개 이름(`DARK_THEME`, `LIGHT_THEME`)과 import 경로는 그대로 유지하고, `get_palette(is_dark)` 헬퍼를 추가했다.
- **objectName 기반 컴포넌트 QSS**: 퀵 툴바/툴바 버튼/테마 토글/고스트 버튼/최신 자막 플로팅 버튼/검색바(입력·이전·다음·닫기·카운트)/상태바(구분선·카운트 칩)/통계 칩/미리보기 컨테이너의 색상을 인라인 `setStyleSheet`에서 두 테마 모두에 정의된 `objectName` QSS 규칙으로 이전했다. 하드코딩된 `rgba(88, 166, 255, ...)` 다크 전용 값이 라이트 테마에서도 팔레트 accent로 자동 재색칠된다.
- **`_apply_theme` 단순화**: `ui/main_window_impl/ui/theme_status.py`의 위젯별 수동 패칭(통계/검색/카운트/미리보기)을 제거하고, 테마 전환은 전체 스타일시트 교체 + 떠 있는 토스트 재색칠만 수행한다.
- **테마 인식 토스트**: `ui/widgets.py`의 `ToastWidget`은 `is_dark` 인자와 `apply_theme()`를 받아 다크/라이트에서 배경·텍스트·accent를 다르게 칠한다. `_show_toast`는 현재 `is_dark_theme`를 전달한다.
- **layout.py 인라인 스타일 정리**: 잔존 인라인 스타일은 테마 무관(투명 배경) 또는 런타임 상태색(상태/연결 인디케이터)만 남긴다.
- **회귀 기준선**: `pytest -q` 263 pass / 1 skipped, `pyright --outputjson` 0 errors / 0 warnings, `--smoke-instantiate-window` exit code 0, 다크/라이트 렌더 스크린샷으로 일관성 확인.

### v16.14.7 PROJECT_AUDIT 후속 1~3단계 조치 메모 (2026-06-25)
- **preview coalescing 제거**: `COALESCED_WORKER_MESSAGE_TYPES`에서 `preview` 제외, 포화 시 overflow passthrough + 우선순위 trim(`OVERFLOW_PASSTHROUGH_MAX=128`) + drop 카운터/토스트
- **stopping preview drain**: `_is_stopping` 동안 `_drain_pending_previews()` 상한 없이 preview-only complete drain
- **재연결 resync**: `reconnected` 메시지 → `_on_capture_reconnected()` + `_soft_resync()`
- **selector 검증**: `core/selector_policy.validate_subtitle_selector()`를 `_start()`에 연결
- **worker/control 큐 분리**: `AppControlMessageQueue` + `_emit_control_message()` 전용 경로, shutdown diagnostic에 `control_queue_size`
- **DB Result 타입**: `DatabaseOperationResult`로 async read 결과 래핑, `_handle_db_task_result()`에서 `ok=False` error 분기
- **extraction worker non-daemon**: `daemon=False`, `name="ExtractionWorker"`, `_wait_worker_shutdown()` 연동
- **복구 UX**: `_prompt_session_recovery_if_available()`에 runtime manifest vs 5분 backup 우선순위 안내
- **release verifier**: `--with-live-smoke` 옵션 추가
- **dead constant 정리**: `SUBTITLE_FINALIZE_DELAY`/`FINALIZE_CHECK_INTERVAL` 제거
- **회귀 기준선**: `pytest -q` 279 pass / 1 skipped, `pyright --outputjson` 0 errors / 0 warnings

### v16.14.7 감사 후속 URL / 복구 / 검색 정책 메모 (2026-06-04)
- **shared URL policy**: `core.url_policy`가 `http/https` + `assembly.webcast.go.kr` 계열 host 검증을 담당한다. `_start()`, 프리셋 add/edit/import, URL history load/save sanitize는 같은 helper를 사용하며 외부 URL은 `_add_to_history()`나 worker 시작 전에 차단한다.
- **default URL consistency**: 히스토리가 없을 때 URL combo는 `Config.DEFAULT_URL`을 사용한다. 기본 본회의 URL은 `xcode=10`이고, bare `player.asp`로 되돌리지 않는다.
- **runtime manifest structure guard**: strict load는 `segments` 항목이 dict가 아니거나 `path`가 비어 있으면 실패한다. salvage mode는 malformed segment를 건너뛰고 `runtime segment #N` warning과 `skipped_files`를 남긴다.
- **DB search error contract**: `DatabaseManager.search_subtitles()`는 빈 검색어만 `[]`로 반환한다. FTS syntax 오류는 literal fallback을 유지하지만 실제 DB/SQLite/connection 오류는 re-raise하여 UI의 `db_task_error`/`검색 실패 ('query'): error` 경로로 보낸다.
- **tooling/docs**: `subtitle_extractor.spec` hidden import에 `core.url_policy`를 추가하고, `.gitignore`는 로컬 CodeGraph 인덱스(`.codegraph/`)를 제외한다.
- **회귀 기준선**: `pytest -q` 254 pass / 1 skipped, `pyright --outputjson` 0 errors / 0 warnings, source storage preflight 통과, `run_release_verification.py --offline --instantiate-window` 통과(PyInstaller clean build, frozen smoke, portable storage preflight 포함).

### v16.14.5 UI/UX 운영 정합성 보강 메모
- **run-source 스냅샷 고정**: 캡처 시작 시 URL, 위원회 태그, 헤드리스, 실시간 저장 여부를 고정하고 저장/백업/세션 메타데이터는 이 스냅샷을 기준으로 기록
- **실행 중 옵션 잠금 확대**: URL, 프리셋, 생중계 목록, 태그 편집, 실시간 저장, 헤드리스 모드를 `_sync_runtime_action_state()`로 함께 disable
- **생중계 목록 정책 분리**: 수동 목록은 `생중계`와 `종료/예정`을 모두 보여주되, `xcgcd`가 없는 row는 URL 적용을 차단하고 자동 감지/URL 보완은 `xstat == "1"` live-only로 제한
- **LiveBroadcastDialog 비차단 종료**: persistent `QThread`를 제거하고 요청당 1회성 fetch + request token으로 다이얼로그 종료 후 늦은 응답을 무시
- **DB/자막 목록 점진 로드**: 세션 히스토리 50건, 자막 검색 100건, 편집/삭제 200개 단위 `더 보기` 로딩과 원본 index 매핑 helper 도입
- **dirty session 종료 기준 정리**: 세션 JSON 저장 성공만 clean으로 간주하고, 종료 프롬프트는 `_session_dirty` + 자막 수 기준으로 `Save / Discard / Cancel` 또는 `Discard / Cancel`을 선택
- **단축키/문서 정렬**: `Escape` 우선순위와 `Ctrl+Shift+C` / `Ctrl+C` 문구를 실제 구현과 맞춤
- **검증 상태**: `pytest -q` 95 pass, `pyright` 0 errors

### v16.14.4 기능 안정화 및 UX 정합성 보강 메모
- **전체 자막 검색 전환**: 검색은 이제 `QTextEdit.toPlainText()`가 아니라 `self.subtitles` 전체 스냅샷을 기준으로 동작하고, `SearchMatch(entry_index, char_start, char_length)`와 `_rendered_entry_text_spans`로 실제 선택 구간을 추적
- **검색 렌더 앵커링**: 최근 500개 tail 렌더 기본값은 유지하되, 검색 중이거나 DB 검색 결과 focus 시 해당 entry가 보이도록 렌더 offset을 동적으로 조정
- **실행 중 상태 변경 차단**: 세션 불러오기/DB 세션 로드/병합/줄넘김 정리/내용 지우기/전체 삭제/편집/삭제를 `_is_runtime_mutation_blocked()`와 `_sync_runtime_action_state()`로 통일
- **세션 로드 payload 통합**: 파일 세션 로드와 DB 세션 로드가 `version`, `url`, `committee_name`, `created_at`, `subtitles`, `skipped`, optional `highlight_sequence`/`highlight_query`를 공유하고 `_complete_loaded_session()`으로 완료 처리
- **DB 검색 결과 액션 강화**: 검색 결과 다이얼로그에서 세션 자체를 로드하거나, 로드 후 `sequence` 기준 해당 자막 위치로 즉시 이동 가능
- **DB 검색 기본 정책**: 기본 검색은 FTS raw 문법이 아니라 literal substring 검색으로 고정하고, 특수문자도 문자 그대로 해석
- **프리셋/저장 정합성**: 프리셋 export/import가 `committee` + `custom` round-trip을 지원하고, add/edit/import는 `http/https` + `assembly.webcast.go.kr` 계열만 허용하며 invalid import 항목은 제외 개수를 요약한다.
- **병합 dedupe 모드 노출**: `보수적(같은 초)`과 `기존(30초 버킷)`을 UI에서 선택 가능하게 정리
- **저장소 hygiene 점검**: `.gitignore`를 재검토해 루트에 실수로 저장된 `세션_*.json` export가 추적되지 않도록 보강
- **검증 상태**: `pytest -q` 85 pass, `pyright` 0 errors

### HWPX 기본 내보내기 추가 메모
- **기본 HWPX export 추가**: `파일 → HWPX 저장` 메뉴와 `core/hwpx_export.py`를 추가해 한컴 미설치 환경에서도 기본 `.hwpx` 문서를 생성할 수 있게 함
- **패키지 구조**: `assets/hwpx/header.xml` 템플릿과 `Contents/section0.xml`, `Preview/PrvText.txt`, `Contents/content.hpf`를 조합해 최소 유효 HWPX 패키지를 작성
- **검증 보강**: HWPX 저장 회귀 테스트와 특수문자/XML escape, 줄바꿈 preview 검증을 추가해 `pytest -q` 85 pass, `pyright` 0 errors 확인
- **multiline 정책**: DOCX/HWPX는 한 `SubtitleEntry`를 한 문단/블록으로 유지하고, 엔트리 내부 개행은 line break로 표현
- **스키마 전면 개편**: 불필요 판정 — 상세는 [`docs/HWPX_EXPORT_ANALYSIS.md`](docs/HWPX_EXPORT_ANALYSIS.md)
- **export 견고성 (2026-08)**: `core/export_text.py` (XML/SRT cue sanitize, cue time range), HWP smart filename·InsertText GetDefault, DOCX 원자적 저장

### v16.14.3 운영 정합성 동기화 메모
- **driver lifecycle 정리**: `self.driver` 접근을 `_driver_lock` + identity helper로 통일해 start/stop/reconnect/finally handoff race를 줄임
- **run-scoped queue 도입**: `MainWindowMessageQueue(maxsize=500)`가 Worker 메시지를 `run_id` envelope로 감싸고 `preview`/`keepalive`/`status`/`resolved_url`를 coalescing
- **subtitle write path 단일화**: `_finalize_subtitle()`가 shared append/merge helper를 사용하도록 정리되고 realtime write/flush는 락 밖으로 이동
- **모델/설정 정합화**: `SubtitleEntry(entry_id=None)` 자동 ID 생성, `공백 기준 단어 수` 문구 고정, `정보위원회`/`NA`/`PP` 기본 코드 제거
- **회귀 테스트 확장**: stale run drop, alert keyword persistence/toast, HWP smoke, SRT/VTT `end_time=None`, auto-backup start rollback 검증 추가
- **도구 체인 고정**: 로컬 `typings/` stub과 `pytest.ini --basetemp=.pytest_tmp`로 글로벌 Python/Windows TEMP 권한 편차를 흡수하고, 루트 `.hwpx` 산출물도 `.gitignore`에 반영
- **HWP 대체 저장 정렬**: `pywin32` 미설치 시 HWP 저장은 즉시 `HWPX`로 자동 대체되고, 저장 실패 경로에서만 RTF/DOCX/TXT 선택 다이얼로그를 유지
- **검증 상태**: `pytest -q` 85 pass, `pyright` 0 errors
### v16.14.2 성능 최적화 중심 리팩토링 메모
- **수집 경로 안정화**: 자막 수집 회귀 대응으로 Worker 캡처 루프는 이전 안정 structured probe 경로로 복귀
- **Pipeline hot path 최적화**: `confirmed_segments` 증분 갱신으로 append/tail update에서 전체 history rebuild를 피함
- **메모리 절감**: `SubtitleEntry.__slots__`, compact cache, `CaptureSessionState.snapshot_clone()`, streaming JSON 저장 적용
- **UI 증분 반영**: `capture_state.entries` 단일화, tail patch render, queue drain time budget(`약 8ms / 최대 50건`) 도입
- **검증 상태**: `commit_live_row` 1,500회 benchmark 약 `10.3초 -> 3.8초`, `pytest -q` 59 pass, `pyright` 0 errors

### 6.0 v16.14.1 자동 줄넘김 정리 기본 활성화 (2026-03-17)
- 메인 옵션 영역에 `✨ 자동 줄넘김 정리` 체크박스를 추가하고 기본값을 활성화
- `QSettings`에 `auto_clean_newlines`를 저장해 재시작 후에도 동일 옵션 유지
- `core/subtitle_pipeline.py`가 preview/live-row/flush 경로에서 동일 설정을 읽어 정규화 동작을 통일
- 옵션이 꺼진 경우 개행을 유지하는 회귀 테스트를 추가해 기본 동작과 옵션 해제를 모두 검증

### 6.1 v16.14.0 크롬 파이프라인 정리 + SOLID 분할 리팩토링 (2026-03-16)
- `ui/main_window.py`를 파사드로 축소하고 capture / pipeline / view / persistence / database / ui mixin으로 분리
- `core/live_capture.py`와 `core/subtitle_pipeline.py`를 운영 기준 코어로 고정하고 row reconciliation + grace reset + prepared snapshot 경로를 유지
- `core/file_io.py`, `core/text_utils.py`, `core/reflow.py`, `core/database_manager.py`를 추가하고 기존 `core/utils.py`, `database.py`는 호환 shim으로 유지
- 테스트 호환을 위해 `MainWindow` 직접 호출 메서드 표면과 import 경로를 유지
- `ui/main_window_types.py`의 `MainWindowHost` 계약, `tests/test_pyright_regression.py`, 확장된 `tests/test_encoding_hygiene.py`로 Pylance/UTF-8 회귀 기준을 고정

### 6.2 수집 정체 완화
- **`.smi_word` 창 수집 보강**: `_read_subtitle_text_by_selectors`가 `.smi_word` 목록 전체를 읽어 최근 텍스트 창을 구성
- **Observer 타겟 우선순위 보강**: `.incont`/`#viewSubtit` 컨테이너를 우선 시도해 DOM 변동에서 수집 연속성 확보

### 6.3 기능 경로 연결 및 안정성 보강
- **`xcgcd` 자동 보완 실연결**: `_detect_live_broadcast`를 워커 시작/재연결 경로 모두에 실제 연결
- **keepalive 경로 활성화**: 동일 raw 유지 구간에서 `("keepalive", raw)` 메시지를 발행해 end_time 주기 갱신
- **finalize dead path 최소 정리**: 미사용 finalize 타이머 경로 정리, 즉시 확정 + keepalive 보정으로 단일화

### 6.4 저장/종료 안정성 강화
- **원자적 텍스트 저장**: `atomic_write_text` 도입으로 TXT/SRT/VTT/RTF 임시파일 교체 저장
- **저장 스레드 종료 대기**: non-daemon 저장 스레드 추적 및 `closeEvent`에서 제한시간 대기
- **로그 경로 정책 통일**: `core/logging_utils.py`가 `Config.LOG_DIR`를 사용하도록 고정

### 6.5 UI/노이즈 품질 보강
- **LiveBroadcastDialog 종료 비차단화**: persistent fetch thread를 제거하고, `done`/`closeEvent`에서는 closing flag + request token만 갱신해 늦은 응답을 무시
- **짧은 발화 허용 + 노이즈 필터**: 한글/영문 1~2자 허용, 숫자/기호-only 문자열 차단

### 6.6 v16.13.2 운영 정합성 업데이트 (2026-03-05)
- **종료 lifecycle 통합**: 파일 저장/세션 저장·불러오기/DB task를 공통 백그라운드 레지스트리로 추적하고 종료 시 drain 대기를 단일화
- **compact 히스토리 상한**: `_confirmed_compact`를 `Config.CONFIRMED_COMPACT_MAX_LEN(50000)`으로 제한해 장시간 세션 메모리 증가를 억제
- **병합 정책 일원화**: 실시간 병합 기준을 Config 상수(`ENTRY_MERGE_MAX_GAP=5`, `ENTRY_MERGE_MAX_CHARS=300`)로 통합
- **세션 병합 dedupe 고도화**: 텍스트-only 제거에서 `정규화 텍스트 + 30초 시간 버킷`(`MERGE_DEDUP_TIME_BUCKET_SECONDS`) 기준으로 전환
- **DB 기본 경로 통일**: `DatabaseManager()` 기본 경로를 `Config.DATABASE_PATH`로 고정

## 6-1. v16.6에서 추가된 기능 (이전)

### 6.1 연결 상태 모니터링 (#30)
- 상태바에 연결 상태 표시: 🟢 연결됨, 🔴 끊김, 🟡 재연결 중
- 툴팁에 응답 시간(latency) 표시
- 5초마다 연결 상태 업데이트

### 6.2 자동 감지 및 재연결 (#31)
- 지수 백오프 알고리즘 (최대 5회 재연결)
- **스마트 `xcgcd` 감지**: `xcode`만 입력해도 `live_list.asp` API 및 페이지 분석을 통해 생중계 주소 자동 확보
- **연결 지점 명확화**: 감지는 `xcgcd`가 없는 URL에서만 시작/재연결 루프에 연결되며, 기존 `xcgcd`가 있으면 원 URL을 유지
- **리다이렉트 대응**: 메인 페이지로 이동 시 해당 위원회의 '생중계' 버튼 자동 클릭
- **생중계 목록 선택 UI**: '📡 생중계 목록' 버튼을 통해 현재/종료 방송을 함께 확인할 수 있고, `xcgcd`가 있는 `종료/예정` 항목은 확인 후 URL만 채우며 dialog가 열려 있는 동안 목록은 자동 새로고침된다 (`LiveBroadcastDialog`)

### 6.3 자동 파일명 생성 (#28)
- 형식: `{날짜}_{위원회명}_{시간}.확장자`
- 예: `20260122_법제사법위원회_134500.txt`
- TXT/SRT/VTT/DOCX/RTF 저장에 적용 (HWP는 기본 파일명 사용)

### 6.4 SQLite 데이터베이스 (#26)
- `database.py` 모듈의 `DatabaseManager` 클래스
- 세션 저장 시 자동으로 DB에도 저장
- DB load는 JSON 세션과 동일한 메타데이터 fidelity를 목표로 하며, additive migration으로 기존 DB를 확장한다.
- 메뉴: 데이터베이스 → 세션 히스토리 / 자막 검색 / 전체 통계
- DB 검색 결과에서 `세션 불러오기`와 `결과로 이동(sequence focus)`를 지원

### 6.5 자막 병합 (#20)
- 메뉴: 도구 → 자막 병합 (Ctrl+Shift+M)
- 여러 세션 파일을 하나로 병합
- 옵션: 중복 제거, 시간순 정렬, dedupe 기준(`보수적 같은 초` / `기존 30초 버킷`)

### 6.6 상임위원회 xcode 최신화 (v16.8)
- 재정경제기획위원회(65), 성평등가족위원회(63) 등 최신화
- 정무위원회(26) 신규 추가 및 약칭 매핑 보강

