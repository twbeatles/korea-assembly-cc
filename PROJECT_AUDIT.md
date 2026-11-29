# Project Audit

감사일: **2026-11-29 (Asia/Seoul)** · 대상: **v16.14.17 / main / `0924671`**

기능 구현·런타임 안정성 중심의 일회 감사다. 애플리케이션 코드·테스트·설정은 수정하지 않았다. 2026-11-16 감사(`c607d15` 기준, ISSUE-001~003)와 그 후속 수정(v16.14.17)은 이번 감사의 출발점으로 삼고, 수정이 코드에 남아 있는지와 회귀 테스트 통과 여부를 먼저 확인한 뒤 남은 위험을 감사했다. 이전 보고서 내용은 git 이력에 보존된다.

## 후속 조치 (2026-11-29, 이번 감사 제안 구현)

아래는 이번 감사 §4–§5·§7–§8의 제안 중 구현한 것이다. 원문 §1–§9는 감사 시점의 기록으로 유지한다.

| 항목 | 상태 | 구현 | 회귀 |
|---|---|---|---|
| ISSUE-001 손상 segment 렌더·검색 중단 | Fixed | 렌더·검색 경로에 관대 로더 `_load_runtime_segment_entries_or_skip`(경고 1회 + `runtime_segment_skips` 카운터 + 건너뜀). 내보내기·세션 저장·hydrate는 엄격 유지(손상분 조용히 쓰지 않음). manifest 로드 precheck는 기존 salvage 경로(`_load_runtime_manifest_payload`, `allow_salvage`)가 이미 담당하므로 추가하지 않음 | `test_missing_archive_preserves_export_and_current_session` 2건 통과 (수정 전 결정적 실패 확인), `test_read_global_entries_window_reuses_cached_window` 스텁 시그니처 일치화 |
| ISSUE-002 게이트 타이머 의존 | Fixed | 위 테스트에 `_render_subtitles(force_full=True)` 직접 호출 + 윈도우 읽기 assert 추가 — 타이머 발화와 무관하게 결정적 | 동일 |
| 진단 신호 (Phase 2 일부) | Done | `CaptureQualityState.runtime_segment_skips` 추가·round-trip 고정 | `test_capture_quality_mapping_round_trip_and_sanitizing` 기대값 갱신 |
| 핀/로컬 분기 추적 (Phase 2 일부) | Done | CI `test` 잡에 `pip freeze` 기록 스텝 추가 | — (CI에서 확인) |
| 추정 2건 종결용 카운터 (Phase 2 나머지) | Done | `stable_row_pending_fallback_drops`(stable row 수신 시 대기 후보 존재 시) + `oversized_raw_inputs`(4KB 초과 원본) 추가 | `tests/test_audit_followup_20261129.py` 4건 통과 |
| 읽기 경로 격리 정책 순수 함수화 (Phase 3 일부) | Done | `core/runtime_segment_policy.py::classify_segment_load_failure` 신설, mixin 관대 로더가 위임. budget 초과·未知 예외는 전파 | `tests/test_runtime_segment_policy.py` 손상 입력 벡터 7건 통과 |
| 커밋 지연·reset 타이밍 측정 스크립트 (Phase 3 일부) | Done | `scripts/measure_pipeline_timing.py` 신설 (합성 이벤트 4종, JSON 리포트, `--check` 임계값). 실행 결과 `ok: true` (첫 commit 2000ms·reset 경계 보존·겹침 1건·초과 원본 1건) | 스크립트 `--check` exit 0 직접 실행 확인 |
| 읽기 경로 순수 분리 (Phase 3 나머지 중 ①) | Done | `core/runtime_window.py` 신설(locator 정규화·창 구간 선택·슬라이스·경로 해석). mixin 4곳이 위임하고 시그니처는 유지(81개 테스트 패치 표면 불변) | `tests/test_runtime_window.py` 손상 입력 벡터 10건 통과 |
| 실사이트 URL 실측 모드 (Phase 3 나머지 중 ②) | Done | `--live-url/--live-seconds` 추가: URL 정책 검증 → 임시 저장소 격리 → headless 실수집 → bounded 종료·정리, JSON 리포트. 심야(생중계 없음) 30초·15초 2회 모두 `ok: true`, entries 0, pump_errors 0 (15초 run: elapsed 21.1초) | 실측 2회 직접 실행 확인 |
| 읽기 경로 mixin 상태 포함 이전 (Phase 3 나머지) | Done | 계산은 전부 순수 함수로 이동(`compute_global_entries_window`, `iter_full_session_entries` 추가)하고 mixin은 상태·캐시·I/O 경계만 담당. 메서드명·시그니처 유지로 81개 테스트 패치 표면 불변. 남은 loader 본체(파일 I/O·무결성 검사)는 impure 경계라 mixin에 둠 | `test_runtime_window.py` 6건 추가(총 14건) + 전체 790 passed |

