# -*- coding: utf-8 -*-
"""P-2 회귀: `slice_from_compact_index` 하이브리드와 기존 루프의 동등성.

구현을 바꾸기 전 검증에서 무작위 30만 건 불일치 0건을 확인했다. 이 테스트는
기존 구현을 참조 복사본으로 두고 고정 시드 1만 건으로 동등성을 고정한다.
"""

import random
from typing import Any

from core.text_utils import slice_from_compact_index


def _reference_slice_from_compact_index(text: str, compact_index: int) -> str:
    """하이브리드 적용 전 기존 구현 (참조 복사본, 수정 금지)."""
    from core.config import Config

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


_ALPHABET = (
    "가나힣abcXYZ0129 ,.\t\n\r\x0b\x0c"
    "\x1c\x1d\x1e\x1f\x85 　 ​‌‍﻿"
)


def _random_text(rng: random.Random) -> str:
    roll = rng.random()
    if roll < 0.05:
        return ""
    if roll < 0.15:
        length = rng.randint(1, 8)
    elif roll < 0.9:
        length = rng.randint(1, 120)
    else:
        length = rng.randint(500, 2000)
    return "".join(rng.choice(_ALPHABET) for _ in range(length))


def test_slice_hybrid_matches_reference_fixed_seed() -> None:
    rng = random.Random(20261213)
    cases = 0
    for _ in range(10000):
        text = _random_text(rng)
        roll = rng.random()
        if roll < 0.6:
            # 끝 근처 (실제 증분 추출 분포)
            index = rng.randint(-2, 30)
            # 텍스트 길이 기반 상대 인덱스로도 변환한다.
            if rng.random() < 0.5:
                index = max(-2, len(text) - index)
        elif roll < 0.8:
            index = rng.randint(0, max(0, len(text)))
        else:
            # 범위 밖
            index = rng.choice([-100, -1, len(text) + 1, len(text) + 500])
        assert slice_from_compact_index(text, index) == (
            _reference_slice_from_compact_index(text, index)
        ), f"text={text!r} index={index}"
        cases += 1
    assert cases == 10000


def test_slice_hybrid_edge_cases() -> None:
    cases: list[Any] = [
        ("", 0, ""),
        ("", 5, ""),
        ("   ", 0, "   "),
        ("   ", 1, ""),
        ("가 나 다", 0, "가 나 다"),
        ("가 나 다", 2, "다"),
        ("가 나 다", 3, ""),
        ("가 나 다", 99, ""),
        ("가 나 다", -1, "가 나 다"),
        ("a\x1cb\x85c　d e​f", 0, "a\x1cb\x85c　d e​f"),
    ]
    for text, index, _ in cases:
        assert slice_from_compact_index(text, index) == (
            _reference_slice_from_compact_index(text, index)
        )
