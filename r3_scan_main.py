# -*- coding: utf-8 -*-
"""Root-level synthetic R3 workload (base='.' so core is importable)."""
from core.subtitle_pipeline_impl.incremental import (
    extract_incremental_text_from_history,
    extract_incremental_text_with_recent_history,
)

BASE = "위원장님 질의 순서를 진행하겠습니다 다음 안건을 상정합니다 "
HISTORY = (BASE * 400)[:5000]


def main() -> None:
    for i in range(300):
        n = (i % 8) + 1
        raw = HISTORY + (" 추가 발언 %d" % i) * n
        extract_incremental_text_from_history(raw, HISTORY)
        extract_incremental_text_from_history(raw, HISTORY, {"auto_clean_newlines": True})
        extract_incremental_text_from_history(HISTORY, HISTORY)
        extract_incremental_text_from_history("짧은 자막 %d" % i, HISTORY)
        extract_incremental_text_from_history("", HISTORY)
        extract_incremental_text_from_history(raw, "")
        extract_incremental_text_with_recent_history(raw, HISTORY, HISTORY[-500:])


if __name__ == "__main__":
    main()
