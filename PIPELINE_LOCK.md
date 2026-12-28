# 자막 파이프라인 구조 고정 문서

## 1. 문서 목적

이 문서는 현재 자막 수집 구조를 안정적으로 유지하기 위한 고정 기준입니다.
운영 목표는 아래 두 가지입니다.

- 반복 누적 방지
- 연속 발화 누락 최소화

---

## 2. 코어 고정 범위

아래 코어 알고리즘의 **글로벌 히스토리 + suffix 의미론**은 유지하되, 매칭 전략과 리셋 정책은 개선되었습니다.

- `ui/main_window_pipeline.py`의 `_process_raw_text`
- `ui/main_window_pipeline.py`의 `_extract_new_part` — `rfind()` 사용 (v16.12)
- `ui/main_window_capture.py`의 `_build_subtitle_selector_candidates` — `.smi_word` 우선순위 유지
- `ui/main_window_capture.py`의 `_read_subtitle_text_by_selectors` — default + iframe/frame 순회 + `.smi_word` 창 수집 유지
- `ui/main_window_capture.py`의 `_inject_mutation_observer` — 타겟 기반 주입 후 폴링 브리지 fallback 유지
- `ui/main_window_capture.py`의 `_collect_observer_changes` — Observer 버퍼 우선 수집 유지
- `ui/main_window_pipeline.py`의 `_join_stream_text` — 공백/문장부호 보존 결합 유지
- `ui/main_window_pipeline.py`의 `_handle_keepalive` — 동일 자막 구간 end_time 연장 유지
- `ui/main_window_view.py`의 `_finalize_subtitle` — 호환용 entry point이지만 shared append/merge 규칙 유지
- `core/utils.py`의 `is_meaningful_subtitle_text` — 짧은 발화 허용 + 노이즈 차단 규칙 유지

고정 의미론
- `_confirmed_compact`와 `_trailing_suffix`를 기준으로 새 텍스트를 추출하는 글로벌 히스토리 + suffix 방식
- 공개 고정 경로는 `ui/main_window_capture.py`, `ui/main_window_pipeline.py`, `ui/main_window_view.py`, `core/live_capture.py`이지만 실제 구현은 `ui/main_window_impl/*`, `core/live_capture_impl/*`로 이동할 수 있다. 고정 의미론 변경 시 facade와 내부 구현 문서를 함께 맞춘다.

### 2.1 코어 수정 이력 (v16.12 ~ v16.15.4)

- `core/live_capture_impl/ledger.py`/`ui/main_window_impl/pipeline_state.py`/`pipeline_stream.py`: v16.15.4(2026-12-22) PROJECT_AUDIT 후속 H-1. 재연결 전 행은 처음 다시 보일 때 한 번 텍스트를 비교한다(접두 관계 또는 유사도 0.6 이상이면 같은 행). 다르면 ledger에서 빼 새 발언으로 commit한다. 재연결 뒤 첫 행 묶음의 새 행만 global baseline을 써 replay 중복을 막는다. 재연결이 없는 경로와 글로벌 히스토리 + suffix `rfind` 의미론은 바꾸지 않는다. 회귀는 `tests/test_audit_followup_20261222.py`에 있다.
- `core/unconfirmed_fallback.py` 신설/`ui/main_window_impl/capture_dom.py`/`capture_browser.py`/`core/config_impl/app_config.py`: 2026-12-22 Chrome 확장 실중계 후속. 인식 중인 자막 줄이 있으면 container fallback 을 연속 차단 횟수로 풀지 않고 확정을 기다린다(최대 60초). 줄 없는 차단의 6회 규칙은 유지하되 읽는 순간 인식 중인 줄이 있으면 허용하지 않는다. suffix·병합 의미론은 바꾸지 않았다. `parity/` `unconfirmedFallbackGate` 벡터로 양쪽을 검증한다.
- `core/subtitle_pipeline_impl/incremental.py`/`core/subtitle_pipeline.py`: 2026-12-13 중복 압축 해소. 이미 정규화·압축된 값을 받는 내부 함수 `_extract_from_compact_history`를 두고 공개 함수는 1회씩만 정규화·압축한 뒤 호출한다. `commit_live_row`/`apply_preview`는 `confirmed_compact` 계열이 이미 압축되어 있음을 호출자가 보증하고(`_histories_are_compact=True`) 재압축을 건너뛴다. 분기·반환 의미론은 바이트 단위로 불변(구 구현 대비 102,114건 차등 불일치 0건)하고 압축 횟수만 축소한다. 회귀는 `tests/test_incremental_compact_budget.py`에 있다.
- `core/runtime_window.py` 신설/`ui/main_window_impl/persistence_runtime_*.py`: v16.14.18(2026-11-29) PROJECT_AUDIT 후속. runtime 읽기 계산(locator 정규화·창 구간 선택·슬라이스·경로 해석·세션 순회·실패 판정)을 Qt·스레드·파일 없는 순수 함수로 옮기고 mixin은 상태·캐시·I/O 경계만 담당한다(메서드명·시그니처 유지). 손상 segment는 렌더·검색에서만 건너뛰고(경고 1회 + `runtime_segment_skips`), 내보내기·세션 저장·hydrate는 엄격 실패를 유지한다. commit 경로·글로벌 히스토리 + suffix `rfind` 의미론은 변경하지 않는다. 회귀는 `tests/test_runtime_window.py`, `tests/test_runtime_segment_policy.py`, `tests/test_audit_followup_20261129.py`에 있다.
- `core/text_utils.py`/`core/subtitle_pipeline_impl/entries.py`/`core/fallback_commit.py`: v16.14.17(2026-11-16) parity 무작위 차등 검증 후속. 결합(`_join_stream_text`)과 fallback raw trim 이 U+FEFF 도 공백으로 자른다(`strip_subtitle_whitespace` 계열). Chrome 은 U+001C–U+001F·U+0085 를 공백으로 보도록 맞췄다. 공유 계약 `capture-contract.json` `whitespace`. suffix 추출 의미론은 바꾸지 않는다.
- `core/fallback_commit.py`/`ui/main_window_impl/pipeline_state.py`/`core/config_impl/app_config.py`: v16.14.17(2026-11-16) PROJECT_AUDIT 후속. fallback 안정 관측 게이트를 순수 함수 `decide_fallback_commit` 으로 옮기고 Chrome 확장 `fallback-commit-gate.ts` 와 `parity/pipeline-vectors.json` `fallbackCommitGate` 벡터로 함께 고정했다. (1) raw 가 계속 바뀌어도 첫 미확정 관측부터 `FALLBACK_COMMIT_MAX_WAIT_MS=2000` 이 지나면 commit 한다(연속 발언 중 commit·타임스탬프가 무기한 밀리던 문제). (2) `subtitle_reset` 수신 즉시, 그리고 reset 적용 직전에 대기 중인 후보를 commit 한다(`commitPendingFallbackOnReset`). 화면 clear 직전 400ms 안에 갱신된 마지막 어절이 후보째 버려지던 유실을 막는다. 발생 횟수는 `CaptureQualityState.fallback_reset_flushes`/`fallback_max_wait_commits` 로 남는다. 글로벌 히스토리 + suffix `rfind` 증분 추출 의미론은 바꾸지 않는다.

