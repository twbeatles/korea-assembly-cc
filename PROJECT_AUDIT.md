# Project Audit

감사일: **2026-12-12 (Asia/Seoul)** · 대상: **v16.15.0 / working tree (`a4c5a8b` + 미커밋 Phase 1+2 배치)**

기능 구현·런타임 안정성 중심의 일회 감사다. 제품 코드는 수정하지 않았고, 이 리포트만 작성했다. 이전 감사(`PROJECT_AUDIT.md` 2026-12-05판, Rust 포트·게이트·체크리스트 후속)는 git 이력에 보존되며, 본 감사는 그 이후 작업 — `PROJECT_ENHANCEMENT_PLAN.md` Phase 1+2 실장분(E-1·E-2·E-3·E-4·E-5·N-3·M-1·M-2·M-3, v16.15.0) — 을 중심으로 감사했다. 기존 파이프라인 코어·수집기·업dater·Rust 포트 영역은 이번 범위가 아니며, 이전 감사 결론을 뒤집을 근거는 찾지 못했다.

## 후속 조치 (2026-12-12~13 구현 완료, v16.15.1)

감사 당일 8건 전부를 같은 작업 세션에서 구현·검증했다. 아래는 실장 내용이며 §4의 원래 권고와 일치한다.

| 이슈 | 조치 | 검증 |
|---|---|---|
| ISSUE-001 | `_move_to_alert_hit`이 tail 미발견 시 archive 포함 전체 순회로 전역 인덱스를 찾아 이동, 실패 시 인라인 검색 대체 | 신규 테스트 3건(archive 이동·대체·토스트) |
| ISSUE-002 | 위원회 목록을 `db_committee_list` 백그라운드 태스크로 캐시, 폼은 캐시로 즉시 표시 후 결과 도착 시 갱신, 저장 완료·시작 시 갱신, 종료 중·실패는 무시 | 신규 테스트 3건(결과 반영·무음 실패·종료 중 스킵·백그라운드 사용) |
| ISSUE-003(a) | 자동 저장본 JSON 최근 30개 유지(원장 `auto_save_ledger.json`, DB 행 유지, 저장소 밖 경로 보호) | 신규 테스트 1건(보존·삭제·범위 밖 제외) |
| ISSUE-003(b) | 날짜 필터를 KST 기준 UTC 범위 비교로 변경(FTS·literal 공유 1곳) | 신규 테스트 1건(자정 경계) + 기존 테스트 그대로 통과 |
| ISSUE-004 | `_replace_subtitles_and_refresh` 진입 1곳에서 이력 초기화(`keep_alert_history`는 undo 복원만) | 신규 테스트 2건 + 기존 undo 테스트에 보존 assertion 추가 |
| ISSUE-005 | 자동 저장 완료 상태에 중지 요약 병합, 수동 저장은 기존 문구 유지 | 신규 테스트 2건 |
| ISSUE-006 | 자동 저장 파일명을 스마트 파일명(위원회_날짜_시간)으로 변경 | 신규 테스트 1건 |
| ISSUE-007 | `site-drift.yml`을 drift/live-smoke 별도 job으로 분리 | 워크플로 계약 테스트에 job명 assertion 추가 |
| ISSUE-008 | README 비교표·저장 형식에 CSV 추가 | README 포함 assertion 추가 |

최종 게이트: 전체 pytest 844 passed·20 skipped(종료 코드 0), `check_before_push.py --pyright-only` 0 errors, parity sync 통과.

---

## 1. Executive Summary

**전체 상태: 양호하나, 새로 들어간 무인·백그라운드 흐름(E-1·E-3·E-4)이 장시간 세션에서 맞물리는 지점에 실제 결함과 공백이 있다.** 파이프라인 코어·원자 저장·operation ID 멱등·손상 격리 등 기존 방어선은 코드에 그대로 있고, 이번 배치의 DB 계약 변경(`latest_only`·additive 필터)은 마이그레이션과 함께 안전하게 설계됐다. 새로 확인된 가장 중요한 문제는 **알림 적중 이력의 "해당 자막으로 이동"이 runtime archive로 flush된 엔트리에는 동작하지 않는다**는 점이다. 헤드리스 장시간 수집(바로 이 배치가 겨냥한 시나리오)에서는 2,000개 초과 시점부터 이력 이동이 실패한다.

**전체 위험도: Medium.** Critical 0건, High 0건, Medium 3건, Low 5건을 보고한다.

