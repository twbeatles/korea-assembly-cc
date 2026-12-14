# 남은 작업 핸드오프 (v16.15.1 이후)

- **작성·검증일:** 2026-12-13
- **기준:** `main` @ `85be95f` (v16.15.1), 작업 트리에는 미추적 `PROJECT_ENHANCEMENT_PLAN.md`만 있음
- **검증 환경:** Windows 11 ARM64, Python 3.15, SQLite 3.53.4. ARM64라 `.fast/lib/*.pyd`(x64)가 로드되지 않으므로 아래 성능 수치는 모두 **Python 폴백 기준**이다.
- **상위 문서:** 규칙·계약은 [`AGENTS.md`](../AGENTS.md)(§4.5 신규 기능 체크리스트), 파이프라인 고정 범위는 [`PIPELINE_LOCK.md`](../PIPELINE_LOCK.md), 원 계획은 `PROJECT_ENHANCEMENT_PLAN.md`, 구조·성능 감사는 [`STRUCTURE_PERF_AUDIT.md`](STRUCTURE_PERF_AUDIT.md), Rust 포트 이력은 [`RUST_PORT_PLAN.md`](RUST_PORT_PLAN.md)다.

이 문서는 다른 에이전트가 바로 착수할 수 있도록 남은 작업을 카드 단위로 정리한다. 각 카드에는 근거(코드 위치와 이번 검증 결과), 변경 범위, 구현 순서, 지켜야 할 계약, 완료 기준, 검증 명령이 있다. 문서와 코드가 충돌하면 코드가 기준이다. 착수 전에 카드에 적힌 줄 번호를 다시 확인한다.

---

## 1. 현황 요약

### 1.1 완료 (v16.15.0~v16.15.1, 다시 하지 않는다)

| ID | 내용 | 근거 |
|---|---|---|
| E-1 | 트레이·최소화 상태 키워드 알림 (풍선, 30초 쿨다운, 작업 표시줄 깜빡임) | `ui/main_window_impl/view_search.py`, `ui/tray.py` |
| E-2 | DB 검색 스니펫, `latest_only` 계보 중복 제거 | `core/database_impl/search_stats.py` |
| E-3 | 알림 적중 이력 칩과 이동 | `view_search.py`, `theme_status.py` |
| E-4 | 중지 시 세션 자동 저장 (기본 ON, 30개 보존 원장) | `persistence_session_save.py` |
| E-5 | DB 검색 조건 (위원회, 기간, 이전 저장본) | `database_dialogs_search.py` |
| N-3 | CSV 내보내기 | `persistence_exports_text.py` |
| M-1 | 사이트 드리프트 워크플로 (v16.15.3부터 수동 실행 전용) | `.github/workflows/site-drift.yml` |
| M-2 | 파이프라인 타이밍 CI 게이트 | `.github/workflows/ci.yml`, `scripts/measure_pipeline_timing.py --check` |
| M-3 | AI 컨텍스트 문서 단일화, CHANGELOG 분리 | `AGENTS.md`, `CHANGELOG.md` |

### 1.2 남은 작업 한눈에 보기

| ID | 제목 | 종류 | 우선순위 | 난이도 | 선행 조건 |
|---|---|---|---|---|---|
| **B-1** | 자동 저장 원장 경로가 저장소 재지정을 따라가지 않음 (이번 검증에서 발견) | 버그 | **P1** | S | 없음 |
| **P-1** | 행 확정마다 50KB 히스토리를 중복 압축 (ISSUE-S01 포함) | 성능 | **P1** | M | parity 벡터 |
| **P-2** | `slice_from_compact_index` 끝에서 세는 하이브리드 | 성능 | **P1** | S | 없음 |
| **P-3** | 철회한 `extract_incremental` 포트 잔재와 착시 테스트 정리 | 정리 | P2 | S | 없음 |
| **N-1** | 방송 시작을 기다렸다가 자동 수집 | 신규 기능 | P2 | M~L | 없음 |
| **N-2** | 방송 종료 감지와 자동 중지 | 신규 기능 | P2 | M | N-1, 실사이트 관찰 |
| **E-6** | 발언자 전환 표시 (옵션) | 개선 | P2 | M | 실데이터 측정 |
| **R-1** | `extract_incremental` Rust 재포트 | 성능 | P3 | M | x64 빌드 환경 |
| **M-4** | FTS trigram 전환 여부 결정 | 성능 | P3 | M | DB 규모 기준 충족 |
| **A-1** | ui/ 파사드 `__all__` 확립 | 유지보수 | P3 | S~M | 없음 |
| **A-2** | x64 Rust 활성 단가 측정의 CI 편입 | 운영 | P3 | S | 없음 |
| **A-3** | 렌더 경로(tail patch와 full 렌더) 비용 측정 수단 | 운영 | P3 | M | 없음 |

### 1.2.1 완료 기록 (2026-12-13)
- **B-1, P-2, P-1(+S01), P-3, A-1, A-2, A-3 완료.** 미추적 파일로 회귀 테스트·측정 스크립트 추가, v16.15.2로 릴리스(`README` 첫 줄·`CHANGELOG`·`AGENTS.md` §6 갱신).
- 남은 범위: **N-1** → [실사이트 관찰] → **N-2**, [실데이터 측정] → **E-6**, [DB 규모 기준 충족] → **M-4**, **R-1**(x64 재포트 환경에서).

