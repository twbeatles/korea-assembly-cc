# -*- mode: python ; coding: utf-8 -*-
"""
국회 의사중계 자막 추출기 PyInstaller Build Spec

버전과 EXE 이름은 README.md 첫 줄과 동기화됩니다.
정적 분석 전용 `typings/`와 workspace temp(`.pytest_tmp`)는 번들에 포함하지 않습니다.
`portable.flag`, `settings.ini`, `session_recovery.json`, `.storage_probe` 같은 저장소/runtime state는 런타임 전용이며 번들에 포함하지 않습니다.
생중계 목록 자동 갱신, 공통 URL policy 기반 시작/프리셋/히스토리 검증,
reset/merge/runtime flush hardening,
persistent snapshot/terminal queue/conditional FTS rebuild/smoke CLI/constructor smoke는 런타임 로직 변경만 포함하며,
README/assets 외 추가 datas는 필요하지 않습니다.
smoke CLI는 표준 라이브러리 argparse/json/ctypes와 기존 PySide6/Selenium/Core/UI import surface만 사용합니다.
facade 뒤 내부 구현은 `core.database_impl`, `core.subtitle_pipeline_impl`,
`core.capture_contracts`, `ui.main_window_impl.persistence_runtime_*` hidden import로 고정합니다.
SOLID 분할 후 `core.config_impl`, `ui.themes_impl`, `ui.main_window_impl.runtime_lifecycle_*`, `persistence_session_*`, `persistence_exports_*`, `database_dialogs_*`도 hidden import에 포함합니다.
DB mixin 타입 계약용 `core.database_impl.contracts`는 런타임 import 표면에 포함합니다.
시작 URL/프리셋/히스토리 sanitize 공통 정책용 `core.url_policy`와 selector 검증용
`core.selector_policy`도 hidden import에 포함합니다.
로그 정책(`core.logging_utils.safe_log_text`, LOG_FILE_LEVEL/SUBTITLE_LOG_LEVEL)과
runtime archive GC·hydrate 상한·exit 가드는 런타임 로직이며 번들 datas 추가 없음.
`scripts/check_live_list_drift.py`, `scripts/run_release_verification.py`,
`.github/workflows/ci.yml`, `docs/RELEASE_CHECKLIST.md`, `PROJECT_AUDIT*.md` 는
개발/검증/문서용이며 frozen 번들에 포함하지 않습니다.
해당 스크립트의 drift strict/offline/skip-build 옵션도 소스 검증 경로 전용입니다.

빌드 명령: pyinstaller --clean subtitle_extractor.spec
"""

import os
import sys
import re
from pathlib import Path

block_cipher = None


def _load_version_from_readme(default: str = "16.16.0") -> str:
    spec_path = Path(globals().get("__file__", "subtitle_extractor.spec")).resolve()
    readme_path = spec_path.parent / "README.md"
    try:
        first_line = readme_path.read_text(encoding="utf-8").splitlines()[0]
    except Exception:
        return default
    match = re.search(r"\bv(\d+(?:\.\d+)*)", first_line, re.IGNORECASE)
    return match.group(1) if match else default


APP_VERSION = _load_version_from_readme()
APP_ENTRYPOINT = "국회의사중계 자막.py"
APP_EXE_NAME = f"국회의사중계자막추출기 v{APP_VERSION}"

# 제외할 모듈 (경량화)
EXCLUDES = [
    # 불필요한 대형 라이브러리
    'matplotlib', 'numpy', 'pandas', 'scipy', 'PIL', 'cv2',
    'tkinter', 'tk', 'tcl',
    'IPython', 'jupyter', 'notebook',
    'pytest', 'unittest', 'test',
    # Qt 불필요 모듈
    'PySide6.QtBluetooth', 'PySide6.QtDesigner', 'PySide6.QtHelp',
    'PySide6.QtMultimedia', 'PySide6.QtMultimediaWidgets',
    'PySide6.QtNfc', 'PySide6.QtOpenGL',
    'PySide6.QtPositioning', 'PySide6.QtPrintSupport',
    'PySide6.QtQml', 'PySide6.QtQuick', 'PySide6.QtQuickWidgets',
    'PySide6.QtRemoteObjects', 'PySide6.QtSensors', 'PySide6.QtSerialPort',
    'PySide6.QtSql', 'PySide6.QtSvg', 'PySide6.QtTest', 'PySide6.QtWebChannel',
    'PySide6.QtWebEngine', 'PySide6.QtWebEngineCore', 'PySide6.QtWebEngineWidgets',
    'PySide6.QtWebSockets', 'PySide6.QtXml', 'PySide6.Qt3DCore',
    'PySide6.Qt3DAnimation', 'PySide6.Qt3DExtras', 'PySide6.Qt3DInput',
    'PySide6.Qt3DLogic', 'PySide6.Qt3DRender',
    # 기타
    'lib2to3', 'pydoc', 'doctest',
    'pkg_resources', 'setuptools', 'distutils',
]