| 순위 | 문제 | 심각도 / 신뢰도 |
|---|---|---|
| 1 | 알림 이력 이동이 archive flush 엔트리를 찾지 못함 (E-3, 무인 장시간 시나리오 정면) | Medium / Confirmed |
| 2 | 위원회 목록 조회를 UI 스레드에서 DB 락 직결로 수행 (E-5, 대용량 저장 중 UI 프리즈) | Medium / Likely |
| 3 | 자동 저장 기본 ON + 보존 정책 없음, 날짜 필터 UTC/KST 9시간 경계 (E-4·E-5, 운영 데이터 증가·조회 누락) | Medium / Likely |
| 4 | 세션 교체·병합·hydrate·리플로우에서 적중 이력 미초기화, 중지 요약 상태 덮어씀, 파일명 규칙 미준수, README 비교표 CSV 누락, drift 실패 시 smoke 스킵 (E-3·E-4·N-3·M-1) | Low / Confirmed |

**데이터 손상/유실 가능성: 유실 없음, 오작동 2건(조회 누락·이동 실패).** 세션 JSON·SQLite·백업이 손상되는 경로는 찾지 못했다. 특히 우려했던 "E-4 자동 저장이 archive를 빠뜨리는가"는 코드 추적과 저장 경로 대조로 반증됐다(수동 저장과 동일한 `_iter_full_session_entries` 스트리밍 경로, `_retire_capture_run`은 큐 상태만 정리하고 archive를 건드리지 않음).

**가장 먼저 볼 영역:** `ui/main_window_impl/view_search.py`(`_move_to_alert_hit`), `ui/main_window_impl/database_dialogs_search.py`(`_show_db_search` 위원회 조회), `ui/main_window_impl/persistence_session_save.py`(`_maybe_auto_save_session_on_stop`), `core/database_impl/search_stats.py`(날짜 비교).

## 2. Project Understanding

### 목적

국회 인터넷의사중계(`assembly.webcast.go.kr`)의 AI 자막을 Selenium/Chrome으로 실시간 수집해 편집·검색·내보내는 Windows용 PySide6 데스크톱 앱이다. 수집 계약을 공유하는 Chrome 확장(`korea-assembly-cc-chrome`)이 형제 제품이며 `parity/` 계약·벡터로 양쪽을 맞춘다. 이번 배치(v16.15.0)는 수집 이후 흐름 — 트레이 알림(E-1), 알림 이력(E-3), 종료 자동 저장(E-4), DB 검색 개선(E-2·E-5), CSV(N-3), CI 게이트(M-1·M-2), 문서 단일화(M-3) — 을 잇는다.

### 주요 entrypoint

- `국회의사중계 자막.py` `main()`: 일반 실행, `--smoke`, `--smoke-storage-preflight`, `--smoke-instantiate-window`, `--apply-update`
- `scripts/apply_update.py`, `scripts/check_before_push.py`, `scripts/run_release_verification.py`, `scripts/measure_pipeline_timing.py`, `scripts/check_live_list_drift.py`
- `.github/workflows/ci.yml`(pytest+pyright+타이밍 게이트), `.github/workflows/site-drift.yml`(주간 계약 점검), `.github/workflows/release.yml`

### 이번 배치의 핵심 모듈

| 영역 | 구현 | 비고 |
|---|---|---|
| 트레이 알림 | `view_search.py` `_check_keyword_alert`→`_notify_keyword_outside_window`, `ui/tray.py` `messageClicked` 연결 | 키워드별 30초 쿨다운(`Config.ALERT_TRAY_COOLDOWN_SECONDS`) |
| 알림 이력 | `view_search.py` `_record_alert_hit`·`_show_alert_history`·`_move_to_alert_hit`, `ui/layout.py` 상태바 칩 | 세션 메모리 상한 500건, 저장 계약 제외 |
| DB 검색 | `core/database_impl/search_stats.py`(`latest_only`·`committee_name`·`date_from`·`date_to`), `database_dialogs_search.py`(스니펫·폼·`_execute_db_search`) | `DatabaseProtocol` 동기 갱신, 마이그레이션은 `schema.py`가 담당 |
| 자동 저장 | `persistence_session_save.py` `_maybe_auto_save_session_on_stop`, `_stop` 후 `_reset_ui` 사이 호출 | 기본 ON(`AUTO_SAVE_SESSION_ON_STOP_DEFAULT=True`), `for_app_exit` 제외 |
| CSV | `persistence_exports_text.py` `_save_csv`·`_iter_csv_rows`·`_sanitize_csv_cell`, 파일 메뉴 항목 | `utf-8-sig`, 수식 주입 `'` 방어, 문단화 미적용 |
| CI | `site-drift.yml` 신설, `ci.yml` 타이밍 게이트 | drift strict + artifact, live smoke 동봉 |
| 문서 | `CHANGELOG.md` 신설, `AGENTS.md` 단일 원본, `CLAUDE.md`·`GEMINI.md` 포인터, v16.15.0 | `test_update_documentation.py`가 새 계약을 고정 |

