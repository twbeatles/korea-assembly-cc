# Structure & Performance Audit

감사일: **2026-12-05 (Asia/Seoul)** · 대상: **v16.14.19 / main** · 범위: **코드 구조·품질 + 성능·병목**
(기능 감사 `PROJECT_AUDIT.md` 2026-12-05판의 제외 영역을 다룬다. 코드는 감사 후 수정했으며, 각 수정은 회귀로 고정했다.)

## 1. Executive Summary

**전체 상태: 구조 잔재는 확정적으로 제거했고, 성능은 예산 내라 코드 수정이 필요 없었다.**
분할 리팩토링 과정에서各 mixin·파사드에 복사된 import 블록이 그대로 남아 있었고(`database_impl` 5종 등),
파사드에 소비처 없는 private import가 섞여 있었으며, 큐 테스트 하네스가 4벌로 중복되어 있었다.
성능은 합성 타이밍 게이트(`--check`, `problems: []`)와 마이크로벤치로 확인한 결과,
틱 예산(200ms) 대비 한 자릿수 % 수준이라 핵심 경로 수정은 하지 않았다.
유일하게 예산에 근접할 수 있는 경로는 ARM64 폴백에서의 다행(multi-row) 배치이며, 측정값과 함께 후속 과제로 남겼다.

**전체 위험도: Low.** Critical/High 0건, Medium 1건(측정 기반 후속 과제), Low 3건(수정 완료).

| 순위 | 문제 | 심각도 / 신뢰도 | 상태 |
|---|---|---|---|
| 1 | 다행 배치에서 행마다 전체 히스토리 재압축 (ARM64 폴백, 최악 ~70ms/틱) | Medium / Likely(측정 기반) | 해소 (2026-12-13, `tests/test_incremental_compact_budget.py`) |
| 2 | 분할 잔재 미사용 import (`database_impl` 5종 + 파사드 7건 + core 12건) | Low / Confirmed | Fixed |
| 3 | 큐 테스트 하네스 4벌 중복 | Low / Confirmed | Fixed (중앙화) |
| 4 | `RUST_FUNCTIONS` 2벌 정의, `tu_workload_scan.py` 하드코딩 경로 | Low / Confirmed | Fixed |

## 2. Project Understanding

### 구조 관점

- 공개 파사드(`ui/main_window.py`, `core/subtitle_pipeline.py`, `core/config.py`, `database.py`, `core/utils.py`) 뒤에
  `ui/main_window_impl/*`, `core/subtitle_pipeline_impl/*`, `core/database_impl/*`, `core/config_impl/*` 구현이 있다.
- 테스트는 모듈 private 표면에 깊이 결합되어 있다(`MainWindow._hold_out_of_order_preview`,
  `release_mod._assert_smoke_payload`, `core.config._probe_*` late-binding). 수정 시 private 표면 유지가 필수다.
- 호환 shim(`core/utils.py` 40개 re-export, `database.py`)은 의도적이며 `tests/test_compat_imports.py`가 고정한다.

### 성능 관점

- 틱 예산: worker probe 200ms(`SUBTITLE_CHECK_INTERVAL`), UI drain 100ms. 합성 게이트 `scripts/measure_pipeline_timing.py --check`.
- Rust 포트가 hottest 3함수(`get_word_diff`, `flatten_subtitle_text`, `extract_incremental_text_from_history`)를 담당(x64).
  ARM64는 Python 폴백으로 동일 경로를 실행한다.
- 확인된 단가(ARM64 Python 폴백, 본 감사 직접 측정): incremental 50k/5k **7.24ms**, worddiff 2k **0.067ms**,
  compact 4k **0.072ms**, commit 2000회 누적 **2.8s**(50KB cap 상한, 평균 ~1.4ms).

### 핵심 실행 흐름 (성능 관점)

```text
probe tick(200ms) → preview 1건 → UI drain(100ms) → structured payload
 → (stable row N건이면 row마다 commit_live_row: baseline 재압축 + 증분 추출)
 → dirty/revision → tail patch 렌더 (interval 변경·검색 시 full 렌더)
```

## 3. Audit Coverage & Limitations

### 직접 확인한 모듈

