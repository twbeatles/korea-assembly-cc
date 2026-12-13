# -*- coding: utf-8 -*-
"""Rust 네이티브 포트 ↔ Python 원본 차등 회귀 (PROJECT_AUDIT.md ISSUE-002).

두 활성 스왑 함수(`get_word_diff`, `flatten_subtitle_text`)에 같은 입력을
두 구현으로 실행해 바이트 동일 출력을 요구한다. 자식 프로세스 2회 실행이므로
`requires_subprocess` 마커를 사용한다(미지원 환경 자동 skip).
Rust 확장을 로드할 수 없는 환경(예: ARM64의 x64 전용 `.pyd`)에서는
비교 자체가 성립하지 않으므로 skip한다. 폴백 정상성은 parity 테스트가 커버한다.
철회된 `extract_incremental_text_from_history` 포트는
`test_withdrawn_extract_port_matches_python_when_loadable`에서 `.pyd` 직접
import로만 비교한다(R-1 재포트 전까지 `strict xfail`, 보관 파일 유지).
"""

from __future__ import annotations

import importlib
import json
import os
import random
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from scripts.run_release_verification import RUST_PORT_FUNCTIONS as RUST_FUNCTIONS

REPO_ROOT = Path(__file__).resolve().parents[1]
DRIVER = REPO_ROOT / "tests" / "test_support" / "rust_parity_driver.py"

_EDGE_TEXTS = [
    "",
    " ",
    "   ",
    "\t\n",
    "국회",
    "가",
    "2026년 본회의",
    "로딩중..",
    "Loading...",
    "hello world",
    "A  B\tC\nD\r\nE\rf",
    "zero\u200bwidth\u200cjoiner\u200d?",
    "bom\ufeffend",
    "\u001c\u001d\u001e\u001f",
    "next\u0085line",
    "이모지 \U0001F600 테스트",
    "숫자 123, 기호 !@#",
    "...,,,",
    "a" * 5000,
    "국회 " * 1500,
    "\n\n\n",
    " 앞뒤 공백 ",
]

_SYLLABLES = [
    "국회", "본회의", "위원", "발언", "의장", "질의", "답변", "법안",
    "예산", "결산", "청문회", "공청회", "상임위", "특별위", "여야",
    "합의", "표결", "가결", "부결", "산회", "hello", "world", "test",
    "AI", "자막", "수집", "....", "123",
]

_SPACES = [" ", "  ", "\t", "\n", "\r\n", "\r", "\u00a0", "\u3000"]
_ZERO_WIDTHS = ["\u200b", "\u200c", "\u200d", "\ufeff", "\u001c", "\u0085"]


def _corpus_text(rng: random.Random) -> str:
    parts = [
        rng.choice(_SYLLABLES)
        for _ in range(rng.randint(1, 12))
    ]
    text = rng.choice(_SPACES).join(parts)
    if rng.random() < 0.4:
        pos = rng.randint(0, len(text))
        text = text[:pos] + rng.choice(_ZERO_WIDTHS) + text[pos:]
    if rng.random() < 0.3:
        text = rng.choice([" ", "\n", "\ufeff"]) + text + rng.choice([" ", "\n"])
    return text