### 1.3 권장 착수 순서

```
B-1 ─┐
P-2 ─┼─▶ P-1 (+S01) ─▶ P-3 ─▶ (x64 환경이 있으면) R-1
     │
N-1 ─▶ [실사이트 관찰] ─▶ N-2
[실데이터 측정] ─▶ E-6
[DB 규모 기준 충족] ─▶ M-4
A-1, A-2, A-3: 독립, 여유 있을 때
```

- B-1, P-2는 서로 독립이고 작아서 병렬로 진행할 수 있다.
- P-1은 P-2 다음에 하면 두 변경의 측정 효과를 분리해서 볼 수 있다.
- 한 PR에는 카드 하나만 넣는다. 성능 카드와 기능 카드를 섞지 않는다.

---

## 2. 작업 카드

### B-1. 자동 저장 원장 경로가 저장소 재지정을 따라가지 않음

- **종류:** 버그 (이번 검증에서 새로 확인) · **우선순위:** P1 · **난이도:** S
- **현상 [검증됨]:** 전체 `pytest`를 실행하면 실제 개발 저장소의 `sessions/auto_save_ledger.json`이 생기거나 덮어써진다. 이번 실행(2026-12-13 21:06:19) 뒤 파일 내용은 다음과 같았다.
  ```json
  ["C:\\...\\.pytest_tmp\\test_user_stop_after_saturated0\\sessions\\20261213_본회의_210619.json"]
  ```
- **원인 [코드 확인]:**
  1. `core/config_impl/app_config.py:314`에서 `AUTO_SAVE_LEDGER_FILE = str(Path(SESSION_DIR) / "auto_save_ledger.json")`를 **클래스 정의 시점에 한 번** 계산한다.
  2. 테스트는 `Config.SESSION_DIR`만 monkeypatch한다(`tests/test_audit_followup_20261212.py:247,371`, `tests/test_enhancement_phase12.py:238`, `tests/test_audit_followup_20261108.py`의 `running` fixture 경로). 원장 경로는 바뀌지 않는다.
  3. 같은 문제가 제품 코드에도 있다. `국회의사중계 자막.py:192` `_apply_cli_storage_override`는 `SESSION_DIR` 등 파생 경로 11개를 다시 설정하지만 `AUTO_SAVE_LEDGER_FILE`은 빠져 있다. `--smoke-storage-dir` 같은 재지정 실행에서 원장만 기본 저장소에 쓰인다.
- **영향:** 데이터 손실은 없다. `_prune_old_auto_saved_sessions`(`persistence_session_save.py:185`)는 `SESSION_DIR` 안의 경로만 지운다(`_in_scope`). 하지만 원장이 오염되고, 저장소 격리 계약(AGENTS.md §4.4 "모두 storage root 아래")이 깨진다.
- **구현 방향:**
  1. 원장 경로를 **호출 시점에** `Config.SESSION_DIR`에서 계산하는 helper로 바꾼다. 예: `persistence_session_save.py`에 `_auto_save_ledger_path()`를 두고 `Path(Config.SESSION_DIR) / "auto_save_ledger.json"`을 반환한다. `_read_auto_save_ledger`와 `_write_auto_save_ledger`가 이 helper를 쓴다.
  2. `Config.AUTO_SAVE_LEDGER_FILE`은 하위 호환용으로 남기되 내부에서는 읽지 않는다. 아니면 `_apply_cli_storage_override`에 한 줄을 추가한다. 1번을 권장한다. 파생 상수를 새로 만들 때마다 override 목록을 고쳐야 하는 구조적 문제를 없애기 때문이다.
  3. 테스트 격리를 보강한다. `tests/conftest.py`에 autouse fixture를 두어 `Config.SESSION_DIR`(필요하면 `STORAGE_DIR` 계열 전체)를 `tmp_path`로 돌리는 방식을 검토한다. 다른 테스트에 영향이 크면, 저장소 루트의 `sessions/`에 쓰기가 일어나면 실패하는 가드 테스트만 추가한다.
- **완료 기준:**
  - `Config.SESSION_DIR`만 monkeypatch해도 원장이 그 폴더 아래에 생긴다(회귀 테스트).
  - `_apply_cli_storage_override` 뒤의 원장 경로가 override root 아래에 있다(회귀 테스트).
  - 전체 `pytest` 뒤 저장소 루트 `sessions/`의 수정 시각이 바뀌지 않는다(수동 확인 또는 가드 테스트).
- **정리 메모:** 지금 저장소 루트의 `sessions/auto_save_ledger.json`은 테스트가 남긴 파일이다. AGENTS.md 규칙에 따라 에이전트가 지우지 말고 사용자에게 알린다.

### P-1. 행 확정마다 50KB 히스토리를 중복 압축 (ISSUE-S01 포함)