### 데이터 저장 방식

저장소 루트는 `core/config_impl/storage.py` 3모드(development=repo root, portable=EXE 폴더, frozen 기본 `%LOCALAPPDATA%\AssemblySubtitle\Extractor`). SQLite `subtitle_history.db`(WAL, `created_at DEFAULT CURRENT_TIMESTAMP` = UTC), 세션 JSON(`sessions/`), 자동 백업, runtime archive(`backups/runtime_sessions/<run>/`), `session_recovery.json`, 실시간 TXT(배타 생성), URL 히스토리·프리셋 JSON, QSettings(portable은 `settings.ini`)를 쓴다. 이번 배치 전후로 저장 포맷·스키마 변경은 additive만 있다(신규 컬럼 없음, 기존 마이그레이션 재사용).

### 핵심 실행 흐름 (이번 배치 관련)

```text
수집 중 commit → _publish_capture_commit → _check_keyword_alert(토스트+트레이/작업표시줄, 키워드 반환)
 → _record_alert_hit(entry_id, keyword) → 상태바 칩 🔔 n
중지 → drain/finalize(2회) → _retire_capture_run(큐 상태만 정리) → _reset_ui
 → _maybe_auto_save_session_on_stop(dirty·run당 1회·UI 스레드) → 백그라운드 원자 저장(JSON+DB)
 → session_save_done(revision 일치 시 dirty 해제)
DB 검색 → (신규) UI 스레드 committee 목록 직결 조회 → 폼 → _execute_db_search → DBWorker
 → 결과(스니펫+툴팁, latest_only 기본) → 더 보기(상태 filters 재사용)
```

## 3. Audit Coverage & Limitations

### 직접 확인한 모듈

`view_search.py`(알림·이력 전 범위), `pipeline_state.py`(이력 기록 호출부), `ui/tray.py`, `ui/layout.py`(칩), `runtime_lifecycle_extraction.py`·`view_editing.py`(이력 초기화점), `pipeline_messages.py`(`_complete_loaded_session`·`session_save_done`·리플로우 적용), `search_stats.py`(신규 인자 전 분기), `sessions.py`(`list_committee_names`), `schema.py`(마이그레이션), `database_dialogs_search.py`(스니펫·폼·실행·더보기), `database_worker.py`(결과 전달), `persistence_session_save.py`(자동 저장), `runtime_lifecycle_stop.py`(호출 순서), `runtime_state.py`(설정 로드), `ui/menus.py`·`ui/theme_status.py`(토글), `persistence_exports_text.py`(CSV), `persistence_runtime_readers.py`(전체 세션 순회), `runtime_driver.py`(`_retire_capture_run`·undo 복원), `core/models.py`(`clone` ID 보존), `main_window_common.py`·`main_window_types.py`(계약), `database_dialogs.py`(퍼사드), `measure_pipeline_timing.py`, `site-drift.yml`, `ci.yml`, `CHANGELOG.md`·`AGENTS.md`·`README.md`·`CLAUDE.md`·`GEMINI.md`, `subtitle_extractor.spec`, `tests/test_update_documentation.py`·`tests/test_ui_ux_plan_20260327.py`(수정분).

### CodeGraph 사용

CodeGraph MCP 도구(`codegraph_explore`)는 이 세션의 도구 목록에 없어 호출하지 못했다(대신 `muse.search` + 원본 직접 열람으로 전수 추적). `.codegraph/` 디렉터리는 저장소에 존재하므로, 인덱스 자체가 없는 것은 아니다. 아래 호출 관계는 전부 원본 파일에서 확인한 것이다.

### 실행한 테스트·스크립트

| 검증 | 결과 |
|---|---|
| `pytest -q --ignore=tests/test_live_contract_smoke.py` (전체, offscreen 아님·실기기 Windows) | **829 passed, 20 skipped, 종료 코드 0** |
| `python scripts/check_before_push.py --pyright-only` | **errors 0, warnings 0 (220 files)** + parity sync 통과 |
| `python scripts/measure_pipeline_timing.py --check` | **ok: true, 종료 코드 0** (first_commit 2000.0ms / 예산 2200ms, 합성 시계라 결정적) |
| FTS 실DB 대조 스크립트(`latest_only`·위원회·`list_committee_names`, 임시 DB) | 최신본 1건·중복 3건·위원회 필터 전부 기대대로 동작, SQL 오류 없음 |
| `ruff check` (프로젝트 미설정·비게이트, 참고용) | 신규 파일의 미사용 import 1건 제거·3.10 호환 `noqa` 1건. 나머지 지적은 베이스라인 기존 관례 |

### 미확인 영역