def _build_cases() -> list[dict[str, object]]:
    rng = random.Random(20261205)
    cases: list[dict[str, object]] = []
    for text in _EDGE_TEXTS:
        cases.append({"kind": "flatten_subtitle_text", "args": [text]})
    for _ in range(120):
        cases.append(
            {"kind": "flatten_subtitle_text", "args": [_corpus_text(rng)]}
        )
    pairs = [("", "국회 본회의"), ("국회", ""), ("국회 본회의", "국회 본회의"),
             ("국회 본회의", "국회 본회의 속개합니다")]
    for last, new in pairs:
        cases.append({"kind": "get_word_diff", "args": [last, new]})
    for _ in range(120):
        last = _corpus_text(rng)
        tail = _corpus_text(rng)
        if rng.random() < 0.5:
            new = last + rng.choice(_SPACES) + tail
        else:
            cut = rng.randint(0, len(last))
            new = last[cut:] + rng.choice(_SPACES) + tail
        cases.append({"kind": "get_word_diff", "args": [last, new]})
    # NOTE: 철회 포트의 extract 케이스는 여기에 넣지 않는다. 스왑 블록이
    # 없으므로 드라이버 비교는 Python 대 Python이 되어 Rust를 검증하지
    # 않으면서 통과하는 착시가 생긴다. 철회 포트 비교는 아래
    # `test_withdrawn_extract_port_matches_python_when_loadable`이
    # 보관 `.pyd` 직접 import로만 수행한다.
    return cases


def _build_withdrawn_extract_cases() -> (
    list[tuple[str, str, dict[str, Any] | None]]
):
    rng = random.Random(20261205)
    cases: list[tuple[str, str, dict[str, Any] | None]] = []
    histories: list[str] = ["", "국회본회의", "국회 본회의 속개합니다"]
    for raw in _EDGE_TEXTS[:12]:
        cases.append((raw, rng.choice(histories), None))
    for _ in range(120):
        history = _corpus_text(rng)
        raw = history + rng.choice(_SPACES) + _corpus_text(rng)
        settings = (
            {"auto_clean_newlines": True} if rng.random() < 0.5 else None
        )
        cases.append((raw, history, settings))
    return cases


def _run_driver(payload: dict[str, object], *, disable_fast: bool) -> dict:
    env = dict(os.environ)
    if disable_fast:
        env["FAST_ANYTHING_DISABLE"] = "1"
    else:
        env.pop("FAST_ANYTHING_DISABLE", None)
    proc = subprocess.run(
        [sys.executable, str(DRIVER)],
        input=json.dumps(payload, ensure_ascii=False),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=str(REPO_ROOT),
        env=env,
        timeout=180,
        check=False,
    )
    assert proc.returncode == 0, f"driver failed: {proc.stderr[-2000:]}"
    return json.loads(proc.stdout)


@pytest.mark.requires_subprocess
def test_rust_and_python_implementations_agree() -> None:
    cases = _build_cases()
    assert cases, "differential corpus must not be empty"
    payload: dict[str, object] = {"cases": cases}
    rust_report = _run_driver(payload, disable_fast=False)
    python_report = _run_driver(payload, disable_fast=True)

    rust_functions = rust_report["functions"]
    native_kinds = {
        name for name in RUST_FUNCTIONS if rust_functions[name]["native"]
    }
    if not native_kinds:
        modules = {
            name: rust_functions[name]["module"] for name in RUST_FUNCTIONS
        }
        pytest.skip(
            "Rust 네이티브 확장을 로드할 수 없어 차등 비교를 건너뜀 "
            f"(모두 Python 폴백: {modules}). 폴백 정상성은 parity 테스트가 커버."
        )
    # Python 강제 모드에서는 네이티브가 섞이면 안 된다.
    for name in RUST_FUNCTIONS:
        assert python_report["functions"][name]["native"] is False, name

    rust_results = rust_report["results"]
    python_results = python_report["results"]
    assert len(rust_results) == len(python_results) == len(cases)
    mismatches = [
        index
        for index, case in enumerate(cases)
        if case["kind"] in native_kinds
        and rust_results[index] != python_results[index]
    ]
    assert not mismatches, (
        f"{len(mismatches)}건의 Rust/Python 발산(앞 5건): "
        + ", ".join(
            f"[{i}] {cases[i]['kind']} {cases[i]['args']!r} "
            f"rust={rust_results[i]!r} python={python_results[i]!r}"
            for i in mismatches[:5]
        )
    )