- **종류:** 성능 · **우선순위:** P1 · **난이도:** M (코어 경로라 parity가 필요함)
- **근거 [검증됨]:** 50,000자 baseline으로 `commit_live_row`를 한 번 호출하며 `compact_subtitle_text` 호출을 계측했다.
  - 호출 5회. 입력 길이 `[50000, 5000, 50000, 313, 5000]`. recent 매칭이 실패하면 50,000자 압축이 한 번 더 일어나 **최대 3회**다.
  - 이미 압축된 50KB 문자열을 다시 압축하는 비용은 **0.71ms/회**(ARM64)다. 1행 확정에 2.39ms가 들었다. 다행 배치(한 틱에 10행)면 약 20~25ms가 중복 압축에 쓰인다.
  - `compact_subtitle_text`는 멱등이다. 공백, `\x1c-\x1f`, `\x85`, NBSP, U+3000, zero-width를 섞은 무작위 50,000건에서 `compact(compact(x)) == compact(x)` 위반이 0건이었다. 그래서 이미 압축된 입력의 재압축을 건너뛰어도 결과가 바뀌지 않는다.
- **중복 위치 [코드 확인]:**
  - `core/subtitle_pipeline.py:151`: `utils.compact_subtitle_text(baseline_compact)[-RECENT_HISTORY_COMPACT_LENGTH:]`. 전체를 압축한 뒤 꼬리만 쓴다.
  - `core/subtitle_pipeline_impl/incremental.py:109-110`: recent와 full을 다시 압축한다.
  - `incremental.py:41`: `extract_incremental_text_from_history` 안에서 history를 또 압축한다(recent 호출과 full 호출 각각).
  - 같은 함수 안에서 `raw_text`의 `_normalize_runtime_text`와 `compact`도 recent 경로와 full 경로에서 두 번씩 반복된다(`incremental.py:39-40`).
- **구현 방향 (의미론을 유지하는 방식):**
  1. `incremental.py`에 내부 함수 `_extract_from_compact_history(normalized_raw, raw_compact, compact_history, settings)`를 만든다. 이미 정규화·압축된 값을 받는다. 공개 함수 `extract_incremental_text_from_history`는 정규화와 압축만 하고 이 함수를 호출하는 얇은 래퍼가 된다. 공개 시그니처와 반환값은 그대로 둔다.
  2. `extract_incremental_text_with_recent_history`는 raw 정규화·압축과 history 압축을 **한 번씩만** 하고 내부 함수를 최대 두 번 호출한다.
  3. `commit_live_row`는 baseline을 한 번 압축하고 그 결과를 넘긴다. 공개 래퍼가 다시 압축하지 않도록 private 키워드(예: `_history_is_compact=True`)를 받거나, 내부 함수를 직접 호출한다.
  4. `apply_structured_entry`가 넘기는 `baseline_compact`(`_confirmed_history_without_last_entry`, `state.confirmed_compact`)는 `entry.compact_text`를 이어 붙인 값이라 이미 압축되어 있다. 이 전제를 `assert`가 아니라 테스트로 고정한다.
- **지켜야 할 계약:** `PIPELINE_LOCK.md`의 글로벌 히스토리 + suffix `rfind` 의미론, `parity/pipeline-vectors.json`, `tests/test_parity_contract.py`. 반환 `IncrementalExtractResult`의 `text/matched/duplicate/ambiguous/reason` 다섯 필드가 모두 바이트 단위로 같아야 한다.
- **완료 기준:**
  - 변경 전후 차등: `scripts/r3_workload.py`, `r3_scan_main.py`, `parity/pipeline-vectors.json` 입력에서 결과 튜플이 같다. 무작위 퍼즈(공백 집합 포함) 10만 건 이상에서 불일치 0건.
  - 연산량 기준 회귀 테스트(STRUCTURE_PERF_AUDIT ISSUE-S01이 요구한 것): `commit_live_row` 한 번에 길이 40,000 이상의 `compact_subtitle_text` 호출이 **1회 이하**임을 monkeypatch 카운터로 어서션한다. 벽시계 시간으로 어서션하지 않는다.
  - `python scripts/measure_pipeline_timing.py --check` 통과.
- **문서:** PIPELINE_LOCK.md §2.1에 "의미론 불변, 압축 횟수만 축소" 이력 한 줄, STRUCTURE_PERF_AUDIT.md ISSUE-S01 상태 갱신.

### P-2. `slice_from_compact_index`를 끝에서부터 세기

