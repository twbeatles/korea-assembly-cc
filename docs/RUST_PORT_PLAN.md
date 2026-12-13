# Rust 포트 계획 (fast-anything)

## 0. 상태 변경 (2026-12-05) — `extract_incremental_text_from_history` 포트 철회

- x64 CI의 `tests/test_rust_python_parity.py` 차등에서 Python 대비 바이트 발산 10건이 확인됐다.
  전부 `\x1c-\x1f` 포함 입력에서 발생한다. 원인: R1 정규식 묶음(`RE_MULTI_SPACE`=`\s+`, `str.strip()`)이
  Python `str.isspace()` 집합(`\x1c-\x1f`·`\x85` 포함)을 쓰는 반면, Rust 측은 `char::is_whitespace`
  (Unicode White_Space, `\x1c-\x1f` 미포함) 기준이다. 공유 계약(`parity/capture-contract.json`
  `whitespace` 합집합)상 Python이 올바르므로 포트 쪽을 고쳐야 한다.
- 조치: `core/subtitle_pipeline_impl/incremental.py`의 fast-anything 스왑 블록을 제거하고 Python 원본으로
  고정했다(`fast-anything` CLI가 없는 환경이라 직접 제거, 원본 함수는 미편집).
  `get_word_diff`·`flatten_subtitle_text` 2종은 차등 262건 일치로 유지한다.
- 재개 조건: Rust 소스의 공백 판정을 Python 집합과 일치시킨 뒤 x64 재빌드 → `.pyd` 교체 →
  `scripts/record_rust_port_hashes.py` manifest 갱신 → 차등 green. 그 전까지 릴리스 게이트는 활성 2종만 요구한다.
- 정리(2026-12-13, P-3): 철회 `.pyd` 파일과 Rust 소스는 R-1 재포트용으로 보관하고,
  번들(`subtitle_extractor.spec`), 해시 manifest, 주 차등 코퍼스에서는 제외했다.
  보관 포트 비교는 `test_withdrawn_extract_port_matches_python_when_loadable`이
  `.pyd` 직접 import로만 수행한다(로드 불가 환경 skip, 발산 중에는 strict xfail).

- 근거 문서: `docs/BOTTLENECK_RUST_ANALYSIS.md` (상태: 부분 완료, `fast-anything scan/bench` 미실행)
- 스킬 절차: `fast-anything` 스킬 (`scan → port → Rust 작성 → verify → enable → bench → report`)
- 진입점: `국회의사중계 자막.py`, 빌드 스펙: `subtitle_extractor.spec`
- 대표 workload: `python scripts/measure_pipeline_timing.py` (Qt 없이 headless, `--check` 지원). 테스트 스위트는 workload가 아니다.

## 1. 범위 (Scope)

### 포함

- P0 번들: R1 정규식 묶음 + R2 `get_word_diff`를 하나의 fast-anything 포트로 함께 전환한다.
- P1: R3 `extract_incremental_text_from_history` (+ recent 래퍼는 같은 크레이트에 포함).
- 포함 전환: R4 overlap 헬퍼 묶음은 R2/R3에 포함해서 전환한다. 단독 포트로 분리하지 않는다.

### 제외 / 연기

- R5 `reflow_subtitles` (`core/reflow.py:169`)는 이번 포트에서 제외하고 연기한다. 이유는 per-tick 경로가 아니라 저장/내보내기 배치 경로이며(`ui/main_window_impl/persistence_tools.py:61` 1곳 호출), 전체 리스트 FFI 교차 비용이 크기 때문이다.
- DB FTS 트리거/리빌드, HWPX XML escape/zip, `reconcile_live_capture`는 대상이 아니다 (배치/I-O 혼합 또는 제자리 변이).

## 2. 파일별 포트 목록

### P0 번들 (R1 + R2, 최우선)

#### `core/text_utils.py:36-44` — `clean_text`

