# Port `core.subtitle_pipeline_impl.incremental.extract_incremental_text_from_history` to Rust

You're in a Rust crate fast-anything generated for this: `C:\Users\soulb\AppData\Local\Temp\kacc-r3-parallel5\.fast\ports\core.subtitle_pipeline_impl.incremental.extract_incremental_text_from_history`.
Write `extract_incremental_text_from_history` in `src/lib.rs` so it behaves **exactly** like the Python below, and runs fast.
Only edit files in this folder. Don't touch the Python project.

## The original (core/subtitle_pipeline_impl/incremental.py:35)

```python
def extract_incremental_text_from_history(
    raw_text: str,
    history_compact: str,
    settings: Optional[dict[str, Any]] = None,
) -> IncrementalExtractResult:
    normalized_raw = _normalize_runtime_text(raw_text, settings)
    raw_compact = utils.compact_subtitle_text(normalized_raw)
    compact_history = utils.compact_subtitle_text(history_compact)

    if not raw_compact:
        return IncrementalExtractResult("", False, True, False, "empty")

    if not compact_history:
        return IncrementalExtractResult(normalized_raw, False, False, False, "no_history")

    if raw_compact == compact_history:
        return IncrementalExtractResult("", True, True, False, "identical_history")

    if (
        len(raw_compact) >= RECENT_DUPLICATE_MIN_LENGTH
        and raw_compact in compact_history
    ):
        return IncrementalExtractResult("", False, True, False, "contained_in_history")

    suffix = compact_history[-SUFFIX_LENGTH:]
    if suffix:
        first_pos = raw_compact.find(suffix)
        last_pos = raw_compact.rfind(suffix)
        if last_pos >= 0:
            compact_start = last_pos + len(suffix)
            text = _slice_from_compact_index(normalized_raw, compact_start)
            predicted_append = max(0, len(raw_compact) - compact_start)
            return IncrementalExtractResult(
                text,
                True,
                not bool(text),
                (
                    first_pos != last_pos
                    and predicted_append > max(LARGE_APPEND_MIN, len(raw_compact) // 3)
                ),
                "suffix" if text else "suffix_duplicate",
            )

    if len(compact_history) >= MIN_COMPACT_ANCHOR:
        history_pos = raw_compact.rfind(compact_history)
        if history_pos >= 0:
            compact_start = history_pos + len(compact_history)
            text = _slice_from_compact_index(normalized_raw, compact_start)
            return IncrementalExtractResult(
                text,
                True,
                not bool(text),
                False,
                "history" if text else "history_duplicate",
            )

    overlap = find_compact_suffix_prefix_overlap(compact_history, raw_compact)
    if overlap > 0:
        text = _slice_from_compact_index(normalized_raw, overlap)
        return IncrementalExtractResult(
            text,
            True,
            not bool(text),
            False,
            "overlap" if text else "overlap_duplicate",
        )

    return IncrementalExtractResult(normalized_raw, False, False, False, "full")
```

## Helpers it calls

Port these as private Rust functions in the same crate (they stay in Python for everyone else).

```python
def _slice_from_compact_index(text: str, compact_index: int) -> str:
    return utils.clean_text_display(utils.slice_from_compact_index(text, compact_index))
```

```python
def find_compact_suffix_prefix_overlap(
    history_compact: str,
    raw_compact: str,
    min_overlap: int = MIN_COMPACT_ANCHOR,
) -> int:
    max_overlap = min(len(history_compact), len(raw_compact))
    for length in range(max_overlap, min_overlap - 1, -1):
        if history_compact[-length:] == raw_compact[:length]:
            return length
    return 0
```

## Real calls

fast-anything recorded 400 real calls (out of 2,100 while the app ran). A few:

```
extract_incremental_text_from_history("위원장님 질의 순서를 진행하겠습니다 다음 안건을 상정합니다 위원장님 질의 순서를 진행하겠습니다 다음 안건을 상정합니다 위원장님…  ->  IncrementalExtractResult(text="추가 발언 0", matched=True, dupl…
extract_incremental_text_from_history("위원장님 질의 순서를 진행하겠습니다 다음 안건을 상정합니다 위원장님 질의 순서를 진행하겠습니다 다음 안건을 상정합니다 위원장님…  ->  IncrementalExtractResult(text="추가 발언 0", matched=True, dupl…
extract_incremental_text_from_history("", "위원장님 질의 순서를 진행하겠습니다 다음 안건을 상정합니다 위원장님 질의 순서를 진행하겠습니다 다음 안건을 상정합니다 …  ->  IncrementalExtractResult(text="", matched=False, duplicate=…
extract_incremental_text_from_history("", "위원장님 질의 순서를 진행하겠습니다 다음 안건을 상정합니다 위원장님 질의 순서를 진행하겠습니다 다음 안건을 상정합니다 …  ->  IncrementalExtractResult(text="", matched=False, duplicate=…
extract_incremental_text_from_history("위원장님 질의 순서를 진행하겠습니다 다음 안건을 상정합니다 위원장님 질의 순서를 진행하겠습니다 다음 안건을 상정합니다 위원장님…  ->  IncrementalExtractResult(text="위원장님 질의 순서를 진행하겠습니다 다음 안건을 상…
extract_incremental_text_from_history("", "위원장님 질의 순서를 진행하겠습니다 다음 안건을 상정합니다 위원장님 질의 순서를 진행하겠습니다 다음 안건을 상정합니다 …  ->  IncrementalExtractResult(text="", matched=False, duplicate=…
extract_incremental_text_from_history("위원장님 질의 순서를 진행하겠습니다 다음 안건을 상정합니다 위원장님 질의 순서를 진행하겠습니다 다음 안건을 상정합니다 위원장님…  ->  IncrementalExtractResult(text="추가 발언 137 추가 발언 137", matche…
extract_incremental_text_from_history("위원장님 질의 순서를 진행하겠습니다 다음 안건을 상정합니다 위원장님 질의 순서를 진행하겠습니다 다음 안건을 상정합니다 위원장님…  ->  IncrementalExtractResult(text="추가 발언 1 추가 발언 1", matched=Tr…
```

100 more recorded calls are held out: verify checks them too and reports a mismatch there without the values.

## Rules

- Same result for every input, edge cases included: empty input, zero, negatives, NaN and infinity, non-ASCII text, very long input. verify tests these too.
- Python `str` indexes by Unicode code point: use `.chars()` (or bytes only after checking `is_ascii()`).
- Python ints don't overflow. `i64` is fine unless the recorded values are bigger.
- Floats must match within 1e-9 of their size (or of the largest value in the same list), and zeros keep their sign: -0.0 is not 0.0. Keep the same order of float operations.
- `.sum()` of an empty float iterator is -0.0 in Rust: start float sums with `fold(0.0, |a, x| a + x)`.
- Where Python raises, raise too (`PyValueError::new_err(...)`, `PyKeyError`, ...).
- Make it fast: no needless allocation or cloning, borrow inputs, `with_capacity`, fast paths for common cases.
- std only, unless a crate clearly pays off. Keep the function and module names as they are.
- Note: calls _slice_from_compact_index, find_compact_suffix_prefix_overlap, they get ported together with it.

## Check

Run `cargo check` here. Then fast-anything builds the crate in release mode and replays all 500 recorded calls against it
(`fast-anything verify core.subtitle_pipeline_impl.incremental.extract_incremental_text_from_history`).
