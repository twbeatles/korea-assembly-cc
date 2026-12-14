# Project Audit

감사일: **2026-12-14 (Asia/Seoul)** · 대상: **v16.15.2 / working tree (`6cfec3d` + 미커밋 `site-drift.yml` schedule 제거·관련 테스트 수정)**

## 후속 조치 (2026-12-14 구현, v16.15.3)

감사 당일 같은 세션에서 아래 항목을 구현·검증했다. 조치 내용은 §4·§5의 권고와 같다.

| 항목 | 조치 | 회귀 테스트 (`tests/test_audit_followup_20261214.py`) |
|---|---|---|
| ISSUE-001 | undo 스냅샷에 `saved_revision` 기록. 스냅샷 이후 저장이 있었으면 복원 후 dirty | 저장 후 undo → dirty, 저장 없는 undo → clean 유지 |
| ISSUE-002 | `_auto_save_after_terminal_capture`를 error·finished·subtitle_not_found 분기에서 모달보다 먼저 호출 | 종료 메시지 4종 트리거·순서, 중지 중 비호출 |
| ISSUE-003 | `format_db_timestamp_kst`로 히스토리·검색 시각을 KST로 표시(저장은 UTC 유지) | 변환 경계·빈 값·형식 오류, 두 표시 함수 |
| ISSUE-004 | 보존 정리를 `session_save_done` 성공 뒤로 이동, 수동 저장 경로는 원장에서 제외, 실패 시 대기 경로 초기화 | 시작 거부 시 무삭제, 성공 시 정리, 수동 덮어쓰기 원장 제외, 실패 초기화 |
| ISSUE-005 | `_coerce_settings_text`로 INI list 값을 문자열로 정규화 | 실제 QSettings INI 왕복 |
| TEST-HANG | 공용 real-Qt fixture(`qt_window`)에서 E-4 자동 저장 비활성화(전용 테스트가 커버). 종료 분기 자동 저장이 시작한 뒤 teardown `close()`가 낡은 revision의 `session_save_done`을 처리해 dirty를 되살려 종료 확인 모달에서 영원히 멈추던 hang 해소 | 전체 pytest 868 passed·22 skipped(29.39s, hang 전 91.5s대·무한 대기) |
| D-1~D-3 | AGENTS §6·10-2, 핸드오프 M-1, README 자동 저장 문구 갱신 | `test_update_documentation.py` |

미조치: **G-1**(방송 종료·무자막 감지)은 동작 방식(알림/자동 중지)과 Chrome 확장 parity 결정이 필요해 보류. **S-1**은 기존 계약 테스트(`tests/test_audit_followup_20261105.py::test_recovery_scan_has_global_budgets_and_cancellation`)가 "한도 초과는 예외로 알린다"를 의도적으로 고정하고 있어, 도달 가능성 측정 없이 바꾸지 않기로 하고 보류했다(구현 시도 후 되돌림). **S-2·S-3**은 측정 전 구조 변경이라 보류.

---

기능 구현·런타임 안정성 중심의 전체 감사다. 감사 시점에는 제품 코드를 수정하지 않았고 이 리포트만 작성했다(조치는 위 "후속 조치" 참고). 이전 감사(2026-12-12판, v16.15.0 배치 대상 8건)는 v16.15.1에서 전부 조치됐고 git 이력에 보존된다. 이번 감사는 그 후속 조치가 실제로 닫혔는지 확인하고, 이전 감사가 범위 밖으로 둔 영역(세션 dirty/undo 계약, worker 종료 경로, DB 표시 시간대, 설정 로드, 복구 탐색, 업데이트 설치)을 다시 추적했다.

---

## 1. Executive Summary

**전체 상태: 양호.** 파이프라인 코어, 원자 저장(`tempfile`+`fsync`+`os.replace`), `save_operation_id` 멱등 저장, 큐 포화 시 coalescing·overflow 보존, 업데이트 서명·해시·롤백 같은 핵심 방어선은 코드와 테스트에 그대로 있다. 전체 pytest는 853 passed·21 skipped로 통과했다. 이전 감사 8건의 조치(아카이브 이동, KST 날짜 필터, 자동 저장 보존, 위원회 비동기 캐시 등)도 코드에서 확인했다.

**전체 위험도: Low~Medium.** Critical 0건, High 0건, Medium 3건, Low 2건을 보고한다. 데이터를 파괴하는 경로는 찾지 못했다. 다만 **"지금 화면의 내용이 저장되어 있다"는 앱의 판단이 실제와 어긋나는 경로**가 두 곳 있다.

| 순위 | 문제 | 심각도 / 신뢰도 |
|---|---|---|
| 1 | 저장 후 되돌리기(Ctrl+Z)를 하면 내용이 바뀌었는데도 세션이 "저장됨"으로 표시되어, 종료·불러오기·시작 시 저장 확인을 건너뜀 (ISSUE-001) | Medium / Confirmed(재현) |
| 2 | 수집이 오류·재연결 소진·자막 없음으로 스스로 끝나면 "수집 종료 시 자동 저장"이 실행되지 않음. 무인 수집에서 가장 흔한 종료 경로다 (ISSUE-002) | Medium / Confirmed |
| 3 | DB 히스토리·검색 결과가 UTC 시각을 그대로 표시해 9시간 어긋남. 날짜 필터는 KST라 결과 날짜가 필터와 모순돼 보임 (ISSUE-003) | Medium / Confirmed(재현) |
| 4 | 자동 저장 보존 정리가 저장 성공 전에 실행되고, 사용자가 덮어쓴 파일도 정리 대상에 남음 (ISSUE-004) | Low / Confirmed |
| 5 | portable 모드에서 `settings.ini`의 키워드 값을 손으로 고치면 시작할 때마다 오류로 종료됨 (ISSUE-005) | Low / Confirmed(재현) |