- **종류:** 성능 (같은 언어 안의 최적화) · **우선순위:** P1 · **난이도:** S
- **근거 [fast-anything 측정]:** `fast_scan`으로 `python r3_scan_main.py`(증분 추출 2,100회, 2.93s)를 측정했다. `core.text_utils.slice_from_compact_index`가 **자기 시간 32%, 하위 호출 포함 49%**로 1위다(호출 900회). 이 함수는 글자를 하나씩 도는 Python 루프다(`core/text_utils.py:138-153`). 증분 추출에서 `compact_index`는 보통 문자열 **끝 근처**(suffix 매칭 직후)이므로 앞에서부터 세면 거의 전체를 돈다.
- **검증한 후보 구현 (이번 검증에서 동등성 확인):**
  ```python
  def slice_from_compact_index(text: str, compact_index: int) -> str:
      if not text:
          return ""
      if compact_index <= 0:
          return text
      text = Config.RE_ZERO_WIDTH.sub('', text)
      if compact_index * 2 <= len(text):          # 앞쪽: 기존 루프 그대로
          count = 0
          for i, ch in enumerate(text):
              if ch.isspace():
                  continue
              if count >= compact_index:
                  return text[i:]
              count += 1
          return ""
      # 뒤쪽: 공백 아닌 글자 총수는 C 속도 정규식으로, 나머지는 끝에서 짧게 센다
      tail = len(Config.RE_MULTI_SPACE.sub('', text)) - compact_index
      if tail <= 0:
          return ""
      seen = 0
      for i in range(len(text) - 1, -1, -1):
          if not text[i].isspace():
              seen += 1
              if seen == tail:
                  return text[i:]
      return ""
  ```
  - **동등성:** 무작위 30만 건(공백, `\x1c-\x1f`, `\x85`, NBSP, U+2028, U+3000, zero-width 4종, 음수와 범위 밖 index 포함)에서 기존 구현과 불일치 0건.
  - **전제 확인:** 정규식 `\s`와 `str.isspace()`는 U+0000~U+10FFFF 전 범위에서 판정이 **완전히 같다**(불일치 0개). 그래서 `RE_MULTI_SPACE`로 센 총수와 `isspace` 루프가 어긋나지 않는다.
  - **속도 (5KB 입력, ARM64):** 끝 근처 403→181µs (**2.2배**), 3/4 지점 1.18배, 중간·앞쪽 1.0배(느려지는 구간 없음). `r3_scan_main.main` 전체는 2,575→1,330ms (**1.94배**).
  - 처음 시도한 `re.finditer(r'\S')` 열거 방식은 **0.61배로 더 느렸다**. 쓰지 않는다.
- **변경 범위:** `core/text_utils.py`의 `slice_from_compact_index` 본문만. 시그니처와 docstring은 유지한다. `core/utils.py` re-export, Rust 포트 내부 함수(`.fast/ports/*/src/lib.rs`)는 건드리지 않는다.
- **지켜야 할 계약:** `parity/capture-contract.json` `whitespace`(Python `isspace` 집합). Chrome 확장 쪽 동일 함수의 의미는 바뀌지 않으므로 parity 벡터는 수정하지 않는다.
- **완료 기준:**
  - 위 퍼즈를 테스트로 옮긴다(예: `tests/test_text_utils_slice_equivalence.py`). 시드를 고정하고 기존 구현을 테스트 안에 참조 구현으로 복사해 둔다. 1만 건이면 충분하다.
  - `tests/test_core_algorithm.py`, `tests/test_parity_contract.py`, `tests/test_rust_python_parity.py` 통과.
  - `fast_scan`(또는 `python r3_scan_main.py`의 시간 측정)을 다시 돌려 개선 수치를 PR에 남긴다.

### P-3. 철회한 `extract_incremental` 포트의 잔재와 착시 테스트 정리

- **종류:** 정리 · **우선순위:** P2 · **난이도:** S
- **근거 [코드 확인]:** 2026-12-05에 `extract_incremental_text_from_history` 스왑 블록을 제거했다(`incremental.py:123-129`, `docs/RUST_PORT_PLAN.md` §0). 릴리스 게이트는 이미 활성 2종만 요구한다(`release.yml`의 `$rustPortNames`, `scripts/run_release_verification.py:26` `RUST_PORT_FUNCTIONS`). 남은 잔재는 다음과 같다.
  1. `subtitle_extractor.spec` `_FAST_RUST_EXTS`에 철회된 `.pyd`(221KB)가 아직 있어 **쓰지 않는 바이너리가 EXE에 들어간다**.
  2. `scripts/record_rust_port_hashes.py:23`과 `.fast/lib/SHA256SUMS.txt`에 그 `.pyd`가 그대로 있다.
  3. **착시 테스트:** `tests/test_rust_python_parity.py`는 `extract_incremental_text_from_history` 케이스 132건을 여전히 생성한다(`:104`, `:116`). 하지만 스왑 블록이 없으므로 `FAST_ANYTHING_DISABLE` 여부와 상관없이 **Python 대 Python** 비교가 된다. 이 케이스는 Rust를 검증하지 않으면서 통과한다.
- **구현 방향:**
  - spec의 `_FAST_RUST_EXTS`에서 철회된 항목을 빼고 주석으로 "재포트(R-1) 시 복구"라고 남긴다.
  - `.pyd` 파일과 Rust 소스는 R-1 재포트용으로 **남긴다**(RUST_PORT_PLAN §0 결정을 유지한다). SHA256SUMS와 `record_rust_port_hashes.py`의 목록을 "활성 포트"와 "보관 포트"로 나누거나, 활성만 기록하도록 정리한다. 릴리스 무결성 검사가 이 manifest를 어떻게 쓰는지 먼저 확인한다(`scripts/verify_update_release_key.py`, `tests/test_release_verification_script.py`).
  - parity 테스트에서 extract 케이스를 `pytest.skip("포트 철회: R-1 재포트 전까지 Rust 경로 없음")`로 명시하거나, 드라이버가 `.pyd`를 **직접 import**해 비교하도록 바꾼다. 후자는 R-1의 회귀 테스트가 되므로 권장한다. 단 지금 `.pyd`로는 10건 발산이 알려져 있으므로 R-1 전까지는 xfail(strict)로 둔다.
- **완료 기준:** frozen 빌드 로그에 철회 포트 WARNING이 나오지 않는다. `tests/test_release_verification_script.py`가 통과한다. parity 테스트 출력에서 extract 케이스의 상태(skip/xfail)가 명시적으로 보인다.

