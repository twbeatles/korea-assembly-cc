# 병목 조사와 Rust 전환 분석

- 상태: 완료. 3개 포트 verify 통과 후 enable, exe 포함·smoke까지 끝남. 상세는 [RUST_PORT_PLAN.md](RUST_PORT_PLAN.md) §6.
- 스택: Python 3.10 + PySide6, 진입점 `국회의사중계 자막.py`, 빌드 `subtitle_extractor.spec`
- 방법: `fast-anything` 스킬 절차 확인, CodeGraph 호출 그래프, 본문 열람, stdlib 타이밍으로 교차 확인
- 한 줄 결론: per-tick 텍스트 파이프라인은 틱당 수 ms 수준이며, 정규식 묶음(`compact/normalize`) + `get_word_diff` + `incremental`이 Rust 전환 이득이 가장 크다.

## 1. 저장소 지도

- 언어/런타임: `pyrightconfig.json`의 `pythonVersion: 3.10`, `requirements-dev.txt`의 `PySide6==6.12.0`, `selenium==4.51.0`, `pytest==9.1.1`
- 진입점: [국회의사중계 자막.py](<../국회의사중계 자막.py>) — `--smoke`, `--smoke-storage-preflight`, `--smoke-instantiate-window`, 숨김 `--apply-update/--recover-update`
- 파사드: `core/subtitle_pipeline.py:67`의 `apply_preview`, `core/config.py`의 `Config`, `database.py`의 `DatabaseManager` 위임
- 중심 심볼: `MainWindow(ui/main_window.py:51)`, `SubtitleEntry(core/models.py:68)`, `CaptureQualityState(core/models.py:17)`
- CodeGraph: `.codegraph/codegraph.db` 존재, `codegraph explore "hot paths and central symbols"` 실행 시 90개 심볼 보고
- CodeGraph 교차 확인(직접 실행): `codegraph explore "compact_subtitle_text callers"` 결과 `compact_subtitle_text(core/text_utils.py:76)`에 "37 sites in 10 files, plus 22 sites in tests"로 보고, 기존 44곳 주장과 다름

## 2. 병목 Top 5

### R1 — 정규식 묶음: `flatten/normalize/compact_subtitle_text`
- 위치: [text_utils.py](../core/text_utils.py) `:56`, `:70`, `:76`
- 코드: `Config.RE_ZERO_WIDTH.sub`, `Config.RE_MULTI_SPACE.sub`를 매 호출마다 수행
- 빈도: 최다. CodeGraph 직접 조회에서 런타임 37곳 + 테스트 22곳 확인
- 순수성: 순수(`str -> str`, 사전 컴파일 정규식만 참조, I/O 없음)
- 측정(관측): 본 세션 직접 실행 `compact_4KB_ms=0.144`, 워크플로 합성 `compact_4KB=0.17ms`, 한글 `0.24ms`
- cProfile(워크플로 보고 인용): worst-tick 0.080초 중 `re.Pattern.sub` 0.067초, 약 84%
- 해석(추론): 단가는 작지만 호출 중복이 많아 틱 CPU 지배

### R2 — `get_word_diff`
- 위치: [text_utils.py](../core/text_utils.py) (`get_word_diff` :306)
- 코드: 8단계 폴백(`startswith`, `in/rfind`, 단어 분할+`find_list_overlap`, compact `rfind`, suffix 루프 `:385`, `find_compact_suffix_prefix_overlap`, `_find_match_with_window`, 전체 반환)
- 호출: `ui/main_window_impl/pipeline_stream.py:569`, `ui/main_window_impl/view_render.py:518`
- 순수성: 순수, `fast-anything` 이동 적합
- 측정(관측): 본 세션 `worddiff_fast_ms=0.345`, 워크플로 `worddiff_fast=0.016ms`, worst 2KB perturbed `1.00ms`
- 해석(추론): per-tick 단위 비용이 가장 큰 단일 함수, R1과 묶음 전환 시 효과 최대

### R3 — `extract_incremental_text_from_history`
- 위치: [incremental.py](../core/subtitle_pipeline_impl/incremental.py) (`extract_...` :35, 헬퍼 :24, recent 래퍼 :104)
- 코드: compact 정규식 2회, `in`, suffix `find/rfind`, history `rfind`, overlap 루프
- 상수: `CONFIRMED_COMPACT_MAX_LEN=50000(core/config_impl/app_config.py:331)`, `RECENT_HISTORY_COMPACT_LENGTH=5000(:335)`, `SUFFIX_LENGTH=50`, `MIN_COMPACT_ANCHOR=10`
- 측정(관측): 본 세션 `incremental_typical_ms=4.6048` (50k history/5k raw), 워크플로 `2.92ms`, nomatch `2.21ms`
- 해석(추론): 이벤트당 1회 수준, history가 커질수록 선형 증가

### R4 — overlap 헬퍼 묶음
- 위치: [text_utils.py](../core/text_utils.py) (`find_compact_suffix_prefix_overlap` :159, `_find_match_with_window` :277, `find_list_overlap` :267)
- 코드: `max_overlap=Config.MAX_WORD_DIFF_OVERLAP=200` 하향 `endswith` 루프, window 20/stride 3 약 67 probes
- 측정(관측): `overlap_nomatch_5k=0.018ms`, cProfile에서 `find_list_overlap 0.006(7.5%)`, `str.rfind 0.002` 수준
- 해석(추론): 단독 전환 효과는 작고 R2/R3 포함 전환 권장