- **2026-11-08 감사 후속:** `pipeline_queue.py`/`pipeline_messages.py`/`pipeline_stream.py`의 수신 순서 레이어만 변경했다. `preview`·`subtitle_reset`·`reconnected`가 run별 sequence를 공유하고, gap 뒤 메시지는 종류와 함께 보류(`PREVIEW_HELD_MAX=1024`)해 sequence 오름차순으로 재적용한다. 큐 처리 순서를 worker 큐 → overflow → coalesced → held로 바꾸고, 재적용은 더 오래된 stream 메시지가 큐·overflow에 남아 있지 않을 때만 수행한다. reset grace·"다음 preview 전 reset commit" 규칙, commit 경로, 글로벌 히스토리 + suffix `rfind` 의미론은 변경하지 않는다. 회귀는 `tests/test_audit_followup_20261108.py`에 있다.
- **2026-11-07 감사 후속:** `pipeline_queue.py`의 preview 수신 순서 레이어만 변경했다. sequence gap 뒤 preview는 거절하지 않고 run별로 보류(`PREVIEW_HELD_MAX=256`)한 뒤 coalesced snapshot(`worker_sequence`)과 함께 오름차순으로 적용하고, 이미 반영한 sequence 이하의 snapshot은 버린다. `_drain_pending_previews`(stop/terminal barrier)와 매 큐 tick이 보류분을 소진한다. commit 경로(`_apply_structured_preview_payload`, `apply_preview`)와 글로벌 히스토리 + suffix `rfind` 의미론은 변경하지 않는다. 회귀는 `tests/test_audit_followup_20261107.py`에 있다.
- **2026-11-05 감사 후속:** `pipeline_state.py`의 순수 snapshot 준비와 live fallback commit을 구분한다. structured preview는 이미 row identity로 확정되어 있으므로 snapshot/종료 시 suffix fallback에 재입력하지 않는다. 마지막 fallback은 `_commit_fallback_preview`로 기록·알림·revision·dirty·tail을 갱신하고, terminal 메시지는 일반/overflow/coalesced preview 소진 후 run을 폐기한다. `SessionSaveSnapshot`은 저장 데이터·메타데이터·revision을 같은 UI 경계에서 고정한다. `_process_raw_text`, `rfind` suffix 매칭·히스토리 의미론은 변경하지 않는다. 회귀는 `tests/test_audit_followup_20261105.py`에 있다.
- 2026-11-03 감사 후속: worker의 구조화된 관측 signature와 commit 부수 효과(realtime/alert), 엄격한 runtime 읽기·일반 JSON budget을 보완했다. 새 stable row identity는 별도 발언 baseline, 기존 row는 ledger baseline, 초기/fallback handoff는 captured global baseline을 사용해 같은 텍스트의 다른 발언을 보존한다. 글로벌 히스토리/suffix 함수와 fallback 증분 추출 규칙은 변경하지 않았다. `PipelineResult.previous_text`는 기록·알림 delta용 메타데이터다. 실제 Qt/Chrome→파일/DB 회귀는 `tests/test_audit_remediation_20261103.py`에서 검증한다.
- `core/text_utils.py`/`core/subtitle_pipeline_impl/entry_policy.py`/`entries.py`/`core/subtitle_pipeline.py`/`ui/main_window_impl/capture_dom.py`/`pipeline_state.py`/`pipeline_stream.py`: 2026-10-22 Chrome 확장 수집 정합 2차. `parity/capture-contract.json`·`parity/pipeline-vectors.json` 을 확장 저장소와 같은 내용으로 두고 `tests/test_parity_contract.py` 로 대조한다. 본문 `\d{4}년` 삭제(`RE_YEAR`) 중단, placeholder(`로딩중..`) 차단, 병합 경계를 확장과 같은 순수 함수(`should_merge_into_last_entry`: 알려진 channel 만 경계, structured/화자 entry 뒤 fallback 은 새 entry, fallback gap ×0.4)로 통일하고 새 entry 의 `speaker_changed` 를 설정한다. keepalive 는 raw 가 마지막 entry 와 같거나 그것으로 끝날 때 연장한다(기존: 완전 일치만). probe 는 미확정 배경 이미지·96개 샘플·container 차단 streak(6회)·내부 raw 4KB tail(본회의 전체)을 쓰고, unstable row 는 commit 하지 않고 container/unstable fallback 은 같은 raw 2회 또는 400ms 안정 관측 뒤에만 commit 한다. 글로벌 히스토리 + suffix `rfind` 증분 추출 의미론은 바꾸지 않는다.
- `ui/main_window_capture.py`/`ui/main_window_impl/capture_browser.py`/`core/config.py`: 브라우저 헬스체크(`window_handles`, `current_url`, script ping), recoverable WebDriver 오류 승격, 같은 모드/마지막 확정 live URL 기반 Chrome 자동 재기동, `reconnected` 상태 반영을 추가했다. 이는 수집 연속성과 driver lifecycle 안정화 레이어 변경이며 글로벌 히스토리 + suffix 의미론 자체는 바꾸지 않는다.
- `ui/main_window.py`/`ui/main_window_capture.py`/`ui/main_window_pipeline.py`/`ui/main_window_view.py`/`core/live_capture.py`: 공개 facade는 유지하고 실제 구현을 `ui/main_window_impl/`, `core/live_capture_impl/`로 재배치했다. 책임 경계와 import 구조만 바뀌며 코어 자막 의미론은 바뀌지 않는다.
- `ui/main_window_database.py`/`ui/main_window_persistence.py`/`subtitle_extractor.spec`: 공개 facade는 유지하되 실제 구현을 `ui/main_window_impl/database_worker.py`, `database_dialogs.py`, `persistence_runtime.py`, `persistence_session.py`, `persistence_exports.py`, `persistence_tools.py`로 재분리했고, PyInstaller hidden import도 같은 경계에 맞춰 갱신했다. 이 변경은 책임 분리와 패키징 정합화이며 코어 의미론은 바뀌지 않는다.
- `ui/main_window_impl/persistence_runtime.py`/`core/database_manager.py`/`core/subtitle_pipeline.py`/`subtitle_extractor.spec`: 공개 facade와 기존 테스트 진입점은 유지하면서 runtime persistence 세부 mixin(`persistence_runtime_*`), DB mixin(`core/database_impl/`), pipeline helper(`core/subtitle_pipeline_impl/`)로 보존형 분리를 추가했고, PyInstaller hidden import도 새 내부 패키지까지 확장했다. 이는 파일 크기와 책임 경계를 정리한 변경이며 글로벌 히스토리 + suffix 의미론은 바뀌지 않는다.
- `ui/main_window.py`/`ui/main_window_persistence.py`/`ui/main_window_pipeline.py`/`core/config.py`: 수동 세션 저장, 종료 저장, 자동 백업이 공통 recovery state(`session_recovery.json`)를 기록하고, 시작 시 최신 복구 가능 스냅샷을 제안하는 흐름을 추가
- `ui/main_window_impl/persistence_runtime.py`/`ui/main_window_impl/persistence_session.py`/`ui/main_window_impl/pipeline_messages.py`: 수동 세션 저장은 실행 중 runtime archive를 더 이상 정리하지 않고, runtime flush/checkpoint/recovery write는 `archive_token` + `run_id` + captured path context를 사용해 stale completion을 무시한다. runtime manifest 복구는 sibling `segment_*.json` + `tail_checkpoint.json` 기준 best-effort salvage를 허용하고, 빈 URL 세션 로드와 recovery pointer 수명주기 hygiene도 같이 정리했다.
- `core/database_manager.py`: `subtitles` 테이블을 additive migration으로 확장해 `entry_id`/`source_*`/`speaker_*`/`speaker_changed`를 lossless round-trip으로 저장하고, 기본 검색을 FTS raw query가 아닌 literal substring 검색으로 고정
- `core/reflow.py`/`ui/main_window_persistence.py`: 수동 reflow를 prepared snapshot 기반 백그라운드 작업으로 이동하고, `SubtitleEntry` 메타데이터 및 timing 정책을 유지하도록 재작성
- `core/hwpx_export.py`/`ui/main_window_persistence.py`: DOCX/HWPX multiline export를 한 `SubtitleEntry = 한 문단/블록` 의미로 통일하고, 내부 개행은 line break로 표현
- `.gitignore`/`subtitle_extractor.spec`: runtime 복구 state(`session_recovery.json`)를 저장소/번들에서 제외하는 규칙을 명시
- `ui/main_window.py`/`ui/main_window_capture.py`/`ui/main_window_database.py`/`ui/main_window_persistence.py`/`ui/main_window_ui.py`/`ui/main_window_view.py`: v16.14.5에서 run-source 스냅샷 고정, live list manual/auto 정책 분리, DB/편집 목록의 점진 로드, dirty-session 종료 프롬프트, 단축키 문구 정합성이 반영되었지만 이 변경은 UI/상태 관리 레이어에 한정되며 코어의 글로벌 히스토리 + suffix 의미론을 바꾸지 않는다.
- `ui/main_window_view.py`/`ui/main_window_pipeline.py`/`ui/main_window_database.py`: v16.14.4에서 검색 기준이 전체 `self.subtitles` 스냅샷으로 바뀌고, 검색/DB 결과 focus 시 해당 entry가 보이도록 렌더 offset을 동적으로 조정했다. 이는 UI 탐색 경로 보강이며 코어의 글로벌 히스토리 + suffix 의미론은 변경하지 않는다.
- `ui/main_window.py`/`ui/main_window_ui.py`/`ui/main_window_persistence.py`/`ui/main_window_database.py`: v16.14.4에서 세션 로드/병합/리플로우/삭제 계열을 공통 runtime mutation guard로 묶고, 파일/DB 세션 로드 payload와 완료 핸들러를 통합했다. 이는 상태 전이 안전성 정리이며 코어 추출 알고리즘 자체는 바꾸지 않는다.
- `core/config.py`/`core/logging_utils.py`/`국회의사중계 자막.py`: v16.14.7(2026-04-08)에서 storage root를 `development/repo`, `portable/EXE`, `frozen default/%LOCALAPPDATA%`로 분리하고 startup storage preflight를 추가했지만, 이는 저장소/배포 경로 안전성 보강일 뿐 코어 파이프라인 의미론을 바꾸지 않는다.
- `core/config.py`/`core/live_list.py`/`ui/dialogs.py`/`ui/main_window_impl/capture_live.py`/`core/database_manager.py`/`ui/main_window_impl/runtime_state.py`/`ui/main_window_impl/runtime_driver.py`/`ui/main_window_ui.py`/`ui/main_window_impl/persistence_exports.py`/`ui/main_window_impl/pipeline_messages.py`: v16.14.7(2026-04-14)에서 storage preflight를 실제 파일 surface + SQLite WAL probe로 확장하고, `live_list.asp` 파서/선택 정책을 `core.live_list`로 일원화했으며, ambiguous multi-live는 자동 선택하지 않도록 바꿨다. DB degraded mode UI, FTS->LIKE fallback, export/message dead branch cleanup, URL history/preset warning surface는 저장/네트워크/UI hygiene 변경일 뿐 코어 자막 의미론은 바꾸지 않는다.
- `core/config.py`/`core/committee_catalog.py`/`core/live_list.py`: 2026-09-17 사이트 실측에서 청문회/공청회 live_list xcode가 `97`(구 `99`)이고 기후노동위 공식명이 `기후에너지환경노동위원회`로 확인되었다. 기본 프리셋은 현재 live_list에 맞추고, 구 xcode/구 공식명은 식별 카탈로그로 유지한다. `select_live_broadcast_row`는 정확 xcode가 없을 때만 위원회 식별자 1건 보정하며, `target_xcode` 없는 자동 선택은 하지 않는다. 네트워크/메타데이터 정합 변경이며 글로벌 히스토리 + suffix 의미론은 바꾸지 않는다.
- `core/config.py`/`core/live_list.py`/`ui/dialogs.py`/`ui/main_window_impl/capture_live.py`/`ui/main_window_impl/pipeline_messages.py`: v16.14.7(2026-05-18)에서 기본 URL/본회의 프리셋은 `xcode=10`으로 고정되고, `특별위원회(91)`, `청문회/공청회(99)` 기본 프리셋과 약칭이 추가되었다. stale `IO` 기본 프리셋은 제거되며, `target_xcode`가 없으면 단일 live row도 자동 선택하지 않는다. 이는 의도하지 않은 위원회로 URL이 보정되는 운영 리스크를 줄이는 네트워크/메타데이터 정책 변경이며 코어 자막 증분 파이프라인 의미론은 바꾸지 않는다.
- `ui/main_window_impl/persistence_runtime_archive.py`/`persistence_runtime_manifest.py`/`persistence_runtime_segments.py`: v16.14.7(2026-05-18)에서 runtime segment/tail load 시 `entry_count`, `first_entry_id`, `last_entry_id`, `entries_digest`를 실제 entries fingerprint와 대조한다. strict load는 실패하고 salvage는 해당 파일을 제외하며 `무결성 불일치` 경고를 남긴다. 이 변경은 복구 입력의 무결성 검증을 추가한 것이며 subtitle merge/history/suffix 의미론은 유지된다.
- `국회의사중계 자막.py`/`scripts/check_live_list_drift.py`/`scripts/run_release_verification.py`/`core/file_io.py`/`ui/main_window_impl/capture_live.py`/`ui/main_window_impl/persistence_session.py`: v16.14.7(2026-05-21)에서 `MainWindow()` constructor smoke, live-list name drift 리포트, live-list 실패 원인 status/toast 노출, 세션/백업 파일명 충돌 방지, release verifier 옵션화가 추가되었다. 이는 운영 진단·검증·저장 파일명 hygiene 변경이며 글로벌 히스토리 + suffix 의미론은 바꾸지 않는다.
- `core/url_policy.py`/`ui/main_window_impl/runtime_lifecycle.py`/`ui/main_window_impl/ui/history_presets.py`/`persistence_runtime_manifest.py`/`core/database_impl/search_stats.py`/`database_worker.py`: v16.14.7(2026-06-04)에서 시작 URL/프리셋/URL history sanitize 정책을 `assembly.webcast.go.kr` 계열로 공통화하고, runtime manifest malformed segment strict/salvage 처리와 DB 검색 실패 표시를 보강했다. 이는 입력/복구/DB 오류 가시성 hardening이며 글로벌 히스토리 + suffix 의미론은 바꾸지 않는다.
- `ui/main_window_impl/persistence_session.py`/`runtime_lifecycle.py`/`database_dialogs.py`/`database_worker.py`/`persistence_runtime.py`/`view_editing.py`/`persistence_tools.py`: dirty-session save는 `저장 후 원래 액션 재개` deferred flow로 통일되고, archived session hydrate는 background worker + progress/cancel로 옮겨졌지만 이는 저장/편집 UX 보강이며 코어의 글로벌 히스토리 + suffix 추출 규칙은 유지된다.
- `core/subtitle_pipeline.py`/`ui/main_window_impl/pipeline_state.py`/`capture_browser.py`/`capture_observer.py`/`persistence_runtime.py`: v16.14.7(2026-04-29)에서 `subtitle_reset`은 grace window를 유지하되 다음 preview 처리 전에 pending reset을 먼저 커밋하도록 고정했다. merge boundary는 `source_node_key`, speaker color/channel, container fallback source mode를 함께 사용하고, observer clear는 `.smi_word` 계열만 즉시 reset으로 신뢰한다. runtime segment flush는 entry fingerprint가 일치할 때만 active prefix를 삭제하며, manifest relative path는 runtime root 내부로 제한한다.
- `ui/main_window_impl/pipeline_state.py`/`persistence_exports.py`/`persistence_session.py`/`persistence_runtime.py`/`persistence_tools.py`/`pipeline_queue.py`/`pipeline_messages.py`/`core/database_manager.py`/`국회의사중계 자막.py`: v16.14.7(2026-05-06)에서 저장/export/자동백업/리플로우 worker는 clone 기반 persistent snapshot을 사용하고, `finished`/`error`/`subtitle_not_found` terminal worker message는 bounded queue 포화 시 priority passthrough로 보존한다. FTS5 rebuild는 최초 생성 또는 sample probe drift 등 필요 시에만 수행하며, source/frozen smoke CLI가 추가되었다. 이는 저장·큐·DB·검증 hardening이며 글로벌 히스토리 + suffix 의미론 자체는 바꾸지 않는다.
- `ui/main_window_impl/capture_browser.py`/`pipeline_messages.py`/`capture_observer.py`: v16.14.8(2026-07-22)에서 ExtractionWorker `finally`의 `finished`를 `clear_worker_run_id` 이전 `_emit_worker_message(..., run_id=)` terminal 경로로 고정하고, stop 중 `finished`/`error`를 멱등 흡수하며, Observer JS 짧은 발화 필터를 파이프라인(`is_meaningful_subtitle_text`)과 정렬했다. 큐/종료/수집 입력 게이트 hardening이며 글로벌 히스토리 + suffix 코어 의미론은 바꾸지 않는다.
- `ui/main_window_impl/pipeline_stream.py` `_soft_resync`: v16.14.8(2026-07-29)에서 최근 5개 활성 엔트리 기반 재구성을 유지하되, 기존 `_confirmed_compact`가 최근 창/마지막 엔트리와 정합하면(포함·접미·말단 스캔) **더 긴 compact 히스토리를 유지**한다. runtime archive 이후 active tail만 남은 세션에서 suffix 맥락 축소를 완화한다. `rfind` suffix 추출 의미론과 `_process_raw_text` 코어는 변경하지 않는다.
- `ui/main_window_impl/runtime_lifecycle.py` `_start`/`_begin_extraction_run`: v16.14.8(2026-07-29)에서 dirty 세션은 종료·불러오기와 동일한 저장/버리기/취소 흐름을 거치고, clean 이지만 자막이 있으면 교체 확인 후 시작한다. 세션 UX hardening이며 수집 알고리즘 의미론은 바꾸지 않는다.
- `ui/main_window_impl/persistence_runtime_segments.py`: fingerprint 불일치 시 manifest 미등록 orphan `segment_*.json`을 best-effort 삭제한다. 복구 I/O hygiene이며 코어 추출 의미론은 바꾸지 않는다.
- `ui/dialogs.py`/`ui/main_window_impl/capture_live.py`/`core/database_manager.py`: live list timeout/schema validation, malformed row drop, DB lineage(`lineage_id`, `parent_session_id`, `is_latest_in_lineage`)와 history badge가 추가되었지만 이는 네트워크/DB 메타데이터 레이어 보강이며 코어 자막 추출 알고리즘 자체는 바꾸지 않는다.
- `ui/main_window.py`/`ui/main_window_capture.py`: `self.driver` 접근을 `_driver_lock` + identity helper로 일원화하고, 시작 시 1회 live URL 감지 + 재연결 URL 재사용으로 handoff race를 줄임
- `ui/main_window_common.py`/`ui/main_window_pipeline.py`: `MainWindowMessageQueue(maxsize=500)`와 `run_id` envelope, 고빈도 메시지 coalescing, stale run drop 도입
- `ui/main_window_pipeline.py`/`ui/main_window_view.py`: `_add_text_to_subtitles`와 `_finalize_subtitle`를 shared append helper로 통합하고 realtime write/flush를 락 밖으로 이동
- `ui/main_window_view.py`: `_render_subtitles()`가 immutable snapshot clone 기준으로 tail patch를 반영
- `core/models.py`/`core/config.py`: `SubtitleEntry(entry_id=None)` 자동 ID 생성, `snapshot_clone()` 문서화, 미검증 `정보위원회`/`NA`/`PP`와 stale `IO` 기본 프리셋 제거, live-list 기준 `본회의(10)`, `특별위원회(91)`, `청문회/공청회`(당시 99, 2026-09 이후 97) 유지
- `ui/main_window_capture.py`: v16.14.2 수집 회귀 대응으로 자막 수집 경로를 이전 안정 structured probe 루프로 복귀
- `core/subtitle_pipeline.py`: `confirmed_segments` 기반 증분 confirmed-history 갱신으로 append/keepalive/last-row update hot path에서 전체 rebuild를 회피
- `core/models.py`: `SubtitleEntry.__slots__`, compact cache, `CaptureSessionState.snapshot_clone()` 도입으로 prepared snapshot 메모리 복제를 완화
- `ui/main_window_pipeline.py`/`ui/main_window_view.py`: `capture_state.entries`를 단일 source of truth로 고정하고, append/tail update는 delta 기반 갱신 + tail patch render 사용
- `ui/main_window_persistence.py`/`core/file_io.py`/`core/database_manager.py`: streaming JSON 저장, `SubtitleEntry` 직접 DB 저장, stale thread connection cleanup cadence 완화
- `typings/`/`pytest.ini`/`.gitignore`: 로컬 PySide6·selenium·pytest stub, workspace basetemp(`.pytest_tmp`), 루트 `.hwpx` ignore 규칙으로 저장소 검증 경로를 고정
- `pyrightconfig.json`/`.vscode/settings.json`/`typings/PySide6/QtNetwork.pyi`/`tests/test_encoding_hygiene.py`: `typings/`를 `stubPath`/`extraPaths`로 명시하고 `.pytest_tmp`를 정적 분석·인코딩 검사에서 제외하며, 로컬 stub 경로의 `reportMissingModuleSource` 경고를 끈다. `QNetworkAccessManager` 경로용 QtNetwork stub을 추가해 CLI `pyright`와 Pylance 결과를 일치시킨다.
- `ui/main_window_persistence.py`/`tests/test_review_20260323_regressions.py`: `pywin32` 미설치 시 HWP 저장은 즉시 HWPX로 대체되고, 저장 실패 후 사용자 선택 다이얼로그는 별도 경로로 유지
- `core/subtitle_pipeline.py`: `auto_clean_newlines` 런타임 옵션 도입, preview/live-row/flush 정규화 경로 통일
- `ui/main_window.py`/`ui/main_window_ui.py`: `✨ 자동 줄넘김 정리` 체크박스 추가, 기본 활성화 + `QSettings` 영속화
- `_extract_new_part`: `find()` → `rfind()` 전환 — suffix 충돌 시 과잉 추출 방지
- `_prepare_preview_raw`: 전체 리셋 → `_soft_resync()` 소프트 리셋 — 대량 중복 유입 방지
- `_extraction_worker`: MutationObserver 하이브리드 아키텍처 도입
- `subtitle_reset` 메커니즘: 발언자 전환(자막 영역 클리어) 감지 시 grace window를 두되, 다음 preview 처리 전 또는 timer 만료 시 완전 리셋을 먼저 커밋
- `_extraction_worker`: 시작/재연결 시 `_detect_live_broadcast` 실연결 (`xcode` → `xcgcd` 보완 URL 반영)
- `_extraction_worker`/`_handle_keepalive`: 동일 raw 유지 시 keepalive 큐 발행 및 end_time 주기 갱신 활성화
- `is_meaningful_subtitle_text`: 의미 있는 1~2자 발화 허용, 숫자/기호-only 문자열 차단
- `_read_subtitle_text_by_selectors`: `.smi_word` 목록 전체를 수집해 최근 창 텍스트로 조합 (첫 문장 이후 정체 완화)
- `_inject_mutation_observer_here`: Observer 타겟 탐색 시 컨테이너 우선 + 긴 텍스트 축약 보강
- `_process_raw_text`/`_soft_resync`: `_confirmed_compact` 상한(`Config.CONFIRMED_COMPACT_MAX_LEN=50000`) 도입
- `_add_text_to_subtitles`: 병합 기준 하드코딩 제거, Config 상수(`ENTRY_MERGE_MAX_GAP=5`, `ENTRY_MERGE_MAX_CHARS=300`)로 일원화
- `_merge_sessions`: 중복 제거 정책을 텍스트-only에서 `정규화 텍스트 + 시간 버킷(30초)` 기준으로 개선
- `closeEvent`/백그라운드 실행 경로: 공통 레지스트리 기반 종료 drain (`신규 작업 차단 -> inflight 대기 -> 자원 정리`)
- v16.16.1(2026-12-28) PROJECT_AUDIT 후속: 큐 콜백 안 모달을 `QTimer.singleShot(0, …)`으로 넘기고(`_defer_after_queue_drain`), 백그라운드 스레드 UI 접근을 control 큐로 넘기며(`queue_backpressure_notice`), 병합된 스트림 메시지를 `queue_drops`에 기록한다. 수신 순서·coalescing·run_id envelope 정책은 유지한다. 증분 렌더 잔상 패치(`view_render.py`)와 문장 정리 시각 분배(`core/reflow.py` `_split_entry_by_sentences`)는 표시·내보내기 레이어 변경이다. `_process_raw_text`·`_extract_new_part`·`_extract_stream_delta`·`_slice_incremental_part`와 글로벌 히스토리 + suffix `rfind` 의미론은 변경하지 않는다. 회귀는 `tests/test_audit_followup_20261228.py`에 있다.