### N-1. 방송 시작을 기다렸다가 자동 수집

- **종류:** 신규 기능 · **우선순위:** P2 · **난이도:** M~L
- **현재 상태 [코드 확인, 2026-12-13 재확인]:**
  - 생중계 목록 조회는 `LiveBroadcastDialog`(`ui/dialogs.py:95`) 안에 `QNetworkAccessManager`(`:107`)와 함께 묶여 있다.
  - 선택 정책은 순수 함수 `select_live_broadcast_row`(`core/live_list.py:186`)다. 이유 코드는 `current_xcgcd`, `target_xcode`, `ambiguous_xcode`, `xcode_not_live`(`:244`), `target_xcode_required`, `no_live`(`:252`)다. URL 적용은 `apply_live_broadcast_to_url`(`:255`)이 한다.
  - 조회 주기 상수는 `Config.LIVE_BROADCAST_REFRESH_INTERVAL = 30`(`core/config_impl/app_config.py:279`)이다.
  - 수집 제어 상태 전이는 `_apply_capture_controls_state(running: bool)`(`ui/main_window_impl/ui/runtime_controls.py:17`), 종료 진단은 `runtime_lifecycle_shutdown.py`에 있다.
  - 비중계로 시작하면 안내 후 종료하고 재시도하지 않는다(AGENTS.md §4.3).
- **구현 순서:**
  1. **fetcher 추출 (동작 불변 리팩터링, 별도 PR):** 다이얼로그의 조회 로직(10초 timeout, 늦게 도착한 응답 무시)을 `LiveListFetcher(QObject)`로 옮기고 다이얼로그가 이를 쓰게 한다. 기존 다이얼로그 테스트가 그대로 통과해야 한다.
  2. **대기 상태 머신:** 새 mixin `ui/main_window_impl/live_wait.py`를 만든다. 상태는 `idle → waiting → starting → idle`(취소·시간 초과 시 `idle`)이다. 시작 버튼 옆에 `⏳ 방송 대기` 동작을 둔다.
  3. **대기 진입 전 선검증:** dirty 세션 프롬프트와 URL 정책 검증을 대기에 **들어가기 전에** 통과시킨다. 자동 시작 시점에 모달이 뜨면 무인 동작이 막힌다.
  4. 30초마다 `select_live_broadcast_row(target_xcode=현재 URL의 xcode)`를 호출한다. `ok`이면 `apply_live_broadcast_to_url` 뒤 기존 `_start()`를 **정확히 한 번** 호출한다. `ambiguous_xcode`면 자동 시작하지 않고 E-1 경로(트레이 풍선)로 알리기만 한다.
  5. 대기 중에는 시작 버튼과 URL 입력을 잠근다. `_apply_capture_controls_state`에 대기 상태를 **명시적으로** 추가한다(bool 인자를 상태 enum으로 바꾸는 것을 검토한다). 최대 대기 시간(기본 12시간)을 둔다. 상태바와 트레이 상태에 `대기 중 (위원회명, 마지막 확인 HH:MM)`을 표시한다.
  6. 종료 경로: 앱 종료나 취소 시 타이머와 진행 중인 reply를 정리하고, `shutdown_diagnostic`에 대기 타이머를 포함한다.
  7. `subtitle_extractor.spec` hidden import에 새 모듈을 추가하고, `ui/main_window_types.py` `MainWindowHost`에 새 메서드 시그니처를 추가한다(pyright 0 errors 유지).
- **지켜야 할 계약:** "`target_xcode` 없이 자동 선택하지 않음" 정책(PIPELINE_LOCK.md 2026-05-18 항목), control 큐 규칙(AGENTS.md §4.1), `run_id` envelope.
- **완료 기준 (fake fetcher로 Qt 테스트):**
  - `no_live → no_live → live` 응답이면 `_start` 호출이 정확히 1회.
  - dirty 세션이면 대기 진입을 거부한다.
  - 취소하면 타이머가 멈추고 active reply가 abort된다.
  - `ambiguous_xcode`면 시작하지 않고 알림만 1회 보낸다.
  - 대기 중 앱을 종료한 뒤 늦게 도착한 응답은 무시된다.
  - 최대 대기 시간이 지나면 `idle`로 돌아가고 알린다.
  - 실사이트 수동 검증: 시작 전 회의에 대기를 걸어 자동 시작되는 것을 1회 이상 확인하고 PROJECT_AUDIT.md에 기록한다.

### N-2. 방송 종료 감지와 자동 중지

