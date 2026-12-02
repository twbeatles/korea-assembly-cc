# Port `core.text_utils.get_word_diff` to Rust

You're in a Rust crate fast-anything generated for this: `D:\twbeatles-repos\korea-assembly-cc\.fast\ports\core.text_utils.get_word_diff`.
Write `get_word_diff` in `src/lib.rs` so it behaves **exactly** like the Python below, and runs fast.
Only edit files in this folder. Don't touch the Python project.

## The original (core/text_utils.py:306)

```python
def get_word_diff(last_text: str, new_text: str) -> str:
    """
    이전 텍스트(last_text)와 새 텍스트(new_text)를 '단어 단위'로 비교하여
    새롭게 추가된 부분만 반환한다.
    
    웹페이지에서 자막이 누적/반복되는 경우를 처리:
    1) 단순 startswith 비교
    2) last_text가 new_text 내에 포함된 경우 rfind로 마지막 위치 감지
    3) 단어 단위 overlap 비교 (띄어쓰기 변화 대응)
    4) compact 기반 rfind 매칭 (공백 무시)
    5) 슬라이딩 윈도우 감지 (앞부분 탈락 케이스)
    6) 완전히 새로운 문장이면 전체 반환
    """
    if not last_text:
        return new_text
    if not new_text:
        return ""
        
    last_text = clean_text_display(last_text)
    new_text = clean_text_display(new_text)

    # 1. 완전 중복 또는 포함 관계면 빈 문자열 (Flicker 방지)
    if is_redundant_text(new_text, last_text):
        return ""

    # 2. 단순 텍스트 확장 (가장 빠름)
    if new_text.startswith(last_text):
        return new_text[len(last_text):].strip()

    # 3. [NEW] last_text가 new_text 내에 포함된 경우 - rfind로 마지막 위치 찾기
    # 웹에서 누적된 텍스트에서 last_text 이후의 새 내용만 추출
    # 예: last="A B C", new="X A B C D E" -> delta="D E"
    if last_text in new_text:
        last_pos = new_text.rfind(last_text)
        if last_pos >= 0:
            delta = new_text[last_pos + len(last_text):].strip()
            if delta:
                return delta
            # last_text가 new_text의 끝부분이면 새 내용 없음
            return ""

    # 4. 단어 단위 분석
    # 공백 기준으로 단어 분리
    last_words = last_text.split()
    new_words = new_text.split()
    
    # 겹치는 부분 찾기
    overlap_count = find_list_overlap(last_words, new_words)
    
    if overlap_count > 0:
        # 겹치는 단어 이후의 단어들만 추출
        added_words = new_words[overlap_count:]
        if added_words:
            return " ".join(added_words)
        else:
            return ""

    # 5. [NEW] compact 기반 rfind 매칭 - 공백 무시하고 포함 관계 감지
    # 예: last="A B C", new="X A  B  C D E" (공백 다름) -> delta="D E"
    last_compact = compact_subtitle_text(last_text)
    new_compact = compact_subtitle_text(new_text)
    
    if last_compact and new_compact and last_compact in new_compact:
        # compact 기준으로 마지막 위치 찾기
        compact_pos = new_compact.rfind(last_compact)
        if compact_pos >= 0:
            # compact 인덱스 이후의 원문 텍스트 추출
            delta = slice_from_compact_index(new_text, compact_pos + len(last_compact))
            if delta:
                return delta.strip()
            return ""
    
    # 6. [NEW] suffix 기반 매칭 - AI 자막 인식으로 텍스트가 약간씩 달라지는 경우
    # last_compact의 끝부분이 new_compact에 포함되면 그 이후만 반환
    # 예: last="...인수가 정당하다는 입장을 계속 얘기하는데"
    #     new="...인수가 정당하다는 그런 입장을 계속 얘기하는데 그러다 보니까"
    # -> 공통 suffix "입장을계속얘기하는데" 이후 "그러다 보니까"만 반환
    if last_compact and new_compact and len(last_compact) >= 10:
        # last_compact의 suffix를 new_compact에서 찾기 (최소 10자~최대 100자)
        for suffix_len in range(min(100, len(last_compact)), 9, -1):
            suffix = last_compact[-suffix_len:]
            pos = new_compact.rfind(suffix)
            if pos >= 0:
                # suffix 이후의 텍스트 추출
                delta = slice_from_compact_index(new_text, pos + suffix_len)
                if delta:
                    return delta.strip()
                return ""
    
    # 7. 슬라이딩 윈도우 감지 - 앞부분이 탈락하고 뒷부분이 유지되는 케이스
    # 예: last="A B C D", new="C D E F" -> delta="E F"
    overlap_len = find_compact_suffix_prefix_overlap(last_compact, new_compact, min_overlap=10)
    if overlap_len > 0:
        # 겹치는 부분 이후만 반환
        delta = slice_from_compact_index(new_text, overlap_len)
        return delta.strip() if delta else ""

    # 7. [NEW] 역방향 윈도우 매칭 (Reverse Window Matching)
    # 중간 내용이 수정되었거나(오타 등), 앞부분이 잘려나간 경우에도 대응
    # last_text의 끝부분 청크가 new_text 어딘가에 존재한다면, 그 이후가 새로운 내용임
    match_end_pos = _find_match_with_window(last_compact, new_compact, window_size=20)
    if match_end_pos != -1:
         # match_end_pos는 new_compact 기준 인덱스.
         # 원문 텍스트 슬라이싱 필요.
         delta = slice_from_compact_index(new_text, match_end_pos)
         # 만약 delta가 너무 짧으면(예: 점 하나), 무의미한 변경일 수 있음
         # 하지만 여기서는 일단 반환하고 상위 로직에서 판단하게 함
         if delta:
             return delta.strip()
         return ""

    # 8. 겹침 없음 -> 새 문장일 가능성 높음

    return new_text
```