- `site-drift.yml` 실제 실행(GitHub Actions + 실사이트 네트워크), live contract smoke(실사이트), PyInstaller 빌드·frozen smoke, 트레이 풍선·작업 표시줄 깜빡임의 실GUI目视 확인은 하지 않았다. 하지 않은 것은 했다고 쓰지 않는다.
- N-1·N-2·E-6·M-4는 이번 배치에 포함되지 않아 감사 범위 밖이다(§8에서 P2 이하 공백으로만 언급된 계획 항목).
- 이전 감사 영역(Rust 포트·업데이터·재연결)은 이번 변경과 접점이 없어 재감사하지 않았다. 전체 스위트 green으로 회귀 없음을 간접 확인했다.

## 4. Findings

### [ISSUE-001] 알림 이력 이동이 archive flush 엔트리를 찾지 못함

- 위치: `ui/main_window_impl/view_search.py` `_move_to_alert_hit` (목록 순회 `getattr(self, "subtitles", [])`); flush 상한 `core/config_impl/app_config.py` `RUNTIME_SEGMENT_FLUSH_THRESHOLD = 2000`
- 심각도 및 우선순위: **Medium / P0**. E-1·E-4가 겨냥한 "헤드리스 장시간 수집" 시나리오에서 정확히 그때(2,000개 초과) 이동이 실패한다.
- 신뢰도: **Confirmed**. 코드 경로가 결정적이다. `_move_to_alert_hit`은 active tail(`self.subtitles`)만 선형 탐색하고, `core/runtime_window.py`의 archive 순회 함수를 쓰지 않는다. 미발견 시 토스트("원본 엔트리를 찾을 수 없습니다")로 끝나며 inline 검색 대체도 없다(계획서 §E-3의 "못 찾으면 인라인 검색으로 대체"가 미실장).
- 문제 및 발생 조건: 수집이 길어져 segment flush가 일어나면, 그 이전 적중분의 `entry_id`는 active tail에 없다. 칩·다이얼로그에는 남아 있으므로 사용자는 "기록은 있는데 이동은 안 됨"을 본다.
- 실제 영향: 기능 부분 실패(데이터 유실 아님). 무인 수집의 핵심 동선 "알림 → 창 열기 → 해당 발언"이 장시간 세션에서 끊긴다.
- 코드·테스트 근거: `view_search.py` 이동 함수 본문; `tests/test_enhancement_phase12.py`는 active tail 내 이동·미발견 토스트만 커버하고 archive 혼합 케이스가 없다.
- 반증 검토 및 보호 장치: 미발견 시 예외 없이 토스트로 끝나므로 크래시는 없다. 단 active tail에 있으면 정상 동작한다.
- 호출 관계 및 영향 범위: `_record_alert_hit` ← `_publish_capture_commit` ← preview 처리. `entry_id`는 `clone()`이 보존하므로 tail 내에서는 안정적이다.
- 권장 수정 방향: `_move_to_alert_hit`에서 tail 미발견 시 `_snapshot_runtime_stream_context` + archive 순회(`_iter_full_session_entries` 계열)로 `entry_id`를 찾아 hydrate 후 `_focus_loaded_session_result`를 호출한다. 못 찾으면 현재처럼 토스트하되, 검색어 텍스트를 인라인 검색창에 채워 주는 대체 동선을 둔다(계획서 원안).
- 회귀 테스트: tail 10건 + archive segment 1건(임시 manifest) 상태에서 archive 소속 `entry_id`로 이동 호출 → focus가 해당 entry에 걸릴 것. segment 분리 후에도 동일.

### [ISSUE-002] 위원회 목록 조회를 UI 스레드에서 DB 락 직결로 수행