- **종류:** 신규 기능 · **우선순위:** P2 · **난이도:** M · **선행:** N-1의 `LiveListFetcher`, 실사이트 관찰
- **현재 상태 [코드 확인]:** `xstat`는 시작 시점 판정(`ui/main_window_impl/capture_live.py:168-169`)과 목록 표시(`ui/dialogs.py:336-362`)에서만 쓰인다. 수집 중 종료를 감지하지 않는다.
- **0단계 관찰 (구현보다 먼저, 필수):** 정회(휴회) 중과 산회 뒤에 `live_list.asp` 응답에서 해당 `xcgcd`의 `xstat`가 어떻게 바뀌는지, 재개 때 같은 `xcgcd`를 쓰는지는 코드로 알 수 없다. `scripts/check_live_list_drift.py`에 `--watch XCODE --interval 60 --output jsonl` 같은 관찰 모드를 추가해 실제 회의 하루치를 기록한다. 이 기록을 테스트 픽스처(익명화된 JSON)로 저장한다. GitHub runner에서는 사이트 접근이 막힐 수 있으므로 로컬에서 수행한다.
- **구현 방향:** 수집 중 같은 주기로 현재 `xcgcd`의 `xstat`를 확인한다. **연속 K회(기본 3회, 약 90초)** 생중계가 아니면 "방송 종료 감지" 알림을 보낸다(E-1 경로). 옵션 `방송 종료 시 자동 중지`(**기본 OFF**)가 켜져 있으면 유예 시간(기본 10분) 뒤 `_stop()`을 호출하고, E-4가 켜져 있으면 저장까지 이어진다. 유예 중에 `xstat`가 다시 `1`이면 취소한다. `CaptureQualityState`에 `broadcast_end_detections` 카운터를 추가하는 것은 선택이며, 추가한다면 additive로 하고 JSON·DB round-trip 테스트를 함께 둔다.
- **완료 기준:** fake 응답 `live×n → off×3`이면 알림 1회, 옵션 ON이면 유예 뒤 `_stop` 1회. `off×2 → live`면 아무 일도 없다. 유예 중 복귀하면 취소된다. 수동 중지 뒤에는 감시 타이머가 정리된다. 0단계 관찰 기록을 재생하는 테스트에서 오탐이 0건이다.

### E-6. 발언자 전환 표시 (옵션)

- **종류:** 개선 · **우선순위:** P2 · **난이도:** M · **선행:** 실데이터 측정
- **현재 상태 [코드 확인]:** `speaker_changed`는 `core/subtitle_pipeline_impl/entries.py:109-119`에서 `is_speaker_boundary`(`entry_policy.py:27`)로 설정되고 JSON·DB에 보존된다. 내보내기 중에는 **CSV만** 이 값을 쓴다(`persistence_exports_text.py:288,312`). 화면 렌더(`core/timestamp_blocks.py:87` `iter_display_rows`, `:42` `DisplayLayout`)와 TXT/DOCX/HWPX/RTF는 쓰지 않는다.
- **0단계 측정 (필수):** 이번 검증 환경에는 실데이터가 없다. 개발 DB `subtitle_history.db`는 스키마조차 없고, `sessions/`와 `backups/runtime_sessions/`도 비어 있다. 따라서 `speaker_changed` 비율은 **아직 측정되지 않았다**. 사용자의 실사용 DB(`%LOCALAPPDATA%\AssemblySubtitle\Extractor\subtitle_history.db`)에서 다음을 실행해 위원회별 비율을 구한다(읽기 전용).
  ```sql
  SELECT s.committee_name, COUNT(*) AS rows, SUM(t.speaker_changed) AS changed,
         ROUND(100.0 * SUM(t.speaker_changed) / COUNT(*), 1) AS pct
  FROM subtitles t JOIN sessions s ON s.id = t.session_id
  WHERE s.is_latest_in_lineage = 1
  GROUP BY s.committee_name ORDER BY rows DESC;
  ```
  상임위 세션에서 비율이 의미 있게(예: 5% 이상) 나오면 진행하고, 0에 가까우면 보류로 기록한다.
- **구현 방향:** 보기 옵션 `발언자 전환 시 새 문단`(기본 OFF)을 추가한다. 켜면 `iter_display_rows`가 `speaker_changed` 엔트리에서 블록을 새로 시작한다. 문서 내보내기(TXT/DOCX/HWPX/RTF)는 문단 앞에 `▶`를 붙인다. `DisplayLayout`에 필드 하나를 추가해 UI 스레드 스냅샷 계약을 유지한다. 발언자 **이름** 식별은 범위 밖이다(원 계획 §8).
- **완료 기준:** 옵션 OFF면 `tests/test_timestamp_blocks.py`와 모든 export 테스트가 변경 없이 통과한다. ON이면 `speaker_changed` 엔트리마다 새 행이 시작되고, tail patch 뒤의 결과가 full render 결과와 같다.

### R-1. `extract_incremental` Rust 재포트 (선택)