## Helpers it calls

Port these as private Rust functions in the same crate (they stay in Python for everyone else).

```python
def _find_match_with_window(last_compact: str, new_compact: str, window_size: int = 20) -> int:
    """
    last_compact의 끝에서부터 윈도우 단위로 끊어 new_compact에서 검색
    
    Returns:
        int: new_compact 내에서 매칭된 부분의 끝 인덱스 (매칭 실패 시 -1)
    """
    if not last_compact or not new_compact:
        return -1
        
    n = len(last_compact)
    # 뒤에서부터 검색 (stride 3 - 촘촘하게 검색하여 정확도 향상)
    # 너무 많이 검색하면 성능 저하되므로 최대 200자까지만 뒤로 탐색
    limit = max(0, n - 200)
    
    for i in range(n, limit, -3):
        start = max(0, i - window_size)
        window = last_compact[start:i]
        
        if len(window) < 10: # 윈도우가 너무 작으면 오탐 가능성 높음
            break
            
        pos = new_compact.rfind(window)
        if pos != -1:
            # 매칭 성공! 해당 윈도우의 끝 위치 반환
            return pos + len(window)
            
    return -1
```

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

```python
def compact_subtitle_text(text: str) -> str:
    """겹침/중복 판별용 정규화 (공백 제거 + zero-width 제거)"""
    if not text:
        return ""
    text = Config.RE_ZERO_WIDTH.sub('', text)
    return Config.RE_MULTI_SPACE.sub('', text).strip()
```

```python
def find_compact_suffix_prefix_overlap(
    last_compact: str,
    text_compact: str,
    min_overlap: int = 10,
    max_overlap: int | None = None,
) -> int:
    """last_compact의 suffix와 text_compact의 prefix가 겹치는 최대 길이(공백 무시)를 반환"""
    if max_overlap is None:
        max_overlap = Config.MAX_WORD_DIFF_OVERLAP  # 성능 최적화 (#1)
    if not last_compact or not text_compact:
        return 0
    max_possible = min(len(last_compact), len(text_compact), max_overlap)
    for overlap_len in range(max_possible, min_overlap - 1, -1):
        if last_compact.endswith(text_compact[:overlap_len]):
            return overlap_len
    return 0
```

```python
def find_list_overlap(existing: list[str], new_items: list[str]) -> int:
    """기존 리스트의 끝부분과 새 리스트의 앞부분이 겹치는 길이를 반환"""
    if not existing or not new_items:
        return 0
    max_check = min(len(existing), len(new_items))
    for i in range(max_check, 0, -1):
        if existing[-i:] == new_items[:i]:
            return i
    return 0
```