`core/database_impl/*.py`(5종 import 블록 전수), `core/subtitle_pipeline.py`(import·`__all__` 유사 목록),
`core/text_utils.py`·`core/file_io.py`·`core/subtitle_pipeline_impl/entries.py`·`incremental.py`·`core/recovery_candidates.py`,
`core/utils.py`·`database.py`(shim), `tests/test_support/` 하네스 4종, `tu_workload_scan.py`,
`ui/main_window_impl/view_search.py`(정규식), `persistence_exports_documents.py`(HWP 재시도 sleep),
`scripts/measure_pipeline_timing.py`.

### CodeGraph·측정 사용

- CodeGraph `codegraph_explore` 6회(기능 감사 시) + 호출 관계 재확인(`_join_stream_text` 등 소비처 전수).
  인덱스 구식 경고(v1.6.4 vs v1.6.7)는 동일하므로 이슈 근거는 원문 재독으로 확정했다.
- `scripts/measure_pipeline_timing.py --check` 직접 실행: `ok: true`, `problems: []`.
- 마이크로벤치 직접 실행(임시 스크립트, repo 미포함): 위 §2 단가 전부 본 세션 측정값이다.

### 실행한 테스트

- 전체 `pytest -q`: **812 passed, 21 skipped** (구조 수정 후 최종).
- `pyright --outputjson`: **0 errors / 0 warnings**.
- ruff F401(게이트 아님): 수정 대상 파일군 **0건**까지 정리. 나머지는 HEAD 베이스라인과 동일한 관례임을 대조 확인.

### 확인하지 못한 것

- x64 Rust 활성 경로의 단가(ARM64-only 환경이라 폴백만 측정).
- Qt 렌더 경로의 프레임 비용(헤드리스 측정 수단 없음).
- 실사이트 장시간 live 분포(합성 입력만 사용).

## 4. High-Risk Issues

> Critical/High 확정 문제는 없다. 아래가 가장 위험도가 높은順이다.

### [ISSUE-S01] 다행 배치에서 행마다 50KB 히스토리를 재압축한다 (ARM64 폴백) — 해소 (2026-12-13)

- **위치:** `core/subtitle_pipeline.py` `commit_live_row` → `extract_incremental_text_with_recent_history`
  → `compact_subtitle_text(baseline_compact)` (매 호출), 호출자 `pipeline_state.py` 행 루프
- **우선순위:** Medium
- **신뢰도:** Likely (단가 측정 + 코드 경로 확인, 실측 틱 초과 미재현)
- **문제:** 호출자가 이미 compact인 baseline을 넘기는데도 함수 내부에서 매번 전체 재압축한다.
  50KB cap 상한이라 1행당 ~1.4–7ms로 bounded되지만, 한 preview에 stable row가 10행이면 ARM64에서 ~70ms로 틱(200ms)의 1/3에 근접한다.
- **발생 조건:** multi-speaker probe 등으로 한 틱에 stable row가 다수 확정될 때. 일반 1행/틱에서는 1% 미만.
- **영향:** 프레임 드롭이 아니라 drain 지연. x64 Rust 경로에서는 4–11배 빨라 여유가 크다.
- **근거:** 직접 측정(incremental 50k/5k 7.24ms/call, 2000 commit 2.8s) + `pipeline_state.py` 행 루프 코드.
- **반증 확인:** cap 상한·Rust 가속·일반 부하 여유로 당장 예산 초과는 아니다. 그래서 수정하지 않았다.
- **조치 (2026-12-13):** `incremental.py`에 `_extract_from_compact_history` 내부 함수를 두고 공개 래퍼는 정규화·압축을 1회씩만 수행한다. `commit_live_row`는 baseline 1회 압축 + `_histories_are_compact=True`로 재압축을 건너뛴다(50KB 호출 3회 → 1회). 의미론은 바이트 단위로 불변(구 구현 대비 102,114건 차등 불일치 0건, `measure_pipeline_timing.py --check` 통과).
- **필요한 회귀 테스트:** 다행 배치 타이밍 계약(벽시계가 아니라 연산량 기준: 재압축 호출 횟수 어서션). → `tests/test_incremental_compact_budget.py`로 고정했다.