### 2.3 구조 분리 이력 (v16.14.0 ~ v16.14.7)
- `ui/main_window.py`는 파사드로 축소되고, 실제 책임은 `ui/main_window_capture.py`, `ui/main_window_pipeline.py`, `ui/main_window_view.py`, `ui/main_window_persistence.py`, `ui/main_window_database.py`, `ui/main_window_ui.py`로 분리되었다.
- `core/live_capture.py`와 `core/subtitle_pipeline.py`는 더 이상 `MainWindow` 내부 임시 로직이 아니라 운영 기준 코어 모듈이다.
- `core/file_io.py`, `core/text_utils.py`, `core/reflow.py`, `core/database_manager.py`를 추가하고, `core/utils.py`와 `database.py`는 호환 shim으로 유지한다.
- `ui/main_window_types.py`는 분할된 mixin이 공유하는 `MainWindowHost` 타입 계약을 제공해 Pylance/Pyright 기준의 공통 `self` 표면을 고정하고, 로컬 `typings/`는 외부 GUI/selenium 패키지 해석 편차를 흡수한다.
- `v16.14.7`에서는 capture/browser/dom/observer, pipeline/state/queue/stream/messages, runtime/state/lifecycle/driver, view/render/search/editing 구현이 `ui/main_window_impl/`로 이동했고, `core/live_capture.py` 내부 구현은 `core/live_capture_impl/ledger.py`, `models.py`, `reconcile.py`로 재배치되었다. `ui/main_window_ui.py`는 공개 UI mixin 경로를 유지한다.
- 후속 리팩토링으로 `ui/main_window_database.py`, `ui/main_window_persistence.py`는 조합 facade만 남기고 세부 책임을 `ui/main_window_impl/database_*`, `ui/main_window_impl/persistence_*`로 세분화했다. facade import 경로와 테스트 진입점은 그대로 유지한다.
- 2026-05-11 보존형 분리에서는 `persistence_runtime.py`, `database_manager.py`, `subtitle_pipeline.py`도 facade/API 표면을 유지하면서 `ui/main_window_impl/persistence_runtime_*`, `core/database_impl/`, `core/subtitle_pipeline_impl/`로 내부 구현을 더 나눴다.