- 위치: `ui/main_window_impl/database_dialogs_search.py` `_collect_db_search_filters` → `db.list_committee_names()`; 락 `core/database_impl/core.py` `self.lock = threading.RLock()`; `save_session`이 동일 락을 전체 트랜잭션 동안 점유(`core/database_impl/sessions.py`)
- 심각도 및 우선순위: **Medium / P1**. 저장은 chunk insert라 대용량 세션에서 락 점유 시간이 길어지고, 그 사이 검색 다이얼로그를 열면 UI 스레드가 블로킹된다. E-4 기본 ON 이후 "중지 → 즉시 검색"이 일상 동선이 되어 현실성이上がった.
- 신뢰도: **Likely**. 코드는 확정적이나(직결 호출 + 전역 저장 락), 실제 프리즈 시간은 세션 크기·디스크에 좌우되어 이 환경에서 재현하지 않았다.
- 문제 및 발생 조건: 대용량 세션(DB 저장 진행 중)에 검색 다이얼로그를 열면 콤보 채우기가 끝날 때까지 UI가 멈춘다. 메시지 큐 타이머도 함께 멈추므로 진행 표시도 갱신되지 않는다.
- 실제 영향: 일시적 UI 프리즈(복구 가능, 데이터 영향 없음). 교착은 아니다(RLock + 단방향 대기).
- 코드·테스트 근거: `_collect_db_search_filters` 본문(try/except는 오류만 처리하고 스레딩은 안 함). 기존에는 UI가 DB에 직접觸らなかった(worker 경유만) — 이번 배치가 첫 직결이다. 관련 테스트는 `_collect_db_search_filters`를 stub 처리하므로 이 경로를 검증하지 않는다.
- 반증 검토 및 보호 장치: `DISTINCT committee_name`은 인덱스(`idx_sessions_committee`)가 있어 저장과 경합하지 않을 때는 즉시 반환한다. 소규모 세션에서는 체감되지 않는다.
- 호출 관계 및 영향 범위: 검색 다이얼로그 진입 1회성 호출. DBWorker 큐와는 별개라 request token stale-drop 보호도 받지 않는다.
- 권장 수정 방향: (a) 다이얼로그를 먼저 띄우고 목록은 `_run_db_task` 비동기로 채운 뒤 콤보에 추가, 또는 (b) 위원회 목록을 DB worker 시작 시 1회 캐시하고 저장 완료 시 무효화. (a)가 기존 stale-drop·busy 패턴과 정합한다.
- 회귀 테스트: 저장 트랜잭션을 락으로 잡은 fake DB에서 다이얼로그 진입 함수가 1초 안에 반환될 것(비동기 전환 후). 또는 진입 경로가 `_run_db_task`를 거칠 것.

### [ISSUE-003] 자동 저장 기본 ON + 보존 정책 없음, 날짜 필터 UTC/KST 9시간 경계

두 건 모두 "운영 데이터가 조용히 늘거나 조용히 빠진다"는 같은 성격이라 하나로 묶는다. 수정은 각각 독립적이다.

**(a) 자동 저장 보존 정책 없음**
- 위치: `ui/main_window_impl/persistence_session_save.py` `_maybe_auto_save_session_on_stop`; 저장소 `Config.SESSION_DIR`; 백업만 상한(`MAX_BACKUP_COUNT`), 세션 JSON 무제한
- 심각도 및 우선순위: **Medium / P1**. 기본 ON이라 매 중지마다 JSON 1개 + DB 행 1개가 쌓인다. 장시간 세션은 수 MB 단위다.
- 신뢰도: **Likely**. 증가 자체는 코드상 확정, 체감 시점은 사용 빈도에 좌우.
- 실제 영향: 디스크·DB 증가(수동 삭제 가능). `PROJECT_ENHANCEMENT_PLAN.md` §8이 "DB 용량 관리"를 보류 항목으로 남긴 것과 정합한다.
- 권장 수정 방향: `sessions/` 자동 저장분에 한해 개수·용량 상한(예: 최근 N개 유지, 초과분은 DB 행 유지·JSON만 정리 — 단 lineage 최신성 계약과 충돌 검토) 또는 설정 화면에 현재 사용량 표시. 기본 ON 유지가 사용자 결정이므로 끄는 것이 아니라 상한이 정답이다.
- 회귀 테스트: 자동 저장 N회 연속 호출 후 `sessions/` 파일 수가 상한 이하일 것(DB 행은 유지될 것).

**(b) 날짜 필터가 UTC `created_at`와 KST 입력일을 비교**
- 위치: `core/database_impl/search_stats.py` (`substr(sess.created_at, 1, 10) >= ?`); `created_at DEFAULT CURRENT_TIMESTAMP`(`core/database_impl/schema.py`, SQLite UTC)
- 심각도 및 우선순위: **Medium / P2**. KST 자정~09시 수집분은 UTC 전날짜로 기록되어 같은 날 조회에서 누락된다.
- 신뢰도: **Likely**. 스키마·SQL은 확정, 한국 시간대 사용자를 전제한다(국내 전용 앱이므로 전제가 강함).
- 실제 영향: 조회 누락(데이터 유실 아님). `date_from == date_to == 오늘` 같은 당일 조회에서 재현율이 가장 뚜렷하다.
- 권장 수정 방향: 비교 기준을 문서화하고 KST로 통일한다. 예: `datetime(created_at, '+9 hours')` 비교, 또는 입력일을 UTC 범위로 환산. FTS·literal 양 분기에 동일 적용(이미 `extra_sql` 공유라 1곳 수정이다).
- 회귀 테스트: KST 2026-12-12 00:30에相当하는 UTC created_at 행을 넣고 `date_from=date_to="2026-12-12"` 검색 → 1건일 것.

