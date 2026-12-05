# 🏛️ 국회 의사중계 자막 추출기 (Korea Assembly CC) v16.14.20

대한민국 국회 의사중계 웹사이트의 **실시간 AI 자막**을 수집·정리·검색하고 파일로 저장하는 PySide6 기반 데스크톱 프로그램입니다. 국회 회의와 발언을 실시간으로 기록하거나, 후속 검토를 위한 자막 파일이 필요한 기자·연구자·시민단체·일반 사용자를 위해 만들었습니다.

수집한 자막은 TXT, SRT, VTT, DOCX, HWPX, HWP, RTF, JSON 세션으로 저장할 수 있습니다. Python과 Chrome을 설치한 뒤 아래 설치 방법의 명령으로 바로 실행할 수 있으며, 최신 배포본은 [GitHub Releases](https://github.com/twbeatles/korea-assembly-cc/releases)에서 받을 수 있습니다.  
별도 프로그램 설치 없이 브라우저에서 바로 사용하고 싶다면 [Chrome 확장 프로그램](https://chromewebstore.google.com/detail/khchppfkjljacdhohihlpkbbkddmoghk)을 이용할 수도 있습니다.

![Python](https://img.shields.io/badge/Python-3.10+-blue)
![PySide6](https://img.shields.io/badge/GUI-PySide6-green)
![Selenium](https://img.shields.io/badge/Automation-Selenium-orange)
![Platform](https://img.shields.io/badge/Platform-Windows-lightgrey)
[![Chrome Web Store](https://img.shields.io/badge/Chrome%20웹%20스토어-확장프로그램-4285F4?logo=googlechrome&logoColor=white)](https://chromewebstore.google.com/detail/khchppfkjljacdhohihlpkbbkddmoghk)

---

## 📋 목차

- [관련 프로젝트: Chrome 확장 프로그램](#-관련-프로젝트-chrome-확장-프로그램)
- [주요 기능](#-주요-기능)
- [활용 사례](#-활용-사례)
- [설치 방법](#-설치-방법)
- [사용 방법](#-사용-방법)
- [단축키](#️-단축키)
- [저장 형식](#-저장-형식)
- [데이터 정확성 및 한계](#-데이터-정확성-및-한계)
- [문제 해결](#-문제-해결)
- [빌드 (EXE)](#️-빌드-exe)
- [개발 및 검증](#-개발-및-검증)
- [변경 이력](#-변경-이력)

---

## 🌐 관련 프로젝트: Chrome 확장 프로그램

별도의 Python 설치나 프로그램 다운로드 없이, **Chrome 웹 브라우저에서 원클릭으로 설치**하여 의사중계 시청과 동시에 우측 패널에서 자막을 실시간으로 확인하고 복사·저장할 수 있는 공식 확장 프로그램도 제공됩니다.

- 🧩 **Chrome 웹 스토어:** [국회 AI 자막 추출기 설치하기](https://chromewebstore.google.com/detail/khchppfkjljacdhohihlpkbbkddmoghk)
- 💻 **확장 소스코드 저장소:** [twbeatles/korea-assembly-cc-chrome (GitHub)](https://github.com/twbeatles/korea-assembly-cc-chrome)
- **주요 특징:**
  - **원클릭 설치:** Chrome 웹 스토어에서 바로 추가 가능 (별도 Python 환경 설정 불필요)
  - **페이지 내 통합 패널:** 국회 의사중계 영상 바로 옆에 우측 패널로 자막 및 실시간 인식 내용 동시 표시
  - **빠른 복사 및 내보내기:** 최근 N줄 즉시 복사, TXT, SRT, VTT, MD, CSV, JSON 내보내기 지원
  - **크로스 플랫폼:** Windows, macOS, Linux 등 Chrome 브라우저가 실행되는 모든 환경 지원

### 🔍 어떤 프로그램을 선택해야 할까요?

| 비교 항목 | PC 데스크톱 프로그램 (현재 저장소) | Chrome 확장 프로그램 (korea-assembly-cc-chrome) |
| :--- | :--- | :--- |
| **형태** | Windows 독립 GUI 데스크톱 프로그램 (PySide6) | Chrome 브라우저 확장 프로그램 (Manifest V3) |
| **설치 방법** | [GitHub Releases](https://github.com/twbeatles/korea-assembly-cc/releases)에서 EXE 다운로드 또는 Python 실행 | [Chrome 웹 스토어](https://chromewebstore.google.com/detail/khchppfkjljacdhohihlpkbbkddmoghk) 원클릭 설치 (가장 간편) |
| **수집 환경** | 백그라운드(헤드리스) 또는 브라우저 자동 제어 수집 | 의사중계 시청 중 우측 페이지 패널에서 바로 수집 |
| **내보내기 형식** | TXT · SRT · VTT · **DOCX · HWPX · HWP · RTF** · JSON | TXT · SRT · VTT · JSON · MD · CSV |
| **저장소** | 로컬 파일 및 SQLite 데이터베이스 | 브라우저 로컬 스토리지 (IndexedDB) |
| **추천 상황** | 영상 시청 없이 백그라운드에서 장시간 수집하거나 한글/워드 보고서 문서가 필요한 경우 | 중계 영상을 시청하며 간편하게 자막을 확인·복사·저장하려는 경우 |

---

## ✨ 주요 기능

### 🎯 실시간 자막 추출
- 국회 의사중계 AI 자막을 실시간으로 캡처 — 고정 키가 있는 행은 즉시, 일반 자막(본회의)은 같은 텍스트가 2회 보이거나 0.4초 유지되면 저장하고, 계속 바뀌는 중에도 최대 2초 안에 저장
- 발언자 전환을 자동 감지해 자막을 구분 저장
- 중복 자막 자동 제거 및 스마트 이어붙이기
- 수집 중 연결 끊김 시 자동 재연결 — 상태바에 🟢 연결됨 / 🔴 끊김 / 🟡 재연결 중 표시. 최초 Chrome/네트워크 오류도 같은 횟수로 재시도하며, 비중계·자막 요소 없음은 즉시 안내하고 재시도하지 않습니다.

### 🏛️ 상임위원회 프리셋
- 본회의·상임위·특별위·청문회 URL을 원클릭으로 선택
- `📡 생중계 목록` — 현재 방송 중인 위원회를 목록에서 직접 선택 (30초마다 자동 갱신)
- 사용자 정의 프리셋 추가 및 관리

### 💾 다양한 저장 형식
TXT, SRT, VTT, DOCX, HWPX, HWP, RTF, JSON 세션

### 🔍 검색 및 편집
- 수집된 **전체 자막** 실시간 검색 (Ctrl+F)
- 키워드 하이라이트 / 알림 키워드 감지 시 토스트 알림
- 자막 편집, 삭제, 줄넘김 정리, 여러 세션 병합

### 🗄️ 세션 및 이력 관리
- 세션 저장/불러오기 — 언제든 중단 후 나중에 재개 가능
- 세션 저장 시 JSON과 함께 SQLite DB에 저장 → 과거 자막 전체 검색 및 세션 불러오기. 무저장 장기 수집의 복구 근거는 runtime archive입니다.
- 저장 도중 편집·수집이 계속되어도 revision 기준으로 미저장 변경을 정확히 유지하고, DB 재시도는 operation ID로 중복 저장 방지
- 대용량 JSON/runtime/DB 세션은 공통 byte·entry budget과 점진 DB 로드(progress/cancel)를 적용
- 5분마다 자동 백업(일반 세션: `backup_*.json`, 장시간 추출: runtime manifest/tail 복구 포인터), 비정상 종료 후 재시작 시 여러 복구 후보를 비교·선택
- 복구 포인터가 없거나 손상되면 `파일 → 백업에서 세션 복구...`에서 기존 백업을 검색합니다. 후보 검색은 백그라운드에서 실행하고 취소할 수 있으며, 취소·실패 시 현재 세션을 유지합니다. 정상 종료 후에는 자동 복구창을 반복 표시하지 않습니다.
- DB 히스토리에서 같은 세션의 저장 계보 (`[최신]`, `[이전 저장본 n/N]`) 확인

### ⚙️ 편의 기능
- **헤드리스 모드** — 브라우저 창을 숨기고 백그라운드에서 실행
- **실시간 저장** — 수집 중 즉시 파일에 기록 (`realtime_output/` 폴더)
- **자동 줄넘김 정리** — 타임스탬프 간격(30초/1분/2분/5분, 기본 1분)마다 문단을 나누고, 그 안의 자막은 한 문단으로 이어 붙여 표시 (기본 ON). 자막 화면·TXT/DOCX/HWPX/HWP/RTF 저장·클립보드 복사에 적용되며 SRT/VTT·세션 JSON·DB의 원본 자막은 바뀌지 않음
- 다크/라이트 테마, 글자 크기 조절
- 저장/백업/DB 파일은 실행 위치와 무관하게 앱 기준 경로에 저장
- preview sequence gap을 감지해 최신 full DOM snapshot으로 복구하고, drop/gap/salvage 품질 진단을 세션에 기록
- 배포 빌드는 도움말의 `업데이트 확인...`에서 Ed25519 서명 manifest와 EXE SHA-256을 검증한 뒤 사용자 승인 시에만 설치; smoke 실패 시 기존 EXE 자동 복원

---

## 💡 활용 사례

- 국회 생중계의 회의·발언을 실시간으로 기록하고 나중에 다시 검토
- 관심 키워드를 모니터링하고 관련 자막을 빠르게 검색
- 연구·보도·시민 활동을 위한 자막 초안과 발언 기록 수집
- 영상 자막 표준인 SRT/VTT 또는 문서 형식으로 내보내 후속 편집·공유
- 수집한 세션을 JSON/SQLite 이력으로 보관하고 필요한 구간을 재확인

이 도구는 자막을 수집하고 정리하는 기능에 집중합니다. 특정 정치인·정당·정책에 대한 평가나 분석을 제공하지 않습니다.

---

## 📦 설치 방법

### 1. Python 설치

Python **3.10 이상**에서 동작합니다. 전체 CI는 Windows/Python **3.15**이며, 호환성 작업은 Windows/3.10과 macOS·Linux/3.15에서 핵심 회귀·격리 저장소 창 생성 smoke를 실행하도록 구성했습니다. 실제 CI 통과 여부는 해당 실행 결과로 확인하세요.
개발·검증·빌드 시 `requirements-dev.txt` 핀을 그대로 설치하세요.  
[Python 공식 사이트](https://www.python.org/downloads/)에서 다운로드하세요.

### 2. 의존성 설치

```bash
pip install -r requirements-dev.txt
```

최소 실행만 필요한 경우:

```bash
pip install PySide6 selenium cryptography
```

### 3. 선택 기능 참고

| 기능 | 필요 패키지 |
|------|------------|
| HWPX 저장 | 추가 설치 없음 (기본 내장) |
| DOCX 저장 | `python-docx` (requirements-dev.txt에 포함) |
| HWP 저장 | `pywin32` + 한컴오피스 (Windows 전용) |

### 4. Chrome 브라우저

Chrome이 설치되어 있어야 합니다. Selenium 4.x가 WebDriver를 자동으로 관리하므로 별도 설치는 불필요합니다.

---

## 🚀 사용 방법

### 1단계: 프로그램 실행

```bash
python "국회의사중계 자막.py"
```

### 2단계: 위원회 선택

세 가지 방법 중 선택합니다.

**방법 A — 프리셋 사용 (권장)**
1. `📋 상임위` 버튼 클릭
2. 원하는 위원회 선택 (예: 본회의, 법제사법위원회)
3. URL이 자동으로 입력됨

**방법 B — 직접 URL 입력**
URL 입력창에 국회 의사중계 주소를 입력합니다.  
예: `https://assembly.webcast.go.kr/main/player.asp?xcode=10`

**방법 C — 생중계 목록 선택**
1. `📡 생중계 목록` 버튼 클릭
2. 현재 방송 중인 위원회 선택
3. URL이 자동으로 입력됨 (목록은 30초마다 자동 갱신)

> `종료/예정` 항목은 확인 후 URL만 입력되며 즉시 재생되지 않습니다.

### 3단계: 옵션 설정

URL·선택자·실시간 저장·헤드리스 모드는 추출 **시작 전**에 설정합니다. 표시 옵션과 타임스탬프 간격은 수집 중에도 변경할 수 있습니다.

| 옵션 | 기본값 | 설명 |
|------|--------|------|
| 자동 스크롤 | ON | 새 자막 추가 시 자동으로 아래로 스크롤 |
| 자동 줄넘김 정리 | ON | 타임스탬프 블록 단위로 자막을 한 문단으로 이어 붙여 표시·저장 |
| ⏱️ 타임스탬프 간격 | 1분 | 새 문단·`[HH:MM:SS]`를 시작하는 간격 (수집 중에도 변경 가능) |
| 실시간 저장 | OFF | 수집 중 즉시 파일에 저장 |
| 헤드리스 모드 | OFF | 브라우저 창 숨기고 백그라운드 실행 |

### 4단계: 추출 시작

`▶ 시작` 버튼 또는 **F5** 키를 누릅니다.

상태바에서 진행 상황을 확인합니다.
- `🔍 현재 생중계 감지 중...` — 생중계 URL 자동 탐지 진행 중
- `자막 모니터링 중` — 정상 수집 중
- `⏳` 표시 자막 — 아직 확정되지 않은 진행 중 자막

### 5단계: 저장

추출 완료 후 파일명이 자동으로 제안됩니다.

HWP 저장이 실패하면 기존 파일은 유지됩니다. 세션 병합은 선택한 파일 중 읽을 수 없거나 손상된 파일이 있으면 현재 자막을 유지하고 원인을 안내합니다. 일반 세션 JSON과 runtime manifest를 병합할 수 있으며, 전체 입력에 공통 크기·자막 수 제한이 적용됩니다. 프리셋은 파일 저장에 성공한 뒤 반영되며, 이름 변경으로 다른 사용자 프리셋을 덮어쓸 때는 확인합니다.

| 메뉴 | 단축키 | 형식 |
|------|--------|------|
| 파일 → TXT 저장 | Ctrl+S | 타임스탬프 포함 텍스트 |
| 파일 → SRT 저장 | — | 영상 자막 표준 형식 |
| 파일 → DOCX 저장 | — | Word 문서 |
| 파일 → HWPX 저장 | — | 한글 문서 (기본 포맷) |
| 파일 → 세션 저장 | Ctrl+Shift+S | 전체 세션 (나중에 불러오기 가능) |

---

## ⌨️ 단축키

### 기본 조작

| 단축키 | 기능 |
|--------|------|
| **F5** | 추출 시작 |
| **Escape** | 검색창 닫기 / 추출 중지 |
| **Ctrl+Q** | 프로그램 종료 |

### 검색 및 편집

| 단축키 | 기능 |
|--------|------|
| **Ctrl+F** | 검색창 열기 |
| **F3** | 다음 검색 결과 |
| **Shift+F3** | 이전 검색 결과 |
| **Ctrl+E** | 자막 편집 |
| **Delete** | 자막 삭제 |
| **Ctrl+Shift+C** | 전체 자막 복사 |
| **Ctrl+C** | 선택한 텍스트 복사 |

### 저장

| 단축키 | 기능 |
|--------|------|
| **Ctrl+S** | TXT 저장 |
| **Ctrl+Shift+S** | 세션 저장 |
| **Ctrl+O** | 세션 불러오기 |
| **Ctrl+Shift+M** | 자막 병합 |

### 보기

| 단축키 | 기능 |
|--------|------|
| **Ctrl+T** | 테마 전환 (다크/라이트) |
| **Ctrl++** | 글자 크기 키우기 |
| **Ctrl+-** | 글자 크기 줄이기 |
| **F1** | 사용법 가이드 |

---

## 📄 저장 형식

| 형식 | 확장자 | 설명 | 추가 설치 |
|------|--------|------|-----------|
| TXT | .txt | 수집 시각(벽시계) 타임스탬프 텍스트 | 없음 |
| SRT | .srt | SubRip — **세션 첫 자막 기준 상대 타임코드** | 없음 |
| VTT | .vtt | WebVTT — **세션 첫 자막 기준 상대 타임코드** | 없음 |
| DOCX | .docx | Word 문서 | python-docx (소스·dev 빌드) |
| HWPX | .hwpx | 한글 문서 (기본 포맷) | 없음 |
| HWP | .hwp | 한글 문서 (COM) | pywin32 + 한컴오피스 (Windows) |
| RTF | .rtf | 서식 있는 텍스트 | 없음 |
| JSON | .json | 전체 세션 저장 (복원 가능) | 없음 |

> HWP 저장 시 한컴오피스가 없으면 자동으로 HWPX로 대체됩니다. RTF 파일도 한글에서 열 수 있습니다.  
> TXT/DOCX/HWP/HWPX 본문의 `[HH:MM:SS]` 는 수집 시각(벽시계)이며, SRT/VTT 큐 시간은 재생 동기화용 상대 시간입니다.  
> **배포 EXE**: DOCX는 빌드 환경에 `python-docx`가 포함되어야 합니다. 없으면 메뉴에서 설치 안내가 뜹니다.

---

## ⚠️ 데이터 정확성 및 한계

- 원본은 국회 의사중계 페이지에서 제공하는 **AI 자막**이므로 음성 인식·구두점·고유명사·발언자 구분에 오류가 포함될 수 있습니다.
- 이 프로그램의 결과는 공식 회의록이나 법적·공식 기록과 동일하지 않습니다. 인용·보도·분석 등 정확성이 중요한 용도에는 국회가 공개한 공식 회의록 또는 원본 영상과 대조하세요.
- 국회 의사중계 사이트의 화면 구조, 자막 제공 방식, 방송 상태가 바뀌면 수집 기능에 영향을 줄 수 있습니다.
- 타임스탬프와 발언자 구분은 수집 시점의 웹 자막 정보에 근거하므로, 최종 사용 전에 필요한 부분을 확인·수정해야 합니다.

---

## 🔧 문제 해결

### 자막이 표시되지 않음
1. 국회 의사중계 페이지에서 AI 자막이 활성화되어 있는지 확인
2. 현재 생중계가 진행 중인지 확인
3. `📡 생중계 목록`에서 방송을 직접 선택해보세요
4. `xcode`만 있는 URL은 시작 후 자동으로 생중계 주소를 보완합니다

### 연결이 자주 끊김
- 연결 끊김 시 자동으로 재연결을 시도합니다 (상태바에 🟡 표시)
- 지속된다면 네트워크 환경을 점검하세요

### Chrome 실행 오류
- Chrome 브라우저가 설치되어 있는지 확인하세요
- Selenium 4.x가 WebDriver를 자동 관리하므로 chromedriver를 별도로 설치할 필요가 없습니다

### 짧은 발화가 누락됨
- `네/예` 같은 1~2글자 발화는 수집됩니다
- `...`, `--`, `123`처럼 한글·영문이 없는 입력은 노이즈로 자동 차단됩니다

### HWP 저장 오류
- 한컴오피스와 `pywin32`가 모두 필요합니다
- 없으면 자동으로 HWPX로 저장되며, 저장 실패 시 RTF/DOCX/TXT 대체 선택 창이 나타납니다

---

## 🛠️ 빌드 (EXE)

```bash
pip install pyinstaller
pyinstaller subtitle_extractor.spec
# dist/국회의사중계자막추출기 v16.14.20.exe
```

**Portable 모드**: EXE 파일 옆에 `portable.flag` 파일을 만들어두면 로그·세션·DB·설정을 EXE 폴더에 저장합니다.  
**기본 실행**: `%LOCALAPPDATA%\AssemblySubtitle\Extractor` 에 저장됩니다.

---

## ✅ 개발 및 검증

```bash
pip install -r requirements-dev.txt
python scripts/install_git_hooks.py   # 푸시 전 pyright 훅 설치 (1회)
python scripts/check_before_push.py --pyright-only   # 푸시 전 수동 검사
pyright           # 정적 분석 (0 errors 기준)
pytest -q         # 회귀 테스트 전체 통과 기준 (in-process smoke 포함)
```

`git push` 시 pre-push 훅이 `pyright`를 실행하며 **errorCount > 0 이면 푸시가 거부**됩니다.  
CI(`.github/workflows/ci.yml`)도 push/PR 에서 pytest + pyright를 실행합니다.

에이전트/샌드박스 환경에서는 `*_subprocess` 회귀가 skip될 수 있습니다. 기본 `pytest -q`는 in-process smoke·pyright fallback으로 녹색을 유지합니다.

릴리스 전 전체 검증:

```bash
python scripts/run_release_verification.py
python scripts/run_release_verification.py --offline --skip-build --instantiate-window
python scripts/run_release_verification.py --with-live-smoke   # live contract smoke 명시 포함
```

릴리스 EXE에 Authenticode를 적용할 때는 인증서 개인 키를 코드에 넣지 않고 Windows 인증서 저장소를 사용합니다.

```powershell
python scripts/run_release_verification.py --skip-live --sign-thumbprint $env:KACC_SIGN_CERT_THUMBPRINT
```

업데이트 채널의 기본 manifest URL과 공개키는 배포 빌드에 내장됩니다. 개발 실행에서는 자동 설치를 하지 않으며, 업데이트 helper는 다음 시작 시 성공·rollback·실패 결과를 알려줍니다. 첫 updater 도입 이전 버전은 GitHub Releases에서 수동 설치가 필요합니다.

업데이트 도중 전원 차단 등으로 기존 바로가기가 실행되지 않으면, 일반 설치는 `%LOCALAPPDATA%\AssemblySubtitle\Extractor\updates`, portable은 EXE 옆 `.updates`에서 해당 업데이트의 `recover-update-helper-*.cmd`를 실행하세요. 이 복구 진입점은 EXE 교체 전에 만들어지며, 설치 EXE가 없을 때만 같은 디렉터리의 백업을 복원하고 재실행합니다. 이미 설치 EXE가 있으면 덮어쓰지 않습니다. 이 복구 파일은 이번 개선을 포함해 빌드한 버전부터 생성됩니다.

실시간 TXT는 새 자막을 시각과 함께 기록하고, 같은 자막의 확장은 `+ 추가 내용`, AI 정정은 `[정정 자막ID] 수정된 전체 내용`으로 남깁니다. 같은 관측·keepalive는 중복 기록하지 않습니다. 최종 정리본이 필요하면 수집 후 TXT 또는 세션 JSON을 저장하세요. 일반 JSON 불러오기는 공통 byte·entry 상한을 검사하며 진행 표시와 취소를 지원합니다. JSON 문법 파싱 자체는 완료 후 취소를 확인합니다.

Windows가 기본 지원 대상입니다. Windows ARM64에서는 소스 GUI·Chrome과 frozen EXE 창 생성 smoke를 검증했습니다. 실제 한컴 COM, Windows x64 빌드와 macOS/Linux는 별도 실기기 검증이 필요합니다. QtWebEngine이 없는 테스트 환경에서는 DOM fixture만 skip됩니다. 설치된 Chrome으로 같은 오프라인 검증을 실행하려면 PowerShell에서 `$env:KACC_TEST_BROWSER='chrome'; python -m pytest tests/test_capture_chrome_parity_p1.py tests/test_audit_remediation_20261103.py -q`를 사용하세요. 이 경로는 Selenium Manager가 드라이버를 준비할 때 네트워크를 사용할 수 있습니다.

자세한 아키텍처·개발 가이드·파이프라인 고정 규칙은 아래 문서를 참고하세요.

| 문서 | 내용 |
|------|------|
| [CLAUDE.md](CLAUDE.md) | 아키텍처, 핵심 규칙, 개발 가이드 |
| [PROJECT_AUDIT.md](PROJECT_AUDIT.md) | 현재 감사·수정 상태, 실행한 검증과 남은 실기기 확인. 과거 개별 감사 문서는 Git 이력에 보존 |
| [docs/RELEASE_CHECKLIST.md](docs/RELEASE_CHECKLIST.md) | 릴리스·서명·프라이버시·CI 배포 체크리스트 |
| [docs/CHROME_EXTENSION_PARITY.md](docs/CHROME_EXTENSION_PARITY.md) | Chrome 확장과 수집 계약 정합 |
| [docs/HWPX_EXPORT_ANALYSIS.md](docs/HWPX_EXPORT_ANALYSIS.md) | HWPX 내보내기 설계·스키마 방침 |
| [PIPELINE_LOCK.md](PIPELINE_LOCK.md) | 자막 수집 파이프라인 고정 기준 |
| [ALGORITHM_ANALYSIS.md](ALGORITHM_ANALYSIS.md) | 알고리즘 잠재 이슈 분석 |

---

## 📝 변경 이력

### v16.14.20 (2026-12-05)
- **감사 후속 구조·릴리스 정리** — 기능 변경 없이 내부·검증 정비. 분할 잔재 import 정리, 큐 테스트 하네스 통합(`tests/test_support/queue_harness.py`), Rust↔Python 차등 테스트·릴리스 `rust_ports` 게이트·바이너리 해시 고정(`.fast/lib/SHA256SUMS.txt`) 추가
- **차등이 포착한 포트 결함 철회** — x64 CI 차등에서 `extract_incremental_text_from_history` Rust 포트의 발산 10건(`\x1c-\x1f` 공백 처리) 확인, 해당 스왑을 철회하고 Python 원본으로 고정. `get_word_diff`·`flatten_subtitle_text` 2종은 일치 확인 후 유지
- **진단 강화** — smoke에 실행 아키텍처(`python_arch`)·Rust 폴백 사유(`rust_port_errors`) 기록. 비-Windows 저장소를 XDG 캐시 관례로 정리(Windows 기본값 불변)
- 회귀: 전체 812 passed / 21 skipped, pyright 0 errors

### v16.14.19 (2026-12-02)
- **자막 파이프라인 Rust 포트 3종** — `get_word_diff`, `flatten_subtitle_text`, `extract_incremental_text_from_history`를 Rust로 포팅해 `.fast/lib/`의 `.pyd`로 동봉. 로드 실패·`FAST_ANYTHING_DISABLE=1`이면 Python 원본이 그대로 동작(의미론 변경 없음)
- **아키텍처 한계 명시** — `.pyd`는 x64 전용이라 ARM64에서는 조용히 폴백한다. 릴리스 게이트는 frozen smoke의 `rust_ports` 3종 전 true를 강제하고, 로컬 검증은 `run_release_verification.py --require-rust-ports`로 수행한다
- **동등성 회귀** — `tests/test_rust_python_parity.py`가 두 구현에 같은 입력을 넣어 바이트 동일 출력을 요구. Rust 미지원 환경에서는 skip
- 회귀: `tests/test_build_spec_contract.py`, `tests/test_release_workflow.py`, `tests/test_release_verification_script.py`

### v16.14.18 (2026-11-29)
- **손상된 저장 구간이 화면·검색·내보내기를 멈추던 문제 수정** — segment 파일이 없어도 자막 목록 렌더와 검색은 해당 구간을 건너뛰고 계속 동작한다(경고 1회 + 품질 카운터 기록). 내보내기·세션 저장·불러오기는 기존처럼 실패를 알리고 원본을 보존한다
- **진단 카운터 3종 추가** — `runtime_segment_skips`, `stable_row_pending_fallback_drops`, `oversized_raw_inputs` (JSON·runtime·DB `capture_quality`로 보존, 실사이트 빈도 측정용)
- **읽기 경로 순수 함수 분리** — `core/runtime_window.py` 신설(locator 정규화·창 구간 선택·슬라이스·경로 해석·세션 순회), mixin은 상태·캐시·I/O 경계만 담당. 손상 입력 벡터 테스트 포함
- **파이프라인 타이밍 측정 스크립트** — `scripts/measure_pipeline_timing.py` (합성 이벤트 4종 + `--live-url/--live-seconds` 실측 모드)
- 회귀: `tests/test_runtime_segment_policy.py`, `tests/test_runtime_window.py`, `tests/test_audit_followup_20261129.py`, 손상 archive 테스트 2건 수정(타이머 비의존화). 전체 **790 passed / 20 skipped**, pyright **0 errors**

### v16.14.17 (2026-11-20)
- **발언자 전환 직전 자막 유실 수정** — 자막 영역이 비워지기 직전 0.4초 안에 갱신된 마지막 어절이 저장되지 않던 문제. 화면 clear 신호를 받으면 대기 중인 텍스트를 먼저 저장한다
- **연속 발언 저장 지연 상한** — 텍스트가 쉬지 않고 바뀌는 동안 저장·타임스탬프가 계속 밀리던 문제. 최대 2초 안에 저장한다
- 위 두 규칙은 Chrome 확장과 같은 공유 계약(`parity/` `fallbackCommitMaxWaitMs`, `commitPendingFallbackOnReset`, `fallbackCommitGate` 벡터)으로 고정했고 확장도 함께 수정
- **시간 역순 자막 내보내기** — 시간순 정렬 없이 병합한 세션에서 타임스탬프 문단이 한 덩어리로 뭉치고 SRT/VTT 큐가 0초가 되던 문제 수정
- **업데이트 임시 파일 정리** — 업데이트마다 남던 helper EXE 사본과 중단된 교체 임시 파일을 다음 시작 때 삭제
- 품질 진단(`capture_quality`)에 `fallback_reset_flushes`, `fallback_max_wait_commits` 추가
- **Chrome 확장과 동일성 검증** — 같은 무작위 입력을 두 구현에 넣어 비교하는 `scripts/parity_differential.py` 추가. 찾아낸 공백 문자 처리 차이(제어문자·BOM)를 공유 계약 `whitespace`로 통일
- **빌드·릴리스** — 로컬 3.15 빌드 EXE가 실행되지 않던 문제(다른 Python의 `python3t.dll` 번들) 수정, 릴리스 워크플로를 Python 3.15로 올리고 frozen smoke가 실제로 종료 코드를 확인하도록 수정. 기록: [`docs/BUILD_TROUBLESHOOTING.md`](docs/BUILD_TROUBLESHOOTING.md)
- 회귀: `tests/test_project_audit_20261116.py`, `tests/test_parity_contract.py`, `tests/test_build_spec_contract.py`, `tests/test_release_workflow.py`

### 감사 후속 수정 (2026-11-08, 배포 버전 유지)

- 내부 메시지 큐가 가득 찬 직후 자막 화면이 지워지면(발언 교체), 이미 기록된 발언이 한 번 더 추가될 수 있던 문제를 고쳤습니다. 자막 관측·화면 지움·재연결 신호를 발생 순서대로 반영합니다.
- 큐 포화로 실제로 메시지가 버려진 수집은 중지/완료 상태 메시지에 드롭 건수를 함께 표시합니다.
- 로컬 전체 테스트 **728 passed / 20 skipped**(QtWebEngine이 없는 ARM64에서 브라우저 DOM 17건 skip), pyright **0 errors / 0 warnings**. 상세는 [감사 문서](PROJECT_AUDIT.md)를 참고하세요.

### 감사 후속 수정 (2026-11-07, 배포 버전 유지)

- 내부 메시지 큐가 가득 찬 직후 수집이 끝나면 마지막 발언이 빠질 수 있던 문제를 고쳤습니다. 순서가 어긋나 도착한 자막 관측도 버리지 않고 순서대로 반영합니다.
- 비정상 종료된 장시간 세션 보관본이 다른 프로그램의 같은 프로세스 번호 때문에 `백업에서 세션 복구` 목록에서 사라지던 문제를 고쳤습니다.
- 로컬 전체 테스트 **715 passed / 20 skipped**(QtWebEngine이 없는 ARM64에서 브라우저 DOM 17건 skip, Chrome으로 별도 통과), pyright **0 errors / 0 warnings**. 상세는 [감사 문서](PROJECT_AUDIT.md)를 참고하세요.

### 감사 후속 수정 (2026-11-05, 배포 버전 유지)

- 파일 선택 후 저장 데이터·archive manifest·revision을 함께 확보하고 메타데이터까지 고정하여, 저장 중 새 발언을 저장 완료로 오판하지 않도록 수정했습니다.
- 종료 메시지 전에 대기 자막을 반영하고, 마지막 fallback의 실시간 기록·키워드 알림·미저장 상태·복구 정보를 갱신합니다. 이미 확정된 structured row의 중복 snapshot도 차단했습니다.
- 포인터 없이 실행할 수 있는 수동 복구 메뉴와 취소 가능한 백그라운드 후보 검색을 추가했습니다. 후보 수·읽기 용량·탐색 경로에 전체 상한을 적용합니다.
- 새 회귀를 CI·릴리스 검증기에 포함하고 최소 Python 및 다른 OS의 소스 호환성 작업을 추가했습니다. 로컬 전체 테스트는 **723 passed / 3 skipped**, pyright는 **202 files / 0 errors / 0 warnings**였습니다. 원격 CI·실기기 미확인 항목은 [감사 문서](PROJECT_AUDIT.md)에 구분했습니다.

### v16.14.16 (2026-10-22)
- **Chrome 확장 수집 알고리즘 정합 2차 + 공유 계약 `parity/`** — 확장 저장소와 같은 내용의 `parity/capture-contract.json`·`pipeline-vectors.json` 으로 두 구현을 테스트(`tests/test_parity_contract.py`)와 `scripts/check_parity_sync.py` 로 대조
- **자막 본문 손실 수정** — `2026년` 처럼 `숫자4자리+년` 표현을 자막에서 지우던 동작 제거
- **로딩 문구 차단** — 사이트의 `로딩중..`/`Loading...` 이 자막으로 저장되던 문제 수정
- **일반 자막(본회의) 안정화** — 고정 키가 없는 행과 container 텍스트는 같은 텍스트가 2회 관측되거나 400ms 유지된 뒤에만 저장, 미확정 판정(배경 이미지·96개 샘플)과 container 차단 해제(연속 6회) 정합
- **병합·keepalive 규칙 통일** — 화자 경계는 알려진 화자색일 때만, fallback 은 새 항목으로 분리, `speaker_changed` 설정, 종료 시각 연장은 화면 텍스트가 마지막 자막으로 끝날 때만
- 회귀: `tests/test_parity_contract.py`, `tests/test_chrome_parity_20261022.py`

### v16.14.15 (2026-10-21)
- **업데이터 교체 방식 변경(rename 스왑)** — 실행 중 exe 덮어쓰기(WinError 5) 대신 설치본→백업 이름 변경 후 새 파일을 목표 경로로 이동. 첫 이동 실패 시 설치본 유지, 낡은 백업은 덮어쓰기, 두 이동 사이 중단 시 다음 실행에서 백업 복구
- **자식 프로세스 환경 정리** — helper·재시작·`--smoke` 실행 시 PyInstaller 부트로더 환경(`_MEIPASS2`·`_PYI_*`)을 제거하고 라이브러리 경로를 원복
- **업데이트 후 자동 재시작** — helper 성공 시 설치된 버전을 다시 실행(`--no-relaunch`로 비활성화 가능)
- 회귀: `tests/test_update_installer.py`, `tests/test_apply_update_script.py`

### v16.14.14 (2026-10-18)
- **자동 줄넘김 정리 전면 정비** — 기존에는 엔트리 내부 개행만 정리해 실질 효과가 없었음. 이제 타임스탬프 간격마다 문단을 나누고 같은 간격 안의 자막을 화자와 무관하게 한 문단으로 이어 붙임
- **적용 범위** — 자막 화면, TXT/DOCX/HWPX/HWP/RTF 저장, 클립보드 복사. 저장된 `SubtitleEntry`·SRT/VTT·세션 JSON·DB는 변경 없음
- **간격 선택·툴팁** — `⏱️ 간격`(30초/1분/2분/5분) 옵션 추가, 체크박스에 예시 포함 설명 툴팁, 툴바 `✨ 줄넘김 정리`(1회 데이터 리플로우)와의 차이 명시
- 회귀: `tests/test_timestamp_blocks.py`

### v16.14.12 (2026-10-01)
- **수집 중지 UX 개선** — 수집 중 Esc 입력 시 확인 창을 표시하고, 메뉴/단축키와 상태 표시 흐름을 정리했습니다.
- **UI 흐름 정리** — 테마와 수집 제어 화면의 상태 표현을 다듬고 회귀 테스트를 추가했습니다.

### v16.14.11 (2026-09-17)
- **의사중계 사이트 계약 동기화** — 청문회/공청회 live_list xcode `97`(구 99), 기후노동위 공식명 `기후에너지환경노동위원회`
- **유연 매칭** — 명칭·약칭·레거시 xcode로 생중계 URL을 보정. 저장된 구 URL도 식별
- 회귀: `tests/test_committee_catalog.py`

### v16.14.10 (2026-09-07)
- **PROJECT_AUDIT 후속** — Windows 업데이트 helper가 부모를 강제 종료하지 않음, runtime checkpoint 세대 commit, 다중 인스턴스 archive 소유권, cross-volume EXE 교체, 비중계 안내, 위원회 정식명 동기화
- 회귀: `tests/test_project_audit_20260907.py`

### v16.14.9 (2026-08-16)
- **업데이트 운영 보강** — 릴리스 개인키·내장 공개키 일치 검증, helper 결과 영속화/다음 시작 알림, 실행 중 수집과의 설치 경합 차단, backup 보존 수 제한, manifest 게시의 main ancestry·직렬화 검증
- **문서·회귀** — 업데이트 채널 기본값과 첫 수동 전환 조건을 문서화하고 key/result/backup 회귀 테스트 보강

### v16.14.8 (2026-06-30 ~ 2026-08-10)
- **2026-08-11 기능 감사 전체 개선** — revision save, DB idempotency, 공통 resource budget/stream load, Windows 경로 정규화, URL·입력 상한, preview gap 복구·품질 metadata, 복구 후보 선택, 서명 업데이트·승인·rollback
- **2026-08-10 수집 정합·export·CI** — Chrome 확장 AI 버튼/active 검사·multi-speaker, export sanitize·SRT/VTT 상대 타임코드, 푸시 전 pyright 훅, CI pyright fail-fast → pytest
- **감사 후속 자동화/TDD 보강** — in-process smoke·pyright fallback, `_prepare_preview_raw`·salvage·reconnect handshake 테스트, capture Protocol, release verifier `pip install`/`--init-codegraph`
- **재연결 중복 append 완화** — `_reconnect_preview_suppress_until_delta` handshake
- **2026-07-22 감사 후속** — worker `finished` terminal 전달 수정, stop 중 finished/error 멱등 흡수, Observer 짧은 발화 정책 정렬, CLAUDE/GEMINI v16.14.8 동기화
- **2026-07-29 기능 감사 후속** — 추출 시작 시 dirty/세션 교체 보호, soft_resync 긴 compact 유지, orphan segment 정리
- **2026-07-29 확장 감사 후속** — 로그 INFO 기본·`safe_log_text`, runtime archive 연령 GC, 종료 중 액션 가드, hydrate 상한·토큰 전달, 검색 `상위 N건+` 표시, GitHub Actions CI, 릴리스 체크리스트
- 회귀 기준: `pytest` 424 pass / 2 skipped, `pyright` 154 files·0 errors/0 warnings, source/창 생성/offline release verification 통과

### v16.14.7 (2026-04-01 ~ 2026-06-25)
- **감사 후속 안정화 (2026-06-25)** — preview coalescing 제거, overflow 우선순위 trim, stopping 시 preview 완전 drain, worker/control 큐 분리(`AppControlMessageQueue`), DB `DatabaseOperationResult`, extraction worker non-daemon, CSS selector 사전 검증, 복구 다이얼로그 우선순위 안내
- Chrome 세션 자동 복구 — 연결 끊김을 감지해 같은 URL로 자동 재기동
- 장시간 세션 지원 — 메모리 절감을 위한 runtime archive 구조 도입
- Portable 모드 및 `%LOCALAPPDATA%` 기본 저장 경로 분리
- 시작 시 저장소 preflight 검증 (쓰기 권한, SQLite WAL 등)
- 생중계 목록 개선 — `생중계` / `종료·예정` 구분 표시, 다중 후보 자동 선택 제거
- DB 세션 계보 배지 (`[최신]`, `[이전 저장본 n/N]`) 추가
- DB degraded mode — FTS 사용 불가 시 literal 검색으로 자동 전환
- URL 정책 일원화 (`assembly.webcast.go.kr` 계열만 허용)
- 토큰 기반 테마 일원화 — 다크/라이트 전환 정확성 개선
- 종료 진단 저장 (`logs/shutdown_diagnostic_*.json`)
- 회귀 기준: `pytest -q` 279 pass / 1 skipped, `pyright` 0 errors

### v16.14.6 (2026-04-01)
- 비정상 종료 후 재시작 시 최신 백업·세션 복구 제안
- 수동 줄넘김 정리를 백그라운드 처리로 전환
- DOCX/HWPX: 엔트리 내부 개행을 줄바꿈(line break)으로 저장

### v16.14.5 (2026-03-27)
- 추출 중 URL·헤드리스·실시간 저장 옵션 잠금
- 생중계 목록 자동 갱신 (30초 간격)
- DB 히스토리·검색 결과 점진 로드 (`더 보기`)
- 세션 dirty tracking — 미저장 변경 시 종료 프롬프트 표시

### v16.14.4 (2026-03-25)
- 검색 기준을 전체 자막으로 확장 (렌더 영역 제한 없음)
- DB 검색 결과에서 세션 불러오기 및 해당 자막 위치로 즉시 이동
- 병합 중복 제거 모드 선택 — `보수적(같은 초)` / `기존(30초 버킷)`

### v16.14.3 (2026-03-23)
- Worker 메시지 큐에 `run_id` 격리 도입 (stale 메시지 자동 폐기)
- HWP 미설치 시 HWPX 자동 대체

### v16.14.2 (2026-03-18)
- 파이프라인 성능 최적화 — 1,500회 처리 기준 약 3.7배 속도 향상
- 자막 렌더링 증분 반영 (tail patch)

### v16.14.1 (2026-03-17)
- `✨ 자동 줄넘김 정리` 옵션 추가 (기본 ON)

### v16.14.0 (2026-03-16)
- MainWindow를 파사드로 축소하고 capture / pipeline / view / persistence 모듈로 분리

### v16.13.2 (2026-03-05)
- 병합 중복 제거 기준 개선 (텍스트 + 30초 시간 버킷)
- 종료 시 저장/DB 작업 완료 대기

### v16.12 (2026-02-12)
- MutationObserver + 폴링 하이브리드 수집 엔진 도입
- 발언자 전환 즉시 감지 (자막 영역 클리어 감지)
- `rfind` 기반 suffix 매칭으로 반복 문구 과잉 추출 방지

### v16.11 (2026-01-29)
- 글로벌 히스토리 + Suffix 매칭 알고리즘 도입 (DOM 루핑 면역)

### v16.6 (2026-01-22)
- 연결 상태 모니터링 (🟢/🔴/🟡)
- 자동 재연결 (지수 백오프)
- 자동 파일명 생성
- SQLite DB 세션 히스토리 및 검색
- 자막 병합 도구

---

## 📄 라이선스

MIT License © 2024-2026
