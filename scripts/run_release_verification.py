from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.config import Config


def _run(label: str, args: list[str], *, env: dict[str, str] | None = None) -> None:
    print(f"\n==> {label}")
    subprocess.run(args, cwd=REPO_ROOT, env=env, check=True)


# 활성 Rust 포트만 요구한다. `extract_incremental_text_from_history` 포트는
# 2026-12-05 x64 차등에서 Python과 발산이 확인되어 철회됐다
# (core/subtitle_pipeline_impl/incremental.py 주석, docs/RUST_PORT_PLAN.md §0).
# 재포트는 Rust 소스 수정 + x64 재빌드 + 차등 green이 조건이다.
RUST_PORT_FUNCTIONS = (
    "get_word_diff",
    "flatten_subtitle_text",
)


def _assert_smoke_payload(
    output_path: Path,
    *,
    expected_kind: str,
    expected_storage_mode: str,
    require_rust_ports: bool = False,
) -> None:
    payload = json.loads(output_path.read_text(encoding="utf-8").strip())
    if payload.get("ok") is not True:
        raise RuntimeError(f"{expected_kind} failed: {payload}")
    if payload.get("kind") != expected_kind:
        raise RuntimeError(f"unexpected smoke kind: {payload}")
    storage = payload.get("storage")
    if not isinstance(storage, dict):
        raise RuntimeError(f"missing storage payload: {payload}")
    if storage.get("storage_mode") != expected_storage_mode:
        raise RuntimeError(
            f"unexpected storage mode for {expected_kind}: {payload}"
        )
    if require_rust_ports:
        rust_ports = payload.get("rust_ports")
        if not isinstance(rust_ports, dict):
            raise RuntimeError(
                f"missing rust_ports payload (old build?): {payload}"
            )
        missing = [
            name
            for name in RUST_PORT_FUNCTIONS
            if rust_ports.get(name) is not True
        ]
        if missing:
            raise RuntimeError(
                f"frozen build lacks active Rust ports {missing}: {payload}"
            )


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="국회의사중계 자막 릴리스 검증")
    parser.add_argument(
        "--offline",
        action="store_true",
        help="네트워크가 필요한 live 검증을 건너뜁니다.",
    )
    parser.add_argument(
        "--skip-live",
        action="store_true",
        help="live contract smoke와 live-list drift report를 건너뜁니다.",
    )
    parser.add_argument(
        "--with-live-smoke",
        action="store_true",
        help="live contract smoke와 drift report를 명시적으로 포함합니다 (기본 온라인 경로).",
    )
    parser.add_argument(
        "--skip-build",
        action="store_true",
        help="PyInstaller build와 frozen smoke/preflight를 건너뜁니다.",
    )
    parser.add_argument(
        "--fail-on-drift",
        action="store_true",
        help="live-list xcode drift가 있으면 실패합니다.",
    )
    parser.add_argument(
        "--fail-on-name-drift",
        action="store_true",
        help="live-list 명칭 drift가 있으면 실패합니다.",
    )
    parser.add_argument(
        "--instantiate-window",
        action="store_true",
        help="source/frozen smoke에서 MainWindow() 생성까지 검증합니다.",
    )
    parser.add_argument(
        "--skip-deps",
        action="store_true",
        help="requirements-dev.txt 설치 단계를 건너뜁니다.",
    )
    parser.add_argument(
        "--require-rust-ports",
        action="store_true",
        help="frozen smoke에서 Rust 네이티브 포트 3종이 모두 활성이어야 합니다. "
        "ARM64 등 .pyd 미지원 환경의 릴리스에서는 사용하지 마세요.",
    )
    parser.add_argument(
        "--init-codegraph",
        action="store_true",
        help="가능한 경우 codegraph init을 실행합니다.",
    )
    parser.add_argument(
        "--sign-thumbprint",
        default="",
        help="빌드된 EXE를 서명할 Windows 인증서 지문입니다. 개인 키는 인증서 저장소에 유지됩니다.",
    )
    parser.add_argument(
        "--timestamp-url",
        default="https://timestamp.digicert.com",
        help="Authenticode RFC3161 타임스탬프 서버 URL입니다.",
    )
    args = parser.parse_args(argv)
    if args.with_live_smoke and args.offline:
        parser.error("--with-live-smoke cannot be combined with --offline")
    return args