- **종류:** 성능 · **우선순위:** P3 · **난이도:** M · **선행:** x64 빌드 환경, P-1·P-2 완료
- **근거 [검증됨]:** 철회 원인은 공백 판정 차이다. 철회된 포트(`.fast/ports/core.subtitle_pipeline_impl.incremental.extract_incremental_text_from_history/src/lib.rs:19,53,100,109,128`)는 `char::is_whitespace`를 쓴다. 살아 있는 두 포트(`get_word_diff`, `flatten_subtitle_text`)는 `is_py_space(c) = c.is_whitespace() || ('\u{1c}'..='\u{1f}').contains(&c)`를 쓴다. Unicode White_Space 집합에 `\x1c-\x1f`를 더한 집합은 Python `str.isspace()` 집합과 **정확히 같다**(전 코드포인트 비교로 확인). 따라서 수정 방법은 철회 포트의 모든 공백 판정을 같은 `is_py_space`로 바꾸는 것이다.
- **주의:** P-1이 Python 쪽 구조(내부 함수 분리)를 바꾸면 Rust 포트가 감싸는 함수의 경계도 같이 정해야 한다. P-1을 먼저 하고, 재포트는 공개 함수 `extract_incremental_text_from_history` 단위로 유지한다.
- **절차:** fast-anything 루프(`fast_port → lib.rs 수정 → fast_verify → fast_enable → fast_bench`) 뒤 `python scripts/record_rust_port_hashes.py`, `RUST_PORT_FUNCTIONS`와 `release.yml` `$rustPortNames`에 다시 추가, spec `_FAST_RUST_EXTS` 복구(P-3에서 남긴 주석), `tests/test_rust_python_parity.py`의 extract 케이스 xfail 해제.
- **완료 기준:** x64 CI에서 차등 테스트 전 케이스 일치(`\x1c-\x1f`, `\x85` 포함 코퍼스). frozen smoke `rust_ports` 3종이 모두 true.
- **ROI 판단:** ARM64 사용자는 혜택이 없고(폴백), P-1과 P-2로 Python 경로가 이미 약 2배 빨라진다. x64에서 타이밍 여유가 부족하다는 측정(A-2)이 나올 때만 진행해도 된다.

### M-4. FTS trigram 전환 여부 결정

- **종류:** 성능 · **우선순위:** P3 · **난이도:** M
- **현재 상태 [코드 확인]:** FTS5(`core/database_impl/fts.py:17`, 기본 `unicode61`)와 트리거 3종을 매 시작 시 보장한다. UI 검색은 `syntax="literal"`, 즉 `LIKE '%q%'` 전체 스캔이다. 쓰기마다 FTS 유지 비용을 내지만 읽기에는 쓰지 않는다.
- **측정 결과 [검증됨, 합성 데이터, ARM64]:** 세션당 2,000행, 문장 12~40어절로 `DatabaseManager`에 저장한 뒤 측정했다.

  | 행 수 | literal 검색 (`latest_only`, limit 50) | `save_session` 2,000행 |
  |---|---|---|
  | 100,000 | 72~111ms | 245ms |
  | 300,000 | 181~216ms | 376ms |

  같은 30만 행에 `tokenize='trigram'` 외부 콘텐츠 FTS를 따로 만들었을 때 결과는 다음과 같다.
  - 빌드 18.8초.
  - `"반도체 특별법"` 16.8ms(LIKE count 303.9ms), 없는 검색어 0.2ms(LIKE 275.6ms). 결과 건수는 LIKE와 **같았다**(11,702건).
  - DB 크기(unicode61 FTS와 trigram FTS를 모두 포함) 263MB.
- **판단:** 지금 규모에서는 전환하지 않는다. 30만 행(세션 약 150개)에서도 검색이 약 0.2초이고, DB 검색 다이얼로그는 백그라운드 worker에서 돈다. E-4 자동 저장으로 DB 행은 계속 쌓인다(JSON만 30개로 정리, DB 행은 유지). 다음 중 하나에 해당하면 착수한다.
  - 실사용 DB가 **50만 행 이상**이 된다.
  - 사용자가 검색이 느리다고 보고한다(목표 300ms 이하).
- **착수 시 구현 방향:** additive migration으로 `subtitles_fts`를 trigram 테이블로 교체(또는 병행)하고 트리거를 갱신한다. **3자 이상** literal 질의는 trigram MATCH(따옴표 phrase, `"` escape)로, **2자 이하**(예: "법안")는 trigram으로 매칭할 수 없으므로 기존 LIKE로 처리한다. 필터(`latest_only`, 위원회, 기간)는 join 뒤에 그대로 적용한다. degraded mode(FTS 불가) 경로를 유지하고, 사용자 번들 SQLite가 3.34 이상인지 확인한다(trigram 도입 버전).
- **완료 기준:** 전환 전후 literal 검색 결과 집합이 같다는 회귀 테스트, 행 수별 검색 ms 측정 보고, 마이그레이션 중단·재시작 안전성 테스트.

### A-1. ui/ 파사드 `__all__` 확립

- **현재 상태 [검증됨]:** `ui/*.py` 13개 중 11개에 `__all__`이 없다(있는 곳은 `main_window_common.py:377`, `themes.py:13`). 데드 import와 의도적 re-export를 린터가 구분하지 못한다(STRUCTURE_PERF_AUDIT §5).
- **방향:** 파일별로 테스트 monkeypatch 표면(`tests/`에서 `ui.<module>.<name>`을 patch하는 지점)을 먼저 grep하고, 그 이름을 반드시 `__all__`에 포함한다. 파일 하나에 커밋 하나씩 진행한다.
- **완료 기준:** pyright 0 errors, 전체 pytest 통과, 모듈별 `__all__` 회귀 테스트(정의되어 있고 모든 이름이 실제로 존재하는지).

### A-2. x64 Rust 활성 단가 측정의 CI 편입

- **방향:** M-2로 만든 timing 잡(windows-latest, x64)에 `python r3_scan_main.py`와 `python tu_workload_scan.py`를 `FAST_ANYTHING_DISABLE=1` 유무로 각각 실행해 시간을 artifact로 남긴다. 실패 게이트가 아니라 **보고용**이다. 이 수치로 R-1과 ISSUE-S01 여유를 판단한다.