- `Config.RE_ZERO_WIDTH.sub('', text)` + `Config.RE_MULTI_SPACE.sub(' ', text)` + `strip()`.
- Rust 주의: `RE_ZERO_WIDTH = [\u200b\u200c\u200d\ufeff]` (`core/config_impl/app_config.py:367`), `RE_MULTI_SPACE = \s+` (`:368`). Python `\s`는 `[ \t\n\r\f\v]` + 유니코드 공백이며 `str.strip()`도 같은 클래스다. Rust에서는 `char::is_whitespace` + U+FEFF를 양 끝에서 제거해야 한다 (`strip_subtitle_whitespace` `:17-33` 규칙과 동일 집합).

#### `core/text_utils.py:46-54` — `clean_text_display`

- zero-width 제거 + `strip()`만 한다. 공백은 유지한다.

#### `core/text_utils.py:56-68` — `flatten_subtitle_text`

- `clean_text_display` → `\r\n`/`\r` → `\n` 정규화 → 행별 `RE_MULTI_SPACE → ' '` + `strip()` → 빈 행 제거 후 `" ".join` → 최종 `RE_MULTI_SPACE → ' '` + `strip()`.
- Rust 주의: 줄 분할은 `\n` 기준이며, 각 행의 내부 공백 압축 순서를 그대로 유지해야 한다.

#### `core/text_utils.py:70-74` — `normalize_subtitle_text`

- `RE_MULTI_SPACE → ' '` + `strip()`.

#### `core/text_utils.py:76-81` — `compact_subtitle_text`

- `RE_ZERO_WIDTH → ''` + `RE_MULTI_SPACE → ''` + `strip()`. 호출 최다 함수이며 CodeGraph 직접 조회 기준 런타임 37곳 + 테스트 22곳이다.

#### `core/text_utils.py:142-157` — `slice_from_compact_index`

- compact 인덱스(공백 제거 기준)부터 원문 슬라이스 반환. zero-width 제거 후 `ch.isspace()` 기준으로 센다.
- Rust 주의: 반드시 유니코드 스칼라(`.chars()`) 기준으로 센다. 바이트 인덱스나 UTF-16 단위로 자르면 한글이 깨진다.

#### `core/text_utils.py:159-174` — `find_compact_suffix_prefix_overlap`

- R4지만 R2에 포함. `max_overlap` 기본값 `Config.MAX_WORD_DIFF_OVERLAP = 200` (`core/config_impl/app_config.py:115`). `max_possible`부터 `min_overlap`까지 하향 `endswith` 루프.

#### `core/text_utils.py:267-275` — `find_list_overlap`

- R4지만 R2에 포함. 단어 리스트 suffix/prefix 겹침 길이.

#### `core/text_utils.py:277-304` — `_find_match_with_window`

- R4지만 R2에 포함. `window_size=20`, stride 3, 뒤에서 최대 200자까지 탐색, 윈도우 10자 미만이면 중단, `rfind` 매칭 시 `pos + len(window)` 반환, 실패 시 `-1`.

#### `core/text_utils.py:306-419` — `get_word_diff`

- 8단계 폴백 전체를 한 번에 이식한다: 빈 입력 처리 → `clean_text_display` 양쪽 정규화 → `is_redundant_text` → `startswith` → `in/rfind` → 단어 분할 + `find_list_overlap` → compact `rfind` → suffix 루프(길이 100→10, `compact.py:385` 하한 10) → `find_compact_suffix_prefix_overlap(min_overlap=10)` → `_find_match_with_window(window_size=20)` → 전체 반환.
- 호출: `ui/main_window_impl/pipeline_stream.py:569`, `ui/main_window_impl/view_render.py:518`.
- Rust 주의: `is_redundant_text` (`:176-194`), `compact_subtitle_text`, `slice_from_compact_index`를 같은 크레이트 내부 함수로 두고 호출 순서를 바꾸지 않는다. `strip()`은 Python 의미의 유니코드 strip이어야 한다.

### P1 (R3, 다음 순위)

#### `core/subtitle_pipeline_impl/incremental.py:35-102` — `extract_incremental_text_from_history`