### 2.2 안정화 이력 (v16.12.1, 2026-02-25)
- `_extraction_worker`: URL에 `xcgcd`가 없을 때만 `xcode` 기반 자동 감지를 연결
- `_process_raw_text`/`_add_text_to_subtitles`: 1~2글자 발화 허용 + 기호/숫자-only 노이즈 차단 게이트 적용
- 세션 로드/병합 경로: 손상 항목만 건너뛰는 내결함성 강화

---

## 3. 현재 고정 파이프라인

```text
Worker(raw) [stable hybrid: MutationObserver 우선 + structured probe fallback]
  -> 시작/재연결 시 _detect_live_broadcast로 xcgcd 보완 URL 확정
  -> selector 후보 우선순위 정렬 (.smi_word:last-child 우선)
  -> .smi_word 목록 기반 창(window) 텍스트 조합
  -> 기본 문서 + 중첩 iframe/frame 순회
  -> driver lifecycle은 _driver_lock + identity helper로 serialize
  -> MutationObserver 버퍼 우선 수집, 미수집 시 structured probe 수행
  -> auto_clean_newlines 옵션(기본 ON)에 따라 줄바꿈/빈 줄 평탄화
     (v16.14.14: 표시 계층 `core/timestamp_blocks.py`가 타임스탬프 블록 단위로 이어 붙임 — 코어 suffix 의미론·SubtitleEntry 데이터는 변경 없음)
  -> clean/compact 기준 중복 전송 억제
  -> 동일 raw 유지 구간 keepalive 메시지 발행
  -> 자막 영역 클리어 감지 → subtitle_reset (완전 리셋)
  -> MainWindowMessageQueue(preview: dict payload, internal run_id envelope)
  -> _prepare_preview_raw(정규화, 게이트, 재동기화, fallback)
     (desync/ambiguous 반복 시 _soft_resync 소프트 리셋)
  -> _process_raw_text(GlobalHistory+Suffix core, rfind 기반)
  -> 후단 정제(get_word_diff, recent compact tail)
  -> _add_text_to_subtitles / _finalize_subtitle(shared append helper, is_meaningful_subtitle_text 필터)
  -> MainWindowMessageQueue(keepalive/status/resolved_url coalesced) -> _handle_keepalive(end_time 연장)
  -> UI delta 반영 (append/tail update 증분 갱신, immutable snapshot + tail patch render)
  -> 종료 시 _drain_pending_previews 강제 플러시
```

