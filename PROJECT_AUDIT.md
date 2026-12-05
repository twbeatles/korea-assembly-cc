# Project Audit

감사일: **2026-12-05 (Asia/Seoul)** · 대상: **v16.14.19 / main / `c02e045`**

기능 구현·런타임 안정성 중심의 일회 감사다. 코드는 수정하지 않았고, 이 리포트만 작성했다. 이전 감사(`PROJECT_AUDIT.md` 2026-11-29판, ISSUE-001 손상 segment 격리 등)는 git 이력에 보존되며, 본 감사는 그 후속 수정이 코드에 남아 있는지 먼저 확인한 뒤 새로운 변경(자막 파이프라인 Rust 포트 3종, v16.14.19)을 중심으로 감사했다.

## 후속 조치 (2026-12-05, 이번 감사 제안 구현)

아래는 이번 감사 §4–§7의 제안 중 구현한 것이다. 원문 §1–§9는 감사 시점의 기록으로 유지한다.

| 항목 | 상태 | 구현 | 회귀 |
|---|---|---|---|
| ISSUE-001 ARM64 폴백 명시·게이트 | Fixed | smoke에 `python_arch`·`rust_port_errors`·`rust_ports_disabled_by_env` 추가, 릴리스 게이트는 frozen smoke `rust_ports` 3종 전 true 강제(`release.yml`, x64 기준), `run_release_verification.py --require-rust-ports` 추가, spec `.pyd` 부재 시 빌드 로그 경고 | `test_smoke_reports_rust_ports_contract`(계약), `test_release_frozen_smoke_rejects_build_without_rust_ports`, `--require-rust-ports` 전달·판정 5건, spec 수집·경고 계약 |
| ISSUE-002 Rust↔Python 차등 테스트 | Fixed | `tests/test_rust_python_parity.py` 신설(자식 프로세스 ×2, Rust 시도/강제 Python, 결정적 코퍼스 약 380건, 바이트 동일 비교; Rust 미지원 시 skip) + `tests/test_support/rust_parity_driver.py` | ARM64에서 skip(사유 명시) 확인. x64 CI 첫 실행에서 `extract_incremental_text_from_history` 발산 10건(`\x1c-\x1f`)을 포착 → 해당 스왑 철회·Python 고정(아래 정정 참조). 2종은 일치 확인 후 유지 |
| ISSUE-003 조용한 저속 빌드 | Fixed | spec skip 경고 + 릴리스 게이트 강제(위와 동일). `test_build_spec_contract.py`에 수집·경고·해시 계약 추가 | `test_fast_rust_extensions_are_collected_with_skip_warning` 통과 |
| 커밋 바이너리 해시 고정 (Phase 3) | Done | `.fast/lib/SHA256SUMS.txt` + `scripts/record_rust_port_hashes.py` + `.gitignore` 예외 | `test_rust_port_binaries_match_hash_manifest` 통과 |
| 비-Windows 저장소 경로 (Phase 3) | Done | `_resolve_local_appdata_dir`에 XDG 캐시 폴백(`$XDG_CACHE_HOME`, 없으면 `~/.cache`), Windows 기본값·기존 테스트 계약 유지 | posix/xdg·posix/dot-cache·nt 3건 통과 |
| 장시간 세션 E2E (Phase 2) | Done | `tests/test_long_session_lifecycle.py`: 3000 엔트리 streaming 저장→읽기 순서·lossless round-trip·budget 거부 | 2건 통과 |
| 큐 포화 복구 (Phase 2) | Done | `tests/test_queue_saturation_recovery.py`: held 1024 초과 trim(오래된 것부터)+카운터, 잔여 sequence順 적용, 수신済 skip | 2건 통과 |
| DOM fixture 계약 (Phase 2) | Done | `tests/test_live_list_contract.py`: 합성 `xlist` 파싱·선택·URL 적용·이슈 요약 (네트워크 없음) | 7건 통과 |
| 문서 불일치 §6 3건 | Done | AGENTS/GEMINI 버전 16.14.19 + v16.14.19 섹션, CLAUDE v16.14.19 섹션, README 산출물명·v16.14.19 이력·Rust 한계 명시 | — (문서) |
| 신규 기능 체크리스트 (Phase 3) | Done | `AGENTS.md` §4.5 신설 | — (문서) |

검증: 전체 pytest **812 passed, 21 skipped**, pyright **0 errors / 0 warnings**. ruff는 프로젝트 게이트가 아니며, 변경 파일의 신규 ruff 지적 3건(ISC004 2건·UP037 1건)은 수정, 나머지는 HEAD 베이스라인과 동일한 기존 관례(UP009·I001·BLE001·TRY004)임을 확인했다.

