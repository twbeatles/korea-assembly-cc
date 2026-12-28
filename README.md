# 🏛️ 국회 의사중계 자막 추출기 (Korea Assembly CC) v16.16.1

대한민국 국회 의사중계 웹사이트의 **실시간 AI 자막**을 수집·정리·검색하고 파일로 저장하는 PySide6 기반 데스크톱 프로그램입니다. 국회 회의와 발언을 실시간으로 기록하거나, 후속 검토를 위한 자막 파일이 필요한 기자·연구자·시민단체·일반 사용자를 위해 만들었습니다.

수집한 자막은 TXT, SRT, VTT, CSV, DOCX, HWPX, HWP, RTF, JSON 세션으로 저장할 수 있습니다. Python과 Chrome을 설치한 뒤 아래 설치 방법의 명령으로 바로 실행할 수 있으며, 최신 배포본은 [GitHub Releases](https://github.com/twbeatles/korea-assembly-cc/releases)에서 받을 수 있습니다.  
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
| **내보내기 형식** | TXT · SRT · VTT · CSV · **DOCX · HWPX · HWP · RTF** · JSON | TXT · SRT · VTT · JSON · MD · CSV |
| **저장소** | 로컬 파일 및 SQLite 데이터베이스 | 브라우저 로컬 스토리지 (IndexedDB) |
| **추천 상황** | 영상 시청 없이 백그라운드에서 장시간 수집하거나 한글/워드 보고서 문서가 필요한 경우 | 중계 영상을 시청하며 간편하게 자막을 확인·복사·저장하려는 경우 |

---

## ✨ 주요 기능

### 🎯 실시간 자막 추출
- 국회 의사중계 AI 자막을 실시간으로 캡처 — 고정 키가 있는 행은 즉시, 일반 자막(본회의)은 같은 텍스트가 2회 보이거나 0.4초 유지되면 저장하고, 계속 바뀌는 중에도 최대 2초 안에 저장
- 발언자 전환을 자동 감지해 자막을 구분 저장
- 중복 자막 자동 제거 및 스마트 이어붙이기
- 수집 중 연결 끊김 시 자동 재연결 — 상태바에 🟢 연결됨 / 🔴 끊김 / 🟡 재연결 중 표시. 최초 Chrome/네트워크 오류(DNS 오류, 연결 거부, 페이지 로드 시간 초과 등)도 같은 횟수로 재시도하며, 비중계·자막 요소 없음은 즉시 안내하고 재시도하지 않습니다.
- 10분 동안 새 자막이 없으면 방송이 진행 중인지 확인해 알려 줍니다. 수집은 자동으로 중지하지 않습니다.

### 🏛️ 상임위원회 프리셋
- 본회의·상임위·특별위·청문회 URL을 원클릭으로 선택
- `📡 생중계 목록` — 현재 방송 중인 위원회를 목록에서 직접 선택 (30초마다 자동 갱신)
- 사용자 정의 프리셋 추가 및 관리

### 💾 다양한 저장 형식
TXT, SRT, VTT, CSV, DOCX, HWPX, HWP, RTF, JSON 세션

### 🔍 검색 및 편집
- 수집된 **전체 자막** 실시간 검색 (Ctrl+F)
- 키워드 하이라이트 / 알림 키워드 감지 시 토스트 알림
- 자막 편집, 삭제, 문장 정리, 여러 세션 병합

### 🗄️ 세션 및 이력 관리
- 세션 저장/불러오기 — 언제든 중단 후 나중에 재개 가능
- 세션 저장 시 JSON과 함께 SQLite DB에 저장 → 과거 자막 전체 검색 및 세션 불러오기. 무저장 장기 수집의 복구 근거는 runtime archive입니다.
- 저장 도중 편집·수집이 계속되어도 revision 기준으로 미저장 변경을 정확히 유지하고, DB 재시도는 operation ID로 중복 저장 방지
- 대용량 JSON/runtime/DB 세션은 공통 byte·entry budget과 점진 DB 로드(progress/cancel)를 적용
- 5분마다 자동 백업(일반 세션: `backup_*.json`, 장시간 추출: runtime manifest/tail 복구 포인터), 비정상 종료 후 재시작 시 여러 복구 후보를 비교·선택
- 복구 포인터가 없거나 손상되면 `파일 → 백업에서 세션 복구...`에서 기존 백업을 검색합니다. 후보 검색은 백그라운드에서 실행하고 취소할 수 있으며, 취소·실패 시 현재 세션을 유지합니다. 정상 종료 후에는 자동 복구창을 반복 표시하지 않습니다.
- DB 히스토리에서 같은 세션의 저장 계보 (`[최신]`, `[이전 저장본 n/N]`) 확인

### ⚙️ 편의 기능
- **Chrome 창 숨기기**(헤드리스 모드) — 브라우저 창을 숨기고 백그라운드에서 실행
- **자막만 보기**(F11) — 주소·도구·설정·통계를 숨기고 자막만 크게 표시
- **실시간 저장** — 수집 중 즉시 파일에 기록 (`realtime_output/` 폴더)
- **문단으로 이어 보기**(자동 줄넘김 정리) — 타임스탬프 간격(30초/1분/2분/5분, 기본 1분)마다 문단을 나누고, 그 안의 자막은 한 문단으로 이어 붙여 표시 (기본 ON). 자막 화면·TXT/DOCX/HWPX/HWP/RTF 저장·클립보드 복사에 적용되며 SRT/VTT·세션 JSON·DB의 원본 자막은 바뀌지 않음
- 다크/라이트 테마, 글자 크기 조절(기본 12pt, 10~24pt)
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

Python **3.10 이상**에서 동작합니다. 전체 CI는 Windows/Python **3.15**이며, 호환성 작업은 Windows/3.10과 macOS·Linux/3.15에서 핵심 회귀·격리 저장소 창 생성 smoke를 실행하도록 구성했습니다. PR에서는 본잡 + Ubuntu/3.15 축소 호환 검사만 실행하고, 전체 매트릭스는 main 푸시·수동 실행에서 검증합니다. 실제 CI 통과 여부는 해당 실행 결과로 확인하세요.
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
1. `생중계 목록` 버튼 클릭
2. 현재 방송 중인 위원회 선택
3. URL이 자동으로 입력됨 (목록은 30초마다 자동 갱신)

> `종료/예정` 항목은 확인 후 URL만 입력되며 즉시 재생되지 않습니다.

### 3단계: 옵션 설정

중계 주소·자막 선택자·실시간 저장·Chrome 창 숨기기는 수집 **시작 전**에 설정합니다. 표시 옵션과 시각 간격은 수집 중에도 변경할 수 있습니다.

| 옵션 | 기본값 | 설명 |
|------|--------|------|
| 새 자막 따라가기 | ON | 새 자막 추가 시 자동으로 아래로 스크롤 |
| 문단으로 이어 보기 | ON | 타임스탬프 블록 단위로 자막을 한 문단으로 이어 붙여 표시·저장 |
| 시각 간격 | 1분 | 새 문단·`[HH:MM:SS]`를 시작하는 간격 (수집 중에도 변경 가능) |
| 실시간 저장 | OFF | 수집 중 즉시 파일에 저장 |
| Chrome 창 숨기기 | OFF | 브라우저 창 숨기고 백그라운드 실행 |

### 4단계: 추출 시작

`수집 시작` 버튼 또는 **F5** 키를 누릅니다.

상태바에서 진행 상황을 확인합니다.
- `🔍 현재 생중계 감지 중...` — 생중계 URL 자동 탐지 진행 중
- `자막 모니터링 중` — 정상 수집 중
- `인식 중` 칸의 자막 — 아직 확정되지 않은 진행 중 자막

### 5단계: 저장

도구 줄의 `저장` 버튼은 TXT로 저장하고, 옆 화살표에서 한글·Word 등 다른 형식을 고를 수 있습니다. 파일명은 자동으로 제안됩니다.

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
| **Ctrl+Q** | 프로그램 종료(트레이 최소화 옵션을 켜도 항상 종료) |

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
| **Ctrl+Z** | 마지막 삭제·정리·병합 되돌리기 |
| **Ctrl+Shift+L** | 문장 정리 |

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
| **F11** | 자막만 보기 |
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
- 중지하는 순간 사이트가 아직 인식 중인 마지막 줄은 저장하지 않습니다. 마지막 발언까지 필요하면 그 줄이 확정된 뒤(보통 수 초에서 15초) 중지하세요.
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
# dist/국회의사중계자막추출기 v16.16.0.exe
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
| [AGENTS.md](AGENTS.md) | 아키텍처, 핵심 규칙, 개발 가이드(단일 원본) |
| [CHANGELOG.md](CHANGELOG.md) | 버전별 변경 메모(단일 원본) |
| [CLAUDE.md](CLAUDE.md) | Claude Code 안내(AGENTS.md 포인터) |
| [PROJECT_AUDIT.md](PROJECT_AUDIT.md) | 현재 감사·수정 상태, 실행한 검증과 남은 실기기 확인. 과거 개별 감사 문서는 Git 이력에 보존 |
| [docs/RELEASE_CHECKLIST.md](docs/RELEASE_CHECKLIST.md) | 릴리스·서명·프라이버시·CI 배포 체크리스트 |
| [docs/CHROME_EXTENSION_PARITY.md](docs/CHROME_EXTENSION_PARITY.md) | Chrome 확장과 수집 계약 정합 |
| [docs/HWPX_EXPORT_ANALYSIS.md](docs/HWPX_EXPORT_ANALYSIS.md) | HWPX 내보내기 설계·스키마 방침 |
| [PIPELINE_LOCK.md](PIPELINE_LOCK.md) | 자막 수집 파이프라인 고정 기준 |
| [ALGORITHM_ANALYSIS.md](ALGORITHM_ANALYSIS.md) | 알고리즘 잠재 이슈 분석 |

---

## 📝 변경 이력

### v16.16.0 (2026-12-23)
- **화면 전면 개편** — 자막 본문을 넓게, 버튼·메뉴 문구를 쉬운 말로, 라이트·다크 대비 개선, `F11` 자막만 보기. 글자 크기 설정이 적용되지 않던 문제와 저장된 자막 검색 오류 수정. 기본 글자 크기 12pt
- 전체 이력은 [`CHANGELOG.md`](CHANGELOG.md)를 본다.

### v16.15.4 (2026-12-22)
- **감사 후속 수정** — 중지 후 바로 재시작할 때 이전 수집이 되살아나던 문제, 최초 접속의 네트워크 오류 재시도, 트레이 사용 중 "저장 후 종료"가 끝나지 않던 문제, 장시간 세션의 저장 확인 자막 수, 중지 후 HWP 재시도 수정. 10분 무자막 알림 추가. 수집 시작 직후 미완성 문장이 저장되던 문제 수정
- 전체 이력은 [`CHANGELOG.md`](CHANGELOG.md)를 본다.

### v16.15.3 (2026-12-14)
- **감사 후속 수정** — 저장 후 되돌리기 시 저장 확인 유지, 수집이 오류·재연결 소진·자막 없음으로 끝나도 자동 저장, DB 히스토리·검색 시각 KST 표시, 자동 저장 보존 정리를 저장 성공 뒤로 이동, portable 설정 키워드 값 보정
- 전체 이력은 [`CHANGELOG.md`](CHANGELOG.md)를 본다.

### v16.15.2 (2026-12-13)
- **핸드오프 잔여 정리** — 자동 저장 원장 경로 저장소 재지정 추적, 증분 추출 중복 압축 해소, 철회 Rust 포트 잔재 정리, `ui/` 파사드 `__all__` 확립, x64 단가·렌더 측정 수단 추가
- 전체 이력은 [`CHANGELOG.md`](CHANGELOG.md)를 본다.

### v16.15.1 (2026-12-13)
- **감사 후속 수정** — 알림 이력의 archive 이동·대체 동선, 이력 초기화 일원화, 위원회 목록 비동기 캐시, 자동 저장 30개 보존·스마트 파일명·상태 요약 병합, DB 날짜 KST 통일, drift/smoke job 분리
- 전체 이력은 [`CHANGELOG.md`](CHANGELOG.md)를 본다.

### v16.15.0 (2026-12-12)
- **백그라운드 알림** — 트레이·최소화 상태에서도 알림 키워드를 트레이 풍선으로 표시(키워드별 30초 쿨다운), 적중 이력은 상태바 `🔔` 칩에서 확인·해당 자막으로 이동
- **DB 검색 개선** — 일치 위치 중심 스니펫 + 전체 텍스트 툴팁, 계보별 최신 저장본만 검색, 위원회·기간·이전 저장본 조건 추가
- **수집 종료 시 세션 자동 저장(기본 ON)** — 사용자 중지뿐 아니라 오류·재연결 소진·자막 없음으로 끝난 경우에도 대화상자 없이 `sessions/`에 저장하고 DB에 기록(보기 메뉴에서 토글)
- **CSV 내보내기** — 표 계산·분석 도구용 원자료 형식 추가(`utf-8-sig`, 수식 주입 방어)
- 전체 이력은 [`CHANGELOG.md`](CHANGELOG.md)를 본다.

---

## 📄 라이선스

MIT License © 2024-2026