---

## 4. 단계별 책임

### 4.1 Worker 입력 안정화 (하이브리드)
- 시작/재연결 시 `_detect_live_broadcast`로 최종 URL(`xcgcd`) 우선 확정
- 감지는 `xcgcd`가 없을 때 시작 시 1회만 수행하고, 재연결에서는 직전 확정 URL을 우선 재사용
- `self.driver` 읽기/쓰기/clear는 `_driver_lock`, `_set_current_driver`, `_take_current_driver`, `_clear_current_driver_if` 경로로만 수행
- MutationObserver 우선 → structured probe fallback — `_inject_mutation_observer`, `_collect_observer_changes`
- 고정 선택자 우선순위
  - `#viewSubtit .smi_word:last-child`
  - `#viewSubtit .smi_word`
  - `#viewSubtit span`
  - `#viewSubtit .incont`
  - `#viewSubtit`
  - `.subtitle_area`
  - `.ai_subtitle`
  - `[class*='subtitle']`
- 프레임 탐색 고정
  - `_last_subtitle_frame_path` 우선
  - default content
  - `_iter_frame_paths(max_depth=3, max_frames=60)`
- Observer 주입 2단계 고정
  - 1차: 타겟 기반 Observer (`allow_poll_fallback=False`)
  - 2차: 타겟 미탐색 시 폴링 브리지 (`allow_poll_fallback=True`)