검증: 전체 pytest **790 passed, 20 skipped**, `check_before_push.py --pyright-only` **0 errors** (213 files) + parity sync 통과. ruff는 프로젝트 설정이 없어 게이트가 아니며, 신규 줄은 기존 관례(코딩 선언·harness lambda·정리 블록 bare except)를 따랐다. 측정 스크립트 합성 모드 `--check` exit 0, 실측 모드 30초·15초 2회 `ok: true` (entries 0·pump_errors 0, 심야 생중계 없음).

| 항목 | 상태 | 확인 방법 |
|---|---|---|
| ISSUE-001 reset 경계 후보 유실 | Fixed 유지 | `pipeline_state.py` 391·410행 flush 코드 + `test_project_audit_20261116` 통과 |
| ISSUE-002 fallback 최대 대기 상한 | Fixed 유지 | `core/fallback_commit.py`, `FALLBACK_COMMIT_MAX_WAIT_MS` + 동일 파일 통과 |
| ISSUE-003 시간 역순 블록·SRT/VTT | Fixed 유지 | `RelativeCueTimeline` 단조 배치 + 동일 파일 통과 |
## 후속 조치 확인 (v16.14.17, 감사 전 상태)

| 항목 | 상태 | 확인 방법 |
|---|---|---|
| ISSUE-001 reset 경계 후보 유실 (구판) | Fixed 유지 | `pipeline_state.py` 391·410행 flush 코드 + `test_project_audit_20261116` 통과 |
| ISSUE-002 fallback 최대 대기 상한 (구판) | Fixed 유지 | `core/fallback_commit.py`, `FALLBACK_COMMIT_MAX_WAIT_MS` + 동일 파일 통과 |
| ISSUE-003 시간 역순 블록·SRT/VTT (구판) | Fixed 유지 | `RelativeCueTimeline` 단조 배치 + 동일 파일 통과 |
| 업데이트 helper 사본 정리 (구판) | Fixed 유지 | `cleanup_update_helper_copies` 존재 (`help.py`에서 호출) |
| 진단 카운터 (구판) | Fixed 유지 | `fallback_reset_flushes`, `fallback_max_wait_commits` + `test_capture_quality` 통과 |
| 문서 불일치 (구판 §6) | Fixed 유지 | README 뱃지·빌드 예시·CLAUDE 흐름도 현재 구현과 일치 확인 |

## 1. Executive Summary

**전체 상태: 양호하나 1건의 High 이슈가 남아 있다.** 저장·복구·DB·업데이트 경로의 방어 장치는 이전 감사 이후 그대로 유지되고, 구판 High/Medium 이슈 3건은 모두 수정된 채 회귀 테스트로 고정되어 있다. 그러나 이번 감사에서 **손상된 runtime archive가 자막 표시·검색·내보내기를 전부 멈추게 하는 경로(ISSUE-001)** 를 테스트 재현으로 확인했다. 데이터 자체는 안전하지만, 핵심 기능이 복구 수단 없이 멈춘다.

**전체 위험도: Medium.** High 1건, Medium 1건. Critical은 없다.