### 정정 (2026-12-05, CI 후속)

- §4 ISSUE-002의 "현재 시점의 발산 증거는 없다"는 감사 시점(ARM64 폴백 경로만 실행) 기준이며, 이후 x64 CI에서 차등 테스트가 실제 발산 10건을 포착했다(전부 `extract_incremental_text_from_history`, `\x1c-\x1f` 포함 입력). 원인은 R1 정규식 묶음의 Python `\s`/`strip()` 집합과 Rust `char::is_whitespace` 집합의 차이이며, 공유 계약상 Python이 올바르다.
- 조치: 해당 스왑을 철회하고 Python 원본으로 고정했다(`core/subtitle_pipeline_impl/incremental.py` 주석, `docs/RUST_PORT_PLAN.md` §0). 릴리스 게이트는 활성 2종만 요구하도록 축소했다. `.pyd` 파일·해시 manifest·spec 수집은 그대로 두었다(미사용 상태로 동봉).

---

## 1. Executive Summary

**전체 상태: 양호하나, 새로 도입된 Rust 네이티브 확장이 아키텍처 종속적이라 검증 범위에 구멍이 있다.** 저장·복구·DB·업데이트 경로의 방어 장치는 이전 감사 이후 그대로 유지되고, 2026-11-29 후속 조치(렌더·검색 관대 로더 `_load_runtime_segment_entries_or_skip`, `runtime_segment_skips` 카운터, `core/runtime_window.py` 순수 분리)가 코드에 남아 있다. 새로 확인된 가장 큰 문제는 **커밋된 `.pyd` 3종이 x64 전용이라 ARM64 Python에서는 로드 실패 후 조용히 Python 폴백으로 동작**한다는 점이다(기능은 정상, 가속·검증 게이트는 무력화).

**전체 위험도: Medium.** Critical 0건, High 0건, Medium 2건, Low 1건을 보고한다.

| 순위 | 문제 | 심각도 / 신뢰도 |
|---|---|---|
| 1 | Rust `.pyd`가 x64 전용이라 ARM64에서 전부 폴백으로 동작, 릴리스 게이트는 이를 검사하지 않음 | Medium / Confirmed |
| 2 | Rust↔Python 동등성을 보증하는 인-레포 차등 테스트가 없음 | Medium / Likely(근거 강함) |
| 3 | 빌드 스펙이 `.pyd` 부재를 조용히 건너뛰어 저속 바이너리가 정상扱이 될 수 있음 | Low / Confirmed |

**데이터 손상/유실 가능성: 유실 없음, 이용 불가 없음(현재 코드 기준).** 세션 JSON·SQLite·백업이 손상되는 경로는 찾지 못했다. 원자 저장(`tempfile` + `fsync` + `os.replace`), 세션 저장 operation ID 멱등, 손상 segment는 렌더·검색에서 건너뛰고 내보내기·저장·hydrate에서는 엄격 실패를 유지한다.

**가장 먼저 볼 영역:** `core/text_utils.py`·`core/subtitle_pipeline_impl/incremental.py`의 fast-anything 스왑 블록, `subtitle_extractor.spec`의 `_FAST_RUST_EXTS`, `.github/workflows/release.yml`의 frozen smoke 판정, `README.md`·`AGENTS.md`·`GEMINI.md`의 버전/문서 정합.

## 2. Project Understanding

### 목적

국회 인터넷의사중계(`assembly.webcast.go.kr`)의 AI 자막을 Selenium/Chrome으로 실시간 수집해 편집·검색·내보내는 Windows용 PySide6 데스크톱 앱이다. 수집 계약을 공유하는 Chrome 확장(`korea-assembly-cc-chrome`)이 형제 제품이며 `parity/` 계약·벡터로 양쪽을 맞춘다. v16.14.19에서 자막 파이프라인 핵심 함수 3종을 Rust로 포팅했다(`docs/RUST_PORT_PLAN.md`).

### 주요 entrypoint

- `국회의사중계 자막.py` `main()`: 일반 실행, `--smoke`, `--smoke-storage-preflight`, `--smoke-instantiate-window`, `--apply-update`
- `scripts/apply_update.py`: frozen EXE 사본이 설치본을 교체하는 helper
- `scripts/check_before_push.py`, `scripts/run_release_verification.py`: 푸시 전·릴리스 검증

### 핵심 모듈

