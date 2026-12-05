from __future__ import annotations

from pathlib import Path

import scripts.run_release_verification as release_mod


def test_release_verification_offline_skip_build_keeps_source_checks(
    tmp_path, monkeypatch
):
    calls: list[tuple[str, list[str], dict[str, str] | None]] = []

    monkeypatch.setattr(release_mod, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(
        release_mod,
        "_run",
        lambda label, args, env=None: calls.append((label, args, env)),
    )

    assert (
        release_mod.main(["--offline", "--skip-build", "--instantiate-window"])
        == 0
    )

    labels = [label for label, _args, _env in calls]
    assert labels == [
        "pip install requirements-dev",
        "audit remediation fixtures",
        "pytest",
        "pyright",
        "source smoke",
        "source storage preflight",
    ]
    fixture_args = calls[1][1]
    assert "tests/test_update_manifest.py" in fixture_args
    assert "tests/test_update_installer.py" in fixture_args
    assert "tests/test_resource_budget.py" in fixture_args
    source_smoke_args = calls[4][1]
    assert "--smoke-instantiate-window" in source_smoke_args
    assert not any(label == "live contract smoke" for label in labels)
    assert not any(label == "PyInstaller clean build" for label in labels)
    assert (tmp_path / ".pytest_tmp").exists()


def test_release_verification_passes_live_drift_strict_flags(tmp_path, monkeypatch):
    calls: list[tuple[str, list[str], dict[str, str] | None]] = []

    monkeypatch.setattr(release_mod, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(
        release_mod,
        "_run",
        lambda label, args, env=None: calls.append((label, args, env)),
    )

    assert (
        release_mod.main(
            ["--skip-build", "--fail-on-drift", "--fail-on-name-drift"]
        )
        == 0
    )

    labels = [label for label, _args, _env in calls]
    assert "live contract smoke" in labels
    drift_call = next(call for call in calls if call[0] == "live list drift report")
    assert drift_call[1][-2:] == ["--fail-on-drift", "--fail-on-name-drift"]
    live_call = next(call for call in calls if call[0] == "live contract smoke")
    assert live_call[2] is not None
    assert live_call[2]["RUN_LIVE_SMOKE"] == "1"


def test_release_verification_skip_live_still_runs_build_and_frozen_smoke(
    tmp_path, monkeypatch
):
    calls: list[tuple[str, list[str], dict[str, str] | None]] = []
    smoke_assertions: list[tuple[Path, str, str]] = []
    exe_dir = tmp_path / "dist"
    exe_dir.mkdir()
    exe_path = exe_dir / f"국회의사중계자막추출기 v{release_mod.Config.VERSION}.exe"
    exe_path.write_text("", encoding="utf-8")

    monkeypatch.setattr(release_mod, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(
        release_mod,
        "_run",
        lambda label, args, env=None: calls.append((label, args, env)),
    )
    monkeypatch.setattr(
        release_mod,
        "_assert_smoke_payload",
        lambda output_path, *, expected_kind, expected_storage_mode, require_rust_ports=False: smoke_assertions.append(
            (Path(output_path), expected_kind, expected_storage_mode)
        ),
    )

    assert release_mod.main(["--skip-live", "--instantiate-window"]) == 0

    labels = [label for label, _args, _env in calls]
    assert "live contract smoke" not in labels
    assert "live list drift report" not in labels
    assert "PyInstaller clean build" in labels
    frozen_smoke_args = next(call[1] for call in calls if call[0] == "frozen smoke")
    assert Path(frozen_smoke_args[0]) == exe_path
    assert "--smoke-instantiate-window" in frozen_smoke_args
    assert "--smoke-output" in frozen_smoke_args
    portable_args = next(
        call[1] for call in calls if call[0] == "frozen portable storage preflight"
    )
    assert Path(portable_args[0]) == exe_path
    assert "--smoke-output" in portable_args
    assert smoke_assertions == [
        (tmp_path / ".pytest_tmp" / "release-frozen-smoke.json", "smoke", "override"),
        (
            tmp_path / ".pytest_tmp" / "release-frozen-portable-preflight.json",
            "storage_preflight",
            "portable",
        ),
    ]


def test_release_verification_can_sign_built_executable(tmp_path, monkeypatch):
    calls: list[tuple[str, list[str], dict[str, str] | None]] = []
    exe_dir = tmp_path / "dist"
    exe_dir.mkdir()
    exe_path = exe_dir / f"국회의사중계자막추출기 v{release_mod.Config.VERSION}.exe"
    exe_path.write_text("", encoding="utf-8")

    monkeypatch.setattr(release_mod, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(
        release_mod,
        "_run",
        lambda label, args, env=None: calls.append((label, args, env)),
    )
    monkeypatch.setattr(release_mod, "_assert_smoke_payload", lambda *a, **k: None)

    assert (
        release_mod.main(
            [
                "--skip-live",
                "--sign-thumbprint",
                "A1B2C3",
                "--timestamp-url",
                "https://timestamp.example.com",
            ]
        )
        == 0
    )

    sign_args = next(args for label, args, _env in calls if label == "Authenticode sign")
    assert "A1B2C3" in sign_args
    assert "https://timestamp.example.com" in sign_args
    assert str(exe_path) in sign_args


def _write_smoke_payload(tmp_path, payload: dict) -> Path:
    import json

    path = tmp_path / "smoke.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _base_smoke_payload() -> dict:
    return {
        "ok": True,
        "kind": "smoke",
        "storage": {"storage_mode": "override"},
        "rust_ports": {
            "get_word_diff": True,
            "flatten_subtitle_text": True,
            "extract_incremental_text_from_history": True,
        },
    }


def test_assert_smoke_payload_accepts_active_rust_ports_when_required(
    tmp_path,
) -> None:
    path = _write_smoke_payload(tmp_path, _base_smoke_payload())
    release_mod._assert_smoke_payload(
        path,
        expected_kind="smoke",
        expected_storage_mode="override",
        require_rust_ports=True,
    )


def test_assert_smoke_payload_rejects_inactive_rust_ports_when_required(
    tmp_path,
) -> None:
    import pytest as _pytest

    payload = _base_smoke_payload()
    assert isinstance(payload["rust_ports"], dict)
    payload["rust_ports"]["get_word_diff"] = False
    path = _write_smoke_payload(tmp_path, payload)
    with _pytest.raises(RuntimeError, match="Rust ports"):
        release_mod._assert_smoke_payload(
            path,
            expected_kind="smoke",
            expected_storage_mode="override",
            require_rust_ports=True,
        )


def test_assert_smoke_payload_rejects_missing_rust_ports_when_required(
    tmp_path,
) -> None:
    import pytest as _pytest

    payload = _base_smoke_payload()
    del payload["rust_ports"]
    path = _write_smoke_payload(tmp_path, payload)
    with _pytest.raises(RuntimeError, match="rust_ports"):
        release_mod._assert_smoke_payload(
            path,
            expected_kind="smoke",
            expected_storage_mode="override",
            require_rust_ports=True,
        )


def test_assert_smoke_payload_ignores_rust_ports_by_default(tmp_path) -> None:
    payload = _base_smoke_payload()
    assert isinstance(payload["rust_ports"], dict)
    payload["rust_ports"]["flatten_subtitle_text"] = False
    path = _write_smoke_payload(tmp_path, payload)
    # 기본값(require_rust_ports=False)에서는 저속 빌드도 통과한다.
    release_mod._assert_smoke_payload(
        path, expected_kind="smoke", expected_storage_mode="override"
    )


def test_withdrawn_port_is_not_required(tmp_path) -> None:
    # 2026-12-05 철회: extract 포트가 비활성이어도 게이트는 통과해야 한다.
    payload = _base_smoke_payload()
    assert isinstance(payload["rust_ports"], dict)
    payload["rust_ports"]["extract_incremental_text_from_history"] = False
    path = _write_smoke_payload(tmp_path, payload)
    release_mod._assert_smoke_payload(
        path,
        expected_kind="smoke",
        expected_storage_mode="override",
        require_rust_ports=True,
    )


def test_require_rust_ports_flag_reaches_frozen_smoke_assertion(
    tmp_path, monkeypatch
) -> None:
    seen: dict[str, object] = {}
    exe_dir = tmp_path / "dist"
    exe_dir.mkdir()
    exe_path = exe_dir / f"국회의사중계자막추출기 v{release_mod.Config.VERSION}.exe"
    exe_path.write_text("", encoding="utf-8")

    monkeypatch.setattr(release_mod, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(
        release_mod, "_run", lambda label, args, env=None: None
    )
    monkeypatch.setattr(
        release_mod,
        "_assert_smoke_payload",
        lambda output_path, **kwargs: seen.update(kwargs),
    )

    assert release_mod.main(["--skip-live", "--require-rust-ports"]) == 0
    assert seen.get("require_rust_ports") is True