**데이터 손상·유실 가능성: 파괴 없음, 조건부 미저장 1건.** ISSUE-001은 사용자가 되돌린 내용이 저장 확인 없이 메모리에서 사라질 수 있는 경로다. 되돌린 내용은 원래 파일이나 DB의 이전 계보 행에 남아 있으므로 복원할 수는 있다. 하지만 앱은 그 사실을 알려주지 않는다. ISSUE-002는 dirty 프롬프트, 5분 자동 백업, runtime archive가 그대로 보호하므로 유실로 이어지지 않는다. ISSUE-004는 JSON만 지우고 DB 행은 유지한다.

## 2. Project Understanding

### 목적

국회 인터넷의사중계(`assembly.webcast.go.kr`)의 AI 자막을 Selenium/Chrome으로 실시간 수집하고, 편집·검색·내보내기(TXT·SRT·VTT·CSV·DOCX·HWPX·HWP·RTF·JSON)와 SQLite 히스토리 관리를 하는 PySide6 데스크톱 앱이다. 주 대상은 Windows이고(`process_wait`·`os.startfile`·HWP COM), 저장 경로 정책에는 비-Windows XDG 분기도 있다. 형제 제품인 Chrome 확장과는 `parity/` 계약·벡터로 수집 의미론을 맞춘다.

### 구조

- **엔트리포인트**: `국회의사중계 자막.py` `main()` — 일반 실행, `--smoke`, `--smoke-instantiate-window`, `--smoke-storage-preflight`, `--apply-update`/`--recover-update`(업데이트 helper).
- **`core/`**: 설정 facade(`config_impl/`), 파이프라인(`subtitle_pipeline*`, `live_capture_impl/`, `fallback_commit.py`), 저장(`file_io.py`, `resource_budget.py`, `recovery_candidates.py`, `runtime_archive_owner.py`), DB(`database_impl/` core·schema·sessions·search_stats·fts), 업데이트(`update_manifest.py`, `update_installer.py`), URL 정책·live list.
- **`ui/`**: `MainWindow` 파사드 + `main_window_impl/`의 책임별 mixin(capture·pipeline·persistence·runtime_lifecycle·database_dialogs·view·ui). 공통 `self` 계약은 `MainWindowHost`(`ui/main_window_types.py`).

### 실행 흐름 (입력 → 결과)

```text
URL 입력 → url_policy 검증 → _start (dirty 확인) → Worker 스레드(Selenium)
 → live_list/페이지에서 xcgcd 보완 → Observer 주입 / structured probe
 → message_queue(maxsize 500, run_id envelope, sequence) → UI 100ms 타이머
 → _prepare_preview_raw → 파이프라인(GlobalHistory+Suffix) → capture_state.entries
 → 렌더·알림·실시간 TXT·segment flush(2,000개)·5분 백업·recovery 포인터
중지 → drain/finalize ×2 → _reset_ui → (E-4) 자동 저장 → 백그라운드 JSON 스트리밍 저장
 → DBWorker(save_session, 단일 트랜잭션) → app_control_queue → session_save_done(revision 일치 시 dirty 해제)
```

### 저장 방식

저장소 루트는 3모드다(development=repo root, portable=EXE 폴더+`settings.ini`, frozen 기본 `%LOCALAPPDATA%\AssemblySubtitle\Extractor`). SQLite `subtitle_history.db`(WAL, 스레드별 연결, `RLock` 직렬화, `created_at DEFAULT CURRENT_TIMESTAMP`=UTC), 세션 JSON(`sessions/`, 자동 저장 원장 `auto_save_ledger.json`), 자동 백업(`backups/`), runtime archive(`backups/runtime_sessions/<run>/` manifest+segment+tail, owner lease), `session_recovery.json`, 실시간 TXT(`realtime_output/`, 배타 생성), URL 히스토리·프리셋 JSON, QSettings(레지스트리 또는 INI)를 쓴다.

### 외부 의존성

PySide6, Selenium 4(Chrome·WebDriver 자동 관리), 국회 `live_list.asp` API·플레이어 페이지 DOM(가장 잦은 외부 변경 요인), python-docx·pywin32(선택), 내장 Ed25519 공개키 기반 업데이트 manifest, Rust 확장(`.pyd`, x64 전용, ARM64는 Python fallback).

## 3. Audit Coverage & Limitations

### 확인한 모듈

`core/file_io.py`, `core/database_impl/`(core·schema·sessions·search_stats), `core/recovery_candidates.py`, `core/update_installer.py`, `ui/main_window_common.py`(두 큐 래퍼), `pipeline_queue.py`(worker·control 메시지 포화 처리), `pipeline_messages.py`(error·finished·subtitle_not_found·session_save_done·reflow_done·세션 로드 완료), `pipeline_stream.py`(`_replace_subtitles_and_refresh`·finalize), `runtime_lifecycle_stop.py`(`_stop` 전체), `runtime_lifecycle_shutdown.py`(`closeEvent`), `runtime_driver.py`(실시간 저장·undo·revision/dirty), `runtime_state.py`(설정 로드), `persistence_session_save.py`(자동 저장·원장·보존·스냅샷 저장), `persistence_session_deferred.py`(dirty 보호), `persistence_session_recovery.py`, `persistence_runtime_archive.py`(archive 정리), `database_worker.py`(DBWorker·결과 처리), `database_dialogs_base.py`(DB 세션 스트리밍 로드), `database_dialogs_history.py`·`database_dialogs_search.py`(표시 형식), `view_editing.py`(파괴적 편집·undo 스냅샷), `capture_live.py`(생중계 감지), `국회의사중계 자막.py` `main()`, `.github/workflows/*.yml`, `README.md`·`AGENTS.md`·`CLAUDE.md`·`GEMINI.md`·`CHANGELOG.md`·`docs/REMAINING_WORK_HANDOFF.md`.