### [ISSUE-004] 세션 교체·병합·hydrate·리플로우에서 적중 이력 미초기화

- 위치: `ui/main_window_impl/view_search.py` `_clear_alert_history` 호출점 2곳(`runtime_lifecycle_extraction.py:186`, `view_editing.py:178`) vs 미호출 4곳(`pipeline_messages.py:130` 세션 로드, `database_dialogs_stats_merge.py:148` 병합, `persistence_runtime_hydration.py:88` hydrate, `pipeline_messages.py:581` 리플로우 적용)
- 심각도 및 우선순위: **Low / P2**. stale `entry_id`는 `_move_to_alert_hit`에서 토스트로 끝나므로害は 토스트 1회에 그친다.
- 신뢰도: **Confirmed**. 호출점 전수 대조로 확정했다(undo 복원은 `clone()`이 ID를 보존하므로 제외 — `core/models.py:149`).
- 문제 및 발생 조건: 다른 세션을 불러오거나 병합한 뒤 예전 칩 숫자가 그대로 남고, 항목 선택 시 "원본을 찾을 수 없습니다"가 뜬다.
- 권장 수정 방향: `_replace_subtitles_and_refresh` 진입점에 `_clear_alert_history()`를 1곳에서 호출(4곳 개별 수정 불필요). 단 undo 복원처럼 ID가 보존되는 경우는 칩이 깜빡일 수 있어, 호출부에 `keep_history_from_subtitles` 같은 플래그가 있으면 그 값을 존중한다.
- 회귀 테스트: 세션 로드 완료 후 칩이 숨김(`🔔` 미표시)·이력 0건일 것. undo 복원 후에는 이력이 유지될 것(ID 보존 케이스).

### [ISSUE-005] 자동 저장 완료가 중지 요약 상태를 덮어씀

- 위치: `ui/main_window_impl/runtime_lifecycle_stop.py`(`_reset_ui` → 자동 저장 비동기 시작 → 중지 요약 표시) + `pipeline_messages.py:462-473`(`session_save_done`이 "세션 저장 완료"로 상태를 덮음)
- 심각도 및 우선순위: **Low / P3**. 정보 손실이 아니라 표시 순서 문제다.
- 신뢰도: **Confirmed**. 호출 순서상 확정적이다.
- 문제 및 발생 조건: E-4 ON 상태에서 중지하면 "⏹ 중지됨 — N문장·M자·HH:MM:SS"가 잠시 보였다가 "세션 저장 완료 (…개, DB 저장 포함)"으로 바뀐다. 수집 요약(문장 수·소요 시간)은 상태바에서 사라진다.
- 권장 수정 방향: 자동 저장 완료 토스트에 중지 요약을 함께 싣거나(`f"세션 저장 완료 — {summary}"`), 저장 완료 시 상태는 유지하고 토스트만 띄운다.
- 회귀 테스트: fake 저장 완료 후 상태바 텍스트에 중지 요약(또는 문장 수)이 남아 있을 것.

### [ISSUE-006] 자동 저장 파일명이 스마트 파일명 규칙 미준수

- 위치: `ui/main_window_impl/persistence_session_save.py` `_maybe_auto_save_session_on_stop` (`세션_%f.json` 고정)
- 심각도 및 우선순위: **Low / P3**. 동작 이상 없음.
- 신뢰도: **Confirmed**. 계획서(E-4 구현 방향 2항)는 `_generate_smart_filename("json")` + `next_available_path`를 명시했으나 실장은 타임스탬프명이다(충돌 방지는 `next_available_path`로 유지됨).
- 권장 수정 방향: 계획대로 위원회명 포함 스마트 파일명으로 교체하거나, 타임스탬프명을 의도적 선택으로 plan에 기록한다(둘 중 하나 — 현재는 계획과 코드가 어긋나 있다).
- 회귀 테스트: 명명 규칙을 어느 쪽으로 정하든 파일명 형식을 고정하는 테스트 1건.

### [ISSUE-007] drift 워크플로 실패 시 live smoke 스킵 + 차단 시 매주 실패

- 위치: `.github/workflows/site-drift.yml` (live smoke 단계에 `if:` 없음 → 앞 단계 실패 시 스킵; 헤더 주석에 차단 가능성 자인)
- 심각도 및 우선순위: **Low / P3**. 운영 관측용 워크플로라 제품 영향은 없다.
- 신뢰도: **Confirmed**(yaml 조건 해석). 차단 시나리오는 미실행이므로 Likely로 분리한다.
- 권장 수정 방향: live smoke에 `if: always()` + 실패해도 job 결론을 흐리지 않는 분리(별도 job)를 검토한다. drift 리포트 artifact 업로드는 이미 `always()`라 유지된다.
- 회귀 테스트: 워크플로 정적 계약 테스트에 "smoke 단계 조건" ожида치를 추가한다(현재 `test_enhancement_phase12.py`는 존재·strict 플래그만 고정).