| 순위 | 문제 | 심각도 / 신뢰도 |
|---|---|---|
| 1 | manifest가 가리키는 segment 파일이 없으면 렌더·검색·내보내기가 매번 예외로 중단됨 | High / Confirmed (테스트 재현) |
| 2 | 위 결함을 막아야 할 회귀 게이트가 CI에서는 녹색·로컬에서는 적색이라 결함을 못 막음 | Medium / Confirmed (동작 분기 확인) |

**데이터 손상/유실 가능성: 유실 없음, 이용 불가 있음.** 저장된 세션 JSON·SQLite·백업이 손상되는 경로는 찾지 못했다. 단, 손상 archive가 로드된 세션에서는 화면이 멈추고 해당 구간 내보내기가 실패한다(원본 파일은 atomic write 덕분에 보존됨).

**가장 먼저 볼 영역:** `_read_global_entries_window`·`_iter_full_session_entries` 계열의 segment 로드 실패 허용(`persistence_runtime_readers.py`, `persistence_runtime_segments.py`).

## 2. Project Understanding

### 목적

국회 인터넷의사중계(`assembly.webcast.go.kr`)의 AI 자막을 Selenium/Chrome으로 실시간 수집해 편집·검색·내보내는 Windows용 PySide6 데스크톱 앱이다. 수집 계약을 공유하는 Chrome 확장(`korea-assembly-cc-chrome`)이 형제 제품이며 `parity/` 계약·벡터로 양쪽을 맞춘다.

### 주요 entrypoint

- `국회의사중계 자막.py` `main()`: 일반 실행, `--smoke`, `--smoke-storage-preflight`, `--smoke-instantiate-window`, `--apply-update`.
- `scripts/apply_update.py`: frozen EXE 사본이 설치본을 교체하는 helper.
- `scripts/check_before_push.py`, `scripts/run_release_verification.py`: 푸시 전·릴리스 검증.

### 핵심 모듈

| 영역 | 구현 | 비고 |
|---|---|---|
| 수집 worker | `capture_browser.py`, `capture_dom.py`, `capture_observer.py`, `capture_live.py` | 0.2초 probe + MutationObserver, 재연결(최대 횟수 제한), live_list 보완 |
| 큐 | `pipeline_queue.py`, `pipeline_messages.py` | `run_id` envelope, capture/control 큐 분리 |
| 파이프라인 | `pipeline_state.py`, `pipeline_stream.py`, `core/subtitle_pipeline.py`, `core/fallback_commit.py` | suffix 증분 추출, reset 전 후보 flush, 최대 대기 상한 |
| 표시 | `view_render.py`, `core/timestamp_blocks.py` | 스냅샷 렌더, 타임스탬프 블록 문단화 |
| 저장·복구 | `persistence_session_*.py`, `persistence_runtime_*.py`, `core/file_io.py` | snapshot clone, streaming JSON, segment/manifest/tail checkpoint, 전부 temp+fsync+replace 원자 저장 |
| DB | `core/database_impl/`, `database_worker.py` | 단일 DBWorker, RLock+스레드별 커넥션, operation ID 멱등 저장 |
| 내보내기 | `persistence_exports_*.py`, `core/export_text.py`, `core/hwpx_export.py` | TXT/SRT/VTT/DOCX/HWPX/HWP/RTF, 백그라운드 저장+중복 실행 가드 |
| 업데이트 | `core/update_manifest.py`, `core/update_installer.py`, `ui/.../ui/help.py` | Ed25519 manifest, rename 스왑+rollback, 복구 launcher |

### 데이터 저장

저장소 루트는 개발 실행=repo root, portable=EXE 폴더(`portable.flag`), 일반 배포=`%LOCALAPPDATA%\AssemblySubtitle\Extractor`. SQLite `subtitle_history.db`(WAL), 세션 JSON(`sessions/`), 자동 백업(`backup_*.json`)과 runtime archive(`backups/runtime_sessions/<run>/`), `session_recovery.json`, 실시간 TXT(`realtime_output/`), URL 히스토리·프리셋 JSON, QSettings(portable은 `settings.ini`).

