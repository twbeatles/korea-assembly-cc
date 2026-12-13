# -*- coding: utf-8 -*-
"""PyInstaller spec 빌드 계약 회귀 (docs/BUILD_TROUBLESHOOTING.md §2.2·§2.3).

로컬 3.15 빌드에서 PATH 의 다른 버전 python3t.dll(C:\\Python314, 3.14t)이 번들되어
frozen EXE 가 `DLL load failed while importing _rust` 로 죽은 문제를 다시 만들지 않는다.
"""

from __future__ import annotations

import re
from pathlib import Path

SPEC_PATH = Path(__file__).resolve().parents[1] / "subtitle_extractor.spec"
SPEC = SPEC_PATH.read_text(encoding="utf-8")


def _extract_assignment(name: str) -> str:
    match = re.search(rf"^{name} = (.+)$", SPEC, re.MULTILINE)
    assert match, f"{name} assignment missing in spec"
    return match.group(1)


def test_python3t_dll_comes_from_current_interpreter_abi3t_compat() -> None:
    assert "os.path.join(sys.base_prefix, 'abi3t-compat', 'python3t.dll')" in SPEC
    # python-build-standalone(uv) 배포판은 prefix 루트에 둔다.
    assert "os.path.join(sys.base_prefix, 'python3t.dll')" in SPEC
    # 같은 이름이 이미 수집돼 있어도 교체해야 한다(이전 구현은 존재하면 추가를 건너뛰었다).
    assert "_binary_basename(b) != _py3t_dest" in SPEC
    assert "a.binaries.append((_py3t_dest, _py3t_dll, 'BINARY'))" in SPEC


def test_foreign_free_threaded_runtime_pattern() -> None:
    pattern_source = _extract_assignment("_FOREIGN_FT_RUNTIME")
    literal = re.search(r"re\.compile\(r'(.+)'\)", pattern_source)
    assert literal, pattern_source
    pattern = re.compile(literal.group(1))
    assert pattern.fullmatch("python314t.dll")
    assert pattern.fullmatch("python315t.dll")
    assert not pattern.fullmatch("python315.dll")
    assert not pattern.fullmatch("python3t.dll")
    assert not pattern.fullmatch("python3.dll")
    assert "_FOREIGN_FT_RUNTIME.fullmatch(_binary_basename(b))" in SPEC


def test_upx_excludes_native_runtime_and_rust_extension() -> None:
    assert "upx_exclude=_UPX_EXCLUDE" in SPEC
    block = SPEC[SPEC.index("_UPX_EXCLUDE = [") : SPEC.index("]", SPEC.index("_UPX_EXCLUDE = ["))]
    for name in ("'_rust.pyd'", "'python3.dll'", "'python3t.dll'", "'vcruntime140.dll'"):
        assert name in block, name
    assert "f'python{sys.version_info.major}{sys.version_info.minor}.dll'" in block


def test_fallback_commit_module_is_bundled() -> None:
    assert "'core.fallback_commit'," in SPEC


def test_missing_interpreter_python3t_with_foreign_copy_fails_the_build() -> None:
    assert "raise SystemExit(" in SPEC
    assert "BUILD_TROUBLESHOOTING.md" in SPEC


def test_fast_rust_extensions_are_collected_with_skip_warning() -> None:
    for name in (
        "fa_core_text_utils_get_word_diff.pyd",
        "fa_core_text_utils_flatten_subtitle_text.pyd",
    ):
        assert name in SPEC, name
    # 철회 포트(extract_incremental)는 번들에 넣지 않는다. R-1 재포트 시 복구.
    exts_block = SPEC[SPEC.index("_FAST_RUST_EXTS = [") : SPEC.index("]", SPEC.index("_FAST_RUST_EXTS = ["))]
    assert "extract_incremental_text_from_history.pyd" not in exts_block
    assert "R-1" in exts_block
    # 목적 경로는 스왑 블록의 '../.fast/lib' 계산과 일치해야 한다.
    assert "('.fast/lib/' + _ext, _ext_path, 'BINARY')" in SPEC
    # .pyd 부재 시 조용한 저속 빌드 방지를 위해 빌드 로그에 경고를 남긴다.
    assert "frozen exe falls back to Python" in SPEC


def test_rust_port_binaries_match_hash_manifest() -> None:
    import hashlib

    manifest_path = (
        Path(__file__).resolve().parents[1] / ".fast" / "lib" / "SHA256SUMS.txt"
    )
    assert manifest_path.is_file(), (
        "해시 manifest가 없다. python scripts/record_rust_port_hashes.py 실행 후 커밋할 것"
    )
    expected: dict[str, str] = {}
    for line in manifest_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, name = line.split(None, 1)
        expected[name.strip()] = digest.strip().lower()
    # 철회된 extract 포트는 R-1 재포트용 보관 파일이라 manifest 대상이 아니다.
    assert set(expected) == {
        "fa_core_text_utils_get_word_diff.pyd",
        "fa_core_text_utils_flatten_subtitle_text.pyd",
    }
    for name, digest in expected.items():
        path = manifest_path.parent / name
        assert path.is_file(), f"manifest에 적힌 바이너리가 없다: {name}"
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        assert actual == digest, (
            f"{name} 해시 불일치(재빌드됨?). "
            "python scripts/record_rust_port_hashes.py 실행 후 변경분을 함께 커밋할 것"
        )
