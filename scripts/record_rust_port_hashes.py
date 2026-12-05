# -*- coding: utf-8 -*-
"""fast-anything Rust 확장(.pyd) 해시 manifest 생성.

커밋된 바이너리의 무결성을 고정한다. `.pyd`를 재빌드하면 해시가 바뀌므로
이 스크립트로 manifest를 다시 생성하고, 변경분을 함께 커밋해야 한다.
검증은 `tests/test_build_spec_contract.py`가 담당한다.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
LIB_DIR = REPO_ROOT / ".fast" / "lib"
MANIFEST_PATH = LIB_DIR / "SHA256SUMS.txt"

EXTENSION_NAMES = (
    "fa_core_text_utils_get_word_diff.pyd",
    "fa_core_text_utils_flatten_subtitle_text.pyd",
    (
        "fa_core_subtitle_pipeline_impl_incremental_"
        "extract_incremental_text_from_history.pyd"
    ),
)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    lines: list[str] = []
    for name in EXTENSION_NAMES:
        path = LIB_DIR / name
        if not path.is_file():
            raise FileNotFoundError(f"missing Rust extension: {path}")
        lines.append(f"{_sha256_file(path)}  {name}\n")
    MANIFEST_PATH.write_text("".join(lines), encoding="utf-8", newline="\n")
    print(f"wrote {MANIFEST_PATH} ({len(lines)} files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