### 분석 도구

- **CodeGraph MCP(`codegraph_explore`)**: 이번 세션에서 사용했다. 파일 I/O 호출자(`canonical_path_key` 18곳·`atomic_write_text` 7곳·`next_available_path` 8곳), 큐 경로(`_emit_control_message` → `AppControlMessageQueue.put_nowait`), `_stop` → `_finalize_pending_subtitle` → `_finalize_subtitle` 흐름, `_maybe_auto_save_session_on_stop`의 호출자(제품 코드에서 `runtime_lifecycle_stop.py` 1곳뿐), `closeEvent` → `_run_after_dirty_session_action` 경로를 확인했다. 결과는 원본 열람과 Grep으로 교차 확인했다.
- **보조**: Grep(호출점 전수 확인), 직접 열람, scratchpad 재현 스크립트(저장소 밖, 제품 코드 무변경).

### 수행한 테스트·검증

| 검증 | 결과 |
|---|---|
| `pytest -q -x --ignore=tests/test_live_contract_smoke.py` (Windows 11 **ARM64**, Python 3.15 arm64) | **853 passed, 21 skipped, 종료 코드 0** (91.5s). `-rs`로 다시 실행해도 같은 결과(52.5s) |
| `python scripts/check_before_push.py --pyright-only` | **pyright 1.1.414 errors=0 warnings=0 (225 files)** + parity sync 통과, 종료 코드 0 |
| ISSUE-001 재현 스크립트(`MainWindow.__new__` + 실제 revision/undo 메서드) | 저장 후 dirty=False·undo 스냅샷 유지 → undo 후 내용 복원·**dirty=False** 확인 |
| ISSUE-003 재현 스크립트(임시 DB, 실제 `DatabaseManager`·표시 함수) | 로컬 21:12:11에 저장한 세션이 히스토리에 **`[2026-12-14 12:12:11]`** 로 표시. 같은 날 KST 필터로는 1건이 정상 조회됨 |
| ISSUE-005 재현 스크립트(PySide6 `QSettings` INI) | 앱이 쓴 값은 따옴표로 감싸져 `str`로 읽힘. 손으로 고친 `highlight_keywords=a,b`는 **`list`** 로 반환됨 |
| 테스트 후 운영 데이터 확인 | 저장소 루트 `subtitle_history.db`(12-13 수정본)·`sessions/`(비어 있음)는 변경 없음. B-1(원장 경로) 수정이 유효함. 재현 스크립트와 테스트가 개발 모드 `logs/subtitle.log`에 로그를 추가한 것 외에는 쓰기가 없었다 |

### 미확인 영역

- 실사이트 수집, live contract smoke(`RUN_LIVE_SMOKE`), `site-drift.yml`·CI 실제 실행, PyInstaller 빌드와 frozen smoke, 업데이트 helper의 실제 EXE 교체, 트레이 풍선과 작업 표시줄 깜빡임은 실행하지 않았다.
- 비-Windows 실행(XDG 경로)은 코드만 읽었고 실행하지 않았다.
- 수 시간 규모의 장시간 수집 부하(대용량 `save_session` 락 점유 시간, 복구 탐색 한도 도달)는 측정하지 않았다. 관련 항목은 §5 Speculative로만 둔다.
- 파이프라인 코어 의미론은 직전 작업(v16.15.2 P-1~P-3)에서 검증됐고 이번 스위트의 parity 계약 테스트도 통과해 다시 감사하지 않았다. 다만 **이 환경은 ARM64라 Rust 차등 테스트 2건이 skip**됐다(`test_rust_python_parity.py:168·267`, 문서화된 정책상 허용). x64 Rust 경로는 이번에 검증하지 않았다.
- **QtWebEngine이 없어 브라우저 DOM 기반 Chrome parity 테스트 17건이 skip**됐다(`test_capture_chrome_parity_p1.py`, `test_support/browser_dom.py`). 실제 DOM probe JS 동작은 이번 실행으로 보증되지 않는다. 나머지 skip 2건은 soak 테스트(`KACC_SOAK_SECONDS` 미지정)와 pyright in-process fallback(subprocess 가능 환경이라 생략)이다.

## 4. Findings

### [ISSUE-001] 저장 후 되돌리기(undo)하면 변경된 내용이 "저장됨"으로 표시됨