| 영역 | 구현 | 비고 |
|---|---|---|
| 수집 worker | `ui/main_window_impl/capture_browser.py`, `capture_dom.py`, `capture_observer.py`, `capture_live.py` | 0.2초 probe + MutationObserver, 재연결, live_list 보완 |
| 큐 | `pipeline_queue.py`, `pipeline_messages.py` | `run_id` envelope, sequence 공유, worker/control 큐 분리 |
| 파이프라인 | `pipeline_state.py`, `pipeline_stream.py`, `core/subtitle_pipeline.py`, `core/fallback_commit.py` | suffix 증분 추출, reset 전 후보 flush, 최대 대기 상한 |
| Rust 포트 | `.fast/lib/fa_core_*.pyd` 3종 + 스왑 블록 | `get_word_diff`, `flatten_subtitle_text`, `extract_incremental_text_from_history` |
| 표시 | `view_render.py`, `core/timestamp_blocks.py` | 스냅샷 렌더, 타임스탬프 블록 문단화 |
| 저장·복구 | `persistence_session_*.py`, `persistence_runtime_*.py`, `core/file_io.py` | snapshot clone, streaming JSON, segment/manifest/tail checkpoint, 전부 temp+fsync+replace 원자 저장 |
| DB | `core/database_impl/`, `database_worker.py` | 단일 DBWorker, RLock+스레드별 커넥션, operation ID 멱등 저장 |
| 내보내기 | `persistence_exports_*.py`, `core/export_text.py`, `core/hwpx_export.py` | TXT/SRT/VTT/DOCX/HWPX/HWP/RTF, 백그라운드 저장+중복 실행 가드 |
| 업데이트 | `core/update_manifest.py`, `core/update_installer.py`, `ui/.../ui/help.py` | Ed25519 manifest, rename 스왑+rollback, 복구 launcher |
| 읽기 경로 | `core/runtime_window.py`, `core/runtime_segment_policy.py` | locator·창 구간·슬라이스 순수 함수, 손상 분류 정책 |

### 데이터 저장 방식

저장소 루트는 `core/config_impl/storage.py`의 3가지 모드로 고정한다. development=repo root, portable=EXE 폴더(`portable.flag`), frozen 기본=`%LOCALAPPDATA%\AssemblySubtitle\Extractor`. SQLite `subtitle_history.db`(WAL), 세션 JSON(`sessions/`), 자동 백업(`backup_*.json`), runtime archive(`backups/runtime_sessions/<run>/`), `session_recovery.json`, 실시간 TXT(`realtime_output/`,排他 생성 `open(..., "x")`), URL 히스토리·프리셋 JSON, QSettings(portable은 `settings.ini`)를 사용한다.

### 외부 의존성

PySide6 6.12, Selenium 4.x + Chrome, cryptography(업데이트 서명), python-docx(선택), pywin32 + 한컴오피스(HWP, 선택). 네트워크는 국회 사이트·`live_list.asp`(10초 timeout), GitHub 업데이트 manifest·release asset이다.

### 핵심 실행 흐름

```text
시작(F5) → URL·selector 검증 → runtime archive + ExtractionWorker → Chrome 접속 → live_list로 xcgcd 보완
 → 0.2초 probe → preview / keepalive / subtitle_reset 을 capture 큐에 put (run_id + worker_sequence)
UI 100ms drain → worker 큐 → overflow → coalesced → held 순서로 재적용 → _apply_structured_preview_payload
 ├ stable row → commit_live_row 즉시 반영
 └ 일반 자막 → fallback 후보(같은 raw 2회 또는 400ms 안정 관측, 최대 2000ms 상한) → apply_preview 반영
 → dirty/revision 증가 → 렌더 → 실시간 TXT → 2,000개 초과 시 runtime segment flush
중지 → preview 큐 소진 → materialize → finalize → driver quit(2초) → worker 대기(3초) → DB checkpoint → close
세션 저장 → UI 스레드 SessionSaveSnapshot 고정 → background 원자 저장 → recovery pointer
 → DBWorker save_session(operation ID, 중복 시 기존 ID 반환) → revision 일치 시에만 dirty 해제
업데이트 → manifest 서명·버전·HTTPS·크기·만료 검증 → artifact 해시·크기 검증
 → 설치 볼륨에 staging → rename 스왑 → smoke → 실패 시 rollback
```

## 3. Audit Coverage & Limitations

### 직접 확인한 모듈

`pipeline_queue.py`(held/overflow/coalesced/sequence 전 범위), `pipeline_stream.py`(realtime write·append 공유 경로), `pipeline_state.py`(structured payload·fallback 게이트), `core/text_utils.py` + `subtitle_pipeline_impl/incremental.py`(Rust 스왑 블록), `persistence_runtime_segments.py`(관대 로더), `persistence_session_save.py`(snapshot·operation ID), `core/file_io.py`(원자 저장 전체), `core/update_manifest.py`·`core/update_installer.py`(서명·스왑·rollback·smoke), `core/database_impl/core.py`·`sessions.py`·`schema.py`·`fts.py`(락·커넥션·마이그레이션·검색), `core/config_impl/storage.py`·`version.py`(저장소·버전), `core/live_list.py`·`capture_live.py`(fetch·선택 정책), `core/url_policy.py`, `subtitle_extractor.spec`(Rust 수집·UPX 제외), `국회의사중계 자막.py`(smoke), `.github/workflows/release.yml`(릴리스 게이트).