### 외부 의존성

PySide6 6.12, Selenium 4.x + Chrome, cryptography(업데이트 서명), python-docx(선택), pywin32 + 한컴오피스(HWP, 선택). 네트워크는 국회 사이트·`live_list.asp`, GitHub 업데이트 manifest·release asset. 모든 외부 HTTP는 timeout + 크기 상한 + HTTPS 강제(업데이트는 리다이렉트까지 검증).

### 핵심 실행 흐름

```text
시작(F5) → URL·selector 검증 + 기존 세션 보호
  → runtime archive + ExtractionWorker → Chrome 접속 → live_list로 xcgcd 보완
  → 0.2초 probe → preview / keepalive / subtitle_reset 을 capture 큐에 put
UI 100ms drain → _apply_structured_preview_payload
  ├ stable row → commit_live_row 즉시 반영
  └ 일반 자막 → fallback 후보(2회 관측 또는 400ms, 최대 상한) → apply_preview 반영
  → dirty/revision 증가 → 렌더 → 실시간 TXT → 2,000개 초과 시 runtime segment flush
중지 → preview 큐 소진 → materialize → finalize → worker 종료 대기 → DB worker 종료 → checkpoint(TRUNCATE) → close
세션 저장 → UI 스레드 snapshot → background 원자 저장 → recovery pointer
  → DBWorker save_session(operation ID) → revision 일치 시에만 dirty 해제
```

## 3. Audit Coverage & Limitations

### 직접 확인한 모듈

`pipeline_state.py`(reset flush·max wait 존재 확인), `runtime_lifecycle_shutdown.py`(전체), `capture_live.py`(live_list fetch·선택), `core/live_list.py`(전체), `core/update_manifest.py`(서명·검증 전체), `core/update_installer.py`(260–500행: stage·swap·rollback·helper), `persistence_runtime_readers.py`(1–220행), `persistence_runtime_segments.py`(217–260·470–561행), `persistence_runtime_hydration.py`(183–269행), `persistence_exports_text.py`(`_save_srt`/`_save_vtt`), `persistence_exports_dispatch.py`(51–115행), `persistence_exports_documents.py`(HWP 231–362행), `persistence_session_save.py`(revision·operation_id), `persistence_session_load.py`(manifest 복원), `persistence_runtime_archive.py`(locator·정리), `core/database_impl/sessions.py`(107–259행)·`core.py`(51–74행), `database_worker.py`(전체), `view_render.py`(70–110·295–330행), `ci.yml`, README·CLAUDE·AGENTS·GEMINI.

### CodeGraph 사용

`codegraph explore`를 shell에서 실제로 실행했다. 확인한 호출 관계:

- `save_session` → 18개 caller, `DatabaseManager` → 34개 caller, 테스트 5종 연결.
- `apply_staged_update` → 17개 caller(`scripts/apply_update.py`), `launch_update_helper` → 4개 caller(`ui/help.py`).
- `_quit_driver`·`_wait_worker_shutdown`·`_force_quit_driver_with_timeout`·`_shutdown_db_worker` 종료 체인.

CodeGraph 응답은 파일당 일부 구간이 생략(gap)되어 돌아오므로, 이슈 근거로 쓴 함수는 모두 원본 파일에서 다시 읽었다.

### 실행한 테스트

| 검증 | 결과 |
|---|---|
| 전체 pytest (`python -m pytest -q`, offscreen) | **763 passed, 20 skipped, 2 failed, 27초** |
| 구판 회귀 6종 (`test_project_audit_20261116`, `test_audit_followup_20261105/07/08`, `test_capture_quality`, `test_parity_contract`) | **151 passed, 1 skipped** |
| 실패 테스트 단독 재실행 | 2 failed로 동일하게 재현 |
| 2026-11-03 시점 트리(`2b7af3a`)를 별도 디렉터리에 export 후 동일 테스트 | 2 failed로 동일하게 재현 (도입 시점부터 미통과) |
| `git fsck --full` | 오류 0건 (dangling만 존재, 정상) |