# 숨겨진 import 명시
HIDDEN_IMPORTS = [
    'database',
    'docx',
    'docx.shared',
    'docx.enum.text',
    'argparse',
    'ctypes',
    'core.capture_contracts',
    'core.config',
    'core.update_manifest',
    'core.update_installer',
    'core.process_wait',
    'core.runtime_archive_owner',
    'scripts.apply_update',
    'cryptography',
    'cryptography.hazmat.primitives.asymmetric.ed25519',
    'core.database_manager',
    'core.database_impl',
    'core.database_impl.contracts',
    'core.database_impl.core',
    'core.database_impl.fts',
    'core.database_impl.schema',
    'core.database_impl.search_stats',
    'core.database_impl.sessions',
    'core.config_impl',
    'core.config_impl.app_config',
    'core.config_impl.storage',
    'core.config_impl.version',
    'core.database_result',
    'core.file_io',
    'core.hwpx_export',
    'core.export_text',
    'core.subtitle_row_split',
    'core.subtitle_confirmation',
    'core.fallback_commit',
    'core.unconfirmed_fallback',
    'core.live_capture',
    'core.live_capture_impl',
    'core.live_capture_impl.ledger',
    'core.live_capture_impl.models',
    'core.live_capture_impl.reconcile',
    'core.live_list',
    'core.committee_catalog',
    'core.logging_utils',
    'core.models',
    'core.reflow',
    'core.selector_policy',
    'core.subtitle_pipeline',
    'core.subtitle_pipeline_impl',
    'core.subtitle_pipeline_impl.entries',
    'core.subtitle_pipeline_impl.entry_policy',
    'core.subtitle_pipeline_impl.history',
    'core.subtitle_pipeline_impl.incremental',
    'core.subtitle_pipeline_impl.types',
    'core.text_utils',
    'core.timestamp_blocks',
    'core.url_policy',
    'core.utils',
    'selenium.common.exceptions',
    'selenium.webdriver.chrome.webdriver',
    'selenium.webdriver.chrome.options',
    'selenium.webdriver.chrome.service',
    'selenium.webdriver.chromium.webdriver',
    'selenium.webdriver.common.by',
    'selenium.webdriver.common.driver_finder',
    'selenium.webdriver.support.ui',
    'selenium.webdriver.support.expected_conditions',
    'ui.dialogs',
    'PySide6.QtNetwork',  # LiveBroadcastDialog(QNetworkAccessManager) 경로
    'ui.main_window',
    'ui.main_window_capture',
    'ui.main_window_common',
    'ui.main_window_database',
    'ui.main_window_impl',
    'ui.main_window_impl.capture_browser',
    'ui.main_window_impl.capture_dom',
    'ui.main_window_impl.capture_live',
    'ui.main_window_impl.capture_observer',
    'ui.main_window_impl.contracts',
    'ui.main_window_impl.database_dialogs',
    'ui.main_window_impl.database_dialogs_base',
    'ui.main_window_impl.database_dialogs_history',
    'ui.main_window_impl.database_dialogs_search',
    'ui.main_window_impl.database_dialogs_stats_merge',
    'ui.main_window_impl.database_worker',
    'ui.main_window_impl.pipeline_messages',
    'ui.main_window_impl.pipeline_queue',
    'ui.main_window_impl.pipeline_state',
    'ui.main_window_impl.pipeline_stream',
    'ui.main_window_impl.persistence_exports',
    'ui.main_window_impl.persistence_exports_dispatch',
    'ui.main_window_impl.persistence_exports_documents',
    'ui.main_window_impl.persistence_exports_session',
    'ui.main_window_impl.persistence_exports_text',
    'ui.main_window_impl.persistence_runtime',
    'ui.main_window_impl.persistence_runtime_archive',
    'ui.main_window_impl.persistence_runtime_hydration',
    'ui.main_window_impl.persistence_runtime_manifest',
    'ui.main_window_impl.persistence_runtime_readers',
    'ui.main_window_impl.persistence_runtime_segments',
    'ui.main_window_impl.persistence_session',
    'ui.main_window_impl.persistence_session_backup',
    'ui.main_window_impl.persistence_session_deferred',
    'ui.main_window_impl.persistence_session_load',
    'ui.main_window_impl.persistence_session_recovery',
    'ui.main_window_impl.persistence_session_save',
    'ui.main_window_impl.persistence_tools',
    'ui.main_window_impl.runtime_driver',
    'ui.main_window_impl.runtime_lifecycle',
    'ui.main_window_impl.runtime_lifecycle_background',
    'ui.main_window_impl.runtime_lifecycle_common',
    'ui.main_window_impl.runtime_lifecycle_detached',
    'ui.main_window_impl.runtime_lifecycle_extraction',
    'ui.main_window_impl.runtime_lifecycle_shutdown',
    'ui.main_window_impl.runtime_lifecycle_stop',
    'ui.main_window_impl.runtime_lifecycle_watch',
    'ui.main_window_impl.runtime_state',
    'ui.main_window_impl.ui',
    'ui.main_window_impl.ui.help',
    'ui.main_window_impl.ui.history_presets',
    'ui.main_window_impl.ui.layout',
    'ui.main_window_impl.ui.menus',
    'ui.main_window_impl.ui.runtime_controls',
    'ui.main_window_impl.ui.theme_status',
    'ui.main_window_impl.ui.tray',
    'ui.main_window_impl.view_editing',
    'ui.main_window_impl.view_render',
    'ui.main_window_impl.view_search',
    'ui.main_window_persistence',
    'ui.main_window_pipeline',
    'ui.main_window_types',
    'ui.main_window_ui',
    'ui.main_window_view',
    'ui.themes',
    'ui.themes_impl',
    'ui.themes_impl.api',
    'ui.themes_impl.palettes',
    'ui.themes_impl.template',
    'ui.icons',
    'ui.qt_translation',
    'ui.widgets',
    'win32com',
    'win32com.client',
    'pythoncom',
    'queue',
    'threading',
    'json',
    'logging',
]

