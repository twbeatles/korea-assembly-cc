# -*- coding: utf-8 -*-
"""Rust↔Python 차등 검증용 자식 프로세스 드라이버.

표준 입력으로 케이스 JSON을 받아 세 스왑 함수에 그대로 통과시키고, 각 함수의
`__module__`(네이티브 판별용)과 결과를 표준 출력 JSON으로 돌려준다.
`FAST_ANYTHING_DISABLE=1` 환경에서는 순수 Python 구현이 실행되어야 한다.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def _ensure_repo_root_on_path() -> None:
    root = str(Path(__file__).resolve().parents[2])
    if root not in sys.path:
        sys.path.insert(0, root)


_ensure_repo_root_on_path()


def _describe(func: object, python_module: str) -> dict[str, object]:
    module_name = str(getattr(func, "__module__", "") or "")
    return {
        "module": module_name,
        "native": bool(module_name) and module_name != python_module,
    }


def main() -> int:
    payload = json.load(sys.stdin)
    cases = payload.get("cases", [])

    from core import text_utils
    from core.subtitle_pipeline_impl import incremental

    functions = {
        "get_word_diff": (
            text_utils.get_word_diff,
            "core.text_utils",
        ),
        "flatten_subtitle_text": (
            text_utils.flatten_subtitle_text,
            "core.text_utils",
        ),
        "extract_incremental_text_from_history": (
            incremental.extract_incremental_text_from_history,
            "core.subtitle_pipeline_impl.incremental",
        ),
    }

    report: dict[str, object] = {
        "functions": {
            name: _describe(func, python_module)
            for name, (func, python_module) in functions.items()
        },
        "results": [],
    }
    results = report["results"]
    assert isinstance(results, list)

    for case in cases:
        kind = case.get("kind")
        args = case.get("args", [])
        if kind == "get_word_diff":
            results.append(text_utils.get_word_diff(args[0], args[1]))
        elif kind == "flatten_subtitle_text":
            results.append(text_utils.flatten_subtitle_text(args[0]))
        elif kind == "extract_incremental_text_from_history":
            result = incremental.extract_incremental_text_from_history(
                args[0], args[1], args[2] if len(args) > 2 else None
            )
            results.append(
                [
                    result.text,
                    result.matched,
                    result.duplicate,
                    result.ambiguous,
                    result.reason,
                ]
            )
        else:
            raise ValueError(f"unknown case kind: {kind!r}")
    json.dump(report, sys.stdout, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