### [ISSUE-008] README 비교표·저장형식 섹션에 CSV 누락

- 위치: `README.md:52`(데스크톱 열: CSV 없음), `README.md:72`(저장 형식 나열에 CSV 없음). 첫 줄 문장(5행)은 CSV 포함으로 갱신됨.
- 심각도 및 우선순위: **Low / P3**.
- 신뢰도: **Confirmed**.
- 권장 수정 방향: 두 곳에 CSV 추가(1줄씩). `test_update_documentation.py`에 형식 목록 정합 assertion을 넣으면 재발을 막는다.
- 회귀 테스트: `README` 비교표 데스크톱 열에 `_save_csv` 존재 시 "CSV" 포함 같은 간접 계약, 또는 단순 문자열 포함.

## 5. Potential Functional Gaps

### 확인된 공백 (Confirmed)

- **G-1. archive 소속 적중 이력 이동 불가.** ISSUE-001과 동일 건. 계획서 E-3의 "못 찾으면 인라인 검색으로 대체"도 미실장이라 대체 동선 자체가 없다.

### 가능성 높은 공백 (Likely)

- **G-2. 대용량 저장 중 검색 진입 프리즈.** ISSUE-002와 동일 건.
- **G-3. 당일(KST) 조회 누락.** ISSUE-003(b)와 동일 건.
- **G-4. 자동 저장본의 보존 상한 부재.** ISSUE-003(a)와 동일 건.

### 검증 필요 가설 (Speculative — 미확인, 재현 필요)

- **G-5. 트레이 풍선 미지원 환경에서의 무음 실패.** `QSystemTrayIcon.isSystemTrayAvailable()` False면 조용히 return한다(토스트도 창이 숨겨져 보이지 않음). Windows 실사용 환경에서는 사실상 발생하지 않으나, 원격 데스크톱·가상 디스플레이 조합에서 검증된 바 없다. 실기기 확인 전까지 심각도를 매기지 않는다.
- **G-6. `_alert_tray_last_shown`의 단조 시계 역행.** `time.monotonic()`은 NTP 조정과 무관해 역행 가설 자체가 성립하지 않는다 — 기각 기록용으로 남긴다.
- **G-7. 수식 방어(`'`)가 붙은 셀의 재검색 불일치.** CSV로 내보낸 `'=SUM...`을 다시 자막으로 불러오는 경로는 없으므로(단방향 export) 문제없음으로 판단한다. 기각 기록용으로 남긴다.

## 6. Documentation Mismatches

| # | 문서 | 코드 현실 | 판단 |
|---|---|---|---|
| D-1 | `README.md:52` 데스크톱 내보내기 열에 CSV 없음, `:72` 저장 형식에 CSV 없음 | `_save_csv`·메뉴 실장됨 | 불일치 (ISSUE-008) |
| D-2 | 계획서 E-4 "스마트 파일명 + next_available" | 실장은 `세션_%f.json` + `next_available` | 계획-코드 불일치 (ISSUE-006) |
| D-3 | 계획서 E-3 "못 찾으면 인라인 검색으로 대체" | 대체 없음, 토스트 종료 | 계획-코드 불일치 (ISSUE-001의 일부) |
| D-4 | `AGENTS.md` §5 메서드 표에 신규 메서드(`_save_csv`·`_maybe_auto_save_session_on_stop`·`_execute_db_search` 등) 없음 | 표는 기존 항목 유지, 신규분 미반영 | 경미한 누락. 표가網羅를標榜하지 않으므로 Low로도 보고하지 않음(기록만) |
| D-5 | 구 버전 표기 잔재 | `16.14.20`은 `CHANGELOG.md` 이력·`PROJECT_ENHANCEMENT_PLAN.md` 기준점에만 남고, 코드·spec·README·AGENTS 현행 표기는 전부 16.15.0 (`Config.VERSION` 실측 확인) | 불일치 아님. 이력 보존은 의도적이다 |

## 7. Recommended Fix Plan

### 즉시 수정 (반나절~1일, ISSUE-001·004 — 무인 동선의 정면 결함)

1. **ISSUE-001**: `_move_to_alert_hit` archive 탐색 + 인라인 검색 대체. `tests/test_enhancement_phase12.py`에 archive 혼합 케이스 추가. 예상: 순수 함수 재사용이라 작음.
2. **ISSUE-004**: `_replace_subtitles_and_refresh` 진입 1곳에서 이력 초기화(undo ID 보존 케이스 플래그 존중). 회귀 2건(로드 초기화·undo 유지).