@pytest.mark.requires_subprocess
def test_smoke_reports_rust_ports_contract(tmp_path) -> None:
    storage_dir = tmp_path / "smoke-storage"
    env = dict(os.environ)
    env.setdefault("QT_QPA_PLATFORM", "offscreen")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    proc = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "국회의사중계 자막.py"),
            "--smoke",
            "--smoke-storage-dir",
            str(storage_dir),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=str(REPO_ROOT),
        env=env,
        timeout=180,
        check=False,
    )
    assert proc.returncode == 0, f"smoke failed: {proc.stderr[-2000:]}"
    lines = [line for line in proc.stdout.splitlines() if line.strip()]
    payload = json.loads(lines[-1])
    assert payload.get("ok") is True
    rust_ports = payload.get("rust_ports")
    assert isinstance(rust_ports, dict), payload
    for name in RUST_FUNCTIONS:
        assert name in rust_ports, rust_ports
        assert isinstance(rust_ports[name], bool), rust_ports
    # 아키텍처·폴백 사유 진단 키 계약.
    assert isinstance(payload.get("python_arch"), str)
    assert payload["python_arch"], payload
    rust_port_errors = payload.get("rust_port_errors")
    assert isinstance(rust_port_errors, dict), payload
    for name in RUST_FUNCTIONS:
        assert name in rust_port_errors, rust_port_errors
        assert isinstance(rust_port_errors[name], str), rust_port_errors
    # `rust_port_errors`는 import 실패 사유만 담는다. 의도적 철회(스왑 제거로
    # import는 성공하지만 비활성)처럼 사유가 빈 문자열인 경우가 있으므로,
    # 여기서는 키·타입 계약만 고정하고 강제 게이트는 --require-rust-ports가 담당한다.
    assert isinstance(payload.get("rust_ports_disabled_by_env"), bool)


_WITHDRAWN_MODULE = (
    "fa_core_subtitle_pipeline_impl_incremental_"
    "extract_incremental_text_from_history"
)


@pytest.mark.xfail(
    strict=True,
    reason=(
        "철회 포트 보관 상태: 공백 판정(`\\x1c-\\x1f`) 10건 발산 확인됨. "
        "R-1 재포트 전까지 `.pyd` 직접 비교는 실패가 정상이다."
    ),
)
def test_withdrawn_extract_port_matches_python_when_loadable() -> None:
    """철회 포트를 보관 `.pyd` 직접 import로만 비교한다.

    - 로드 불가(예: ARM64의 x64 전용 `.pyd`)면 skip한다. x64 재포트 환경에서 실행한다.
    - 지금은 알려진 발산 때문에 실패 → xfail이 정상 상태다.
    - R-1 재포트 뒤 통과하면 strict XPASS로 스위트가 깨지므로 이 테스트를 삭제한다.
    """
    lib = str(REPO_ROOT / ".fast" / "lib")
    if lib not in sys.path:
        sys.path.insert(0, lib)
    try:
        native = importlib.import_module(_WITHDRAWN_MODULE)
    except ImportError:
        pytest.skip(
            "보관 포트(x64 전용 `.pyd`)를 로드할 수 없어 건너뜀. "
            "x64 재포트 환경에서 실행할 것."
        )

    from core.subtitle_pipeline_impl.incremental import (
        extract_incremental_text_from_history as python_impl,
    )

    mismatches: list[str] = []
    for raw, history, settings in _build_withdrawn_extract_cases():
        expected = python_impl(raw, history, settings)
        actual = native.extract_incremental_text_from_history(
            raw, history, settings
        )
        got = (
            actual.text,
            actual.matched,
            actual.duplicate,
            actual.ambiguous,
            actual.reason,
        )
        want = (
            expected.text,
            expected.matched,
            expected.duplicate,
            expected.ambiguous,
            expected.reason,
        )
        if got != want:
            mismatches.append(f"raw={raw!r} history={history!r} rust={got!r} python={want!r}")
    assert not mismatches, (
        f"{len(mismatches)}건의 Rust/Python 발산(앞 5건): " + "; ".join(mismatches[:5])
    )