- **위치**: `ui/main_window_impl/runtime_driver.py:299-314` `_store_destructive_undo_snapshot`(스냅샷 시점의 `dirty` 기록), `runtime_driver.py:320-367` `_restore_last_destructive_change`(`:359-362`에서 기록된 dirty로 복원하고 False면 `_clear_session_dirty()`). 저장 완료 경로가 undo를 무효화하지 않는 곳: `ui/main_window_impl/pipeline_messages.py:441-503`(`session_save_done`), `ui/main_window_impl/persistence_session_save.py:451-471`(`_prompt_write_session_snapshot`).
- **심각도 및 우선순위**: **Medium / P1.** 사용자의 편집 결과가 저장 확인 없이 버려질 수 있는 유일한 경로다. 다만 되돌린 내용은 이전 파일과 DB 계보에 남아 있어 복원할 수 있다.
- **신뢰도**: **Confirmed.** 재현 스크립트로 확인했다.
- **문제 및 발생 조건**: ① 세션을 불러오거나 저장해 clean 상태가 된다. ② 파괴적 작업(줄넘김 정리, 병합, 전체/내용 지우기, 일괄 편집)을 한다. 이때 스냅샷에는 `dirty=False`가 기록되고 세션은 dirty가 된다. ③ 세션을 저장한다. `session_save_done`이 dirty를 해제하지만 undo 스냅샷은 남는다. ④ Ctrl+Z를 누른다. 내용은 ② 이전으로 돌아가는데, 스냅샷의 `dirty=False`를 그대로 적용해 `_clear_session_dirty()`가 호출된다. 이제 화면 내용은 마지막 저장본(②의 결과)과 다른데도 dirty가 아니다.
- **실제 영향**: `_confirm_dirty_session_action`(`persistence_session_deferred.py:81`)이 dirty가 아니라고 보고 바로 진행한다. 그래서 **앱 종료(`runtime_lifecycle_shutdown.py:338`), 세션·DB 불러오기, 복구, 추출 시작, 업데이트 설치에서 저장 확인이 나오지 않는다.** 사용자는 되돌린 상태가 보존됐다고 믿지만, 마지막 저장본·DB 최신 계보는 되돌리기 전 내용이다. `current_db_session_id`·lineage도 저장본 기준으로 남는다.
- **코드·테스트 근거**: 재현 출력은 `저장 후 dirty: False / undo 스냅샷 유지: True` → `undo 복원 내용: ['원본 1', '원본 2']` → `undo 후 dirty: False`였다. 기존 테스트 `tests/test_ui_ux_plan_20260327.py:630`은 "스냅샷 시점의 dirty를 복원한다"는 현재 동작을 고정할 뿐, 중간에 저장이 낀 경우는 다루지 않는다.
- **반증 검토 및 보호 장치**: undo 스냅샷을 지우는 곳(`_clear_destructive_undo_state`·`_invalidate_destructive_undo`)을 전수 확인했다. 세션 로드 완료(`pipeline_messages.py:135`), 추출 시작(`runtime_lifecycle_extraction.py:210`), 수집 commit(`pipeline_stream.py:146`, `pipeline_state.py:324·776`), 단건 편집(`view_editing.py:305`), undo 자신(`runtime_driver.py:367`)뿐이고 **저장 완료 경로에는 없다.** 저장 이전에 undo하면(②→④) 스냅샷의 clean 상태가 실제로 맞으므로 문제가 없다. 결함은 "중간 저장" 조건에서만 생긴다. revision 카운터(`_session_revision`)도 undo 시 증가하지 않아 이 상황을 막지 못한다.
- **호출 관계 및 영향 범위**: `_restore_last_destructive_change` ← Ctrl+Z 단축키·편집 메뉴. 영향은 dirty를 판정하는 모든 확인 흐름(`_run_after_dirty_session_action` 호출 7곳)과 E-4 자동 저장(수집 중에는 undo가 비활성이라 직접 영향은 없음)이다.
- **권장 수정 방향**: 저장 완료 시점의 revision과 undo 스냅샷의 revision을 비교한다. 가장 단순한 안은 ① undo 복원은 항상 `_mark_session_dirty()`로 처리하고, 스냅샷 이후 저장이 없었을 때만 clean을 복원하는 것이다. 이를 위해 스냅샷에 `saved_revision_at_snapshot`을 기록하고, 복원 시 `_session_saved_revision`이 같을 때만 clean으로 둔다. 대안은 ② 저장 완료(`session_save_done`·동기 저장) 시 undo 스냅샷을 무효화하는 것인데, 사용자가 저장 후 되돌리기를 못 하게 되므로 ①을 권장한다.
- **회귀 테스트**: clean 로드 → 스냅샷 저장 → `_mark_session_dirty` → `_clear_session_dirty(saved_revision=현재)` → `_restore_last_destructive_change` 순서로 실행했을 때 `_has_dirty_session()`이 True일 것. 저장 없이 undo하면 기존처럼 False일 것(`test_ui_ux_plan_20260327.py:630` 유지).

### [ISSUE-002] 수집이 스스로 끝나면 "수집 종료 시 자동 저장"이 실행되지 않음

