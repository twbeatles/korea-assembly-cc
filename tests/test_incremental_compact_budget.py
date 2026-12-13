# -*- coding: utf-8 -*-
"""P-1 회귀: 행 확정마다 50KB 히스토리를 반복 압축하지 않는다 (ISSUE-S01).

- `commit_live_row` 1회에 길이 40,000 이상인 `compact_subtitle_text` 호출은
  1회 이하여야 한다 (벽시계가 아닌 연산량 기준).
- `_histories_are_compact=True` 경로는 기본 경로와 바이트 단위로 같아야 한다.
"""

import random
from datetime import datetime
from typing import Any

from core import utils
from core.subtitle_pipeline import (
    commit_live_row,
    create_empty_capture_state,
)
from core.subtitle_pipeline_impl.incremental import (
    extract_incremental_text_with_recent_history,
)


def _build_large_state(n_entries: int = 60) -> Any:
    from datetime import timedelta

    from core.models import SubtitleEntry
    from core.subtitle_pipeline_impl.history import rebuild_confirmed_history

    state = create_empty_capture_state()
    base = datetime.now()
    state.entries = [
        SubtitleEntry(f"발언 {i} " + "가나" * 500, base + timedelta(seconds=10 * i))
        for i in range(n_entries)
    ]
    rebuild_confirmed_history(state, None)
    assert len(state.confirmed_compact) >= 40000, len(state.confirmed_compact)
    return state


def test_commit_live_row_large_compact_call_budget(monkeypatch: Any) -> None:
    state = _build_large_state()
    assert len(state.confirmed_compact) >= 40000

    real_compact = utils.compact_subtitle_text
    large_inputs: list[int] = []

    def counting(text: str) -> str:
        if len(text) >= 40000:
            large_inputs.append(len(text))
        return real_compact(text)

    monkeypatch.setattr(utils, "compact_subtitle_text", counting)

    tail_text = state.entries[-1].text
    row_text = tail_text + " 새로운 추가 발언입니다"
    result = commit_live_row(state, row_text, row_text, datetime.now(), None)

    assert len(large_inputs) <= 1, large_inputs
    assert result.appended_entry is not None or result.updated_entry is not None
    done = result.appended_entry or result.updated_entry
    assert done is not None and "새로운추가발언입니다" in done.compact_text


def test_precompacted_histories_match_default_path() -> None:
    rng = random.Random(20261213)
    alphabet = "가나힣abcXYZ0129 ,.\t\n\x1c\x85 　​"
    settings_choices: list[Any] = [None, {"auto_clean_newlines": True}]
    for _ in range(2000):
        raw = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 300)))
        hist = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 600)))
        recent = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 120)))
        settings = settings_choices[rng.randrange(2)]

        default = extract_incremental_text_with_recent_history(
            raw, hist, recent, settings
        )
        fast = extract_incremental_text_with_recent_history(
            raw,
            utils.compact_subtitle_text(hist),
            utils.compact_subtitle_text(recent),
            settings,
            _histories_are_compact=True,
        )
        assert (
            fast.text,
            fast.matched,
            fast.duplicate,
            fast.ambiguous,
            fast.reason,
        ) == (
            default.text,
            default.matched,
            default.duplicate,
            default.ambiguous,
            default.reason,
        )