a = Analysis(
    [APP_ENTRYPOINT],
    pathex=[],
    binaries=[],
    # Config.VERSION이 README 첫 줄에서 버전을 읽으므로 빌드 산출물에도 함께 포함한다.
    # HWPX 기본 내보내기는 assets/hwpx/header.xml 템플릿을 사용한다.
    # portable.flag / settings.ini / session_recovery.json / .storage_probe / subtitle_history.db /
    # url_history.json / committee_presets.json / logs / sessions / backups / .pytest_tmp 는 런타임 또는 workspace temp
    # 산출물이라 frozen 번들에 포함하지 않는다.
    # typings/ 는 pyright/Pylance 전용 로컬 stub이므로 frozen 번들에는 포함하지 않는다.
    datas=[('README.md', '.'), ('assets/icon.ico', 'assets'), ('assets/hwpx', 'assets/hwpx'), ('assets/ui', 'assets/ui')],
    hiddenimports=HIDDEN_IMPORTS + ['sqlite3'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

# Python 3.15 abi3t: cryptography _rust.pyd 는 python3t.dll 을 import 하는데
# PyInstaller 가 자동으로 모으지 않거나, PATH 에 있는 다른 Python(예: C:\Python314,
# 3.14 free-threaded → python314t.dll forward) 사본을 집어 온다. 그 사본은 3.15
# 런타임에서 "DLL 초기화 루틴 실패/프로시저 없음"으로 _rust import 를 깨뜨린다.
# 항상 빌드 인터프리터의 사본으로 교체하고, 함께 끌려온 free-threaded 런타임
# DLL(python3XXt.dll)은 제거한다(이 앱은 GIL 인터프리터로 빌드한다).
# 상세: docs/BUILD_TROUBLESHOOTING.md §2.1·§2.2
_PY3T_CANDIDATES = [
    # python.org 설치본 (actions/setup-python 포함)
    os.path.join(sys.base_prefix, 'abi3t-compat', 'python3t.dll'),
    # python-build-standalone(uv 등) 배포판은 루트에 둔다
    os.path.join(sys.base_prefix, 'python3t.dll'),
]
_py3t_dll = next((path for path in _PY3T_CANDIDATES if os.path.isfile(path)), None)
_py3t_dest = 'python3t.dll'
_FOREIGN_FT_RUNTIME = re.compile(r'python3\d+t\.dll')


def _binary_basename(entry) -> str:
    return os.path.basename(str(entry[0] or '')).lower()


def _binary_source(entry) -> str:
    return os.path.normcase(os.path.abspath(str(entry[1] or '')))


if _py3t_dll:
    a.binaries = [
        b for b in a.binaries
        if _binary_basename(b) != _py3t_dest
        and not _FOREIGN_FT_RUNTIME.fullmatch(_binary_basename(b))
    ]
    a.binaries.append((_py3t_dest, _py3t_dll, 'BINARY'))
else:
    _foreign_py3t = [
        _binary_source(b) for b in a.binaries if _binary_basename(b) == _py3t_dest
    ]
    if _foreign_py3t:
        raise SystemExit(
            'python3t.dll for the build interpreter was not found under '
            f'{sys.base_prefix}, but PyInstaller collected {_foreign_py3t} from PATH. '
            'That copy belongs to another Python and breaks cryptography._rust in the '
            'frozen exe. See docs/BUILD_TROUBLESHOOTING.md section 2.2.'
        )

# 불필요한 바이너리 제거 (추가 경량화)
a.binaries = [x for x in a.binaries if not any(
    exc in x[0].lower() for exc in [
        'qt6webengine', 'qt6designer', 'qt6quick', 'qt6qml',
        'qt6multimedia', 'qt6pdf', 'qt6positioning',
        'd3dcompiler', 'opengl32sw',
    ]
)]

# fast-anything Rust 확장 (.pyd) 포함: python3t 필터/제거 블록보다 뒤에 추가해야
# _FOREIGN_FT_RUNTIME 정리에 휩쓸리지도, python3t.dll 교체를 방해하지도 않는다.
# .pyd가 없으면(verify 전 등) 조용히 건너뛰어 frozen 빌드가 깨지지 않는다.
_FAST_RUST_EXTS = [
    'fa_core_text_utils_get_word_diff.pyd',
    'fa_core_text_utils_flatten_subtitle_text.pyd',
    # 철회 포트(`extract_incremental_text_from_history`, 공백 판정 발산)는
    # 번들에 넣지 않는다. R-1 재포트 시 이 목록에 복구한다. `.pyd` 파일과
    # Rust 소스는 `.fast/ports/.../`와 `.fast/lib/`에 보관한다.
]
for _ext in _FAST_RUST_EXTS:
    _ext_path = os.path.join(SPECPATH, '.fast', 'lib', _ext)
    if os.path.isfile(_ext_path):
        # 목적 경로를 소스트리와 같은 '.fast/lib'으로 맞춰 frozen(_MEIPASS)과
        # 개발 트리 모두에서 스왑 블록의 '../.fast/lib' 계산과 일치시킨다.
        a.binaries.append(('.fast/lib/' + _ext, _ext_path, 'BINARY'))
    else:
        # 기능 폴백은 되지만 저속 바이너리가 되므로 빌드 로그에 남긴다.
        # 릴리스 게이트(release.yml frozen smoke의 rust_ports 검사)가 최종 차단한다.
        print(f'WARNING: fast-anything Rust extension missing, frozen exe falls back to Python: {_ext}')
del _ext, _ext_path

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

# UPX 압축 제외 목록 (basename 일치).
# - cryptography `_rust.pyd`(Rust 확장, TLS 콜백 보유)와 Python 런타임/forwarder DLL,
#   VC 런타임은 압축 이득이 작고 UPX 압축 시 로더 문제 위험만 있다. frozen 업데이트
#   서명 검증이 `_rust` 를 쓰므로 여기서 깨지면 --smoke 가 dependency_import 로 죽는다.
# UPX 가 설치되지 않은 환경(CI release runner)에서는 영향이 없다.
_UPX_EXCLUDE = [
    '_rust.pyd',
    # fast-anything Rust 확장: UPX 압축 시 로더 문제 위험만 있고 이득이 작다.
    'fa_core_text_utils_get_word_diff.pyd',
    'fa_core_text_utils_flatten_subtitle_text.pyd',
    'fa_core_subtitle_pipeline_impl_incremental_extract_incremental_text_from_history.pyd',
    f'python{sys.version_info.major}{sys.version_info.minor}.dll',
    'python3.dll',
    'python3t.dll',
    'vcruntime140.dll',
    'vcruntime140_1.dll',
]

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name=APP_EXE_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,  # Windows에서는 strip 비활성화
    upx=True,  # UPX 압축 사용 (설치되어 있다면)
    upx_exclude=_UPX_EXCLUDE,
    runtime_tmpdir=None,
    console=False,  # 콘솔 창 숨김 (GUI 앱)
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    # 아이콘 설정 (있을 경우)
    icon='assets/icon.ico',
)