- **위치**: 제품 코드의 유일한 호출점은 `ui/main_window_impl/runtime_lifecycle_stop.py:122`(사용자 `_stop`)다. 미호출 종료 경로: `ui/main_window_impl/pipeline_messages.py:386-395`(`error`), `:397-433`(`finished`, 재연결 소진 포함), `:613-628`(`subtitle_not_found`). 문서: `README.md:385` "수집 종료 시 세션 자동 저장(기본 ON)".
- **심각도 및 우선순위**: **Medium / P1.** E-4는 무인·헤드리스 수집을 겨냥한 기능인데, 무인 수집이 가장 자주 끝나는 경로(네트워크 단절 → 재연결 5회 소진, worker 오류)에서 동작하지 않는다.
- **신뢰도**: **Confirmed.** CodeGraph와 Grep 모두 `_maybe_auto_save_session_on_stop` 호출자를 `_stop` 1곳으로 확인했다. 세 종료 분기 모두 `_finalize_terminal_capture_state` → `_retire_capture_run` → `_reset_ui`로 끝나고 저장 호출이 없다.
- **문제 및 발생 조건**: 자동 저장 ON 상태에서 수집 중 worker가 `error`, `finished(success=False/True)`, `subtitle_not_found`를 보내 스스로 끝난다.
- **실제 영향**: 수집분이 `sessions/`·DB에 자동 기록되지 않는다. 세션은 dirty로 남으므로 종료 시 저장 확인이 나오고 5분 백업도 있어 **유실은 아니다.** 그러나 사용자가 자리를 비운 동안 끝난 수집은 DB 검색에 나오지 않는다. `error` 분기는 `QMessageBox.critical` 모달까지 띄워, 사용자가 돌아올 때까지 다른 후속 동작도 없다.
- **코드·테스트 근거**: `tests/test_enhancement_phase12.py:270-307`, `tests/test_audit_followup_20261212.py:366-402`는 `_maybe_auto_save_session_on_stop`을 직접 호출하는 단위 테스트뿐이다. worker 종료 메시지에서 자동 저장이 트리거되는지 검증하는 테스트는 없다.
- **반증 검토 및 보호 장치**: `_is_stopping` 중에 들어온 종료 메시지는 멱등 흡수되고 `_stop`이 자동 저장을 맡으므로 중복 저장은 없다. 자동 저장 함수 자체에 `for_app_exit`·dirty·`_session_save_in_progress` 가드가 있어, 종료 경로에서 호출해도 중복 실행이나 빈 세션 저장 위험은 낮다.
- **호출 관계 및 영향 범위**: worker → `message_queue` → `_handle_message` 종료 분기 3곳. 수정 범위는 이 3곳이다. 앱 종료 중인 경우는 `closeEvent`의 dirty 흐름이 이미 맡고 있다.
- **권장 수정 방향**: 세 종료 분기의 `_reset_ui()` 직후에 `_maybe_auto_save_session_on_stop(for_app_exit=self._is_exit_in_progress())`를 호출한다. 모달 `QMessageBox.critical`보다 먼저 호출해야 저장이 사용자 응답을 기다리지 않는다. 의도적으로 "사용자 중지에만" 저장하는 설계라면 README·메뉴 문구를 "수집 중지 시"로 고치고 그 결정을 기록한다.
- **회귀 테스트**: 자동 저장 ON·dirty 상태에서 `_handle_message(win, "finished", {"success": False, "error": "x"})`, `"error"`, `"subtitle_not_found"`를 각각 보내면 `_start_async_session_snapshot_save`가 1회 호출될 것. `_is_stopping=True`에서는 호출되지 않을 것.

### [ISSUE-003] DB 히스토리·검색 결과가 UTC 시각을 그대로 표시함 (9시간 차이)

- **위치**: `ui/main_window_impl/database_dialogs_history.py:25` `_format_db_history_item`(`created_at[:19]`), `ui/main_window_impl/database_dialogs_search.py:44` `_format_db_search_item`(`created_at[:10]`). 원천: `core/database_impl/schema.py:23`(`DEFAULT CURRENT_TIMESTAMP`, SQLite UTC). 대조: `core/database_impl/search_stats.py:11-22·66-77`(필터는 KST로 환산).
- **심각도 및 우선순위**: **Medium / P2.** 모든 세션의 표시 시각이 9시간 이르다. KST 00:00~08:59에 저장한 세션은 날짜까지 전날로 보인다. v16.15.1에서 필터만 KST로 고쳐, 필터와 표시가 서로 모순되는 상태가 됐다.
- **신뢰도**: **Confirmed.** 임시 DB로 재현했다.
- **문제 및 발생 조건**: 항상 발생한다. 날짜가 어긋나는 것은 KST 오전 9시 이전에 저장한 세션이다(오전 회의는 이 구간에 흔히 시작한다).
- **실제 영향**: 사용자가 히스토리에서 세션을 시각으로 식별할 때 틀린 정보를 본다. 예를 들어 "12-14 08:30 본회의"가 `[2026-12-13 23:30:00]`으로 보인다. 날짜 필터 `2026-12-14`로 검색하면 결과 줄이 `[2026-12-13]`로 표시돼 필터가 고장 난 것처럼 보인다. 데이터 자체는 정확하다.
- **코드·테스트 근거**: 재현 출력은 `로컬 시각: 2026-12-14 21:12:11` / `DB created_at: 2026-12-14 12:12:11` / `히스토리 표시: [최신] [2026-12-14 12:12:11] 본회의 …`였다. `tests/test_ui_ux_plan_20260327.py:894`는 계보 배지만 검증하고 시간대는 검증하지 않는다.
- **반증 검토 및 보호 장치**: 정렬(`ORDER BY created_at`)과 계보 비교는 같은 UTC 문자열끼리라 정확하다. 결함은 표시 계층에만 있다. 세션 JSON의 `created`는 로컬 `datetime.now().isoformat()`이라 이 문제가 없다.
- **호출 관계 및 영향 범위**: 히스토리 다이얼로그 목록, 추가 로드, 삭제 후 갱신, 검색 결과·더 보기. DB 계층은 바꿀 필요가 없다.
- **권장 수정 방향**: 표시 함수 2곳에 공용 helper(`utc_db_text → KST 문자열`)를 하나 두고 변환한다. `search_stats.py`의 `_KST`와 같은 정의를 재사용한다. DB 값은 UTC로 유지한다(기존 행·필터와의 호환을 위해 저장 형식은 바꾸지 않는다).
- **회귀 테스트**: `created_at="2026-12-13 23:30:00"` 행을 입력하면 히스토리 표시에 `2026-12-14 08:30:00`이, 검색 표시에 `[2026-12-14]`가 나올 것. 빈 값이나 형식 오류는 원문을 그대로 표시할 것.