로컬 환경: Python 3.15.2, PySide6 6.12.0, Selenium **4.54.0**(핀 4.51.0), pytest **9.2.0**(핀 9.1.1). 핀과 달라 핀 환경 재현을 대신하지 않는다.

### 확인하지 못한 것

- **실제 생중계 DOM.** 사이트에 접속하지 않았다. ISSUE-001의 손상 archive가 실사이트에서 얼마나 자주 생기는지는 모른다.
- frozen EXE 빌드·실제 업데이트 설치·한컴 COM 저장·장시간 수집·macOS/Linux 실행.
- Chrome 확장 저장소(parity 벡터 일치만 확인).
- 손상 manifest가 재시작 후 복구 로드로 다시 올라오는지의 전체 경로(부분만 추적).

### 분석상의 한계

CodeGraph 인덱스가 현재 트리 기준인지 보장할 수 없어 호출 수는 참고용으로만 썼다. 타이밍 의존 동작(재연결·종료 대기)은 코드 판독과 기존 테스트로만 판단했다.

## 4. High-Risk Issues

### [ISSUE-001] manifest가 가리키는 segment 파일이 없으면 렌더·검색·내보내기가 매번 예외로 중단된다

- **위치:** `ui/main_window_impl/persistence_runtime_readers.py` — `_read_global_entries_window`(182행), `_iter_full_session_entries`(47행), `_get_runtime_segment_search_texts`(554행); `persistence_runtime_segments.py` — `_load_runtime_segment_entries`(518–519행); 호출자 `view_render.py` `_render_subtitles`(326행)·`_flush_scheduled_ui_refresh`(82–103행)
- **우선순위:** High
- **신뢰도:** Confirmed (테스트 재현 3회: 현 트리 2회 + 2026-11-03 트리 1회)
- **문제:** `_load_runtime_segment_entries`는 manifest에 적힌 segment 파일이 없으면 `FileNotFoundError`를 던진다. 이 함수를 그대로 호출하는 렌더·검색·전체 세션 순회에는 `try`가 없다. 결과적으로 UI 새로고침 타이머가 돌 때마다 `_flush_scheduled_ui_refresh → _render_subtitles`에서 예외가 터지고, 해당 틱의 화면 갱신이 통째로 버려진다. 내보내기(TXT/SRT/VTT/DOCX/HWPX/HWP/RTF·세션 저장도 같은 `_iter_full_session_*`를 씀)도 실패한다.
- **발생 조건:** `_runtime_segment_manifest`에 기록된 `path`의 실파일이 없을 때. 예: segment flush와 manifest 기록 사이 crash, 백신·사용자의 외부 삭제, 디스크 오류, 복구 로드가 segment가 정리된 manifest를 읽은 경우.
- **영향:** 자막 목록 화면이 멈춘 것처럼 보인다(예외는 Qt가 stderr에만 찍고 다음 틱에 또 터짐). 검색·SRT/VTT를 포함한 내보내기·세션 저장이 실패한다. 저장 데이터 자체는 건드리지 않으며, 내보내기 대상 원본 파일은 atomic write 덕분에 보존된다.
- **근거:** `tests/test_audit_remediation_20261103.py::test_missing_archive_preserves_export_and_current_session` 2개 파라미터 전부 실패. 공통 원인은 Qt 이벤트 루프에 포착된 예외다.
  ```text
  view_render.py:101 _flush_scheduled_ui_refresh
    → view_render.py:326 _render_subtitles
    → persistence_runtime_readers.py:182 _read_global_entries_window
    → persistence_runtime_segments.py:519 raise FileNotFoundError("runtime segment가 없습니다: missing.json")
  ```
  테스트는 손상 archive에서도 내보내기 원본 보존과 현재 세션 유지를 기대하지만, 렌더 예외가 먼저 터져 테스트가 실패한다.