### CodeGraph 사용

`codegraph_explore`를 6회 실행했다. 확인한 호출 관계는 entrypoint·워커(`_extraction_worker`, `_start`/`_stop`), 파이프라인(`_process_raw_text`, `_apply_structured_preview_payload`, `commit_live_row`), 저장·복구(runtime manifest·segment·recovery), DB(`DatabaseManager.save_session`, operation ID), 내보내기·실시간 저장, 업데이트·큐 오버플로우이다. CodeGraph 응답에 **인덱스 구식 경고**(v1.6.4/extraction 29 vs 실행 엔진 v1.6.7/extraction 30)가 표시되어, 이슈 근거로 쓴 함수는 모두 원본 파일에서 다시 읽어 확인했다.

### 실행한 테스트

| 검증 | 결과 |
|---|---|
| `pytest -q tests/test_parity_contract.py tests/test_database_save_idempotency.py tests/test_file_io_safety.py tests/test_runtime_window.py tests/test_runtime_segment_policy.py tests/test_audit_followup_20261129.py` (offscreen) | **164 passed** |
| `FAST_ANYTHING_DISABLE=1` parity 3종(`test_parity_contract`, `test_chrome_parity_20261022`, `test_capture_chrome_parity_p1`) | **110 passed, 16 skipped** |
| `python "국회의사중계 자막.py" --smoke` (offscreen) | `ok: true`, 단 `rust_ports` 3종 전부 `false` |
| `.fast/lib` 직접 import 재현 | `ImportError: DLL load failed` (x64 전용 `.pyd`를 ARM64 Python 3.15.2에서 로드 불가) |

로컬 환경: Python 3.15.2 ARM64, PySide6 설치됨, Selenium 4.54.0(핀 4.51.0). 전체 pytest·pyright는 실행하지 않았고, 실행하지 않은 테스트는 실행했다고 쓰지 않는다.

### 확인하지 못한 것

- **실제 생중계 DOM.** 사이트에 접속하지 않았다. selector 드리프트·장시간 수집은 미확인이다.
- **frozen EXE·x64 Rust 활성 경로.** 본 감사의 모든 테스트는 ARM64 Python 폴백 경로에서 실행됐다. x64에서의 Rust 활성 동작은 포트 시점 verify 기록(`docs/`)에만 의존한다.
- 실제 업데이트 설치·한컴 COM 저장·macOS/Linux 실행·장시간 수집.
- Chrome 확장 저장소(parity 벡터 일치만 확인).

## 4. High-Risk Issues

> 본 감사에서 Critical/High에 해당하는 확정 문제는 없다. 아래는 가장 위험도가 높은順으로, 모두 반증을 시도한 뒤 남은 것만 기록한다.

### [ISSUE-001] Rust 네이티브 확장 3종이 x64 전용이라 ARM64에서는 전부 Python 폴백으로 동작한다

