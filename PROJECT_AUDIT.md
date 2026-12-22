# Project Audit

감사일: **2026-12-22 (Asia/Seoul)** · 대상: **v16.15.3 / `75958c5` + 미커밋 `requirements-dev.txt` 버전 상향**

기능 구현과 런타임 안정성 중심의 감사다. 제품 코드는 수정하지 않았고 이 보고서만 작성했다. 이전 판(2026-12-14, v16.15.2 대상, ISSUE-001~005)은 v16.15.3에서 조치됐으며 git 이력에 남아 있다. **이번 판의 ISSUE 번호는 이전 판과 무관하다.**

> **후속 조치 (2026-12-22, v16.15.4):** 아래 본문은 수정 전 상태의 감사 기록이다. 조치 결과는 [§10](#10-후속-조치-2026-12-22-v16154)에 있다.

---

## 1. Executive Summary

**전체 상태: 양호. 전체 위험도: Low~Medium.** Critical·High 0건, Medium 3건, Low 2건이다. 5건 모두 재현 스크립트로 확인했다(Confirmed).

| ISSUE | 문제 | 심각도 | 우선순위 |
|---|---|---|---|
| 001 | Chrome 시작이 느릴 때 중지 후 곧바로 다시 시작하면, 이전 worker가 종료되지 않고 되살아나 Chrome 두 개가 동시에 수집함 | Medium | P1 |
| 002 | 최초 접속의 DNS 오류·연결 거부·페이지 로드 timeout이 재시도 없이 바로 실패함. README의 설명과 다름 | Medium | P1 |
| 003 | 트레이 최소화 옵션을 켠 상태에서 "중지하고 종료" → "저장"을 고르면, 저장만 되고 앱은 트레이에 남음 | Medium | P2 |
| 004 | 장시간 세션의 저장 확인 창이 전체가 아니라 메모리에 남은 자막 수만 표시함 | Low | P2 |
| 005 | 수집을 중지한 뒤 HWP로 저장하면 실패 시 재시도가 실행되지 않음 | Low | P3 |

**데이터 손상 가능성:** 저장된 파일이나 DB를 파괴하는 경로는 찾지 못했다. ISSUE-001에서도 이전 worker의 메시지는 `run_id`로 걸러지므로 자막이 섞이지 않는다. ISSUE-004는 표시만 틀리고 실제 저장에는 전체 자막이 포함된다. 단, 재연결 뒤 기존 자막이 덮어써질 수 있는 가설이 하나 있다(§5 H-1). 코드 동작은 확인했으나 사이트가 그 조건을 만드는지는 확인하지 못해 결함에 넣지 않았다.

## 2. Project Understanding

### 목적

국회 의사중계(`assembly.webcast.go.kr`)의 AI 자막을 Selenium/Chrome으로 실시간 수집해 편집·검색·내보내기하고, SQLite 히스토리로 관리하는 PySide6 데스크톱 앱이다. 기본 지원 대상은 Windows다. 수집 규칙은 형제 저장소인 Chrome 확장과 `parity/` 계약으로 맞춘다.

### 구조

- **엔트리포인트**: `국회의사중계 자막.py`의 `main()`. 일반 실행 외에 smoke, 업데이트 적용(`--apply-update`), 업데이트 복구(`--recover-update`) 모드가 있다.
- **`core/`**: 설정, 자막 파이프라인, 파일 I/O, DB, 업데이트, URL 정책.
- **`ui/`**: `MainWindow`와 `main_window_impl/`의 책임별 mixin.

### 실행 흐름

```text
URL·선택자 입력 → validate_assembly_url / validate_subtitle_selector
 → 저장 안 된 변경 확인 → _begin_extraction_run (run_id 발급, stop_event.clear)
 → ExtractionWorker: Chrome 생성 → 페이지 로드 → xcgcd 보완 → 자막 활성화 → Observer 주입
 → message_queue(500개, run_id 포함) → UI 스레드 100ms 타이머
 → structured row 또는 fallback commit → 화면 갱신, 세션 dirty 표시
 → runtime archive·자동 백업 → 중지/종료 시 세션 저장(JSON + DB)
 → 실패 시 상태 표시줄·대화상자, 비정상 종료 시 다음 실행에서 복구 제안
```

### 저장 방식

- **파일**: 임시 파일 작성 → fsync → `os.replace`로 원자 저장(세션 JSON, TXT·SRT·VTT·CSV). DOCX와 HWP도 임시 파일을 거쳐 교체한다.
- **DB**: SQLite WAL, 단일 트랜잭션과 rollback, `save_operation_id` unique index로 중복 저장 방지.
- **장시간 세션**: 오래된 자막을 digest가 붙은 segment 파일로 내보내고 메모리에는 최근 자막을 유지한다(`RUNTIME_ACTIVE_TAIL_ENTRIES = 1000`).

### 외부 의존성

Chrome과 Selenium(드라이버 자동 관리), 국회 의사중계 사이트의 DOM과 `live_list` API, GitHub Releases(서명된 업데이트 manifest). HWP 저장에만 한컴오피스 COM이 필요하다.

## 3. Audit Coverage & Limitations

### 확인한 모듈

- **전체 또는 대부분을 읽음**: 수집(`capture_browser`·`capture_dom`·`capture_observer`·`capture_live`), 큐·파이프라인(`pipeline_*`), 시작·중지·종료(`runtime_lifecycle_*`, `runtime_driver`, `runtime_state`), 저장·복구(`persistence_session_*`, `persistence_runtime_*`), 내보내기(`persistence_exports_*`), DB worker와 히스토리·통계·병합 대화상자, `view_editing`, 트레이, 업데이트 UI, `core`의 파이프라인·ledger·DB·파일 I/O·URL 정책·live list·복구 탐색·프로세스 확인·`update_installer`, 엔트리포인트, CI와 릴리스 workflow.
- **일부만 확인**: `fts.py`, `hwpx_export.py`, `export_text.py`, `update_manifest.py`, `view_render`, `view_search`, `history_presets`, DB 검색 대화상자, `site-drift.yml`, 빌드 spec. 이 영역에서 결함이 없다고 보증하지 않는다.

### 분석 도구

CodeGraph MCP로 시작 흐름과 메시지 처리의 호출 관계·영향 범위를 확인했다. 본문이 길어 잘린 부분은 원본을 직접 읽고 grep으로 교차 검증했다.

### 수행한 테스트

| 검증 | 결과 |
|---|---|
| `python -m pytest -q -rs -x --ignore=tests/test_live_contract_smoke.py` | 893 passed, 2 skipped, 1 xfailed (69.91s) |
| `python -m pyright` | 227개 파일, 오류 0건 |
| ISSUE별 재현 스크립트 | 5건 모두 재현. 001·003은 정상 동작하는 대조 조건도 확인 |

- 환경: Windows 11 AMD64, Python 3.15.3, PySide6 6.12.1, selenium 4.55.0, pytest 9.2.0. 미커밋 `requirements-dev.txt`의 새 버전과 일치한다.
- skip 2건은 명시적으로 켜야 하는 장시간 soak 테스트와, subprocess를 쓸 수 없는 환경 전용 pyright 검사다.
- 재현 스크립트는 저장소 밖에 두었고, 실제 `MainWindow`를 임시 저장소와 임시 설정 파일로 띄웠다. ISSUE-002는 실제 headless Chrome으로 로컬 주소와 존재하지 않는 도메인(`nonexistent.invalid`)에만 접속했다. 국회 사이트에는 접속하지 않았다.
- ISSUE-001 재현의 첫 시도에서는 Chrome 대체가 적용되지 않아 실제 Chrome이 잠시 실행됐다. 페이지는 열지 않았고 남은 프로세스가 없는 것을 확인했다. 결과는 대체를 고친 뒤 다시 실행한 값이다.
- 감사 전후로 `subtitle_history.db`와 `url_history.json`의 크기·수정 시각이 같고, `sessions/`와 `backups/runtime_sessions/`는 비어 있다. `logs/subtitle.log`에는 테스트 로그가 추가됐다.

### 미확인 영역

- 실제 생중계 수집과 `tests/test_live_contract_smoke.py`
- 한컴오피스 COM을 통한 실제 HWP 저장
- 빌드된 EXE의 실행과 자동 업데이트
- macOS·Linux·Windows ARM64
- 수 시간 이상의 연속 수집

## 4. Findings

### [ISSUE-001] 중지 후 다시 시작하면 이전 worker가 되살아나 Chrome 두 개가 동시에 수집함

- **위치**: `ui/main_window_impl/runtime_lifecycle_extraction.py:231` `_begin_extraction_run()`, `runtime_lifecycle_stop.py:78-119` `_stop()`, `runtime_state.py:110` `stop_event`, `capture_browser.py:71` `_open_initial_capture_driver_session()`, `:454` `_extraction_worker()`
- **심각도 및 우선순위**: Medium / P1. 동시성 문제지만 자막이 섞이지 않고, 다시 중지하면 둘 다 정리되므로 High로 보지 않았다.
- **신뢰도**: Confirmed(재현)
- **문제 및 발생 조건**: 모든 수집이 `stop_event` 하나를 같이 쓴다. `_stop()`은 worker를 3초 기다린 뒤 끝나지 않아도 `self.worker = None`으로 참조를 버린다. 이후 시작하면 `stop_event.clear()`가 실행되고, 아직 살아 있던 이전 worker는 중지 신호를 보지 못한 채 수집 루프로 들어간다. 두 경로를 확인했다.
  1. Chrome을 만드는 중에 중지하고, 생성이 끝나기 전에 다시 시작한 경우. 이때는 driver가 아직 등록되지 않아 강제 종료할 대상도 없다.
  2. 중지 후 뒤늦게 만들어진 Chrome을 새 시작이 종료한 경우. 이전 worker는 이를 복구 가능한 오류로 보고 Chrome을 새로 만든다.
- **실제 영향**: 다음 중지까지 Chrome이 하나 더 떠서 자원을 쓰고 사이트에 중복 접속한다. `self.driver`가 이전 run의 driver로 바뀌고, `_unconfirmed_fallback_gate`와 `_last_subtitle_frame_path`를 두 worker가 함께 갱신한다. 공유 게이트가 확정 시점에 미치는 영향은 측정하지 않았다.
- **코드·테스트 근거**:

  | 조건 | worker | 살아 있는 driver | `self.driver` |
  |---|---|---|---|
  | 경로 1: Chrome 생성 7초, 중지 직후 재시작 | 2개 | #1, #2 | #1(이전 run) |
  | 경로 2: Chrome 생성 4.5초, 3초 뒤 재시작 | 2개 | #2, #3 | #3(이전 run) |
  | 대조: Chrome 생성 0.3초 | 1개 | #2 | #2(정상) |

  경로 2에서는 Chrome이 종료될 때의 오류를 `invalid session id`로 흉내 냈다. 세 경우 모두 다시 중지하자 worker와 driver가 전부 정리됐다. 이 상황을 다루는 기존 테스트는 찾지 못했다.
- **반증 검토 및 보호 장치**: `run_id` 필터가 이전 worker의 메시지를 버린다. `_dispose_driver()`는 자기 driver인지 확인하고 지운다. `_start()`는 종료·저장·불러오기 중인지는 검사하지만 이전 worker가 살아 있는지는 검사하지 않는다. Chrome이 3초 안에 준비되는 일반적인 경우에는 발생하지 않는다. 드라이버를 처음 내려받을 때나 PC가 느릴 때 가능성이 커진다.
- **호출 관계 및 영향 범위**: 시작 버튼·F5·트레이 메뉴 → `_start()` → `_begin_extraction_run()`. 같은 `stop_event`를 `capture_live`, `capture_observer`, HWP 저장(ISSUE-005)도 사용한다.
- **권장 수정 방향**: 수집마다 새 `threading.Event`를 만들어 worker에 인자로 넘기고, worker가 부르는 함수도 그 event를 쓰게 한다. driver 등록(`_set_current_driver`)은 현재 `run_id`일 때만 허용하고, 아니면 그 driver를 바로 종료한다. 이전 worker가 끝날 때까지 시작을 막는 방법은 더 간단하지만 사용자가 기다려야 한다.
- **회귀 테스트**: Chrome 생성을 event로 멈춘 상태에서 시작 → 중지 → 재시작 → 생성 재개. 기대 결과는 이전 worker 종료, 이전 driver의 `quit()` 호출, `self.driver`가 새 driver를 가리키는 것이다. 경로 2도 같은 방식으로 검증한다.

### [ISSUE-002] 최초 접속의 네트워크 오류가 재시도 없이 바로 실패함

- **위치**: `ui/main_window_impl/capture_browser.py:115-133` `_is_recoverable_webdriver_error()`, `:71` `_open_initial_capture_driver_session()`, `:273` `_open_capture_driver_session()`
- **심각도 및 우선순위**: Medium / P1. 사용자가 다시 시작하면 되지만, 문서에 적힌 기능이 대표적인 네트워크 오류에서 동작하지 않고 수정 범위도 작다.
- **신뢰도**: Confirmed(실제 Chrome으로 재현)
- **문제 및 발생 조건**: 재시도 여부를 오류 메시지의 영문 문구로 판단한다. 목록에는 `connection refused`, `connection reset`처럼 공백이 있는 문구만 있다. Chrome은 `net::ERR_CONNECTION_REFUSED`처럼 밑줄을 쓰므로 일치하지 않는다. DNS 오류와 페이지 로드 timeout에 해당하는 문구는 목록에 없다.
- **실제 영향**: 시작 순간에 네트워크가 잠깐 끊기거나 사이트 응답이 늦으면 5회 재시도 없이 수집이 끝난다. 시작해 두고 자리를 비운 경우에는 자막을 전혀 수집하지 못한다.
- **코드·테스트 근거**: 최대 시도 횟수를 3으로 두고 실행했다.

  | 상황 | Chrome 오류 | 실제 시도 |
  |---|---|---|
  | 존재하지 않는 도메인 | `net::ERR_NAME_NOT_RESOLVED` | 1회 |
  | 닫힌 포트 | `net::ERR_CONNECTION_REFUSED` | 1회 |
  | 응답하지 않는 서버 | `Timed out receiving message from renderer` | 1회 |

- **반증 검토 및 보호 장치**: `ERR_INTERNET_DISCONNECTED`는 `disconnected`와 일치하므로 재시도 대상이다. 수집이 시작된 뒤에는 헬스체크가 두절을 감지하고, 재연결 중 실패하면 driver가 없는 상태가 복구 가능한 오류로 처리되므로 이 문제가 없다. 최초 접속에만 해당한다.
- **호출 관계 및 영향 범위**: `_extraction_worker()` → `_open_initial_capture_driver_session()` → `_open_capture_driver_session()`. 같은 판정 함수를 수집 루프, 자막 요소 탐색, 생중계 감지도 쓴다.
- **권장 수정 방향**: `driver.get()` 실패를 별도로 분류해 `TimeoutException`과 일시적인 `net::ERR_*`(이름 확인 실패, 연결 거부·재설정·시간 초과, 네트워크 변경)를 재시도 대상으로 바꾼다. 인증서 오류와 비중계·자막 요소 없음은 지금처럼 바로 알린다. 공용 문구 목록을 넓히면 다른 호출자의 동작도 바뀌므로 피한다.
- **회귀 테스트**: 위 세 오류를 첫 시도에 내고 두 번째에 성공하는 가짜 driver → 2회 시도 후 수집 시작. `NoBroadcastError`와 인증서 오류 → 1회로 종료. 대기 중 중지 → 추가 시도 없음.

### [ISSUE-003] 트레이 옵션을 켜면 "종료 → 저장"을 골라도 앱이 종료되지 않음

- **위치**: `ui/main_window_impl/runtime_lifecycle_shutdown.py:251-334` `closeEvent()`, `ui/main_window_impl/ui/tray.py:80-83` `_quit_from_tray()`
- **심각도 및 우선순위**: Medium / P2. 데이터는 저장되고 트레이 메뉴에서 다시 종료할 수 있다.
- **신뢰도**: Confirmed(재현)
- **문제 및 발생 조건**: 트레이 최소화 옵션이 켜진 상태에서 수집 중 창을 닫고 "추출을 중지하고 프로그램을 종료"와 "저장"을 차례로 고르면 발생한다. 저장은 비동기라서 끝난 뒤 `self.close()`를 다시 부른다. 이때는 수집 중이 아니므로 `closeEvent()`가 일반적인 창 닫기로 보고 트레이로 숨긴다. 처음에 고른 종료 의사가 어디에도 남지 않는다.
- **실제 영향**: 사용자는 종료했다고 생각하지만 앱이 계속 실행된다. 앱 종료 중에는 자동 저장이 실행되지 않으므로, 저장하지 않은 자막이 있으면 매번 이 저장 창을 거친다.
- **코드·테스트 근거**:

  | 조건 | 결과 |
  |---|---|
  | 트레이 옵션 켬 + 저장 | 저장 완료, 앱은 트레이에 남음 |
  | 트레이 옵션 켬 + 저장 안 함 | 정상 종료 |
  | 트레이 옵션 끔 + 저장 | 저장 후 정상 종료 |

- **관련 문제(같은 상태 관리)**: 트레이 메뉴의 "종료"는 먼저 `minimize_to_tray`를 `False`로 바꾼다. 이어진 확인 창에서 취소해도 값이 돌아오지 않는다. 재현에서 메뉴는 체크된 상태인데 실제 값은 `False`였다. 이후 창을 닫으면 트레이로 가지 않고 종료 절차가 시작된다. 설정 파일의 값은 바뀌지 않으므로 앱을 다시 켜면 복구된다.
- **반증 검토 및 보호 장치**: 업데이트 설치는 `_force_quit_for_update`로 이 문제를 피한다. 기존 테스트는 업데이트 종료와 트레이 옵션을 끈 경우만 다룬다.
- **호출 관계 및 영향 범위**: `closeEvent()` → `_run_after_dirty_session_action()` → 비동기 저장 → `continue_close()` → `close()`.
- **권장 수정 방향**: 사용자 설정(`minimize_to_tray`)과 별도로 "종료 요청됨" 플래그를 둔다. "중지하고 종료"와 트레이의 "종료"에서 켜고, 취소하거나 저장에 실패하면 끈다.
- **회귀 테스트**: 위 표의 세 조건에서 모두 종료되는지 확인한다. 저장 실패나 취소 후에는 앱이 유지되고 트레이 최소화가 다시 동작해야 한다.

### [ISSUE-004] 장시간 세션의 저장 확인 창이 자막 수를 적게 표시함

- **위치**: `ui/main_window_impl/persistence_session_deferred.py:87-94` `_confirm_dirty_session_action()`
- **심각도 및 우선순위**: Low / P2. 표시 문제지만 "저장 안 함"을 고르는 판단에 영향을 주고, 수정이 간단하다.
- **신뢰도**: Confirmed(재현)
- **문제 및 발생 조건**: 자막 일부가 파일로 옮겨진 장시간 세션에서, 메모리에 남은 자막 수만 센다.
- **실제 영향**: 사용자가 잃을 수 있는 양을 실제보다 적게 알고 "저장 안 함"을 고를 수 있다.
- **코드·테스트 근거**: 옮겨진 자막 500개와 메모리의 2개로 상태를 만들자 전체 수는 502인데 "저장하지 않은 세션 변경 2개"로 표시됐다.
- **반증 검토 및 보호 장치**: "저장"을 고르면 옮겨진 자막까지 모두 저장한다. 시작 전 교체 확인 창은 `_get_global_subtitle_count()`를 써서 올바르게 표시한다. 병합 창의 "현재 N개의 자막" 문구도 메모리의 수만 센다(`database_dialogs_stats_merge.py`).
- **호출 관계 및 영향 범위**: 종료, 세션 불러오기, 추출 시작, 병합, 업데이트 설치의 저장 확인 창이 모두 이 함수를 쓴다.
- **권장 수정 방향**: 표시와 `subtitle_count > 0` 판정에 `_get_global_subtitle_count()`를 쓴다. 병합 창 문구도 함께 바꾼다.
- **회귀 테스트**: 옮겨진 자막 500개 + 메모리 2개 → "502개" 표시. 옮겨진 자막만 있는 경우에도 "저장" 버튼 표시.

### [ISSUE-005] 수집을 중지한 뒤에는 HWP 저장이 재시도되지 않음

- **위치**: `ui/main_window_impl/persistence_exports_documents.py:325-346` `do_save_with_error()`
- **심각도 및 우선순위**: Low / P3
- **신뢰도**: Confirmed(재현. COM은 가짜 객체로 대체)
- **문제 및 발생 조건**: HWP 저장은 실패하면 1초 뒤 한 번 더 시도하도록 되어 있다. 대기에 수집용 `stop_event`를 쓰는데, 이 신호는 중지 후 다음 시작까지 켜져 있다. 그래서 중지 뒤 저장하면 대기가 즉시 끝나고 재시도를 건너뛴다.
- **실제 영향**: 한글 프로그램이 잠시 응답하지 않는 경우에도 바로 실패 창이 뜬다.
- **코드·테스트 근거**: COM 호출이 계속 실패하게 했을 때 시도 횟수가 신호가 꺼진 상태에서는 2회, 켜진 상태에서는 1회였다.
- **반증 검토 및 보호 장치**: 실패하면 HWPX·RTF·DOCX·TXT로 저장하도록 안내한다. 임시 파일을 거쳐 교체하므로 기존 파일은 손상되지 않는다.
- **호출 관계 및 영향 범위**: 파일 메뉴의 HWP 저장 → `_save_in_background()`. 다른 형식에는 이 재시도가 없다.
- **권장 수정 방향**: 수집용 신호 대신 앱 종료 여부를 나타내는 신호로 대기를 중단한다. ISSUE-001에서 `stop_event`를 바꿀 때 함께 고친다.
- **회귀 테스트**: `stop_event`가 켜진 상태에서 첫 시도 실패, 두 번째 성공 → 파일 저장. 앱 종료 중 → 재시도 없음.

## 5. Potential Functional Gaps

### 확인된 공백

- **G-1. 방송 종료와 장시간 무자막을 감지하지 않는다.** 이전 감사에서 이월됐다. 방송이 끝나도 수집 상태가 계속된다. 알림만 할지 자동으로 중지할지 제품 결정이 필요하다.
- **G-2. 중지하는 순간 사이트가 아직 인식 중인 마지막 줄은 저장하지 않는다.** 미완성 문장을 저장하지 않으려는 의도된 동작이다. 확장 저장소의 `DESKTOP_PARITY.md`는 확정까지 실측 약 1~14.6초가 걸린다고 기록한다. 데스크톱 README의 한계 항목에는 이 설명이 없다.

### 가능성 높은 공백

- **G-3. 이전 worker가 남아 있다는 사실을 화면에 알리지 않는다.** 3초 안에 끝나지 않으면 로그만 남기고 "중지됨"으로 표시한다. ISSUE-001을 고치면 영향이 줄어든다.

### 검증 필요 가설 (확인된 결함 아님)

- **H-1. 재연결 뒤 기존 자막이 새 자막으로 덮어써질 수 있다.** 재연결해도 행 식별 기록(ledger)을 초기화하지 않는다. 재연결 후 `class:stxt1`에 다른 문장을 넣자 새 항목이 추가되지 않고 첫 자막이 바뀌었다. 실제로 문제가 되려면 사이트가 페이지를 다시 열 때 `stxt` 번호를 처음부터 다시 매겨야 한다. 이 점은 저장소의 문서와 테스트로 확인하지 못했다. **번호가 재사용된다면 자막 유실이므로 High다.** 생중계 중 새로고침 전후의 `stxt` 번호를 비교하면 판정할 수 있다.
- **H-2. 복구 후보 탐색이 한도를 넘으면 일부가 아니라 전체가 실패한다**(이전 S-1). 1만 개 경로나 256MB에 실제로 도달하는지 측정해야 한다. 기존 테스트가 현재 동작을 의도한 것으로 고정하고 있다.
- **H-3. DB 세션을 불러오거나 크게 저장하는 동안 다른 DB 작업이 기다린다**(이전 S-2·S-3). `iter_session_subtitles()`가 잠금을 쥔 채 결과를 하나씩 넘긴다(`core/database_impl/sessions.py:94-109`). 작업이 DBWorker에서 차례로 실행되므로 교착은 확인되지 않았고, 대기 시간은 측정하지 않았다.

## 6. Documentation Mismatches

| 문서 | 내용 | 실제 |
|---|---|---|
| `README.md:64` | 최초 Chrome/네트워크 오류도 같은 횟수로 재시도 | DNS 오류·연결 거부·로드 timeout은 재시도하지 않음(ISSUE-002). 문서보다 코드를 고치는 편이 맞음 |
| `AGENTS.md:115` | 최초 접속의 recoverable 오류는 자동 재연결 | "recoverable"의 범위에 위 오류가 빠져 있음 |
| 앱 내 기능 소개 `ui/main_window_impl/ui/help.py:455` | 3초 동안 바뀌지 않으면 자동 확정 | 행 식별자가 있으면 즉시, 없으면 2회 관측 또는 0.4초, 최대 2초(README의 설명이 맞음) |
| `CHANGELOG.md` | 버전별 변경의 단일 원본 | 최신 커밋 `75958c5`의 수집 동작 변경이 빠져 있음. `docs/CHROME_EXTENSION_PARITY.md` §4.4에는 있음 |
| `docs/BOTTLENECK_RUST_ANALYSIS.md:10` | PySide6 6.12.0, selenium 4.51.0, pytest 9.1.1 | 미커밋 `requirements-dev.txt`는 6.12.1, 4.55.0, 9.2.0. 버전 상향을 커밋할 때 갱신 여부 결정 |

`AGENTS.md`와 `CHANGELOG.md`의 "868 passed"는 v16.15.3 당시 기록이므로 불일치로 보지 않았다.

## 7. Recommended Fix Plan

난이도는 변경 범위와 회귀 위험을 기준으로 한 예상이다.

### 즉시 수정

1. **ISSUE-002** 최초 접속 오류 분류. 난이도 낮음, 다른 작업과 독립.
2. **ISSUE-001** 수집별 중지 신호와 `run_id` 기반 driver 등록. 난이도 중간. `stop_event`를 직접 바꾸는 기존 테스트가 많아 함께 조정해야 한다.
3. **H-1 실측.** 코드 수정이 아니라 확인 작업이다. 번호가 재사용되면 가장 먼저 고친다.

### 안정성 개선

4. **ISSUE-005** HWP 재시도 신호 분리. 난이도 낮음, 2번 다음에 진행.
5. **ISSUE-003** 종료 요청 상태 분리. 난이도 낮음~중간.
6. **ISSUE-004** 전체 자막 수 표시. 난이도 낮음.
7. §6 문서 정리와 G-2 설명 추가. 난이도 낮음.

### 구조 개선

8. **G-1** 방송 종료·무자막 감지. 난이도 중간. 동작 방식과 Chrome 확장과의 정합을 먼저 결정해야 한다.
9. **H-2·H-3** 측정 후 진행 여부 결정.

## 8. Test Recommendations

- **단위**: 최초 접속 오류 분류표(재시도할 오류와 바로 끝낼 오류), 저장 확인 창의 자막 수.
- **통합**: 트레이 옵션과 저장·저장 안 함·취소의 조합별 종료 결과, 중지 후 HWP 재시도.
- **동시성**: Chrome 생성을 event로 멈춘 채 시작·중지·재시작을 반복하고, worker와 driver가 하나씩만 남는지 확인. 시간 지연 대신 event를 써야 불안정한 테스트가 되지 않는다.
- **E2E**: 생중계 중 강제 재연결 전후의 `stxt` 번호와 저장된 자막 비교(H-1).
- **플랫폼**: 실제 한컴오피스가 있는 Windows에서 HWP 저장.

## 9. Final Assessment

| 항목 | 평가 | 근거 |
|---|---|---|
| 기능 정확성 | 양호 | 전체 테스트 통과. 최초 접속 재시도가 문서와 다름(ISSUE-002) |
| 안정성 | 보통~양호 | 큐와 저장은 견고하나 중지 신호를 모든 수집이 공유함(ISSUE-001) |
| 데이터 무결성 | 양호 | 원자 저장, 트랜잭션, digest 검증, 중복 저장 방지 확인. H-1은 실측 필요 |
| 오류 복구 | 양호 | 수집 중 재연결, 세션 복구, 업데이트 rollback이 있음. 최초 접속은 취약 |
| 호환성 | 조건부 양호 | Windows AMD64에서 확인. CI에 Python 3.10과 macOS·Linux 일부 테스트가 있음. 다른 환경의 실기기 동작은 미확인 |
| 테스트 신뢰도 | 양호 | 893건 통과, 불안정한 실패 없음(1회 실행). 이번 5건의 조건을 다루는 테스트는 없었음 |

**가장 먼저 처리할 3가지**

1. **ISSUE-001**: 이전 수집이 되살아나는 문제. ISSUE-005의 원인이기도 하다.
2. **ISSUE-002**: 최초 접속 재시도. 수정 범위가 작고 문서에 적힌 기능을 회복한다.
3. **ISSUE-003**: 종료를 선택했는데 앱이 계속 실행되는 문제.

H-1 실측은 이와 별도로 다음 생중계 때 진행하는 것이 좋다. 결과에 따라 우선순위가 바뀔 수 있다.

## 10. 후속 조치 (2026-12-22, v16.15.4)

| 항목 | 상태 | 내용 |
|---|---|---|
| ISSUE-001, G-3 | 수정 | run별 중지 신호, 중지된 worker의 driver 등록 거부, 정리 중 안내 |
| ISSUE-002 | 수정 | 일시적 네트워크 오류와 로드 시간 초과 재시도. 인증서 오류 등은 바로 종료 |
| ISSUE-003 | 수정 | 1회성 종료 요청. 취소해도 트레이 설정 유지 |
| ISSUE-004 | 수정 | 저장 확인 창과 DB 병합 안내에 전체 자막 수 표시 |
| ISSUE-005 | 수정 | 앱 종료 중에만 재시도 중단 |
| G-1 | 구현 | 10분 무자막 시 방송 상태 확인 후 알림. 정회와 구분할 수 없어 자동 중지는 하지 않음 |
| G-2 | 문서화 | README 한계 항목에 추가. 동작은 의도한 것이라 유지 |
| H-1 | 방어 구현 | 재연결 뒤 같은 번호에 다른 문장이 오면 새 자막으로 저장 |
| H-2 | 수정 | 한도 초과 시 최근 후보 일부와 안내 표시 |
| H-3 | 일부 수정 | 읽기는 묶음마다 잠금 해제. 대용량 저장은 한 트랜잭션이어야 하므로 유지 |
| §6 문서 | 수정 | 표의 5개 항목 모두 반영 |

**H-1 확인 결과:** 2026-12-22 15:19에는 본회의 생중계만 있었고 그 화면에 `stxt` 행이 없어 새로고침 전후를 비교하지 못했다. 사이트 스크립트를 보면 번호는 자막 서버가 보내는 `segment` 값이다. 재접속 때 유지되는지는 여전히 미확인이다. 방어 로직은 텍스트 유사도로 판단하므로, 번호가 재사용되고 문장까지 비슷하면 구분하지 못할 수 있다.

**남은 확인:** 실제 생중계에서의 강제 재연결, 한컴오피스가 있는 PC에서의 HWP 저장. 빌드한 EXE는 2026-12-22 로컬(AMD64)에서 `--smoke --smoke-instantiate-window`를 통과했다.