### [ISSUE-S02] 분할 잔재 미사용 import (database_impl 5종 + 파사드·core 19건)

- **위치:** `core/database_impl/{core,fts,schema,search_stats,sessions}.py`,
  `core/subtitle_pipeline.py`(private 7건 + `SubtitleEntry`),
  `core/text_utils.py`(6건), `core/file_io.py`(4건),
  `core/subtitle_pipeline_impl/{entries,incremental}.py`(7건), `core/recovery_candidates.py`(1건)
- **우선순위:** Low
- **신뢰도:** Confirmed (ruff F401 + 소비처 없음 전수 확인 + 제거 후 전체 green)
- **문제:** mixin 분할 때 복사된 import 블록이 그대로 남아 있었다. 가독성·정적분석 신뢰 저하.
- **반증 확인:** 제거 과정에서 2건이 실제 사용처였음이 테스트로 드러나 복구했다
  (`sessions.py: uuid4`, `fts.py: re` — ruff flag 범위를 넘어선 수기 일반화 실수, 아래 §8 테스트가 포착).
  `file_io.py: Union`, `subtitle_pipeline.py: SubtitleEntry`도 같은 방식으로 복구/제거 판정했다.
  교훈: **flag된 이름만 제거하고, 전체 green을 증거로 요구**한다.
- **호출/영향 범위:** import 문만 변경, 런타임 의미론 변화 없음.
- **권장 수정 방향:** 완료. 잔여(ui/·tests/ 파사드 re-export 300여건)는 `__all__` 관례 도입 후속으로 남긴다.
- **필요한 회귀 테스트:** 기존 전체 스위트(제거 즉시 NameError로 실패하므로 별도 테스트 불필요).

### [ISSUE-S03] 큐 테스트 하네스 4벌 중복

- **위치:** `tests/test_preview_gap_recovery.py::_window`, `tests/test_project_audit_queue_hardening.py::_build_queue_window`,
  `tests/test_runtime_resource_limits.py::_window`, `tests/test_queue_saturation_recovery.py::_build_saturation_window`
- **우선순위:** Low
- **신뢰도:** Confirmed
- **문제:** 같은 bare-host 조립이 4곳에 분산. 하네스 의미론 drift 시 테스트 신뢰 저하.
- **반증 확인:** `_is_active_capture_run` 실구현이 순수 `__dict__` 판독이라 기존 lambda와 등가임을 코드로 확인했다.
- **권장 수정 방향:** 완료. `tests/test_support/queue_harness.py::build_queue_window`로 통합
  (`queue_kind=none|plain|bounded`), `record_handler` 포함. 기존 테스트 의미론 변경 없음(전체 green).
- **필요한 회귀 테스트:** 기존 큐 회귀 전부(그대로 통과).

### [ISSUE-S04] 기타 중복·하드코딩 (RUST_FUNCTIONS, workload 경로, spacing)

- **위치:** `tests/test_rust_python_parity.py::RUST_FUNCTIONS` vs `scripts/run_release_verification.py::RUST_PORT_FUNCTIONS`,
  `tu_workload_scan.py:11` 하드코딩 `D:\...`, `core/text_utils.py:93` `=re.compile`
- **우선순위:** Low
- **신뢰도:** Confirmed
- **문제:** 이름 목록 이중 관리(이름 추가 시 한쪽 누락 가능), 워크로드 스크립트의 체크아웃 경로 고정, 사소한 스타일 편차.
- **권장 수정 방향:** 완료. 테스트는 스크립트 상수를 import, workload 경로는 `__file__` 기준, spacing 수정.
- **필요한 회귀 테스트:** 기존 smoke 계약·차등 테스트(그대로 통과).

## 5. Potential Functional Gaps

- **Likely Gap — ui/ 파사드 re-export 300여건의 의도 불명확.** `__all__`이 없어 데드 import와 의도적 re-export를 린터가 구분하지 못한다.
  `core/utils.py`·`database.py`에는 이번에 `__all__` 패턴을 확립했으니, ui/ 파사드로 같은 패턴을 확장하는 것이 후속 과제다. (테스트 monkeypatch 표면과 충돌하지 않게 파일별 확인 필요.)