```python
def is_redundant_text(candidate: str, last_text: str) -> bool:
    """이미 확정된 자막과 중복/포함 관계인지 판단"""
    cand_norm = normalize_subtitle_text(candidate)
    last_norm = normalize_subtitle_text(last_text)
    if not cand_norm or not last_norm:
        return False
    if cand_norm == last_norm:
        return True
    if len(cand_norm) <= len(last_norm) and cand_norm in last_norm:
        return True

    # 공백 차이(예: "국 장" vs "국장")로 인해 중복/포함 판단이 실패하는 케이스 보완
    cand_compact = compact_subtitle_text(candidate)
    last_compact = compact_subtitle_text(last_text)
    if cand_compact and last_compact:
        if cand_compact == last_compact:
            return True
        return len(cand_compact) <= len(last_compact) and cand_compact in last_compact
    return False
```

```python
def slice_from_compact_index(text: str, compact_index: int) -> str:
    """compact 인덱스(공백 제거 기준) 위치부터 원문 슬라이스를 반환"""
    if not text:
        return ""
    if compact_index <= 0:
        return text

    text = Config.RE_ZERO_WIDTH.sub('', text)
    count = 0
    for i, ch in enumerate(text):
        if ch.isspace():
            continue
        if count >= compact_index:
            return text[i:]
        count += 1
    return ""
```

## Real calls

fast-anything recorded 320 real calls (out of 400 while the app ran). A few:

```
get_word_diff("", "존경하는 위원장님과 선배 동료 위원 여러분")  ->  "존경하는 위원장님과 선배 동료 위원 여러분"
get_word_diff("존경하는 위원장님과 선배 동료 위원 여러분", "존경하는 위원장님과 선배 동료 위원 여러분 오늘 상정된 법률안에 대해 질의를 시작하겠습니다")  ->  "오늘 상정된 법률안에 대해 질의를 시작하겠습니다"
get_word_diff("존경하는 위원장님과 선배 동료 위원 여러분 오늘 상정된 법률안에 대해 질의를 시작하겠습니다", "존경하는 위원장님과 선배 동료 위원 여러분 오늘 상정된 법률안에 대해 질…  ->  "정부 측의 입장이 계속 바뀌고 있는데 명확히 밝혀주시기 바랍니다"
get_word_diff("존경하는 위원장님과 선배 동료 위원 여러분 오늘 상정된 법률안에 대해 질의를 시작하겠습니다 정부 측의 입장이 계속 바뀌고 있는데 명확히 밝혀주시기 바랍니다", "존경하는…  ->  "인수가 정당하다는 입장을 계속 얘기하는데 그러다 보니까"
get_word_diff("존경하는 위원장님과 선배 동료 위원 여러분 오늘 상정된 법률안에 대해 질의를 시작하겠습니다 정부 측의 입장이 계속 바뀌고 있는데 명확히 밝혀주시기 바랍니다 인수가 정당하…  ->  "속기록을 확인한 결과 앞부분 발언과 뒤부분 발언이 일치합니다"
get_word_diff("존경하는 위원장님과 선배 동료 위원 여러분 오늘 상정된 법률안에 대해 질의를 시작하겠습니다 정부 측의 입장이 계속 바뀌고 있는데 명확히 밝혀주시기 바랍니다 인수가 정당하…  ->  "예산안 심사와 관련하여 추가 자료 제출을 요청드립니다"
get_word_diff("오늘 상정된 법률안에 대해 질의를 시작하겠습니다  정부 측의 입장이 계속 바뀌고 있는데 명확히 밝혀주시기 바랍니다  인수가 정당하다는 입장을 계속 얘기하는데 그러다 보니…  ->  "회의를 잠시 정회하였다가 오후에 속개하겠습니다"
get_word_diff("정부 측의 입장이 계속 바뀌고 있는데 명확히 밝혀주시기 바랍니다 인수가 정당하다는 입장을 계속 얘기하는데 그러다 보니까 다음은 김철수 위원님 질의하시겠습니다 속기록을 확…  ->  "존경하는 위원장님과 선배 동료 위원 여러분"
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
- Note: calls _find_match_with_window, clean_text_display, compact_subtitle_text, they get ported together with it.

## Check

Run `cargo check` here. Then fast-anything builds the crate in release mode and replays all 400 recorded calls against it
(`fast-anything verify core.text_utils.get_word_diff`).
