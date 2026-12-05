# -*- coding: utf-8 -*-
"""live_list 계약의 기록형 회귀 테스트 (네트워크 없음).

실사이트 `live_list.asp` 응답 형식을 합성 fixture로 고정해 파싱·정규화·선택·
URL 적용·이슈 요약이 오프라인에서도 검증되도록 한다. 실측 드리프트 감지는
`RUN_LIVE_SMOKE=1` live smoke와 `scripts/check_live_list_drift.py`가 담당한다.
"""

from __future__ import annotations

import json
from typing import cast

from core.live_list import (
    apply_live_broadcast_to_url,
    is_live_broadcast_row,
    normalize_live_list_row,
    parse_live_list_payload,
    select_live_broadcast_row,
    summarize_live_selection_issue,
)

LIVE_ROW = {
    "xstat": "1",
    "xcgcd": "DCM000010abcd1234",
    "xcode": "10",
    "xname": "본회의",
    "xdesc": "제1차 본회의",
    "time": "10:00",
}
ENDED_ROW = {
    "xstat": "0",
    "xcgcd": "DCM000062efgh5678",
    "xcode": "62",
    "xname": "기후에너지환경노동위원회",
    "xdesc": "종료된 회의",
    "time": "09:00",
}
MALFORMED_ROWS = [
    {"xcode": "!!", "xcgcd": "also!!bad", "xname": "깨짐"},
    {"unexpected": "shape"},
    "not-a-dict",
]


def _payload_bytes(rows: object) -> bytes:
    return json.dumps({"xlist": rows}, ensure_ascii=False).encode("utf-8")


def test_parse_valid_payload_keeps_live_and_drops_malformed() -> None:
    payload = parse_live_list_payload(_payload_bytes([LIVE_ROW, *MALFORMED_ROWS]))
    assert payload["ok"] is True
    assert payload["dropped_rows"] == len(MALFORMED_ROWS)
    rows = cast(list[dict[str, str]], payload["result"])
    assert len(rows) == 1
    assert rows[0]["xcode"] == "10"
    assert rows[0]["xcgcd"] == "DCM000010abcd1234"


def test_parse_rejects_invalid_json_and_schema() -> None:
    broken = parse_live_list_payload(b"{not json")
    assert broken["ok"] is False
    assert broken["error_type"] == "invalid_json"

    no_list = parse_live_list_payload(
        json.dumps({"xlist": "oops"}).encode("utf-8")
    )
    assert no_list["ok"] is False
    assert no_list["error_type"] == "invalid_schema"


def test_select_single_live_row_by_target_xcode() -> None:
    selection = select_live_broadcast_row([LIVE_ROW, ENDED_ROW], target_xcode="10")
    assert selection["ok"] is True
    assert selection["reason"] == "target_xcode"
    row = cast(dict[str, str], selection["row"])
    assert row["xcgcd"] == "DCM000010abcd1234"
    # 종료/예정 row는 live 후보가 아니다.
    assert is_live_broadcast_row(ENDED_ROW) is False
    assert is_live_broadcast_row(LIVE_ROW) is True


def test_select_reports_ambiguity_and_missing_target() -> None:
    twin = dict(LIVE_ROW, xcgcd="DCM000010zzzz9999")
    ambiguous = select_live_broadcast_row([LIVE_ROW, twin], target_xcode="10")
    assert ambiguous["ok"] is False
    assert ambiguous["reason"] == "ambiguous_xcode"
    assert ambiguous["candidate_count"] == 2

    no_target = select_live_broadcast_row([LIVE_ROW])
    assert no_target["ok"] is False
    assert no_target["reason"] == "target_xcode_required"

    none_live = select_live_broadcast_row([ENDED_ROW], target_xcode="10")
    assert none_live["ok"] is False
    assert none_live["reason"] == "xcode_not_live"


def test_apply_row_to_url_preserves_existing_params() -> None:
    row = normalize_live_list_row(LIVE_ROW)
    assert row is not None
    url = apply_live_broadcast_to_url(
        "https://assembly.webcast.go.kr/main/player.asp?v=1", row
    )
    assert "xcgcd=DCM000010abcd1234" in url
    assert "xcode=10" in url
    assert "v=1" in url


def test_selection_issue_summary_is_human_readable() -> None:
    for reason in (
        "ambiguous_xcode",
        "target_xcode_required",
        "xcode_not_live",
        "live_list_error",
    ):
        message = summarize_live_selection_issue(
            reason,
            target_xcode="10",
            candidate_count=2,
            error_type="http_error",
            error="boom",
        )
        assert isinstance(message, str) and message.strip(), reason