### R5 — `reflow_subtitles` 배치
- 위치: [reflow.py](../core/reflow.py) (`reflow_subtitles` :169, `_split_embedded_timestamps` :54, `_split_sentences` :106, `_expand_entries` :153)
- 코드: `finditer` + `datetime.strptime` + 조각별 `clone`, 병합 루프, 배치 `O(N)`
- 호출 정정(관측): `core/utils.py:25`는 re-export뿐, 실제 런타임 호출은 `ui/main_window_impl/persistence_tools.py:61` 1곳 확인. 기존 10곳 주장은 과장
- 측정(관측, 워크플로 인용): 2000 entries `30.5ms`, 1k당 `15.25ms`, 150k 외삽 약 `2287ms` 일회성 비용
- 해석(추론): per-tick이 아니라 저장/내보내기 경로라 우선순위 낮음

## 3. Rust 전환 이득표

| 순위 | 대상 | 순수성/교차 비용 | 기대 속도 | 우선순위 |
|---|---|---|---|---|
| P0 | R1 정규식 묶음 | 순수, 행 단위 짧은 문자열이라 FFI 비용 작음 | S(2-4x, 중복 제거가 본체) | 최우선 |
| P0 | R2 `get_word_diff` | 순수, R1과 묶음 전환 | M(루프 5-10x, 정규식부 제외) | 최우선 |
| P1 | R3 incremental | 순수(settings 읽기만), 두 문자열이라 비용 작음 | M(문자열 탐색 Rust 이득) | 다음 |
| P1 | R4 overlap 헬퍼 | 순수, 절대값 작음 | M-H(포함 전환) | R2/R3에 포함 |
| P2 | R5 reflow | `SubtitleEntry` 그래프 의존, 전체 리스트 FFI라 교차 비용 큼 | L-M | 후순위 |

제외(관측 기반):

- DB FTS 트리거/리빌드, HWPX XML escape/zip: 배치/I-O 혼합이라 상위 5 밖
- `reconcile_live_capture`: ledger 제자리 변이 + clone + 순서 유지라 `fast-anything` 대상 아님

## 4. 정량 부록

- 폴링 예산: `SUBTITLE_CHECK_INTERVAL=0.2(core/config_impl/app_config.py:70)` 확인
- 합성 베이스라인(워크플로 인용, CPU 프로파일 아님): `scripts/measure_pipeline_timing.py` headless `ok=true`, `first_commit 2000.0ms <= FIRST_COMMIT_BUDGET 2200ms`
- 시뮬레이션(워크플로 인용): typical-tick `1.75ms=200ms 대비 0.88%`, worst-tick `4.40ms=2.20%`, 한글 재측 `4.16ms`
- 본 세션 교차 확인(관측):
  - `compact_4KB_ms=0.144`
  - `worddiff_fast_ms=0.345`
  - `incremental_typical_ms=4.6048`
  - `tests/test_core_algorithm.py`: `9 passed`
- 위 수치는 같은 차수이며 worst-tick이 200ms 예산의 약 1-2%라는 결론을 지지한다. 정확한 점유율은 아니다.
- 상수(관측): `FALLBACK_INTERNAL_RAW_MAX_CHARS=4096(:320)`, `STREAM_SUBTITLE_MAX_LENGTH=300` 계열, `HYDRATE_MAX_ENTRIES=150000`, `MAX_WORD_DIFF_OVERLAP=200`

## 5. 정정 사항

- `compact_subtitle_text` 호출수 44곳 주장은 미재현. 직접 CodeGraph 조회는 런타임 37곳 + 테스트 22곳이다.
- `reflow` 10곳 주장은 오기. `core/utils.py:25`는 re-export이고 실제 호출은 1곳이다.
- `4KB raw per 200ms tick` 직결은 미추적. 4096은 container-fallback tail 상수이며 diff 입력은 `STREAM_SUBTITLE_MAX_LENGTH` 지배를 받는다.
- `get_word_diff` 2곳 호출은 lock/이벤트 경로이며 200ms 타이머와 직접 연결된 추적은 아직 없다.

## 6. 다음 단계

```powershell
fast-anything scan -- python app.py
fast-anything port <id>
cargo check
fast-anything verify <id>
fast-anything enable <id>
fast-anything bench <id>
fast-anything report
```

- 대표 workload로는 `python scripts/measure_pipeline_timing.py` 또는 실제 캡처 루틴을 사용한다.
- `fast-anything`은 실호출 최대 500개를 `.fast/ports/<id>/`에 기록하고 `TASK.md`가 편집 파일을 지정한다.
- `verify` 전수 replay 전에 `enable`하지 않는다.
- 롤백: `FAST_ANYTHING_DISABLE=1` 또는 `fast-anything disable <id>`.
- 호출수 확정: `codegraph explore "compact_subtitle_text callers"` 재질의.

## 7. 미해결

- 정확한 CPU 점유율 미측정: `fast-anything scan/bench` 미실행, 2% 룰 미적용.
- 50k/5k 상수와 관측 raw 길이 분포를 결합한 최악비용 미계산, live 길이 분포 미측정.
- `get_word_diff` 4KB/200ms 직결 미추적.
- CodeGraph 90-symbol 원문 일부와 repo-map 본문 일부는 요약 수준으로 남는다.

