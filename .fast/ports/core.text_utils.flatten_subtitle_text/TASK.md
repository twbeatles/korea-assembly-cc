# Port `core.text_utils.flatten_subtitle_text` to Rust

You're in a Rust crate fast-anything generated for this: `D:\twbeatles-repos\korea-assembly-cc\.fast\ports\core.text_utils.flatten_subtitle_text`.
Write `flatten_subtitle_text` in `src/lib.rs` so it behaves **exactly** like the Python below, and runs fast.
Only edit files in this folder. Don't touch the Python project.

## The original (core/text_utils.py:56)

```python
def flatten_subtitle_text(text: str) -> str:
    """줄바꿈/빈 줄을 내용 손실 없이 한 줄 텍스트로 평탄화한다."""
    cleaned = clean_text_display(text)
    if not cleaned:
        return ""

    normalized = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    parts = [
        Config.RE_MULTI_SPACE.sub(" ", line).strip()
        for line in normalized.split("\n")
    ]
    flattened = " ".join(part for part in parts if part)
    return Config.RE_MULTI_SPACE.sub(" ", flattened).strip()
```

## Helpers it calls

Port these as private Rust functions in the same crate (they stay in Python for everyone else).

```python
def clean_text_display(text: str) -> str:
    """표시/저장용 텍스트 정리 (공백 유지).

    `2026년` 같은 본문 연도 표현은 지우지 않는다 (Chrome 확장 cleanDisplayText 정합).
    """
    if not text:
        return ""
    text = Config.RE_ZERO_WIDTH.sub('', text)
    return text.strip()
```

## Real calls

fast-anything recorded 320 real calls (out of 400 while the app ran). A few:

```
flatten_subtitle_text("존경하는\n위원장님과\n선배\n동료\n위원\n여러분")  ->  "존경하는 위원장님과 선배 동료 위원 여러분"
flatten_subtitle_text("존경하는\n위원장님과\n선배\n동료\n위원\n여러분\n오늘\n상정된\n법률안에\n대해\n질의를\n시작하겠습니다")  ->  "존경하는 위원장님과 선배 동료 위원 여러분 오늘 상정된 법률안에 대해 질의를 시작하겠습니다"
flatten_subtitle_text("존경하는\n위원장님과\n선배\n동료\n위원\n여러분\n오늘\n상정된\n법률안에\n대해\n질의를\n시작하겠습니다\n정부\n측의\n입장이\n계속\n바뀌고\n있…  ->  "존경하는 위원장님과 선배 동료 위원 여러분 오늘 상정된 법률안에 대해 질의를 시작하겠습니다 정부 측의 입…
flatten_subtitle_text("존경하는\n위원장님과\n선배\n동료\n위원\n여러분\n\n오늘\n상정된\n법률안에\n대해\n질의를\n시작하겠습니다\n\n정부\n측의\n입장이\n계속\n바뀌…  ->  "존경하는 위원장님과 선배 동료 위원 여러분 오늘 상정된 법률안에 대해 질의를 시작하겠습니다 정부 측의 입…
flatten_subtitle_text("존경하는\n위원장님과\n선배\n동료\n위원\n여러분\n오늘\n상정된\n법률안에\n대해\n질의를\n시작하겠습니다\n정부\n측의\n입장이\n계속\n바뀌고\n있…  ->  "존경하는 위원장님과 선배 동료 위원 여러분 오늘 상정된 법률안에 대해 질의를 시작하겠습니다 정부 측의 입…
flatten_subtitle_text("오늘\n상정된\n법률안에\n대해\n질의를\n시작하겠습니다\n\n정부\n측의\n입장이\n계속\n바뀌고\n있는데\n명확히\n밝혀주시기\n바랍니다\n\n인수가\…  ->  "오늘 상정된 법률안에 대해 질의를 시작하겠습니다 정부 측의 입장이 계속 바뀌고 있는데 명확히 밝혀주시기 …
flatten_subtitle_text("정부\n측의\n입장이\n계속\n바뀌고\n있는데\n명확히\n밝혀주시기\n바랍니다\n인수가\n정당하다는\n입장을\n계속\n얘기하는데\n그러다\n보니까\n다음은…  ->  "정부 측의 입장이 계속 바뀌고 있는데 명확히 밝혀주시기 바랍니다 인수가 정당하다는 입장을 계속 얘기하는데…
flatten_subtitle_text("인수가\n정당하다는\n입장을\n계속\n얘기하는데\n그러다\n보니까\n다음은\n김철수\n위원님\n질의하시겠습니다\n속기록을\n확인한\n결과\n앞부분\n발언과…  ->  "인수가 정당하다는 입장을 계속 얘기하는데 그러다 보니까 다음은 김철수 위원님 질의하시겠습니다 속기록을 확…
```

80 more recorded calls are held out: verify checks them too and reports a mismatch there without the values.

## Rules

- Same result for every input, edge cases included: empty input, zero, negatives, NaN and infinity, non-ASCII text, very long input. verify tests these too.
- Python `str` indexes by Unicode code point: use `.chars()` (or bytes only after checking `is_ascii()`).
- Python ints don't overflow. `i64` is fine unless the recorded values are bigger.
- Floats must match within 1e-9 of their size (or of the largest value in the same list), and zeros keep their sign: -0.0 is not 0.0. Keep the same order of float operations.
- `.sum()` of an empty float iterator is -0.0 in Rust: start float sums with `fold(0.0, |a, x| a + x)`.
- Where Python raises, raise too (`PyValueError::new_err(...)`, `PyKeyError`, ...).
- Make it fast: no needless allocation or cloning, borrow inputs, `with_capacity`, fast paths for common cases.
- std only, unless a crate clearly pays off. Keep the function and module names as they are.
- Note: calls clean_text_display, they get ported together with it.

## Check

Run `cargo check` here. Then fast-anything builds the crate in release mode and replays all 400 recorded calls against it
(`fast-anything verify core.text_utils.flatten_subtitle_text`).
