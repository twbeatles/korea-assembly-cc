# -*- coding: utf-8 -*-
"""렌더 경로 비용 측정용 opt-in 스크립트 (A-3).

offscreen Qt에서 1만 행 세션을 만들고 full 렌더·tail patch·append 세 경로의
벽시계 시간을 잰다. 파이프라인 게이트(`measure_pipeline_timing.py`)가 재지
않는 Qt 렌더 경로의 회귀 판단 근거다. 실패 게이트가 아니라 보고용이며,
E-6(발언자 전환 표시) 구현 전에 기준선을 남기는 데 쓴다.

사용법: `python scripts/measure_render_cost.py --entries 10000 --repeat 5`
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

SENTENCES = [
    "존경하는 위원장님과 선배 동료 위원 여러분",
    "오늘 상정된 법률안에 대해 질의를 시작하겠습니다",
    "정부 측의 입장이 계속 바뀌고 있는데 명확히 밝혀주시기 바랍니다",
    "다음은 김철수 위원님 질의하시겠습니다",
    "속기록을 확인한 결과 앞부분 발언과 뒤부분 발언이 일치합니다",
    "예산안 심사와 관련하여 추가 자료 제출을 요청드립니다",
    "회의를 잠시 정회하였다가 오후에 속개하겠습니다",
]


def _build_entries(count: int):
    from core.models import SubtitleEntry

    base = datetime.now().replace(microsecond=0) - timedelta(seconds=count)
    return [
        SubtitleEntry(
            f"{SENTENCES[i % len(SENTENCES)]} ({i})",
            base + timedelta(seconds=i),
        )
        for i in range(count)
    ]


def _timed(repeat: int, func):
    samples = []
    for _ in range(repeat):
        started = time.perf_counter()
        func()
        samples.append((time.perf_counter() - started) * 1000.0)
    return {
        "samples_ms": [round(s, 2) for s in samples],
        "median_ms": round(statistics.median(samples), 2),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Qt 렌더 경로 비용 측정")
    parser.add_argument("--entries", type=int, default=10000)
    parser.add_argument("--repeat", type=int, default=5)
    parser.add_argument("--output", default="render_cost.json")
    args = parser.parse_args()

    from PySide6.QtWidgets import QApplication

    import importlib.util
    from core.config import Config

    entry_spec = importlib.util.spec_from_file_location(
        "kacc_entry", REPO_ROOT / "국회의사중계 자막.py"
    )
    assert entry_spec is not None and entry_spec.loader is not None
    entry_module = importlib.util.module_from_spec(entry_spec)
    entry_spec.loader.exec_module(entry_module)

    import tempfile

    storage_tmp = Path(tempfile.mkdtemp(prefix="render_cost_"))
    entry_module._apply_cli_storage_override(Config, storage_tmp)

    from ui.main_window import MainWindow

    app = QApplication.instance() or QApplication(["kacc-render-measure"])
    window = None
    try:
        window = MainWindow()
        window.subtitles = _build_entries(max(1, args.entries))

        full = _timed(
            args.repeat, lambda: window._render_subtitles(force_full=True)
        )

        last = window.subtitles[-1]
        last.update_text(last.text + " 추가 발언 꼬리")
        tail_patch = _timed(
            args.repeat, lambda: window._render_subtitles(force_full=False)
        )

        from core.models import SubtitleEntry

        window.subtitles = list(window.subtitles) + [
            SubtitleEntry(
                "새로 추가된 발언입니다",
                window.subtitles[-1].timestamp + timedelta(seconds=1),
            )
        ]
        append = _timed(
            args.repeat, lambda: window._render_subtitles(force_full=False)
        )

        from core.config import Config

        report = {
            "total_entries": len(window.subtitles),
            "max_render_entries": int(Config.MAX_RENDER_ENTRIES),
            "full_render": full,
            "tail_patch": tail_patch,
            "append": append,
        }
    finally:
        if window is not None:
            try:
                window.close()
                window.deleteLater()
            except Exception:
                pass
        try:
            app.processEvents()
            app.processEvents()
        except Exception:
            pass

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