### [ISSUE-004] 자동 저장 보존 정리가 저장 성공 전에 실행되고, 덮어쓴 파일도 정리 대상에 남음

- **위치**: `ui/main_window_impl/persistence_session_save.py:195-223` `_prune_old_auto_saved_sessions`, 호출 순서 `:263`(정리) → `:272`(저장 시작).
- **심각도 및 우선순위**: **Low / P3.**
- **신뢰도**: **Confirmed.** 코드 순서상 확정이다. 덮어쓰기 시나리오는 사용자의 명시적 선택이 필요하다.
- **문제 및 발생 조건**: (a) 저장 시작이 거부되거나(종료 중) 백그라운드 저장이 실패해도(디스크 부족 등) 가장 오래된 자동 저장 JSON은 이미 삭제된 뒤다. (b) 사용자가 수동 "세션 저장"에서 기존 자동 저장 파일을 골라 덮어쓰면, 그 경로가 원장에 남아 있어 30회 뒤 자동 정리로 삭제된다.
- **실제 영향**: JSON만 지워지고, 같은 내용의 DB 행은 유지되므로(`save_session`은 JSON과 함께 DB에 기록) DB 히스토리에서 복원할 수 있다. (b)는 DB 저장이 실패한 경우(`db_available=False`)에만 실제 유실이 된다.
- **반증 검토 및 보호 장치**: 정리 대상은 원장에 있고 `SESSION_DIR` 바로 아래에 있는 파일로 한정된다(`_in_scope`). 저장소 밖 경로는 건드리지 않는다. 원장 경로도 B-1에서 저장소 재지정을 따라가도록 고쳐졌다(이번 테스트 후 저장소 루트 `sessions/`가 비어 있음을 확인).
- **권장 수정 방향**: 정리를 `session_save_done`(저장 성공) 처리로 옮기고, 성공한 경로만 원장에 추가한다. 수동 저장 경로가 원장에 있으면 원장에서 뺀다(사용자가 소유권을 가져간 것으로 본다).
- **회귀 테스트**: 원장 30개 상태에서 저장 시작이 거부되면 파일 30개가 그대로일 것. 원장에 있는 경로로 수동 저장하면 원장에서 빠질 것.

### [ISSUE-005] portable `settings.ini`의 키워드 값을 손으로 고치면 시작할 때마다 오류로 종료됨

- **위치**: `ui/main_window_impl/runtime_state.py:117-139`(`self.settings.value("highlight_keywords", "")`·`"alert_keywords"`를 `type` 없이 읽은 뒤 `.split(",")`).
- **심각도 및 우선순위**: **Low / P3.**
- **신뢰도**: **Confirmed.** PySide6로 재현했다.
- **문제 및 발생 조건**: portable 모드(`settings.ini`)에서 사용자가 `highlight_keywords=특검,예산`처럼 따옴표 없이 값을 고친다. Qt INI 파서는 따옴표 없는 쉼표 값을 `list`로 반환하고, 그러면 `.split`에서 `AttributeError`가 난다. 앱이 직접 쓴 값은 따옴표로 감싸져(`"특검,예산"`) 문제가 없다.
- **실제 영향**: `MainWindow()` 생성이 실패한다. `main()`의 최상위 `except`(`국회의사중계 자막.py:510-516`)가 "프로그램 실행 중 오류 발생: 'list' object has no attribute 'split'"를 띄우고 종료한다. INI를 고치거나 지우기 전까지 매번 재발한다.
- **반증 검토 및 보호 장치**: 레거시 키 `keywords`(`:119`)와 `layout.py:280`은 `type=str`을 쓴다. 레지스트리(비-portable)에서는 문자열로 저장돼 재현되지 않는다.
- **권장 수정 방향**: 두 값을 읽을 때 `list`면 `",".join`, 그 밖의 값은 `str()`로 정규화하는 작은 helper를 둔다. 다른 `type=bool/int` 설정은 Qt 변환이 실패하면 기본값을 돌려주므로 이번 범위에 들지 않는다.
- **회귀 테스트**: INI에 `highlight_keywords=a,b`(따옴표 없음)를 두고 설정 로드 함수를 호출하면 `keywords == ["a", "b"]`이고 예외가 없을 것.

## 5. Potential Functional Gaps

### 확인된 공백 (Confirmed)

- **G-1. 방송 종료·장시간 무자막 감지 없음.** `xstat`은 생중계 선택에만 쓰이고, 수집 중 방송이 끝났거나 N분 동안 자막이 없는 상황을 감지해 종료하거나 알리는 로직이 없다(`idle` 문자열은 연결 상태 라벨뿐). 무인 수집에서는 사용자가 멈출 때까지 수집이 계속되고, ISSUE-002를 고쳐도 "방송 종료 → 자동 저장"으로 이어지지 않는다. 무인 수집이 제품 목표(E-1·E-4)인 만큼 가장 큰 기능 공백이다.
- **G-2. worker 종료 시 자동 저장 없음.** ISSUE-002와 같은 건이다.

### 가능성 높은 공백 (Likely)