- `_normalize_runtime_text` (`core/subtitle_pipeline_impl/history.py:127-133`: `auto_clean_newlines` 설정이면 `flatten_subtitle_text`, 아니면 `clean_text_display`) → 양쪽 `compact_subtitle_text` → `empty` / `no_history` / `identical_history` / `contained_in_history` (`RECENT_DUPLICATE_MIN_LENGTH=8` 이상이고 `raw_compact in compact_history`) → suffix 분기(`SUFFIX_LENGTH=50`, `first_pos`/`last_pos`, `LARGE_APPEND_MIN=200`, `predicted_append > max(200, len/3)`이면 ambiguous) → history `rfind` 분기(`MIN_COMPACT_ANCHOR=10`) → overlap 분기 → `full`.
- 상수 출처: `core/subtitle_pipeline_impl/types.py:12-18`, `CONFIRMED_COMPACT_MAX_LEN=50000` / `RECENT_HISTORY_COMPACT_LENGTH=5000` (`core/config_impl/app_config.py:331-335`).

#### `core/subtitle_pipeline_impl/incremental.py:24-33` — `find_compact_suffix_prefix_overlap` (incremental 전용)

- R4지만 R3에 포함. `text_utils` 버전과 시그니처가 다르다 (`min_overlap=MIN_COMPACT_ANCHOR`, 상한 없음). 별도 함수로 유지하고 합치지 않는다.

#### `core/subtitle_pipeline_impl/incremental.py:21-22` — `_slice_from_compact_index`

- `utils.slice_from_compact_index` + `utils.clean_text_display` 래퍼. 같은 크레이트에 포함.

#### `core/subtitle_pipeline_impl/incremental.py:104-122` — `extract_incremental_text_with_recent_history`

- recent compact와 full compact가 다를 때만 recent로 먼저 시도하고, matched/duplicate면 recent 결과를 반환한다. R3 포트에 포함한다.

#### `core/subtitle_pipeline_impl/history.py:127-133` — `_normalize_runtime_text`

- R3의 입력 정규화이므로 동작을 고정한다. Rust로 옮기지 않고 Python에 두되, Rust 크레이트가 `flatten`/`clean_display`를 이미 포함하므로 의미가 어긋나지 않게 한다.

### 포함하되 별도 포트로 분리하지 않는 것 (R4)

- 위 P0/P1에 열거된 overlap 헬퍼 전체가 R4다. 단독 `fast-anything port`를 따지 않는다.

### 연기 (R5, 이번 계획 제외)

- `core/reflow.py:54-103` `_split_embedded_timestamps` (`_TIMESTAMP_PATTERN`, `datetime.strptime("%H:%M:%S")`, `_clone_entry`).
- `core/reflow.py:106-126` `_split_sentences`, `:129-150` `_split_entry_by_sentences`, `:153-159` `_expand_entries`, `:162-167` `_can_merge_entries`, `:169-208` `reflow_subtitles`.
- 연기 이유: per-tick이 아니라 저장/내보내기 배치 경로이며, `SubtitleEntry` 그래프 전체를 FFI로 넘기는 교차 비용이 크다. 2000 entries 30.5ms는 일회성 비용이다.

## 3. fast-anything 명령

대표 workload는 합성 타이밍 스크립트 또는 실제 캡처 루틴이다. 테스트 스위트로 scan하지 않는다.

```powershell
fast-anything scan -- python scripts/measure_pipeline_timing.py
fast-anything port <id>
cargo check
fast-anything verify <id>
fast-anything enable <id>
fast-anything bench
fast-anything report
```

절차 규칙:

