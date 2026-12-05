# -*- coding: utf-8 -*-
"""Rust 네이티브 포트 ↔ Python 원본 차등 회귀 (PROJECT_AUDIT.md ISSUE-002).

세 스왑 함수(`get_word_diff`, `flatten_subtitle_text`,
`extract_incremental_text_from_history`)에 같은 입력을 두 구현으로 실행해
바이트 동일 출력을 요구한다. 자식 프로세스 2회 실행이므로
`requires_subprocess` 마커를 사용한다(미지원 환경 자동 skip).
Rust 확장을 로드할 수 없는 환경(예: ARM64의 x64 전용 `.pyd`)에서는
비교 자체가 성립하지 않으므로 skip한다. 폴백 정상성은 parity 테스트가 커버한다.
"""

from __future__ import annotations

import json
import os
import random
import subprocess
import sys
from pathlib import Path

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
    histories: list[str] = ["", "국회본회의", "국회 본회의 속개합니다"]
    for raw in _EDGE_TEXTS[:12]:
        cases.append(
            {
                "kind": "extract_incremental_text_from_history",
                "args": [raw, rng.choice(histories), None],
            }
        )
    for _ in range(120):
        history = _corpus_text(rng)
        raw = history + rng.choice(_SPACES) + _corpus_text(rng)
        settings = (
            {"auto_clean_newlines": True} if rng.random() < 0.5 else None
        )
        cases.append(
            {
                "kind": "extract_incremental_text_from_history",
                "args": [raw, history, settings],
            }
        )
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
    # 폴백 보고의 정합: 환경 변수가 아닌 로드 실패로 비활성화된 포트는
    # 사유 문자열이 있어야 한다.
    disabled_by_env = bool(payload.get("rust_ports_disabled_by_env"))
    for name in RUST_FUNCTIONS:
        if rust_ports[name] is False and not disabled_by_env:
            assert rust_port_errors[name], (name, payload)