- `clean_text_display` 적용
- compact 기준으로 동일 입력 반복 전송 억제
- 동일 raw 유지 시 keepalive 주기 발행 (`Config.SUBTITLE_KEEPALIVE_INTERVAL`)
- **자막 영역 클리어 감지 (발언자 전환)**
  - Observer: `{kind:"reset", selector, previousLength}` 이벤트 또는 legacy `__SUBTITLE_CLEARED__` 마커 → 신뢰 가능한 `.smi_word` clear만 `subtitle_reset` 메시지
  - Broad container clear는 즉시 reset하지 않고 structured probe 재확인 경로로 유지
  - 폴링: 텍스트 빈 문자열 + 이전에 내용 있었음 → `subtitle_reset` 메시지

### 4.2 발언자 전환 처리 (`subtitle_reset`)
메시지: `("subtitle_reset", source)` 또는 `("subtitle_reset", {"source": ..., "selector": ..., "frame_path": ..., "previous_length": ...})`

핸들러 동작 (순서 중요):
1. reset marker 수신 시 대기 중인 fallback 후보를 먼저 commit 하고(`COMMIT_PENDING_FALLBACK_ON_RESET`), `Config.SUBTITLE_RESET_GRACE_MS` 동안 pending reset으로 보관
2. timer 만료 또는 다음 structured preview 처리 직전 `_commit_scheduled_subtitle_reset()` 실행
3. `CaptureSessionState`의 preview/confirmed history/last raw/desync counter를 완전 리셋하고 `last_committed_reset_at`을 기록
4. 새 preview는 reset 커밋 이후 처리되므로 이전 발언자 entry와 merge되지 않음