def _maybe_init_codegraph() -> None:
    codegraph_cmd = "codegraph"
    if os.name == "nt":
        codegraph_cmd = "cmd"
        init_args = ["/c", "codegraph", "init"]
    else:
        init_args = ["init"]
    try:
        if os.name == "nt":
            subprocess.run(
                [codegraph_cmd, *init_args],
                cwd=REPO_ROOT,
                check=True,
            )
        else:
            subprocess.run(
                [codegraph_cmd, *init_args],
                cwd=REPO_ROOT,
                check=True,
            )
    except (FileNotFoundError, subprocess.CalledProcessError) as exc:
        print(f"codegraph init skipped: {exc}")


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    python = sys.executable
    smoke_root = REPO_ROOT / ".pytest_tmp"
    smoke_root.mkdir(exist_ok=True)

    if not args.skip_deps:
        _run(
            "pip install requirements-dev",
            [python, "-m", "pip", "install", "-r", "requirements-dev.txt"],
        )
    if args.init_codegraph:
        print("\n==> codegraph init")
        _maybe_init_codegraph()

    _run(
        "audit remediation fixtures",
        [
            python,
            "-m",
            "pytest",
            "tests/test_resource_budget.py",
            "tests/test_update_manifest.py",
            "tests/test_update_installer.py",
            "tests/test_audit_remediation_20261103.py",
            "tests/test_additional_audit_20261103.py",
            "tests/test_audit_followup_20261105.py",
            "tests/test_audit_followup_20261107.py",
            "tests/test_audit_followup_20261108.py",
            "tests/test_recovery_candidates.py",
            "tests/test_session_storage_integration.py",
            "tests/test_database_save_idempotency.py",
            "-q",
        ],
    )
    _run("pytest", [python, "-m", "pytest", "-q"])
    _run("pyright", [python, "-m", "pyright", "--outputjson"])
    source_smoke_args = [
        python,
        "국회의사중계 자막.py",
        "--smoke",
        "--smoke-storage-dir",
        str(smoke_root / "release-smoke-storage"),
    ]
    if args.instantiate_window:
        source_smoke_args.append("--smoke-instantiate-window")
    _run(
        "source smoke",
        source_smoke_args,
    )
    _run(
        "source storage preflight",
        [
            python,
            "국회의사중계 자막.py",
            "--smoke-storage-preflight",
            "--smoke-storage-dir",
            str(smoke_root / "release-storage-preflight"),
        ],
    )

    skip_live = bool(args.offline or args.skip_live) and not bool(args.with_live_smoke)
    if args.with_live_smoke:
        print("\n==> live smoke enabled (--with-live-smoke)")
    if not skip_live:
        live_env = os.environ.copy()
        live_env["RUN_LIVE_SMOKE"] = "1"
        _run(
            "live contract smoke",
            [python, "-m", "pytest", r"tests\test_live_contract_smoke.py", "-q"],
            env=live_env,
        )
        drift_args = [python, "scripts/check_live_list_drift.py"]
        if args.fail_on_drift:
            drift_args.append("--fail-on-drift")
        if args.fail_on_name_drift:
            drift_args.append("--fail-on-name-drift")
        _run("live list drift report", drift_args)

    if args.skip_build:
        print("\nRelease verification completed.")
        return 0

    _run(
        "PyInstaller clean build",
        [python, "-m", "PyInstaller", "--clean", "subtitle_extractor.spec"],
    )

    exe_path = REPO_ROOT / "dist" / f"국회의사중계자막추출기 v{Config.VERSION}.exe"
    if not exe_path.exists():
        raise FileNotFoundError(f"frozen executable not found: {exe_path}")

    if args.sign_thumbprint:
        _run(
            "Authenticode sign",
            [
                "powershell",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(REPO_ROOT / "scripts" / "sign_release.ps1"),
                "-Path",
                str(exe_path),
                "-CertificateThumbprint",
                args.sign_thumbprint,
                "-TimestampUrl",
                args.timestamp_url,
            ],
        )

    frozen_smoke_args = [
        str(exe_path),
        "--smoke",
        "--smoke-storage-dir",
        str(smoke_root / "release-frozen-smoke-storage"),
    ]
    frozen_smoke_output = smoke_root / "release-frozen-smoke.json"
    frozen_smoke_output.unlink(missing_ok=True)
    frozen_smoke_args.extend(["--smoke-output", str(frozen_smoke_output)])
    if args.instantiate_window:
        frozen_smoke_args.append("--smoke-instantiate-window")
    _run("frozen smoke", frozen_smoke_args)
    _assert_smoke_payload(
        frozen_smoke_output,
        expected_kind="smoke",
        expected_storage_mode="override",
        require_rust_ports=bool(args.require_rust_ports),
    )

    portable_flag = exe_path.parent / "portable.flag"
    created_portable_flag = not portable_flag.exists()
    if created_portable_flag:
        portable_flag.write_text("", encoding="utf-8")
    portable_smoke_output = smoke_root / "release-frozen-portable-preflight.json"
    portable_smoke_output.unlink(missing_ok=True)
    try:
        _run(
            "frozen portable storage preflight",
            [
                str(exe_path),
                "--smoke-storage-preflight",
                "--smoke-output",
                str(portable_smoke_output),
            ],
        )
        _assert_smoke_payload(
            portable_smoke_output,
            expected_kind="storage_preflight",
            expected_storage_mode="portable",
        )
    finally:
        if created_portable_flag:
            portable_flag.unlink(missing_ok=True)

    print("\nRelease verification completed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