- **위치:** `core/text_utils.py` 421–457행(스왑 블록 2종), `core/subtitle_pipeline_impl/incremental.py` 124–141행(스왑 블록 1종), `.fast/lib/fa_core_*.pyd` 3종, `subtitle_extractor.spec` 299–313행, `국회의사중계 자막.py` 289–304행(smoke `rust_ports`)
- **우선순위:** Medium
- **신뢰도:** Confirmed (smoke + 직접 import 재현)
- **문제:** `.fast/lib`의 `.pyd` 3종이 x64 빌드라 ARM64 Python(`3.15.2 ARM64`)에서는 `ImportError: DLL load failed`로 로드되지 않고, 스왑 블록의 `except ImportError: return None`에 의해 조용히 Python 구현으로 대체된다. `--smoke` 결과 `rust_ports` 3종이 전부 `false`였다.
- **발생 조건:** ARM64 Windows(또는 `.pyd`와 ABI가 맞지 않는 모든 환경)에서 개발 실행·frozen 실행 시 항상 발생한다.
- **영향:** 기능 오류는 없다(폴백이 정상 동작하고 parity 3종이 폴백 모드에서 110 passed). 영향은 (1) Rust 포트 성능 목표가 해당 환경에서 무효화되고, (2) `docs/RUST_PORT_PLAN.md`가 릴리스 조건으로 내건 "`rust_ports` 전부 true"가 실제로는 강제되지 않으며(§4 ISSUE-003), (3) 아키텍처별로 서로 다른 코드 경로가 실행되는데 본 감사 포함 ARM64 검증은 폴백 경로만 커버한다.
- **근거:** `Get-ChildItem .fast/lib` 3종 존재 확인, `import fa_core_text_utils_get_word_diff` 실패 재현, `--smoke` JSON의 `"rust_ports": {...false, false, false}`. 스왑 블록은 `FAST_ANYTHING_DISABLE=1`이 아닐 때 `sys.path`에 `.fast/lib`을 추가한 뒤 bare `import`를 시도한다.
- **반증 확인:** 폴백 자체는 방어적이다(`ImportError` 포착 → 원래 Python 함수 유지, 모듈 삭제 없음). `parity` 3종이 폴백 모드에서도 통과하므로 자막 정확성 회귀는 관측되지 않았다. 단 이는 "폴백이 맞다"는 증거이지 "Rust 활성 경로가 맞다"는 증거가 아니다(본 환경에서 Rust 경로는 한 번도 실행되지 않음).
- **호출/영향 범위:** CodeGraph 기준 `get_word_diff` 호출자는 `pipeline_stream.py`(증분 추출)·`view_render.py`, `flatten_subtitle_text`는 정규화 경로 전반, `extract_incremental_text_from_history`는 live-row·fallback commit 핵심 경로이다. 즉 영향 범위는 자막 파이프라인 전체이며, 다행히 폴백 시 의미론은 기존 검증된 Python 그대로이다.
- **권장 수정 방향:** (a) ARM64용 `.pyd` 빌드·동봉 또는 미지원 아키텍처임을 문서·smoke에 명시하고, (b) 릴리스 게이트에서 x64 빌드에 한해 `rust_ports` 전 true를 강제하며, (c) spec의 조용한 skip을 유지하더라도 빌드 로그에 경고를 남긴다.
- **필요한 회귀 테스트:** ARM64/x64 관계없이, 같은 프로세스에서 Rust 구현과 Python 구현에 동일 퍼즈 입력을 넣어 비교하는 차등 테스트(ISSUE-002). smoke JSON 계약 테스트(`rust_ports` 키 존재·불리언).

### [ISSUE-002] Rust↔Python 동등성을 보증하는 인-레포 차등 테스트가 없다

- **위치:** `core/text_utils.py`(스왑 블록), `core/subtitle_pipeline_impl/incremental.py`(스왑 블록), `tests/`(차등 테스트 부재), `parity/pipeline-vectors.json`(구현 구분 없음)
- **우선순위:** Medium
- **신뢰도:** Likely (테스트 스위트 부재는 Confirmed, 발산 가능성은 Likely)
- **문제:** 동등성 근거가 (1) 포트 시점 1회성 verify 기록, (2) parity 벡터 테스트라는 두 간접 수단에 의존한다. parity 벡터는 어느 구현(Rust/Python)이 실행됐는지 기록하지 않으며, `tests/`·`scripts/` 어디에도 `FAST_ANYTHING_DISABLE`를 토글해 양쪽을 비교하는 테스트가 없다(해당 문자열 검색: 스왑 블록 주석과 `docs/`에만 존재).
- **발생 조건:** Rust `char::is_whitespace` vs Python `str.isspace` + U+FEED 집합 차이, 유니코드 스칼라 vs UTF-16 인덱싱, `RE_MULTI_SPACE(\s)` 경계 케이스 등에서 미래 수정이 한쪽에만 반영될 때 발산한다. `RUST_PORT_PLAN.md` 자체가 이 위험을 상세히 나열(§1 범위 문서의 유니코드 주의사항)하고 있다.
- **영향:** 발산 시 자막 증분 추출(`get_word_diff`, `extract_incremental_text_from_history`) 결과가 아키텍처에 따라 달라져 수집 내용이 달라진다. 데이터 파괴는 아니지만 핵심 기능 정합성 문제이다.
- **근거:** `muse.search`로 `FAST_ANYTHING_DISABLE|rust_ports|fa_core`를 검색하면 테스트 파일에는 `test_release_verification_script.py`(frozen smoke 인자 확인)와 `test_release_workflow.py`(종료 코드)만 걸리고, 구현 비교 테스트는 0건이다. 본 감사에서 Rust 활성/폴백 양쪽으로 parity 3종을 실행했으나 ARM64라 양쪽 모두 폴백으로 실행된 것으로 보인다(동일 결과 110 passed가 동등성 증거가 되지 못함).
- **반증 확인:** 포트 문서의 주의사항(공백 집합, `.chars()` 기준 슬라이스, strip 의미론)이 포팅 시점에 반영됐고, parity 벡터가 공백 규칙(`capture-contract.json` `whitespace`)을 고정하므로 현재 시점의 발산 증거는 없다. "지금 틀렸다"가 아니라 "앞으로 틀려도 못 잡는다"가 이슈다.
- **호출/영향 범위:** ISSUE-001과 동일(파이프라인 코어 3함수 + 호출자 `pipeline_stream.py`, `view_render.py`, `pipeline_state.py`).
- **권장 수정 방향:** `tests/test_rust_python_parity.py` 신설. 같은 프로세스에서 Rust 함수와 Python 원본(리로드 또는 `FAST_ANYTHING_DISABLE` 분리 프로세스)에 ASCII·한글·zero-width·U+FEFF·서로게이트 경계·4KB 초과 원본을 포함한 퍼즈 입력을 비교한다. x64 CI에서 필수 실행한다.
- **필요한 회귀 테스트:** 위 차등 테스트(입력: 한글+공백 변종+제어문자 혼합 1만 케이스, 기대: 양쪽 출력 바이트 동일). smoke에 `rust_ports` 값을 함께 기록하는 계약 테스트.