> ⚠️ 여기서는 `_soft_resync()` 대신 **완전 리셋**을 사용합니다.
> 소프트 리셋은 이전 발언자의 suffix를 복원하므로 새 발언자 텍스트에서 desync가 반복됩니다.
> grace window는 false reset 완화용이며, 새 preview 앞에서는 반드시 reset을 먼저 커밋합니다.

### 4.3 Preview 게이트
함수: `_prepare_preview_raw`

역할
- suffix desync 감지
- ambiguous suffix 감지
- fallback으로 증분 추출 시도
  - `_extract_stream_delta`
  - `_slice_incremental_part`
- 반복 실패 누적 시 `_soft_resync()` 소프트 리셋 (최근 자막 기반 복원)

### 4.4 Core
함수: `_process_raw_text`, `_extract_new_part`

역할
- 글로벌 히스토리 + suffix 기준으로 new_part 확정
- `rfind()` 사용으로 suffix 충돌 시 마지막 위치 기준 추출

### 4.5 후단 정제
- `get_word_diff` 기반 2차 정제
- recent compact tail 포함 여부 확인으로 대량 재누적 차단
- 유의미 텍스트 게이트로 짧은 발화(한글/영문 포함) 허용 및 노이즈(기호-only/숫자-only) 차단
- `is_meaningful_subtitle_text` 기준으로 의미 텍스트만 반영

### 4.6 종료 보정
함수: `_drain_pending_previews`

역할
- 종료 직전 preview와 segments 소진
- 게이트 통과 실패 시에도 강제 처리 (`forced = clean_text_display(data)`)
- 누락 감소를 위한 2회 drain + `_finalize_pending_subtitle`
- stop timeout 뒤 inactive run으로 전환된 worker 메시지는 더 이상 세션 상태에 반영되지 않음

### 4.7 저장/렌더링 경로 고정
- `capture_state.entries`가 런타임 단일 source of truth이며, `self.subtitles`는 alias/view로만 유지한다
- `_finalize_subtitle()`는 호환용 API지만 `_add_text_to_subtitles()`와 같은 shared append/merge helper를 사용한다
- prepared snapshot은 `CaptureSessionState.snapshot_clone()`을 사용한다
  - pending preview 없음: shallow list snapshot
  - pending preview 있음: 마지막 엔트리만 clone 허용
- 세션 저장/자동 백업은 streaming JSON writer를 사용하고, DB 저장은 `SubtitleEntry` 직접 입력을 허용한다
- UI는 `PipelineResult` delta 기준으로 append/tail update를 증분 반영하며, 렌더 입력은 immutable snapshot clone을 사용하고 마지막 visible entry 수정은 full clear 대신 tail patch를 우선 사용한다

---

## 5. 리셋 정책 정리

| 상황 | 리셋 방식 | 이유 |
|------|----------|------|
| `subtitle_reset` (발언자 전환) | **완전 리셋** | 자막 영역 클리어됨, 중복 위험 없음 |
| desync 임계값 초과 | `_soft_resync` | 자막 영역에 이전 텍스트 존재, 중복 위험 있음 |
| ambiguous 임계값 초과 | `_soft_resync` | 자막 영역에 이전 텍스트 존재, 중복 위험 있음 |

---

## 6. 허용 조정 영역

문제 대응은 아래 영역에서만 조정합니다.

1) Worker 전처리
- 정규화 방식
- compact 기준 전송 억제 조건

2) Preview 게이트 임계값
- `_preview_resync_threshold` (현재: 10)
- `_preview_ambiguous_resync_threshold` (현재: 6)
- ambiguous large append 기준

3) fallback 파라미터
- `_extract_stream_delta` 사용 조건
- `_slice_incremental_part`의 `min_anchor`, `min_overlap`
- Observer 재시도 간격 (`observer_retry_interval`)

4) 종료 플러시 정책
- 종료 직전 강제 처리 조건

코어 알고리즘 직접 수정 시 이 문서의 §2 수정 이력을 함께 갱신합니다.

---

## 7. 현재 운영 임계값

- `_preview_resync_threshold = 10`
- `_preview_ambiguous_resync_threshold = 6`
- ambiguous large append 기준: `max(200, len(raw_compact) // 3)`
- 누락 완화를 위해 fallback delta는 1자 이상 허용
- `_add_text_to_subtitles` 병합 조건: `ENTRY_MERGE_MAX_GAP=5`, `ENTRY_MERGE_MAX_CHARS=300`
- fallback 경로 merge gap: `ENTRY_MERGE_MAX_GAP × FALLBACK_MERGE_GAP_FACTOR(0.4)` (최소 1초)
- fallback 안정 관측: `FALLBACK_COMMIT_OBSERVATION_THRESHOLD = 2`, `FALLBACK_COMMIT_STABLE_MS = 400`, 최대 대기 `FALLBACK_COMMIT_MAX_WAIT_MS = 2000` (raw 가 바뀌어도 첫 미확정 관측부터), reset 시 대기 후보 선 commit
- 미확정 판정: `UNCONFIRMED_DESCENDANT_SAMPLE_LIMIT = 96`, container 차단 허용 streak `UNCONFIRMED_FALLBACK_ALLOW_STREAK = 6`(인식 중인 줄이 없을 때만), 인식 중인 줄의 확정 대기 `UNCONFIRMED_PENDING_ROWS_WAIT_MS = 60000`
- 위 상수는 `parity/capture-contract.json` 과 Chrome 확장에 같은 값으로 고정된다
- 짧은 발화 정책: 한글/영문 포함 텍스트는 길이와 무관하게 허용
- keepalive 간격: `Config.SUBTITLE_KEEPALIVE_INTERVAL = 1.0초`
- `_confirmed_compact` 최대 길이: `Config.CONFIRMED_COMPACT_MAX_LEN = 50000`
- 세션 병합 dedupe 버킷: `Config.MERGE_DEDUP_TIME_BUCKET_SECONDS = 30`
- Observer 재시도 간격: `3.0초`
- 폴링 브리지 간격: `180ms`
- Worker queue 최대 크기: `500`
- coalesced worker message types: `preview`, `keepalive`, `status`, `resolved_url`
- UI queue drain budget: `약 8ms`, 최대 `50`건

