# -*- coding: utf-8 -*-
"""Representative text_utils workload for fast-anything scan/port.

Simulates a live-caption stream: growing/overlapping Korean subtitle raws
fed through the R1+R2 bundle (compact/normalize/flatten + get_word_diff +
overlap helpers), as the capture pipeline does on every poll tick.
"""
import sys
from pathlib import Path

REPO_ROOT = Path(r"D:\twbeatles-repos\korea-assembly-cc")
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.text_utils import (
    _find_match_with_window,
    compact_subtitle_text,
    find_compact_suffix_prefix_overlap,
    find_list_overlap,
    flatten_subtitle_text,
    get_word_diff,
    normalize_subtitle_text,
    slice_from_compact_index,
)

BASE_SENTENCES = [
    "존경하는 위원장님과 선배 동료 위원 여러분",
    "오늘 상정된 법률안에 대해 질의를 시작하겠습니다",
    "정부 측의 입장이 계속 바뀌고 있는데 명확히 밝혀주시기 바랍니다",
    "인수가 정당하다는 입장을 계속 얘기하는데 그러다 보니까",
    "다음은 김철수 위원님 질의하시겠습니다",
    "속기록을 확인한 결과 앞부분 발언과 뒤부분 발언이 일치합니다",
    "예산안 심사와 관련하여 추가 자료 제출을 요청드립니다",
    "회의를 잠시 정회하였다가 오후에 속개하겠습니다",
]


def build_stream(rounds: int) -> list[str]:
    raws: list[str] = []
    acc: list[str] = []
    for i in range(rounds):
        acc.append(BASE_SENTENCES[i % len(BASE_SENTENCES)])
        # live tick: cumulative text with occasional whitespace wobble
        sep = "  " if i % 3 == 0 else " "
        raws.append(sep.join(acc[-6:]))
    return raws


def main() -> None:
    raws = build_stream(400)
    last = ""
    for raw in raws:
        c = compact_subtitle_text(raw)
        n = normalize_subtitle_text(raw)
        f = flatten_subtitle_text(raw.replace(" ", "\n"))
        d = get_word_diff(last, raw)
        lc = compact_subtitle_text(last)
        find_compact_suffix_prefix_overlap(lc, c)
        find_list_overlap(last.split(), raw.split())
        _find_match_with_window(lc, c)
        slice_from_compact_index(raw, 5)
        last = raw
    # keep results live so nothing is optimized away
    print(f"done compact_len={len(c)} norm_len={len(n)} flat_len={len(f)} delta={d!r}")


if __name__ == "__main__":
    main()