### [ISSUE-003] 빌드 스펙이 `.pyd` 부재를 조용히 건너뛰고 릴리스 게이트도 가속 포함을 검사하지 않는다

- **위치:** `subtitle_extractor.spec` 302·307–313행, `.github/workflows/release.yml` 64–72행(frozen smoke 판정)
- **우선순위:** Low
- **신뢰도:** Confirmed (코드 판독)
- **문제:** spec은 `.pyd`가 없으면 "조용히 건너뛰어 frozen 빌드가 깨지지 않는다"고 명시한다. release.yml의 frozen smoke 판정은 종료 코드와 `smokeResult.ok`만 검사하고 `rust_ports`는 검사하지 않는다. 따라서 네이티브 가속이 빠진 저속 바이너리도 릴리스 파이프라인을 정상 통과한다.
- **발생 조건:** `.pyd` 커밋 누락·아키텍처 불일치·스왑 블록 경로 변경 시 발생한다. 기능은 정상이므로 누구도 눈치채지 못한다.
- **영향:** 성능 저하만 발생하고 정확성·무결성 영향은 없다(폴백이 동일 의미론). `RUST_PORT_PLAN.md` §"릴리즈 빌드"의 "smoke의 `rust_ports`가 전부 true여야 확정" 규칙이 코드로 강제되지 않는 문서-구현 불일치이기도 하다.
- **근거:** spec 309–312행 주석 "조용히 건너뛰어", release.yml 70–72행 판정 조건(`ExitCode`, `ok`만 확인).
- **반증 확인:** 조용한 skip은 의도된 설계(verify 전 빌드 보호)이며, 기능 폴백이 완전하므로 빌드 실패로 만들 이유는 없다. 문제는 "알림 없는" 부분뿐이다.
- **호출/영향 범위:** 빌드·릴리스 파이프라인 한정. 런타임 영향은 ISSUE-001과 동일 경로.
- **권장 수정 방향:** spec skip 시 `print`(빌드 로그 경고) + release.yml에서 `rust_ports` 전 true를 x64 릴리스 조건으로 검사(ARM64 릴리스가 생기면 조건 분리). 또는 `run_release_verification.py`에 `--require-rust-ports` 옵션 추가.
- **필요한 회귀 테스트:** `test_build_spec_contract.py`에 `.pyd` 3종 수집 어설션(현 파일 존재 전제), release smoke 판정 로직에 `rust_ports` 검사 단위 테스트.

## 5. Potential Functional Gaps