---

## 8. 로그 기반 운영

관측 로그
- `subtitle_reset 감지: observer_cleared selector=... frame_path=... previous_length=...` — Observer가 신뢰 가능한 `.smi_word` clear 감지
- `broad observer clear 재확인` — broad container clear를 reset으로 확정하지 않고 probe 재확인
- `subtitle_reset 감지: polling_cleared` — 폴링이 발언자 전환 감지
- `preview suffix desync reset` — desync 임계값 도달, 소프트 리셋
- `preview ambiguous suffix reset` — ambiguous 임계값 도달, 소프트 리셋
- `소프트 리셋: suffix=` — 소프트 리셋 실행
- `MutationObserver 주입 성공` — Observer 정상 주입
- `MutationObserver 폴링 브리지 활성화` — 타겟 미탐색, JS 브리지 fallback 활성
- `MutationObserver 주입 실패: 대상 요소 없음` — Observer/브리지 모두 실패
- `MutationObserver 비활성화, 폴링 fallback` — Observer 죽음, 폴링 전환

해석
- `subtitle_reset`이 정상 빈도로 발생 → 발언자 전환 감지 작동 중
- desync/ambiguous 로그가 과도하면 → 게이트 임계값 조정 필요
- 로그가 거의 없는데 누락 → 게이트가 너무 보수적

---

## 9. 튜닝 우선순위

아래 순서로만 조정합니다.

1. `_prepare_preview_raw` 임계값 조정
2. fallback 조건 조정
3. 종료 플러시 조건 조정
4. Worker 전처리 조건 조정

코어 알고리즘 직접 수정 시 이 문서의 §2 수정 이력을 함께 갱신합니다.

---

## 10. 변경 전 체크리스트

- 재현 로그 5줄 이상 확보
- 반복 문제인지 누락 문제인지 분류
- 변경 범위가 코어 외곽 레이어인지 확인

## 11. 변경 후 체크리스트

- 문법 검사
  - `python -c "import ast, pathlib; ast.parse(pathlib.Path('ui/main_window.py').read_text(encoding='utf-8'))"`
- 정적 분석/회귀 테스트
  - `pyright`
  - `pytest -q`
- 스모크 테스트
  - `python tests/test_reflow.py`
  - `python tests/test_core_algorithm.py`
- 실운영 확인
  - 반복 누적 감소 여부
  - 연속 발화 누락 여부
  - 발언자 전환 시 자막 누락 여부

---

## 12. 관련 함수 인덱스

- 수집: `_extraction_worker` (MutationObserver 하이브리드)
- 선택자 후보: `_build_subtitle_selector_candidates`
- 선택자/프레임 탐색: `_read_subtitle_text_by_selectors`, `_switch_to_frame_path`, `_iter_frame_paths`
- Observer 주입: `_inject_mutation_observer`
- Observer 주입(현재 문맥): `_inject_mutation_observer_here`
- Observer 수집: `_collect_observer_changes`
- 발언자 전환: `subtitle_reset` 핸들러 (`_handle_message` 내)
- 입력 게이트: `_prepare_preview_raw`
- 재동기화: `_soft_resync`
- fallback: `_extract_stream_delta`, `_slice_incremental_part`
- core: `_process_raw_text`, `_extract_new_part`
- 후단 반영: `_add_text_to_subtitles`
- 공백 보존 결합: `_join_stream_text`
- 자막 확정: `_finalize_subtitle`
- 종료 소진: `_drain_pending_previews`

---

## 13. 저장소 기준 파일

- `pyrightconfig.json`: 저장소 공통 타입 체크 기준(`standard`, Python 3.10)
- `.vscode/settings.json`: Pylance 워크스페이스 설정
- `.editorconfig`, `.gitattributes`: UTF-8 without BOM + CRLF 기준 유지
- `typings/`: 글로벌 인터프리터 편차를 흡수하는 로컬 PySide6/selenium/pytest stub
- `pytest.ini`: 워크스페이스 내부 basetemp(`.pytest_tmp`) 강제
- `requirements-dev.txt`: 개발/검증 및 optional export 의존성 기준선
- `ui/main_window_types.py`: 분할된 `MainWindow` mixin의 공통 `self` 타입 계약(`MainWindowHost`)
- `tests/test_encoding_hygiene.py`: repo tracked 텍스트 파일의 UTF-8/BOM/U+FFFD 위생 및 핵심 한글 문자열 round-trip 검증
- `tests/test_pyright_regression.py`: 워크스페이스 전체 `pyright --outputjson` 결과가 `0 errors`인지 회귀 검증

---

## 13. 문서 유지 원칙

- 파이프라인 구조가 바뀌면 이 문서를 먼저 갱신
- 임계값 변경 시 이유와 기대 효과를 함께 기록
- `README.md`, `CLAUDE.md`, `GEMINI.md`와 내용 충돌 금지

---

## 14. 다음 제안 백로그 (코어 비수정)

1. 선택자 적중률 로그 강화
- 목표: `selector_candidates`별 적중/미적중 빈도와 frame_path를 로그로 수집
- 기대 효과: 특정 위원회/화면 레이아웃에서 실패 셀렉터를 빠르게 교체

2. Observer 재시도 정책 적응형화
- 목표: 현재 고정값(3초)을 최근 실패 횟수 기준으로 1~5초 범위에서 가변 조정
- 기대 효과: 불안정 구간 복구 속도 개선 + 과도한 재주입 감소

3. 발언자 전환 병합 억제 힌트
- 2026-04-29 반영: structured preview의 pending reset 선커밋, source node/speaker metadata/container fallback 기반 merge suppression을 적용했다. 이후 조정은 실제 국회 DOM 변화 로그를 근거로 selector/source mode 조건을 세분화한다.
- 기대 효과: 서로 다른 발화가 같은 엔트리로 붙는 케이스 감소

4. 게이트 임계값 프로파일 프리셋
- 목표: `_preview_resync_threshold`, `_preview_ambiguous_resync_threshold`를 보수/기본/공격 3개 프리셋으로 관리
- 기대 효과: 회의 유형(빠른 공방/정책 설명)에 맞춰 운영 튜닝 시간 단축

5. 회귀 테스트 보강
- 목표: Observer 반환 누락, 폴링 브리지 활성화, `.smi_word` 우선 선택, 공백 보존 결합에 대한 테스트 추가
- 기대 효과: 재발성 회귀(주입 실패 오탐, 공백 품질 저하) 사전 차단