- **반증 확인:**
  - orphan 정리(`_cleanup_orphan_runtime_segment_file`, 217행~)는 manifest에 **없는** 파일만 지우므로 이 경로를 만들지 않는다. 반대 방향(manifest에 있는데 파일이 없음)은 막지 않는다.
  - hydrate worker(183–265행)는 `try/except`로 받아 `hydrate_failed`를 보내므로 정상 처리된다. 렌더·검색·export 순회에는 그 장치가 없다.
  - 정상 종료(`closeEvent` 365–366행)는 archive 정리 + recovery 해제로 손상 상태를 버리므로, clean 종료 후에는 잔류하지 않는다. crash·외부 삭제·복구 로드 경로에서는 잔류한다.
  - 같은 파일의 `_resolve_runtime_relative_path`(470–490행)는 traversal을 막지만, 존재하지 않는 파일 자체는 막지 않는다(존재 검사는 518행에서 raise로 끝남).
- **호출/영향 범위:** `_read_global_entries_window` ← `_render_subtitles`(매 UI 틱), `_get_global_entry_text`; `_iter_full_session_entries` ← 모든 export·세션 저장·표시 행 생성; `_get_runtime_segment_search_texts` ← 자막 검색. archive 구간을 쓰는 사실상 모든 읽기 경로다.
- **권장 수정 방향:** `_read_global_entries_window`와 `_iter_full_session_entries`에서 segment 로드 실패를 해당 segment 건너뜀 + 경고 1회(로그·품질 카운터)로 격리한다. 건너뛴 구간이 있다는 사실을 export 결과·화면에 표시한다(조용한 유실 방지). manifest 로드 시점에 segment 존재 여부를 검증하는 precheck도 함께 둔다.
- **필요한 회귀 테스트:** manifest에 없는 segment 1건을 섞은 상태 → (a) 렌더 1틱에 Qt 루프 예외 없음 + 나머지 행 표시, (b) SRT 저장 시 건너뜀 안내(toast/로그) + 원본 보존, (c) 검색이 나머지 구간에서 동작. 현재 실패 중인 위 테스트 2건이 그대로 이 역할을 한다.

### [ISSUE-002] 손상 archive 회귀 게이트가 CI에서는 녹색이라 결함을 못 막는다

- **위치:** `tests/test_audit_remediation_20261103.py::test_missing_archive_preserves_export_and_current_session`; CI 게이트 `.github/workflows/ci.yml` ("Audit remediation fixture gates")
- **우선순위:** Medium
- **신뢰도:** Confirmed (분기 자체 확인. 타이밍 의존이라는 메커니즘은 Likely)
- **문제:** ISSUE-001을 막아야 할 테스트가 main 최신 CI(2026-11-20, GitHub Actions)에서는 통과했고, 로컬(핀과 다른 Selenium/pytest)에서는 3회 연속 실패한다. 즉 게이트는 녹색인데 결함은 재현된다.
- **발생 조건:** 테스트가 손상 manifest를 세팅한 뒤 렌더 타이머가 돌 때 Qt 루프 예외가 터진다. 예외 발생 여부가 UI 새로고침 타이밍·이벤트 펌프 상태에 따라 달라진다.
- **영향:** 회귀 게이트가 결함 존재를 알리지 못한다. main이 녹색이라는 이유로 ISSUE-001이 장기간 방치될 수 있다.
- **근거:** 로컬 전체 1회 + 단독 2회 + 2026-11-03 트리 1회 모두 동일 실패. GitHub API로 확인한 최신 main CI `conclusion: success`. 2026-11-19에는 CI `failure` 1건도 있어 게이트가 간헐적으로 흔들린 전례가 있다.
- **반증 확인:** 로컬 실패가 환경 문제일 가능성을 검토했다. Selenium(4.54.0 vs 핀 4.51.0)은 이 테스트 경로와 무관하고, pytest(9.2.0 vs 9.1.1)가 Qt 루프 예외 포착 방식을 바꿨다는 근거는 없다. 실패 지점의 코드는 버전 무관하게 예외를 던진다. 따라서 환경 탓이 아니라 타이밍 탓일 가능성이 크다.
- **호출/영향 범위:** CI `ci.yml`의 fixture gates 전체의 신뢰도 문제. 당장 깨지는 것은 이 테스트 1건이다.
- **권장 수정 방향:** 이 테스트를 타이머에 의존하지 않게 바꾼다(손상 manifest 세팅 후 `_flush_scheduled_ui_refresh`를 직접 호출하거나 타이머를 멈춘 상태로 export/hydrate만 검증). ISSUE-001을 고치면 이 테스트가 양쪽 환경에서 안정적으로 통과해야 한다.
- **필요한 회귀 테스트:** 위와 동일. 추가로 CI에 핀 고정 검증(`pip freeze` 대조나 `pip install --require-hashes` 수준은 아니더라도 최소 버전 기록)을 두면 환경 분기를 추적할 수 있다.