1. `scan`에서 2% 룰을 적용한다. 2% 미만 함수는 포트하지 않는다.
2. `port <id>`는 실호출 최대 500개를 `.fast/ports/<id>/`에 기록하고 `TASK.md`가 편집 파일을 지정한다. `TASK.md`를 끝까지 읽고 지정된 파일(`src/lib.rs` 또는 언어별 `src/port.rs`)만 편집한다. 원본 Python 함수는 편집하지 않는다. 스왑은 모듈에 추가되는 블록이 담당한다.
3. Rust 작성 시 함수명·모듈명을 유지하고, 유니코드 코드 포인트(`.chars()`), 정수 범위, float 연산 순서, 에러 케이스를 보존한다. ASCII fast path와 `with_capacity`를 사용한다. `cargo check`는 해당 크레이트에서 실행한다.
4. `verify` 전수 replay를 통과하기 전에는 `enable`하지 않는다. 기록된 호출을 편집하지 않는다.
5. P0 번들(R1+R2)을 먼저 `port → verify → enable → bench`까지 끝낸 뒤 P1(R3)을 시작한다. R4 단독 포트는 만들지 않는다.

민감 데이터 주의: workload에 실제 자막 전문이 들어가면 기록에 남는다. 대표 workload는 합성값 또는 비식별화된 값을 사용한다.

## 4. 수락 기준 (Acceptance)

- `fast-anything verify <id>`가 P0 번들과 P1 각각 전수 replay를 통과한다. 실패한 호출이 있으면 수정 후 다시 `verify`하고, 기록을 손대지 않는다.
- `fast-anything bench` + `fast-anything report`로 end-to-end와 per-call 수치를 기록한다.
- Python 테스트가 통과한다:

```powershell
python -m pytest tests/test_core_algorithm.py -q
python -m pytest tests/test_subtitle_pipeline_v2.py tests/test_reflow.py tests/test_subtitle_text_gate.py -q
python scripts/measure_pipeline_timing.py --check
```

- `tests/test_core_algorithm.py`는 기존 기준 9 passed다. 회귀가 있으면 Rust 코드가 틀린 것으로 보고 Python 테스트를 고치지 않는다.
- `measure_pipeline_timing.py --check`는 첫 commit 2200ms 이내와 reset 경계 보존을 검사한다.

## 5. exe 통합 설계 (PyInstaller)

- 전제: `fast-anything enable`은 원본 모듈에 스왑 블록을 추가한다. frozen exe에서도 그 블록이 동일하게 동작해야 하며, `.pyd`가 없으면 순수 Python으로 폴백해야 한다.
- `subtitle_extractor.spec` 변경안:
  - P0 번들의 빌드 산출물(`.pyd`)을 `Analysis.binaries`에 추가한다. 예: `(.fast 출力的 .pyd 경로, '.')` 형태의 튜플을 `binaries=[...]`에 넣는다.
  - 스왑 블록이 동적 import를 하면 해당 모듈명을 `HIDDEN_IMPORTS`에 추가한다 (`core.text_utils`, `core.subtitle_pipeline_impl.incremental`는 이미 있음. 새로 생기는 Rust 모듈명이 있으면 추가).
  - `datas`는 추가하지 않는다 (`README.md`, `assets/icon.ico`, `assets/hwpx` 외 불필요).
  - UPX 제외 목록(`_UPX_EXCLUDE`)에 Rust `.pyd` basename을 추가한다. `cryptography._rust.pyd` 선례와 같은 이유(압축 시 로더 문제 위험, frozen 서명 검증 경로 보호)다.
  - 기존 `python3t.dll` 교체 로직과 `_FOREIGN_FT_RUNTIME` 정리는 그대로 둔다. Rust `.pyd` 추가가 그 로직과 충돌하지 않게 `a.binaries` 필터 뒤에 추가한다.
- 폴백 설계:
  - 스왑 블록은 `try: import <rust_ext> except ImportError: <rust_ext> = None` 형태이며, 확장 로드 실패 시 순수 Python 원본 함수를 그대로 호출한다.
  - frozen exe에서 `.pyd`가 누락돼도 `--smoke`, `--smoke-storage-preflight`, `--smoke-instantiate-window`가 죽지 않아야 한다.
  - 단일 실행 비활성화는 `FAST_ANYTHING_DISABLE=1` 환경변수로 확인한다.