- **G-3. undo와 저장 상태 연동 부재.** ISSUE-001의 일반화다. undo·redo 모델이 revision 체계와 분리돼 있어, 앞으로 redo나 다단계 undo를 넣으면 같은 문제가 커진다.

### 검증 필요 가설 (Speculative — 확인된 버그 아님)

- **S-1. 복구 후보 탐색이 한도 하나만 넘어도 전체 실패.** `discover_recovery_candidates`는 runtime 디렉터리 순회 1만 경로(`paths`)나 총 256MB(`total_bytes`)를 넘으면 예외를 던지고, 호출부는 "복구 후보 검색 실패" 토스트만 띄운다(`persistence_session_recovery.py:147·183`). 그 시점까지 찾은 유효 후보도 버려진다. 다만 archive는 최근 3개·7일 보존 정책(`persistence_runtime_archive.py:436-445`)으로 정리되므로 실제 도달 가능성은 측정하지 않으면 판단할 수 없다. 장시간 세션 3개와 백업 상한을 기준으로 파일 수와 바이트를 한 번 계산해 보기를 권장한다.
- **S-2. `iter_session_subtitles`가 generator 안에서 DB `RLock`을 쥔 채 yield함.** DB 세션 로드 중에는 DBWorker 스레드가 락을 소비 루프 전체 동안 점유한다(`sessions.py:94-109`). 예산 초과나 취소 예외가 나도 CPython 참조 해제로 같은 스레드에서 generator가 닫혀 락이 풀리는 것으로 보이지만, `holder["error"]`처럼 예외 객체를 오래 보관하는 경로와 겹치면 해제가 늦어질 수 있다. 현재 이 iterator는 비동기 `_run_db_task`(holder 없음)에서만 쓰여 실제 문제는 확인하지 못했다. 소비 루프를 락 밖으로 빼는(배치 단위 fetch 후 락 해제) 구조 개선 후보로만 기록한다.
- **S-3. 대용량 `save_session` 동안 다른 DB 작업 대기.** `save_session`은 전체 트랜잭션 동안 `RLock`을 쥐고, 그 안에서 runtime segment 파일을 읽는다. 모든 DB 작업이 DBWorker 하나로 직렬화돼 있어 UI 프리즈는 아니지만(위원회 목록도 v16.15.1에서 비동기화됨), 저장 중에 연 검색·히스토리는 대기한다. 체감 시간은 측정하지 않았다.

### 기각한 가설 (기록용)

- 제어 큐 포화로 `db_task_result`가 유실되어 `_db_tasks_inflight`가 영구 잠김 → `db_task_result/error`는 task별 coalescing 키로 보존된다(`pipeline_queue.py:546-581`). 기각.
- 업데이트 교체 중 크래시로 EXE 소실 → 다음 실행에서 `_recover_interrupted_replacement`가 복원하고, helper 옆에 `.cmd` 복구 런처가 미리 생성된다. smoke 실패·타임아웃도 롤백된다. 기각.
- 테스트가 운영 DB나 세션 원장을 덮어씀 → 이번 실행 후 저장소 루트 DB 수정 시각과 `sessions/`가 그대로였다. 기각(B-1 수정 유효).

## 6. Documentation Mismatches

| # | 문서 | 코드 현실 | 판단 |
|---|---|---|---|
| D-1 | `AGENTS.md:291` "주 1회 사이트 드리프트 워크플로", `docs/REMAINING_WORK_HANDOFF.md:24` "주 1회", 직전 `PROJECT_AUDIT.md`의 "주간 계약 점검" | working tree의 `.github/workflows/site-drift.yml`은 `schedule`을 제거하고 `workflow_dispatch`만 남김(미커밋) | 불일치. 해당 변경을 커밋할 때 AGENTS §6을 "수동 실행 전용(업무시간)"으로 고쳐야 한다. `CHANGELOG.md:30`은 v16.15.0 당시 기록이라 이력으로 유지하되, 다음 버전 항목에 변경을 적는다 |
| D-2 | `README.md:385` "수집 종료 시 세션 자동 저장" | 사용자 중지에만 동작 | 불일치(ISSUE-002) |
| D-3 | `AGENTS.md:10-2` "모든 세션 mutation은 `_session_revision`을 증가시킨다" | undo 복원은 revision을 올리지 않고 dirty를 스냅샷 값으로 되돌림 | 불일치(ISSUE-001의 근거) |
| D-4 | `AGENTS.md:273` "전체 pytest 853 passed" | 이번 실행 853 passed·21 skipped | 일치 |
| D-5 | `README.md` 첫 줄 v16.15.2, `AGENTS.md` §1·§6 v16.15.2 | 일치 | 일치 |

## 7. Recommended Fix Plan

### 즉시 수정 (각 반나절 이하)

1. **ISSUE-001** undo 복원 시 dirty 판정을 저장 revision 기준으로 바꾸기. 난이도 낮음(스냅샷에 필드 1개, 복원 분기 1곳). 회귀 테스트 2건.
2. **ISSUE-002** 종료 분기 3곳에서 자동 저장 호출. 모달보다 앞에 둔다. 난이도 낮음. 회귀 테스트 3건과 `_is_stopping` 비호출 1건. 의도된 설계라면 README 문구만 수정한다.

### 안정성 개선 (1일 이내)