### 안정성 개선 (1~3일, ISSUE-002·003)

3. **ISSUE-002**: 위원회 목록 비동기화(다이얼로그 선행 표시 + `_run_db_task` 채움). 회귀: 락 점유 중 진입 즉시 반환.
4. **ISSUE-003(a)**: 자동 저장본 보존 상한 + 사용량 표시. 회귀: 상한 테스트.
5. **ISSUE-003(b)**: 날짜 비교 KST 통일(`datetime(..., '+9 hours')` 또는 UTC 환산). 회귀: 자정 경계 케이스. FTS·literal 공유 1곳이라 수정은 작다.

### 구조·문서 정리 (반나절, ISSUE-005~008)

6. **ISSUE-005**: 저장 완료 메시지에 중지 요약 병합.
7. **ISSUE-006**: 파일명 규칙 결정 후 plan·코드 일치화 + 형식 테스트.
8. **ISSUE-007**: smoke 단계 조건 정리 + 워크플로 계약 테스트 보강.
9. **ISSUE-008**: README 2곳에 CSV 추가 + 형식 목록 정합 테스트.

의존 순서: 1→2→(3·4·5)→(6·7·8). 1·2는 서로 독립. 5의 날짜 수정은 3과 무관하게 먼저 가도 된다.

## 8. Test Recommendations

- **단위**: `_build_db_search_snippet` 경계(0자·100자 초과·대소문자), `_is_valid_search_date` (이미 있음 — 유지), `_sanitize_csv_cell` 전체 접두 집합(있음 — 유지), 쿨다운 경계(있음 — 유지).
- **통합**: 자동 저장 fake run → `sessions/` JSON + DB 행 + dirty 해제 전 과정(현재는 `_start_async…`를 stub하므로 실제 기록 경로 미검증 — 실기록 통합 테스트 추가 권장). archive 혼합 이동(ISSUE-001 회귀). 락 점유 중 검색 진입(ISSUE-002 회귀). KST 자정 경계(ISSUE-003 회귀).
- **E2E**: "수집(소규모 fake worker) → 중지 → 자동 저장 → DB 검색 조건 조회" 1건. 계획서 Phase 2 완료 판단 기준과 일치하며 현재 없다.
- **동시성**: 저장 트랜잭션 중 `list_committee_names` 직결 호출의 블로킹 시간 측정(실DB·대용량 세션). DBWorker 직렬화와 UI 직결의 상호작용이 처음이므로 1회 측정 권장.
- **플랫폼**: 트레이 풍선·작업 표시줄 alert는 Windows 실기기에서 1회目视 확인(자동화 불가 영역). ARM64에서는 Rust skip 경로가 그대로인지(기존 테스트가 커버).
- **불안정 테스트**: 이번 실행에서 flaky는 관찰되지 않았다(전체 1회 + 부분 다회). 타이밍 게이트는 합성 시계라 결정적이다.

## 9. Final Assessment

| 축 | 평가 | 근거 |
|---|---|---|
| 기능 정확성 | 양호 | 신규 16건 포함 전체 829 passed. FTS 실DB 대조에서 `latest_only`·위원회 필터가 기대대로 동작. 스니펫·CSV 라운드트립·쿨다운·자동 저장 분기 전부 테스트로 고정됨 |
| 안정성 | 조건부 양호 | 크래시 경로는 없음(전 경로 try/except 또는 토스트 종료). 단 대용량 저장 중 검색 진입 프리즈(ISSUE-002)가 현실적이다 |
| 데이터 무결성 | 양호 | 원자 저장·operation ID·마이그레이션 backfill(`legacy-<id>`·COALESCE) 확인. 자동 저장도 수동과 동일 스트리밍 경로라 archive 유실 없음(추적 반증) |
| 오류 복구 | 양호 | 저장 실패 토스트·dirty 유지·재시도 가능. `for_app_exit` 제외로 종료 프롬프트와 충돌 없음 |
| 호환성 | 양호 | Python 3.10~3.15 매트릭스 유지(`datetime.UTC` 미사용 등). spec 기본값·README·AGENTS·CHANGELOG 버전 일치 실측 |
| 테스트 신뢰도 | 양호 | 프로젝트 게이트(pyright 0 + pytest) 전부 통과. 단 폼 다이얼로그 실물·실GUI·실사이트·빌드는 미실행이라 그 영역은 무보증이다 |

**가장 먼저 수정할 문제 3개:** ① ISSUE-001 archive 이동 (무인 시나리오 정면, P0), ② ISSUE-002 위원회 목록 비동기화 (E-4 ON 이후 일상 동선, P1), ③ ISSUE-003(a) 자동 저장 보존 상한 (기본 ON의 누적 비용, P1).