- **Likely Gap — 장시간 세션 전주기 E2E 부재.** runtime segment flush → manifest → tail checkpoint → hydrate → 내보내기 전주기 테스트가 없다. 단위 회귀(`test_runtime_window`, `test_runtime_segment_policy`, `test_audit_followup_20261129`)는 있으나 수천 엔트리·수시간 수집에서의 메모리·flush 임계·hydrate 취소 경로는 미검증이다. `ResourceBudget` 상한(`SESSION_LOAD_MAX_BYTES` 100MB 등)은 존재한다.
- **Likely Gap — 생중계 DOM 드리프트 감지가 opt-in에만 의존.** 사이트 구조 변경 시 `live_list.asp` 스키마·selector 후보가 깨지지만, 감지 수단(`RUN_LIVE_SMOKE=1` live contract smoke)은 기본 회귀에서 skip된다. 기록된 DOM fixture 기반 계약 테스트가 없어 평시에는 드리프트를 못 잡는다.
- **Likely Gap — 큐 포화 시나리오의 복구 테스트 부재.** held 1024·overflow 128 trim은 카운터(`queue_drops`)·토스트로 알리지만, 모달 대화상자 등으로 UI drain이 장시간 멈춘 뒤 preview 유실이 full-window 재수집으로 복구되는지를 보이는 테스트가 없다. 설계상(매 preview가 완전 DOM 창 probe) 복구 가능해 보이나 증명되지 않았다. 추정 수준이며 버그로 단정하지 않는다.
- **추정 — 커밋된 `.pyd` 바이너리의 무결성 고정 없음.** `.fast/.gitignore`가 `lib/fa_core_*.pyd`를 예외로 두어 바이너리가 git에 포함되지만, 해시 핀이나 로드 시 검증이 없다. 단 작업 트리의 `.py`도 같은 신뢰 경계이므로 단독 공급망 위험으로 과장하지 않는다. 재현 빌드 가능 여부(`.fast/ports/*/TASK.md` + Cargo.lock)는 문서상 확보되어 있다.
- **추정 — 비-Windows 저장소 경로의 어색함.** `storage.py` `_resolve_local_appdata_dir`는 `LOCALAPPDATA`가 없으면 `~/AppData/Local/...`을 만드는데, 이는 Linux/macOS 관례가 아니다. 앱이 Windows 우선(README 뱃지 Windows, HWP/pywin32는 `ImportError` 가드 존재)이므로 실사용 영향은 낮다.

반증되어 제외한 것: `shell=True`·`os.system`·`pickle`·`eval` 실행 없음(검색 0건), subprocess는 전부 리스트 인자 + 살균 env(외부 입력 삽입 없음, 복구 launcher는 따옴표·개행 검증), SQL은 전부 `?` 플레이스홀더(f-string은 고정 컬럼명 딕셔너리 키에만 사용), realtime 파일은 `open(..., "x")`排他 생성 + 32회 충돌 회피 + 쓰기 실패 시 run 단위 중단·토스트, DB는 RLock + 스레드별 커넥션 + WAL + busy_timeout 5초 + operation ID 멱등 + IntegrityError 경합 폴백, 업데이트는 Ed25519·HTTPS 강제·크기·만료·해시·smoke·rollback 완비.

## 6. Documentation Mismatches

- **버전 표기 불일치 (Confirmed).** `Config.VERSION`은 `core/config_impl/version.py`가 `README.md` 첫 줄에서 추출하므로 코드는 16.14.19이다. `README.md`·`CLAUDE.md`는 16.14.19, 반면 `AGENTS.md` 8행·`GEMINI.md` 18행은 **v16.14.18**, 두 파일의 "최신 변경 요약 (v16.14.18 기준)" 섹션도 v16.14.19 변경(Rust 포트)을 누락했다.
- **Rust 포트 문서 누락 (Confirmed).** `docs/RUST_PORT_PLAN.md`·`docs/BOTTLENECK_RUST_ANALYSIS.md`·`docs/AGENT_HANDOVER_RUST_PORT.md`는 존재하지만, `README.md`·`AGENTS.md`·`CLAUDE.md`·`GEMINI.md` 본문에는 fast-anything·Rust 언급이 없고 설치·빌드·검증 안내도 Python 전용 그대로이다. 사용자가 ARM64에서 실행하면 가속 없이 동작하는데도 알 방법이 없다.
- **README의 낡은 산출물명 (Confirmed).** `README.md` 311행 `dist/국회의사중계자막추출기 v16.14.17.exe`는 현재 버전과 불일치한다.
- 불일치 없음으로 확인한 것: README의 수집 의미론(400ms 안정 관측·최대 2초, reset 전 flush), CLAUDE.md의 스레드·큐·파이프라인 흐름도, `parity/` 계약 언급은 현재 구현과 일치한다.

## 7. Recommended Fix Plan

### Phase 1 — Immediate

1. ISSUE-002 차등 테스트 신설(`tests/test_rust_python_parity.py`) + x64 CI 필수 실행. 데이터 정합성의 유일한 무인 감시 공백이다.
2. 릴리스 게이트에 `rust_ports` 검사 추가(release.yml 또는 `run_release_verification.py --require-rust-ports`, 아키텍처 조건부). ISSUE-001·003의 "조용한 저속 릴리스"를 막는다.
3. 문서 버전·Rust 누락 정리(§6 3건). `Config.VERSION`이 README에서 파생되므로 README가 곧 진실의 원천이다.

실제 코드는 수정하지 않는다(본 감사의 제약). 위는 다음 작업자에게 넘기는 순서이다.

### Phase 2 — Stability

