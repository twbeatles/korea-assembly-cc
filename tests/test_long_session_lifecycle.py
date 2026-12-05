# -*- coding: utf-8 -*-
"""장시간 세션 파일 생애주기 E2E (합성 3000 엔트리).

runtime segment flush → manifest → hydrate → 내보내기로 이어지는 전주기 중
파일 I/O 계층(streaming 저장·읽기·budget)이 대용량에서도 순서·무결성을
유지하는지 검증한다. Qt 없이도 실행되도록 순수 파일 계층만 사용한다.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta

import pytest

from core import utils
from core.file_io import atomic_write_json_stream, read_limited_json_file
from core.models import SubtitleEntry
from core.resource_budget import ResourceLimitExceeded

ENTRY_COUNT = 3000


def _build_entries(count: int) -> list[SubtitleEntry]:
    base = datetime(2026, 12, 5, 10, 0, 0)
    entries: list[SubtitleEntry] = []
    for index in range(count):
        entry = SubtitleEntry(
            f"제{index}항 발언 내용입니다. 국회 본회의 속개합니다.",
            base + timedelta(seconds=index * 7),
        )
        if index % 3 == 0:
            entry.source_selector = "#viewSubtit .smi_word"
            entry.source_node_key = f"row-{index}"
            entry.speaker_channel = "primary" if index % 2 == 0 else "secondary"
        entries.append(entry)
    return entries


def test_large_session_streaming_round_trip_preserves_order(tmp_path) -> None:
    entries = _build_entries(ENTRY_COUNT)
    path = tmp_path / "session_large.json"
    atomic_write_json_stream(
        path,
        head_items=[
            ("format", "test_large_session_v1"),
            ("entry_count", len(entries)),
        ],
        sequence_key="subtitles",
        sequence_items=utils.iter_serialized_subtitles(entries),
        ensure_ascii=False,
    )

    data = read_limited_json_file(
        path, max_bytes=100 * 1024 * 1024, label="대용량 세션"
    )
    assert isinstance(data, dict)
    raw_entries = data["subtitles"]
    assert len(raw_entries) == ENTRY_COUNT
    assert raw_entries[0]["text"].startswith("제0항")
    assert raw_entries[ENTRY_COUNT - 1]["text"].startswith(f"제{ENTRY_COUNT - 1}항")
    # 중간 항목 lossless round-trip: 식별·출처·화자 메타데이터 보존.
    restored = SubtitleEntry.from_dict(raw_entries[1500])
    original = entries[1500]
    assert restored.text == original.text
    assert restored.entry_id == original.entry_id
    assert restored.source_selector == original.source_selector
    assert restored.source_node_key == original.source_node_key
    assert restored.speaker_channel == original.speaker_channel


def test_large_session_read_budget_rejects_oversized_file(tmp_path) -> None:
    path = tmp_path / "session_large.json"
    path.write_text(json.dumps({"subtitles": [{"text": "x"}]}), encoding="utf-8")
    with pytest.raises(ResourceLimitExceeded):
        read_limited_json_file(path, max_bytes=10, label="대용량 세션")