## 5. Potential Functional Gaps

- **Confirmed Gap — 구판 "추정" 2건이 여전히 미확인이다.** stable/unstable row 혼합(`AGENTS.md` §4.2 502행 취지), 본회의 raw 무제한(`preserveFullRaw`)은 실사이트 관측 없이는 확정도 기각도 못 한다. v16.14.17 진단 카운터가 빈도 측정의 첫 근거가 되므로, 다음 감사 전에 카운터 수치를 모아 두 항목을 종결해야 한다.
- **Confirmed Gap — 실사이트 E2E 회귀가 없다.** `RUN_LIVE_SMOKE`는 `live_list` 스키마만 본다. commit 지연·reset 타이밍 측정용 opt-in 경로는 아직 없다(구판 Phase 3 잔여).
- **Likely Gap — 로컬 검증 환경이 핀과 어긋난다.** 로컬에 Selenium 4.54.0/pytest 9.2.0이 설치되어 있고 핀(4.51.0/9.1.1)과 다르다. ISSUE-002 분기의 한 축이며, 릴리스 검증이 핀 환경과 다른 결과물을 볼 수 있다.
- **추정 — 손상 manifest가 재시작 후 복구 로드로 다시 올라오는지 전체 경로를 추적하지 않았다.** `_complete_loaded_session`의 manifest 복원(`allow_salvage`)까지는 확인했으나, 그 manifest가 렌더 상태로 그대로 이어지는지는 미확인이다. ISSUE-001을 고치면 함께 해소되는지 볼 필요가 있다.

## 6. Documentation Mismatches

없다. 구판에서 지적된 README "즉시 반영" 표현·PyQt6 잔재·빌드 예시 버전은 모두 정리되어 있고, 이번에 README 84행(5분 백업=`AUTO_BACKUP_INTERVAL=300000`)·115행(Python 버전·CI)·뱃지(PySide6), CLAUDE·GEMINI의 v16.14.17 후속 기록을 구현과 대조해 일치함을 확인했다. 참고로 구판 작성 시점에는 없던 `AGENTS.md`가 현재 존재한다(Codex용 컨텍스트, CLAUDE.md와 동등 내용).

## 7. Recommended Fix Plan

### Phase 1 — Immediate

1. **ISSUE-001:** segment 로드 실패를 읽기 경로에서 격리한다(건너뜀 + 경고 + export 표시). manifest 로드 precheck를 추가한다. 현재 실패 중인 테스트 2건이 회귀 게이트가 된다.
2. **ISSUE-002:** 위 테스트를 타이머 비의존적으로 고쳐 CI·로컬 양쪽에서 안정적으로 실패·통과하도록 만든다.

### Phase 2 — Stability

- 손상 archive 진단 신호(건너뛴 segment 수·사유)를 `CaptureQualityState`와 복구 UI에 노출한다.
- 핀 환경과 로컬 환경의 분기를 CI에서 감지한다(버전 기록 또는 핀 강제).
- 구판 "추정" 2건 종결용 실사이트 카운터 수집을 시작한다.

### Phase 3 — Structural