- ARM64 `.pyd` 제공 또는 미지원 명시 + smoke 메시지에 아키텍처·폴백 사유 포함.
- 장시간 세션 E2E(flush→hydrate→export) 및 모달-스톨 큐 복구 테스트.
- 생중계 DOM fixture 기반 계약 테스트(평시 실행 가능 형태로).
- spec skip 시 빌드 로그 경고.

### Phase 3 — Structural

- 커밋 바이너리 해시 고정(예: `parity/`처럼 기대 SHA-256 기록 + spec/테스트 검증) 또는 소스 빌드 재현 절차의 CI화.
- 저장소 경로의 비-Windows 관례 정리(현 우선순위 낮음).
- 감사에서 확인된 방어 패턴(원자 저장·operation ID·sequence 큐)을 신규 기능 체크리스트에 문서화.

## 8. Test Recommendations

- **Unit — Rust↔Python 차등(ISSUE-001·002).** 입력: 한글·zero-width·U+FEFF·U+001C~U+001F·서로게이트 경계·4KB 초과 원본을 섞은 1만 케이스를 `get_word_diff`·`flatten_subtitle_text`·`extract_incremental_text_from_history` 양쪽에 투입. 기대: 바이트 동일 출력. x64 CI 필수, ARM64는 스킵 사유 기록.
- **Unit — 손상 segment 정책.** 입력: manifest가 가리키는 파일 삭제·깨진 JSON·지문 불일치·예산 초과. 기대: 렌더·검색은 건너뛰고 `runtime_segment_skips` 증가, 내보내기·저장·hydrate는 엄격 실패(부분 결과 미생성). 일부는 `test_runtime_segment_policy.py`에 존재하므로 누락된 예산 초과 케이스 추가.
- **Integration — 장시간 세션 전주기.** 입력: 수천 엔트리 합성 수집 → segment flush → 재시작 흉내(manifest salvage) → hydrate → SRT 내보내기. 기대: 엔트리 수·순서·타임코드 단조성 보존, 취소 시 부분 상태 미반영.
- **Integration — 세션 저장 멱등·동시성.** 입력: 동일 operation ID로 `save_session` 2회 + DBWorker 동시 저장. 기대: 같은 session ID 반환 1행만 생성. `test_database_save_idempotency.py` 존재, worker 경합 케이스 추가.
- **Concurrency — 큐 순서·포화.** 입력: preview·reset·reconnected를 역순·대량으로 주입(held 1024 초과 포함). 기대: sequence順 적용, reset이 오래된 preview를 앞지르지 않음, drop 시 `queue_drops`·토스트 발생. 모달-스톨 후 full-window 복구 케이스 추가.
- **Regression — 문서·버전·스펙 계약.** 입력: README 첫 줄 버전 vs `Config.VERSION` vs AGENTS/GEMINI 표기, spec의 `.pyd` 3종 수집, smoke `rust_ports` 키. 기대: 전부 일치하거나 아키텍처 조건부로 명시적 스킵.
- **Platform-specific — ARM64/x64·한글 경로.** 입력: ARM64(폴백)·x64(Rust 활성) 동일 워크로드, 한글·공백 포함 경로의 저장·내보내기. 기대: 동일 결과, smoke가 폴백 사유를 노출.

## 9. Final Assessment

| 영역 | 평가 | 근거 |
|---|---|---|
| Functional Correctness | Acceptable | 파이프라인·저장·내보내기 정확성은 parity·회귀(164 passed)로 뒷받침. 단 Rust 활성 경로는 본 감사에서 미실행 |
| Runtime Stability | Acceptable | 큐 backpressure·sequence·종료 drain·driver 타임아웃 완비. 장시간·모달-스톨 증명 없음 |
| Data Integrity | Good | 원자 저장·operation ID 멱등·무결성 지문·엄격/관대 경로 분리. 손상 경로 미발견 |
| Error Resilience | Acceptable | live_list·DB degraded·FTS→LIKE·업데이트 rollback 완비. DOM 드리프트 평시 감시 없음 |
| Cross-platform Robustness | Needs Work | x64 전용 `.pyd`(ARM64 폴백), Windows 우선 설계, 비-Windows 저장소 경로 어색 |
| Test Confidence | Acceptable | 스위트 광범위·green이나 Rust 차등·장시간 E2E·아키텍처별 커버리지 공백 |

**실제로 먼저 수정할 문제 3개:**

1. **Rust↔Python 차등 테스트 신설 + x64 CI 강제** (ISSUE-002) — 핵심 파이프라인의 유일한 무인 공백.
2. **릴리스 게이트에 `rust_ports` 검사 추가** (ISSUE-001·003) — 조용한 저속 릴리스 방지.
3. **문서 버전·Rust 누락 정리** (§6) — `Config.VERSION`의 진실 원천(README)과 AGENTS/GEMINI·빌드 안내 일치화.
