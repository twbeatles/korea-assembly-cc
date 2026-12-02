# 에이전트 인계 (Rust 포트 실행)

- 계획 본문: `docs/RUST_PORT_PLAN.md`
- 근거 분석: `docs/BOTTLENECK_RUST_ANALYSIS.md`
- 본 인계 문서는 실행 순서·담당·복귀만 정의한다. 판단이 필요하면 계획 본문을 따른다.

## 1. 역할

- P0 담당: `core/text_utils.py` 번들 (R1 정규식 묶음 + R2 `get_word_diff` + R4 overlap 헬퍼 포함).
- P1 담당: `core/subtitle_pipeline_impl/incremental.py` (R3 + incremental 전용 overlap 포함).
- 빌드 담당: `subtitle_extractor.spec` exe 통합과 폴백 smoke.
- 검증 담당: `verify` replay + `pytest` + `measure_pipeline_timing.py --check` + frozen smoke.

1인 실행이면 P0 → P1 → 빌드 → 검증 순서로 진행하고, R5(`core/reflow.py`)에는 손대지 않는다.

## 2. 파일 소유자

- P0 소유: `core/text_utils.py` (`clean_text:36`, `clean_text_display:46`, `flatten_subtitle_text:56`, `normalize_subtitle_text:70`, `compact_subtitle_text:76`, `slice_from_compact_index:142`, `find_compact_suffix_prefix_overlap:159`, `find_list_overlap:267`, `_find_match_with_window:277`, `get_word_diff:306`). 원본 Python을 직접 고치지 않는다. `fast-anything port`가 만든 크레이트의 지정 파일만 고친다.
- 설정 읽기 전용: `core/config_impl/app_config.py` (`MAX_WORD_DIFF_OVERLAP=200:115`, `RE_ZERO_WIDTH:367`, `RE_MULTI_SPACE:368`). 상수를 Rust에 하드코딩하기 전에 이 파일을 다시 읽는다.
- P1 소유: `core/subtitle_pipeline_impl/incremental.py` (`_slice_from_compact_index:21`, `find_compact_suffix_prefix_overlap:24`, `extract_incremental_text_from_history:35`, `extract_incremental_text_with_recent_history:104`), 입력 정규화 `core/subtitle_pipeline_impl/history.py:127-133`, 상수 `core/subtitle_pipeline_impl/types.py:12-18`. `core/utils.py:25-48`은 re-export이므로 수정하지 않는다.
- 빌드 소유: `subtitle_extractor.spec` (`HIDDEN_IMPORTS:77-221`, `binaries` 필터 `:291-297`, `_UPX_EXCLUDE:306-313`, `EXE:315-337`). 빌드 명령은 `pyinstaller --clean subtitle_extractor.spec` 하나다.
- 명시적 비소유: `core/reflow.py` 전체, DB FTS, HWPX export, `reconcile_live_capture`. 건드리면 인계 위반이다.

## 3. 다음 명령 (순서대로, PowerShell)

P0부터 시작한다. `<id>`는 `scan`이 출력한 실제 id로 바꾼다.

```powershell
fast-anything scan -- python scripts/measure_pipeline_timing.py
fast-anything port <id>
cargo check
fast-anything verify <id>
fast-anything enable <id>
fast-anything bench
fast-anything report
```

`port` 뒤에는 `.fast/ports/<id>/TASK.md`를 끝까지 읽고 지정된 편집 파일만 수정한다. 그 다음:

```powershell
python -m pytest tests/test_core_algorithm.py -q
python -m pytest tests/test_subtitle_pipeline_v2.py tests/test_reflow.py tests/test_subtitle_text_gate.py -q
python scripts/measure_pipeline_timing.py --check
pyinstaller --clean subtitle_extractor.spec
```

P0의 `verify` + 위 `pytest` 2줄 + `--check`가 전부 통과한 뒤에만 P1(R3)을 같은 순서로 반복한다. `verify` 통과 전 `enable` 금지, 기록된 호출 편집 금지, 2% 미만 함수 포트 금지는 그대로 적용한다.

## 4. 완료 정의

- P0: `fast-anything verify <id>` 전수 replay 통과 + `bench`/`report` 수치 기록 + 위 테스트·`--check` 통과.
- P1: 위와 동일하게 반복 통과.
- 빌드: `.pyd` 포함 빌드와 `.pyd` 제거(폴백) 빌드가 각각 smoke 통과 (`--smoke` 계열이 죽지 않음).
- R5 미변경: `git status`에 `core/reflow.py` 변경이 없다.

## 5. 롤백

- 단일 실행 비활성화 (재설치 없이 동작 확인):

```powershell
$env:FAST_ANYTHING_DISABLE = '1'; python scripts/measure_pipeline_timing.py --check
```

- 포트별 비활성화:

```powershell
fast-anything disable <id>
```

- 확인: 비활성화 뒤 `pytest`와 `--check`가 순수 Python으로 통과하면 롤백 완료다. 스왑 블록을 지우지 말고 `disable` 상태를 유지한다. exe에 `.pyd`가 들어간 빌드는 폴백 smoke로 별도 확인한다.

## 6. 실행 결과 (2026-12-02, 모두 완료)

- P0 2개 + P1 1개 포트 모두 verify 통과 후 enable됨. `fast-anything status` 3개 on (Rust).
- R3은 별도 워크트리에서 포트 후 본 트리로 머지(드라이버·포트·`.pyd`·state 항목 복사, 본 트리에서 verify 671/671 재확인).
- 알려진 함정 2건: (1) `fast-anything scan -- python scripts/measure_pipeline_timing.py`는 base가 `scripts/`가 되어 `core/*` 후보를 찾지 못한다. 루트 기준 자막 스트림 드라이버(`tu_workload_scan.py`, `r3_scan_main.py`)로 스캔해야 한다. (2) 포트 디렉터리 안에서 직접 `cargo build --release`는 Windows 경로 길이(LNK1104)로 실패한다. `verify` 경로를 쓰고 체크아웃 경로는 짧게 유지한다.
- spec은 `.pyd` 3개를 목적 경로 `.fast/lib/<name>`으로 수집한다. `.fast/.gitignore`에 `!lib/fa_core_*.pyd` 예외를 두어 릴리즈 빌드에 포함된다.
- smoke는 `rust_ports` 3개 불리언을 보고한다. Rust 모드에서 전부 true, `FAST_ANYTHING_DISABLE=1`에서 전부 false여야 한다.
- 벤치 헬퍼(`tu_workload_scan.py`, `r3_scan_main.py`, `scripts/r3_workload.py`)는 삭제하지 않는다.