3. **ISSUE-003** 표시 계층 UTC→KST 변환 helper. 난이도 낮음. 1·2와 독립적이다.
4. **ISSUE-004** 보존 정리를 저장 성공 이후로 옮기고 수동 저장 시 원장에서 제외. 난이도 낮음. ISSUE-002 이후에 하면 자동 저장 경로가 늘어난 상태에서 함께 검증할 수 있다.
5. **ISSUE-005** INI 키워드 값 정규화. 난이도 매우 낮음.
6. **D-1** 미커밋 drift 워크플로 변경을 커밋할 때 AGENTS §6과 핸드오프 문구를 함께 갱신.

### 구조 개선 (계획 필요)

7. **G-1** 방송 종료·무자막 N분 감지 → 상태 알림, 선택적 자동 중지(→ 자동 저장). live_list `xstat` 폴링이나 commit 간격 감시 중 하나를 고른다. Chrome 확장과의 parity 계약 영향도 검토해야 한다. 난이도 중간.
8. **S-1·S-2** 복구 탐색 부분 결과 반환, DB generator 락 범위 축소. 측정 후 판단한다.

의존 순서: 1·2·3·5는 서로 독립이다. 4는 2 이후. 7은 2 이후(종료 경로에서 자동 저장이 동작해야 의미가 있음).

## 8. Test Recommendations

- **단위**: undo–저장–undo 순서의 dirty 판정(ISSUE-001), UTC→KST 표시 변환 경계(23:30 UTC, 빈 값, 형식 오류)(ISSUE-003), INI 리스트 값 정규화(ISSUE-005), 보존 정리 시점(ISSUE-004).
- **통합**: `_handle_message` 종료 메시지 3종 → 자동 저장 트리거 → 실제 `atomic_write_json_stream`과 임시 DB `save_session`까지 기록되는지(현재 자동 저장 테스트는 모두 `_start_async_session_snapshot_save`를 stub한다). 임시 저장소에서 "수집(fake worker) → 재연결 소진 → 자동 저장 → DB 히스토리 표시 시각" 1건.
- **E2E**: 실사이트 smoke는 `RUN_LIVE_SMOKE=1`로 업무시간에 수동 실행한다(schedule 제거 결정과 일치). 방송 종료 감지(G-1)를 구현하면 종료된 방송 URL로 수집을 시작해 상태 알림을 확인하는 수동 체크리스트 항목을 추가한다.
- **동시성**: 대용량 세션(수만 행) `save_session` 진행 중 검색 요청의 대기 시간 측정(S-3). DB 로드 취소 직후 다른 스레드의 DB 접근이 막히지 않는지 확인(S-2).
- **플랫폼**: portable INI 왕복(앱 저장 → 수동 편집 → 로드). 비-Windows XDG 경로 smoke는 CI 매트릭스(`ci.yml`에 3.10·3.15 job 존재)에서 storage preflight가 도는지 확인.
- **불안정 테스트**: 전체 스위트를 2회 실행했고 두 번 모두 853 passed였다. flaky는 관찰되지 않았다.
- **skip 의존 영역**: skip 21건 중 17건이 QtWebEngine 부재로 인한 DOM parity 테스트다. 이 영역은 QtWebEngine이 설치된 x64 CI job에서 실제로 실행되는지(skip 0건인지) 한 번 확인할 것을 권장한다. 확인 전까지는 "CI green"이 DOM probe 회귀를 보증한다고 보면 안 된다.

## 9. Final Assessment

| 축 | 평가 | 근거 |
|---|---|---|
| 기능 정확성 | 양호 | 853 passed. 파이프라인·내보내기·DB 검색 필터·계보 처리가 테스트로 고정돼 있다. 표시 시간대(ISSUE-003)만 일관되게 틀렸다 |
| 안정성 | 양호 | 큐 포화 coalescing·overflow 보존, DBWorker 직렬화, 종료 대기·escalation, 업데이트 롤백이 코드로 확인됐다. 시작 실패는 수기 INI 편집 조건에서만 발생(ISSUE-005) |
| 데이터 무결성 | 조건부 양호 | 원자 저장, operation ID 멱등, revision 기반 dirty 해제, 손상 항목 격리가 있다. 단 undo 경로가 revision 체계를 우회한다(ISSUE-001) |
| 오류 복구 | 양호, 무인 시나리오 공백 | 복구 후보 선택, runtime archive, 업데이트 복구 런처가 있다. worker 자체 종료 시 자동 저장 없음(ISSUE-002), 방송 종료 감지 없음(G-1) |
| 호환성 | 양호 | Windows 경로·대소문자 정규화(`canonical_path_key`), 3모드 저장소, Python 3.10/3.15 CI, ARM64 Rust fallback이 있다. portable INI 수기 편집만 취약 |
| 테스트 신뢰도 | 양호 | 게이트(pytest 853 passed + pyright 0 errors)가 통과한다. 자동 저장·종료 경로는 stub 위주라 통합 검증이 비어 있다. 이 환경(ARM64, QtWebEngine 없음)에서는 Rust 차등과 DOM parity가 skip됐고, 실사이트·빌드·GUI는 이번에 실행하지 않았다 |

**가장 먼저 수정할 문제 3개:**
1. **ISSUE-001** 저장 후 undo의 dirty 오판. 저장 확인 없이 사용자 편집이 버려질 수 있는 유일한 경로다.
2. **ISSUE-002** worker 종료 경로의 자동 저장 누락. 무인 수집 기능의 정면 공백이고, G-1의 전제다.
3. **ISSUE-003** DB 표시 UTC 9시간 차이. 모든 사용자에게 항상 보이고, 직전 KST 필터 수정과 모순된다.