### A-3. 렌더 경로 비용 측정 수단

- **방향:** `measure_pipeline_timing.py`는 파이프라인만 잰다. offscreen Qt(`QT_QPA_PLATFORM=offscreen`)에서 `_build_render_chunk`의 tail patch와 full 렌더를 1만 행 세션으로 측정하는 opt-in 스크립트를 추가한다. E-6 구현 전에 있으면 회귀를 판단하기 좋다.

---

## 3. 모든 카드에 공통으로 적용할 규칙

AGENTS.md §4.5를 요약한 것이다. 원문이 우선한다.

- **파일 쓰기:** `core/file_io.py` 원자 저장, `canonical_path_key` 중복 가드.
- **DB:** `operation_id` 멱등 저장, additive migration만.
- **큐·스레딩:** capture는 worker 큐, 저장·DB·UI는 control 큐. `run_id` envelope와 sequence 순서를 유지한다.
- **파이프라인 의미론:** `parity/`를 먼저 고치고 `tests/test_parity_contract.py`를 통과시킨다. Rust 포트가 닿으면 `tests/test_rust_python_parity.py`도 통과시킨다(x64 필수).
- **타입:** 새 mixin 메서드는 `ui/main_window_types.py` `MainWindowHost`에 추가한다. 파일 단위 `# pyright:` directive는 금지다.
- **인코딩:** 소스와 문서는 UTF-8 without BOM(`tests/test_encoding_hygiene.py`).
- **버전·문서:** 사용자에게 보이는 변경이면 `README.md` 첫 줄 버전, `CHANGELOG.md`, `AGENTS.md` §6을 함께 갱신한다. `CLAUDE.md`와 `GEMINI.md`는 포인터라 수정하지 않는다.
- **패키징:** 새 모듈은 `subtitle_extractor.spec` hidden import에 추가한다.
- **삭제 금지:** untracked 잔재(`tools_probe.txt`, `shell_probe.txt`, B-1의 원장 파일)는 에이전트가 지우지 않고 사용자에게 알린다.

**PR마다 실행할 검증 명령**

```bash
python -m pytest -q                                   # 기준선: 845 passed, 21 skipped
python scripts/check_before_push.py --pyright-only    # pyright 0 errors
python scripts/measure_pipeline_timing.py --check     # 첫 commit 2.2초 이내, reset 보존
python "국회의사중계 자막.py" --smoke --smoke-instantiate-window --smoke-storage-dir .pytest_tmp/smoke-window
```

성능 카드(P-1, P-2, R-1)는 위에 더해 `python r3_scan_main.py`의 전후 시간 또는 fast-anything `fast_scan` 결과를 PR 본문에 남긴다.

---

## 4. 이번 검증 기록 (2026-12-13)

| 검증 | 방법 | 결과 |
|---|---|---|
| 기준선 테스트 | `python -m pytest -q -x` | **845 passed, 21 skipped** (34.8s) |
| 파이프라인 타이밍 게이트 | `measure_pipeline_timing.py --check` | `problems: []` |
| fast-anything 스캔 1 | `fast_scan python r3_scan_main.py` | wall 2.93s. `slice_from_compact_index` self 32% / incl 49%, `compact_subtitle_text` 25%, `flatten_subtitle_text` 20% |
| fast-anything 스캔 2 | `fast_scan python tu_workload_scan.py` | wall 0.07s. `flatten_subtitle_text` 25%, `get_word_diff` 22% (x64에서는 Rust가 담당하는 함수) |
| Rust 포트 로드 여부 | `platform.machine()` | ARM64. 두 활성 포트 모두 Python 폴백 |
| P-1 중복 압축 | `compact_subtitle_text` 계측 | 1행 확정에 5회 호출, 50KB 압축 2~3회, 0.71ms/회 |
| 압축 멱등성 | 무작위 50,000건 | 위반 0 |
| P-2 동등성 | 무작위 300,000건 × 2 후보 | 불일치 0 |
| `\s`와 `isspace` | 전 코드포인트 | 불일치 0 |
| P-2 속도 | timeit | 끝 근처 2.2배, 최악 1.0배, R3 전체 1.94배 |
| R-1 공백 집합 | White_Space ∪ `\x1c-\x1f`와 `isspace` 비교 | 같음 |
| M-4 검색·trigram | 합성 10만·30만 행 | 표는 M-4 카드 참고, trigram과 LIKE 결과 건수 같음 |
| E-6 실데이터 | 로컬 DB·세션 조회 | **데이터 없음.** 측정은 사용자 실사용 DB에서 수행해야 함 |
| B-1 원장 누수 | pytest 실행 뒤 `sessions/` 확인 | 테스트 경로가 담긴 원장 생성 확인 |

검증 스크립트는 세션 임시 폴더에서 실행했고 저장소에 추가하지 않았다. 재현이 필요하면 카드의 후보 코드와 설명대로 다시 만들면 된다. 합성 DB는 측정 직후 삭제했다.

**하지 못한 것:** x64 환경 측정(Rust 활성 경로), 실사이트(`assembly.webcast.go.kr`) 접속과 정회 중 `xstat` 관찰, 실사용 DB의 `speaker_changed` 비율, Qt 렌더 경로 측정.
