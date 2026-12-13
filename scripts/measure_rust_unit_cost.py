# -*- coding: utf-8 -*-
"""x64 Rust 활성 단가 측정 보고용 스크립트 (A-2).

`r3_scan_main.py`와 `tu_workload_scan.py`를 Rust 활성/폴백(`FAST_ANYTHING_DISABLE=1`)
두 모드로 실행해 벽시계 시간을 기록한다. 실패 게이트가 아니라 보고용이며,
항상 exit 0으로 끝나고 결과 JSON을 남긴다. R-1과 ISSUE-S01 여유 판단 근거다.

CI: `.github/workflows/ci.yml` "x64 Rust unit-cost report" 단계가 이 스크립트를
실행하고 산출물을 업로드한다 (windows-latest, x64).
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

WORKLOADS = ("r3_scan_main.py", "tu_workload_scan.py")

ACTIVE_FUNCTIONS = (
    ("core.text_utils", "get_word_diff"),
    ("core.text_utils", "flatten_subtitle_text"),
)


def _native_flags() -> dict[str, bool]:
    """현재 인터프리터에서 스왑 함수가 네이티브인지 보고한다."""
    import importlib

    flags: dict[str, bool] = {}
    for module_name, func_name in ACTIVE_FUNCTIONS:
        try:
            module = importlib.import_module(module_name)
            func = getattr(module, func_name)
            flags[f"{module_name}.{func_name}"] = (
                str(getattr(func, "__module__", "") or "") != module_name
            )
        except Exception:
            flags[f"{module_name}.{func_name}"] = False
    return flags


def _run_workload(script: str, *, disable_fast: bool) -> dict[str, object]:
    env = dict(os.environ)
    if disable_fast:
        env["FAST_ANYTHING_DISABLE"] = "1"
    else:
        env.pop("FAST_ANYTHING_DISABLE", None)
    started = time.perf_counter()
    try:
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / script)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=str(REPO_ROOT),
            env=env,
            timeout=600,
            check=False,
        )
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        tail = (proc.stdout or "").strip().splitlines()[-1:]
        return {
            "workload": script,
            "mode": "python" if disable_fast else "rust",
            "elapsed_ms": round(elapsed_ms, 1),
            "returncode": proc.returncode,
            "stdout_tail": tail[0][-500:] if tail else "",
        }
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        return {
            "workload": script,
            "mode": "python" if disable_fast else "rust",
            "elapsed_ms": round(elapsed_ms, 1),
            "returncode": -1,
            "stdout_tail": f"error: {exc!r}"[-500:],
        }


def main() -> int:
    parser = argparse.ArgumentParser(description="x64 Rust 단가 보고")
    parser.add_argument(
        "--output",
        default="rust_unit_cost.json",
        help="결과 JSON 경로",
    )
    args = parser.parse_args()

    report: dict[str, object] = {
        "native": _native_flags(),
        "runs": [
            _run_workload(script, disable_fast=disable)
            for script in WORKLOADS
            for disable in (False, True)
        ],
    }
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