- runtime 읽기 경로(`readers` + `segments`)를 UI mixin에서 분리해 순수 함수 수준에서 손상 입력 벡터를 테스트한다.
- 실사이트 commit 지연·reset 타이밍 opt-in 측정 스크립트를 둔다(`RUN_LIVE_SMOKE` 확장).

실제 코드는 수정하지 않는다.

## 8. Test Recommendations

**Unit**
- `_load_runtime_segment_entries`: 없는 파일 입력 → `FileNotFoundError` 발생 자체는 유지(계약), 호출자가 격리하는 구조로 바뀐 뒤에는 각 호출자 단위 테스트.
- `_read_global_entries_window`: manifest에 없는 segment 1건 포함 → 예외 없이 나머지 행 반환 + 건너뜀 1건 기록.
- `_iter_full_session_entries`: 동일 입력 → export 순회가 중단 없이 tail까지 도달.

**Integration** (`MainWindow.__new__` + 가짜 타이머 방식)
- 손상 manifest 세팅 → `_flush_scheduled_ui_refresh()` 직접 호출 → Qt 루프 예외 없음 + 정상 행 렌더.
- 손상 manifest 상태에서 SRT 저장 → 원본 파일 바이트 동일 + 실패 안내(toast/로그) 1건.
- 손상 manifest 상태에서 DB 세션 저장 → 실패하거나 건너뛰되 DB에 반쪽 세션이 남지 않을 것(현재 동작 고정용).

**End-to-End**
- segment 파일을 지운 runtime archive로 앱 시작 → 복구 후보 선택 → 화면이 멈추지 않고 나머지 세션이 보이는지.
- 손상 archive 세션의 TXT·SRT 저장 → 원본 보존 + 건너뜀 표시.

**Concurrency**
- segment flush 진행 중 종료 → manifest와 파일의 어긋남이 생기는지, 생기면 다음 시작 시 렌더가 버티는지.
- DB 저장 중 종료 → operation ID 덕분에 재시작 후 중복 저장이 없는지(이미 테스트 존재, 유지).

**Regression**
- 현재 실패 중인 `test_missing_archive_preserves_export_and_current_session` 2건을 ISSUE-001 수정 후 양쪽 환경(CI 핀·로컬)에서 통과 고정.
- `test_project_audit_20261116`, followup 3종, `test_capture_quality`, `test_parity_contract` 유지(이번 감사에서 전부 통과 확인).

**Platform-specific**
- 핀 환경(Selenium 4.51.0, pytest 9.1.1)에서 전체 테스트 1회 — ISSUE-002 분기 추적용.
- frozen EXE에서 손상 archive 복구 흐름 1회(일반 사용자가 만나는 경로).

## 9. Final Assessment

| 항목 | 평가 | 근거 |
|---|---|---|
| Functional Correctness | Acceptable | 핵심 수집·저장 흐름은 동작하고 구판 이슈는 수정됐다. 손상 archive에서 읽기 경로가 멈춘다 |
| Runtime Stability | Acceptable | 재연결·종료 drain·rollback이 갖춰져 있으나, 손상 archive에서 매 틱 예외가 난다 |
| Data Integrity | Good | 저장 데이터 손상 경로 없음. 원자 저장·멱등 저장·revision dirty가 유지됨 |
| Error Resilience | Acceptable | 파일·DB·네트워크 실패는 전달되나, segment 부재는 렌더·검색·export에서 미처리 |
| Cross-platform Robustness | Acceptable | Windows 전용 설계 범위에서 경로·인코딩·프로세스 대기 처리. 타 OS 미검증 |
| Test Confidence | Needs Work | 763건 통과·parity 벡터가 있으나, 손상 archive 게이트가 CI에서 결함을 못 막는다 |

**먼저 수정할 3개**

1. **ISSUE-001** — segment 로드 실패를 읽기 경로에서 격리한다(렌더·검색·내보내기).
2. **ISSUE-002** — 손상 archive 테스트를 타이머 비의존적으로 고쳐 게이트를 믿을 수 있게 한다.
3. **핀·로컬 환경 분기 해소** — ISSUE-002의 한 축을 제거하고 재현성을 확보한다.