- 검증:
  - `pyinstaller --clean subtitle_extractor.spec` 빌드 후 dist exe에서 `scripts/measure_pipeline_timing.py --check`에 대응하는 smoke (`--smoke`)를 실행한다.
  - `.pyd` 포함 빌드와 `.pyd` 제거 빌드(폴백 경로) 두 가지를 각각 smoke한다.

## 6. 실행 결과 (2026-12-02, 모두 완료)

- 3개 포트 모두 verify 통과 후 enable됨: `fast-anything status`에서 전부 on (Rust).
  - `get_word_diff` 700/700, per-call 38818ns → 10717ns (3.62x)
  - `flatten_subtitle_text` 664/664, per-call 28376ns → 5431ns (5.22x)
  - `extract_incremental_text_from_history` 671/671, per-call 687.6us → 58.5us (12x)
- bench: tu 워크로드 end-to-end 1.2x (141ms → 125ms, 노이즈 경계), R3 워크로드 5.3x (1.92s → 344ms).
- `fast-anything report` 재생성됨 (`.fast/report.md`, `.fast/report.svg`).
- spec: `.pyd` 3개를 `Analysis.binaries`에 목적 경로 `.fast/lib/<name>`으로 추가. frozen(`_MEIPASS`)과 개발 트리 모두 스왑 블록의 `../.fast/lib` 계산과 일치한다. `PKG-00.toc`에서 수집 확인. `_UPX_EXCLUDE`에 3개 basename 추가. `HIDDEN_IMPORTS`는 변경 없음(이미 포함).
- 빌드: `pyinstaller --clean subtitle_extractor.spec` 성공, dist `v16.14.18.exe`. exe 안에 `.pyd` 3개 포함 확인.
- frozen smoke: `--smoke`가 Rust 모드와 `FAST_ANYTHING_DISABLE=1` 폴백 모드 모두에서 `ok=true`, exit 0.
- pyright: 스왑 블록에 줄 단위 `# pyright: ignore[reportMissingImports/reportRedeclaration]` 추가. 파일 단위 지시문은 정책상 금지라 사용하지 않음. workspace 0 errors 게이트 통과.
- 테스트: `test_core_algorithm` 9 passed, `test_subtitle_pipeline_v2`/`test_reflow`/`test_reflow_regression`/`test_subtitle_text_gate` 17 passed, `measure_pipeline_timing.py --check` problems 없음, pyright 회귀 테스트 통과.
- 벤치 헬퍼(`tu_workload_scan.py`, `r3_scan_main.py`, `scripts/r3_workload.py`)는 저장소에 함께 커밋한다. 향후 bench 재실행에 필요하므로 삭제하지 않는다.

## 7. 릴리즈 (v16.14.19)

- 버전은 `README.md` 첫 줄(`Config.VERSION`)에서 읽는다. `v16.14.19` 태그가 `main`에 있어야 릴리즈 워크플로가 돈다.
- 릴리즈 빌드는 깨끗한 체크아웃에서 돌아가므로 `.pyd` 3개가 git에 있어야 한다. `.fast/.gitignore`의 `!lib/fa_core_*.pyd` 예외가 이를 보장한다. recordings(`*.jsonl`)와 `target/`은 제외한다.
- 출하용 `.pyd`는 반드시 휴대용 빌드여야 한다. 포트 생성 시 들어가는 `.cargo/config.toml`의 `target-cpu=native`를 제거하지 않으면 로컬 CPU 전용 명령어가 들어가 다른 머신에서 `0xc000001d`로 죽는다(CI windows-3.10에서 확인). `verify`로 재빌드하면 portable `.pyd`가 나온다.
- CI 순서: `pyright` 0 errors → `pytest` 전체 → `pyinstaller --clean` → frozen smoke(`rust_ports` 포함) → GitHub Release(exe + latest.json) → `updates/latest.json`을 main에 발행.
- smoke의 `rust_ports`가 전부 true여야 Rust 포함 릴리즈로 확정한다. 하나라도 false면 릴리즈를 중단하고 `.pyd` 수집(spec 목적 경로)과 swap 블록을 먼저 점검한다.