- **추정 — 렌더 경로 비용 미측정.** tail patch vs full 렌더 분기는 있으나 Qt 없이 측정할 수단이 없다. `measure_pipeline_timing.py`는 파이프라인만 잰다.
- **추정 — x64 Rust 활성 단가 미측정.** 본 환경이 ARM64라 계획서 인용값(4.4x/5.6x/11x)에 의존한다. x64 CI에서 `--bench` 성격의 측정을 남기면 ISSUE-S01의 여유가 확정된다.
- **반증되어 제외한 것:** `view_search.py` 정규식(escape+컴파일 1회+debounce, ReDoS 아님), HWP 저장 `sleep`(백그라운드+stop_event 우선),
  `tools_probe.txt`·`shell_probe.txt`(untracked+gitignore라 삭제 불가, 사용자에게 보고만), `.pyd` 3종 중복 로더(생성 코드라 손대지 않음).

## 6. Documentation Mismatches

- 없음(신규). 기존 `docs/RUST_PORT_PLAN.md`·`docs/BOTTLENECK_RUST_ANALYSIS.md`의 수치·범위 서술은 이번 측정과 같은 차수이며 모순이 없다.
- `tu_workload_scan.py`의 `D:\` 경로는 문서가 아니라 코드였으므로 §4 ISSUE-S04에서 수정했다.

## 7. Recommended Fix Plan

### Phase 1 — Immediate (완료)

1. ISSUE-S02 import 잔재 제거 + 전체 green 확인.
2. ISSUE-S03 하네스 중앙화, ISSUE-S04 중복 해소.

### Phase 2 — Stability

- ui/ 파사드 `__all__` 확립(파일별 테스트 패치 표면 대조 후).
- `tools_probe.txt`·`shell_probe.txt` untracked 잔재를 사용자가 직접 정리(에이전트 삭제 금지 규칙).

### Phase 3 — Structural

- ISSUE-S01 배치 amortize 설계(parity 벡터 동반).
- x64 단가 측정 CI화.

## 8. Test Recommendations

- **Unit — import 잔재 회귀.** 제거된 이름이 다시 추가되면 ruff F401이 잡지만 게이트가 아니므로,
  현행대로 전체 pytest가 NameError로 즉시 실패하는 구조를 유지한다(이번에 실제 포착됨).
  `__all__` 계약 테스트(`test_compat_imports.py` 확장: `utils.__all__`의 모든 이름이 callable/접근 가능)를 권장한다.
- **Unit — 하네스 의미론 고정.** `build_queue_window`의 run 판별이 실구현과 같은지 assert하는 테스트를 권장한다
  (현재는 코드 리뷰로만 확인).
- **Integration — 다행 배치 연산량.** 벽시계 대신 `compact_subtitle_text` 호출 횟수를 세는 방식으로
  ISSUE-S01의 상한을 고정한다(구현 후).
- **Performance — 합성 게이트 유지.** `measure_pipeline_timing.py --check`를 CI에서 계속 실행한다.

## 9. Final Assessment

| 영역 | 평가 | 근거 |
|---|---|---|
| Structural Clarity | Acceptable | 잔재 import 제거·하네스 통합·단일 상수원. ui/ `__all__`은 후속 |
| Duplication | Acceptable | 테스트 하네스·상수 중복 해소. 생성 코드·파사드 re-export는 의도적 유지 |
| Dead-code Risk | Good | 소비처 전수 확인 + 전체 green. 과삭제 2건은 테스트가 포착·복구 |
| Hot-path Efficiency | Acceptable | 틱 예산 내(한 자릿수 %). 다행 배치만 후속 측정 과제 |
| Scalability | Acceptable | 50KB cap·budget 상한으로 bounded. 렌더·x64는 미측정 |
| Perf Test Confidence | Acceptable | `--check` green + 직접 측정. x64·렌더는 공백 |

**먼저 손댈 문제 3개(후속):**

1. **ui/ 파사드 `__all__` 확립** — 300여 F401 중 의도와 잔재 분리.
2. **ISSUE-S01 배치 amortize** — parity 동반 설계.
3. **x64 단가 측정 CI화** — Rust 가속 여유 확정.
