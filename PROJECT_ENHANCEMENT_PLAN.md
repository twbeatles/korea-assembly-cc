# Project Enhancement Plan

작성일: **2026-12-12 (Asia/Seoul)** · 기준: **v16.14.20 / main / `a4c5a8b`** · 범위: 기능 보완·신규 기능·유지보수 개선 제안

이 문서는 분석과 제안만 담는다. 제품 코드는 수정하지 않았다. 버그·리스크 감사는 [`PROJECT_AUDIT.md`](PROJECT_AUDIT.md), 구조·성능 감사는 [`docs/STRUCTURE_PERF_AUDIT.md`](docs/STRUCTURE_PERF_AUDIT.md)를 따른다. 이 문서는 그 결과와 겹치지 않는 **사용자 가치 중심의 개선**을 다룬다.

근거 표기:

- **[코드 확인]** 이번 분석에서 실제 소스를 읽어 확인한 사실
- **[추정]** 코드로 확정할 수 없어 실사이트 관찰이나 측정이 필요한 판단

---

## 0. 요약

**전체 평가.** 수집 파이프라인, 저장·복구, DB 멱등성, 업데이트 신뢰 경계는 여러 차례 감사를 거쳐 견고하다. 남은 개선 여지는 대부분 **안정성이 아니라 작업 흐름**에 있다. 문서가 내세우는 "헤드리스·트레이 백그라운드 장시간 수집" 시나리오가 수집 이후 흐름(알림, 저장, DB 아카이브 검색)까지 이어지지 않는다.

**최우선 권장 작업 3개**

| 순위 | 작업 | 이유 |
|---|---|---|
| 1 | **E-1 트레이·최소화 상태의 알림 키워드 표시** | 광고된 기능(백그라운드 수집 + 키워드 알림)이 핵심 시나리오에서 보이지 않는다. 수정 범위가 작다 |
| 2 | **E-2 DB 검색 결과 정확도 (일치 위치 스니펫, 저장본 중복 제거)** | 검색 결과에 검색어가 안 보이거나 같은 발언이 저장 횟수만큼 반복된다. 변경 범위가 좁다 |
| 3 | **E-4 수집 종료 시 세션 자동 저장(옵션)** | DB 검색·히스토리는 사용자가 직접 세션을 저장했을 때만 데이터가 쌓인다. 기존 비동기 저장 경로를 그대로 재사용한다 |

---

## 1. 분석 방법과 한계

### 1.1 확인한 자료

- 문서: `README.md`, `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `PROJECT_AUDIT.md`, `docs/STRUCTURE_PERF_AUDIT.md`, `docs/CHROME_EXTENSION_PARITY.md`
- CodeGraph `codegraph_explore`로 DB 검색·세션·통계 경로의 호출 관계와 소스를 확인했다. 결론 근거가 된 함수는 모두 원본 파일과 대조했다.
- 직접 읽은 코드: 알림·토스트·트레이(`view_search.py`, `ui/theme_status.py`, `ui/tray.py`, `runtime_lifecycle_shutdown.py`), DB 검색·저장(`database_dialogs_search.py`, `core/database_impl/search_stats.py`·`sessions.py`·`fts.py`·`schema.py`), 세션 저장(`persistence_exports_session.py`, `persistence_session_save.py`), 생중계 목록(`core/live_list.py`, `ui/dialogs.py`), 표시 규칙(`core/timestamp_blocks.py`), 파이프라인 commit(`pipeline_state.py`), CI(`.github/workflows/ci.yml`)

### 1.2 하지 않은 것

- 실제 의사중계 사이트에 접속하지 않았다. 방송 상태 전이(`xstat`), 정회 중 표시, 화자 구분 빈도는 **[추정]**으로 남긴다.
- 테스트, pyright, 빌드를 실행하지 않았다. 이번 작업은 문서 작성만 한다.
- 유사 오픈소스는 조사하지 않았다. 국회 의사중계 DOM 전용 도구라 직접 비교할 대상이 형제 제품인 Chrome 확장뿐이며, 비교는 parity 문서로 대신했다.

### 1.3 이미 구현되어 제안에서 뺀 기능

문서와 코드에서 구현을 확인한 기능이다. 이 목록은 다시 제안하지 않는다.

| 기능 | 근거 |
|---|---|
| 자동 재연결·브라우저 헬스체크·`xcgcd` 자동 보완 | `capture_browser.py`, `capture_live.py`, `core/live_list.py` |
| 생중계 목록 30초 자동 갱신 | `ui/dialogs.py` `LiveBroadcastDialog` |
| 하이라이트·알림 키워드 (설정 저장 포함) | `view_search.py:417-474` |
| 전체 세션 인라인 검색, DB 통합 검색과 결과 위치 이동 | `view_search.py`, `database_dialogs_search.py` |
| 세션 저장·불러오기·병합·계보 배지·복구 후보 선택 | `persistence_session_*`, `database_dialogs_history.py` |
| 5분 자동 백업, runtime archive, 수동 복구 메뉴 | `persistence_session_backup.py`, `persistence_runtime_*` |
| 실시간 TXT 저장 (추가·정정 기록) | `pipeline_stream.py` |
| 타임스탬프 블록 문단화 (30초/1분/2분/5분) | `core/timestamp_blocks.py` |
| 파괴적 변경 되돌리기 | `menus.py` `undo_destructive_action` |
| 트레이 최소화·백그라운드 수집 | `ui/tray.py`, `runtime_lifecycle_shutdown.py:258` |
| 서명 업데이트·rollback, 포터블 모드, 저장소 preflight | `core/update_*`, `core/config_impl/storage.py` |
| 통계 내보내기, 수집 품질 진단 카운터 | `menus.py`, `core/models.py` `CaptureQualityState` |

---

## 2. 현재 프로젝트 평가

| 영역 | 평가 | 근거 |
|---|---|---|
| 수집 정확성 | 좋음 | suffix 코어 고정(`PIPELINE_LOCK.md`), Chrome 확장과 공유 계약·벡터, fallback commit 게이트 |
| 데이터 안전성 | 좋음 | 원자 저장, revision 기반 dirty, operation ID 멱등 DB 저장, 손상 segment 격리 |
| 장시간·백그라운드 수집 | 보통 | 수집은 견고하다. 하지만 알림이 창 밖에 안 보이고(E-1), 방송 종료를 감지하지 못하며(N-2), 저장은 수동이다(E-4) |
| 아카이브 활용 (DB) | 보통 이하 | 검색은 단일 입력창, 스니펫 절단, 저장본 중복, 필터 없음(E-2, E-5). FTS 인덱스는 유지하지만 UI가 쓰지 않는다(M-5) |
| UI/UX | 좋음 | 테마 토큰화, 상태 칩, Esc 확인, 오버레이 버튼까지 정리됨 |
| 유지보수성 | 보통 | 코드 분할·타입 계약·테스트(90개 파일)는 좋다. AI 컨텍스트 문서 3벌이 서로 어긋나고(M-3), 일부 검증 스크립트가 CI 밖에 있다(M-1, M-2) |

**개발 방향 판단.** 최근 6개월 작업은 거의 전부 감사 후속(안정성·정합성)이었다. 핵심 경로는 이미 충분히 방어돼 있으므로, 다음 투자는 **"수집 → 알림 → 저장 → 다시 찾기"를 사람 개입 없이 잇는 것**이 프로젝트 목적(기록·검토용 자막 확보)에 가장 직접적으로 기여한다. 파이프라인 코어 의미론은 건드리지 않는 범위에서 모두 가능하다.

---

## 3. 기존 기능 보완점

### E-1. 트레이·최소화 상태에서 알림 키워드가 보이지 않음

- **분류:** 기존 기능 완성도 / 결함 성격
- **현재 상태 [코드 확인]:** `_check_keyword_alert`(`ui/main_window_impl/view_search.py:466`)는 `_show_toast`만 호출한다. `_show_toast`(`ui/main_window_impl/ui/theme_status.py:135`)는 `ToastWidget(self.centralWidget(), ...)`, 즉 메인 창의 자식 위젯을 만든다. 창이 트레이로 숨겨졌거나(`runtime_lifecycle_shutdown.py:276`의 `self.hide()`) 최소화된 상태에서는 알림이 사용자에게 보이지 않는다. 알림 기록도 남지 않는다.
- **개선 필요성:** README는 "헤드리스 + 백그라운드 장시간 수집"과 "알림 키워드 감지 시 토스트 알림"을 함께 내세운다. 키워드 알림이 가장 필요한 때가 창을 보지 않을 때인데, 바로 그때 동작하지 않는다.
- **구현 방향:**
  1. `_check_keyword_alert`에서 창이 보이지 않거나(`not self.isVisible()`) 최소화 상태(`self.isMinimized()`)이면 `self.tray_icon.showMessage(...)`를 추가로 호출한다. 이 API는 종료 흐름에서 이미 쓰고 있다.
  2. 창이 보이지만 비활성일 때는 `QApplication.alert(self)`로 작업 표시줄을 깜빡인다(Qt 내장, 새 의존성 없음).
  3. 같은 키워드가 연달아 터지는 경우를 막기 위해 키워드별 최소 간격(예: 30초) 쿨다운을 둔다. 트레이 풍선이 쌓이는 것을 막는다.
  4. 트레이 풍선을 클릭하면(`messageClicked`) `_show_from_tray()`로 창을 연다.
- **관련 파일:** `view_search.py`, `ui/theme_status.py`, `ui/tray.py`, `core/config_impl/app_config.py`(쿨다운 상수)
- **재사용성:** 높음. `tray_icon`, `_show_from_tray`, 알림 키워드 캐시가 모두 있다.
- **사용자 효과:** 백그라운드 수집 중 관심 안건이 나오면 바로 알 수 있다.
- **난이도:** Low · **유지보수 부담:** 낮음
- **위험·영향:** 트레이를 지원하지 않는 환경에서는 `QSystemTrayIcon.isSystemTrayAvailable()`로 확인한 뒤 건너뛴다. 파이프라인이나 저장 경로에는 영향이 없다.
- **ROI:** High · **우선순위:** **P0**
- **완료 기준·검증:** 창을 숨긴 상태에서 알림 키워드가 포함된 commit이 들어오면 `tray_icon.showMessage`가 한 번 호출된다(fake tray로 단위 테스트). 쿨다운 안에서 같은 키워드가 다시 나오면 호출되지 않는다. 창이 보이면 기존처럼 토스트만 뜬다.

### E-2. DB 검색 결과 정확도: 스니펫 절단과 저장본 중복

- **분류:** 기존 기능 완성도 / 사용성
- **현재 상태 [코드 확인]:**
  - `_format_db_search_item`(`database_dialogs_search.py:23-27`)은 `text[:100]`만 보여 준다. 일치 위치가 100자 뒤에 있으면 결과 줄에 검색어가 나타나지 않는다. 병합 상한이 300자(`ENTRY_MERGE_MAX_CHARS`)라 흔히 생길 수 있다.
  - 같은 세션을 다시 저장하면 `save_session`이 기존 행의 `is_latest_in_lineage`를 0으로 바꾸고 전체 자막이 담긴 새 세션 행을 INSERT한다(`core/database_impl/sessions.py:140-193`). 그런데 `search_subtitles`(`search_stats.py:13-76`)에는 계보 필터가 없다. 그래서 같은 발언이 저장 횟수만큼 결과에 반복된다.
- **구현 방향:**
  1. 스니펫은 대소문자를 무시한(`casefold`) 첫 일치 위치를 중심으로 앞뒤 약 40자를 자르고 `…`를 붙인다. 전체 텍스트는 항목 툴팁으로 보여 준다.
  2. `search_subtitles`에 `latest_only: bool = True` 인자를 **추가**하고(기존 시그니처 기본값 유지), `sess.is_latest_in_lineage = 1` 조건을 붙인다. `DatabaseProtocol`(`ui/main_window_common.py:153`)도 함께 갱신한다. 이전 저장본까지 보고 싶은 경우를 위해 E-5에서 토글을 노출한다.
- **관련 파일:** `database_dialogs_search.py`, `core/database_impl/search_stats.py`, `ui/main_window_common.py`
- **재사용성:** 높음. 인덱스 `idx_sessions_lineage_latest`가 이미 있다(`schema.py:85`).
- **사용자 효과:** 결과 목록만 보고 맥락을 판단할 수 있고, 중복 없이 훑어볼 수 있다.
- **난이도:** Low · **유지보수 부담:** 낮음
- **위험·영향:** 기본값을 `True`로 바꾸면 기존 테스트 중 저장본 여러 개를 검색하는 케이스의 기대 건수가 달라질 수 있다. 테스트를 확인하고 의도를 명시해야 한다. 데이터 변경은 없다.
- **ROI:** High · **우선순위:** **P1**
- **완료 기준·검증:** 300자 텍스트의 250번째 위치에 검색어가 있으면 표시 문자열에 검색어가 포함된다. 같은 lineage를 3번 저장한 뒤 검색하면 1건만 나오고, `latest_only=False`면 3건이 나온다(`tests/test_database_manager.py` 확장).

### E-3. 알림 키워드 적중 이력과 해당 자막으로 이동

- **분류:** 기능 연계 / 작업 흐름 간소화
- **현재 상태 [코드 확인]:** 알림은 일회성 토스트다(`view_search.py:473`). 여러 번 적중해도 어디서 나왔는지 다시 찾으려면 인라인 검색을 따로 돌려야 한다. DB 검색에는 이미 "결과로 이동"이 있고, 그 기반인 `_focus_loaded_session_result(entry_index, query)`(`view_render.py:259`)가 존재한다.
- **구현 방향:**
  1. `_publish_capture_commit`(`pipeline_state.py:51-79`)에서 알림이 발생하면 `(entry_id, keyword, timestamp)`를 세션 메모리의 상한 리스트(예: 최근 500건)에 기록한다. 판정은 기존 `_check_keyword_alert`가 하고, 반환값만 추가한다.
  2. 상태바에 `🔔 n` 칩을 두고, 클릭하면 적중 목록 다이얼로그를 연다. 항목을 고르면 `entry_id`로 현재 인덱스를 찾아 `_focus_loaded_session_result`를 호출한다.
  3. 이력은 세션 JSON이나 DB에 저장하지 **않는다**. 키워드는 언제든 다시 검색할 수 있으므로 저장 계약(lossless round-trip)을 늘릴 이유가 없다.
- **관련 파일:** `pipeline_state.py`, `view_search.py`, `view_render.py`, `ui/layout.py`(칩), `ui/main_window_types.py`(Host 계약)
- **재사용성:** 높음. focus·검색 렌더 경로를 그대로 쓴다.
- **사용자 효과:** 수집 후 "어디서 그 안건이 나왔지?"를 한 번의 클릭으로 해결한다. E-1과 합치면 "알림 → 창 열기 → 해당 발언"이 이어진다.
- **난이도:** Low~Medium · **유지보수 부담:** 낮음
- **위험·영향:** runtime archive로 flush된 엔트리는 `entry_id → index` 해석에 archive locator가 필요하다. `core/runtime_window.py`의 기존 순회 함수를 쓰거나, 못 찾으면 인라인 검색으로 대체한다. 세션 교체나 지우기 때는 이력을 초기화해야 한다.
- **ROI:** Medium · **우선순위:** **P2**
- **완료 기준·검증:** 알림 3건이 발생하면 칩에 3이 표시되고, 항목을 선택하면 해당 entry가 렌더 범위에 들어와 선택된다(archive flush 이후 엔트리 포함). 세션을 지우거나 불러오면 이력이 0이 된다.

### E-4. 수집 종료 시 세션 자동 저장 (옵션)

- **분류:** 작업 흐름 자동화 / 기능 연계 (수집 ↔ DB 아카이브)
- **현재 상태 [코드 확인]:** 세션 저장(`_save_session`, `persistence_exports_session.py:29`)은 항상 `QFileDialog`(`_choose_session_snapshot_path`, `persistence_session_save.py:80`)를 연다. DB에는 세션 저장을 거쳐서만 기록된다. 자동 백업과 runtime archive는 복구용이지 아카이브가 아니다. 그래서 사용자가 저장을 잊은 수집은 DB 검색·히스토리·통계에 나타나지 않는다.
- **구현 방향:**
  1. 보기 메뉴에 `수집 종료 시 세션 자동 저장` 체크 항목(QSettings `auto_save_session_on_stop`, 첫 배포는 기본 OFF)을 둔다.
  2. 수동 중지와 정상 `finished` 이후(`_reset_ui` 완료 시점)에 자막이 있고 `_session_dirty`이면, `Config.SESSION_DIR` 아래에 `_generate_smart_filename("json")`(`persistence_exports_text.py:138`) + `next_available_path`로 경로를 정한다. 그다음 `_start_async_session_snapshot_save(path, entries, runtime_root=..., runtime_manifest=...)`(`persistence_session_save.py:99`)를 대화상자 없이 호출한다. 저장 성공 토스트에는 경로를 표시한다.
  3. 앱 종료 중 중지(`for_app_exit=True`)에서는 자동 저장하지 않는다. 기존 dirty 프롬프트가 처리한다.
- **관련 파일:** `runtime_lifecycle_stop.py`, `ui/runtime_controls.py`, `persistence_session_save.py`, `ui/menus.py`, `runtime_state.py`
- **재사용성:** 매우 높음. 스냅샷 고정, 원자 저장, operation ID, DB 기록, revision 판정이 이미 비동기 저장 경로에 다 들어 있다.
- **사용자 효과:** 수집만 하면 DB에 쌓이고 나중에 통합 검색할 수 있다. N-1·N-2와 결합하면 무인 수집이 완결된다.
- **난이도:** Medium (종료 시점 순서와 중복 저장 방지 때문) · **유지보수 부담:** 낮음
- **위험·영향:** `sessions/` 용량이 늘어난다(장시간 세션은 수 MB). 기본 OFF로 시작하고, 저장 중에 다음 수집을 시작하는 경우는 기존 `_session_save_in_progress` 가드로 막는다. 종료 메시지 drain과 finalize가 끝난 **뒤에** 스냅샷을 잡아야 마지막 발언이 빠지지 않는다(2026-11-05 감사 후속 순서 유지).
- **ROI:** High · **우선순위:** **P1**
- **완료 기준·검증:** 옵션이 켜진 상태에서 fake worker로 수집 → 중지하면 대화상자 없이 `sessions/`에 JSON 1개와 DB 세션 1행이 생긴다. 같은 run에서는 한 번만 저장되고, revision이 바뀌지 않았으면 dirty가 해제된다. 옵션이 꺼져 있으면 기존과 동일하게 동작한다. `for_app_exit=True`에서는 자동 저장이 호출되지 않는다.

### E-5. DB 검색 조건 (위원회·기간·이전 저장본)

- **분류:** 사용성 / 기존 데이터 재활용
- **현재 상태 [코드 확인]:** 검색은 `QInputDialog.getText` 한 줄 입력이다(`database_dialogs_search.py:74`). `search_subtitles`에는 위원회와 날짜 조건이 없다. 인덱스 `idx_sessions_date`와 `idx_sessions_committee`는 이미 있다(`schema.py:77-84`). 결과 다이얼로그 안에서 다시 검색할 수도 없다.
- **구현 방향:** `search_subtitles`에 `committee_name`, `date_from`, `date_to` 선택 인자를 추가한다(additive, 기본 `None`). 입력은 작은 폼 다이얼로그(검색어 + 위원회 콤보 + 기간 + E-2의 "이전 저장본 포함" 체크)로 바꾼다. 위원회 목록은 `SELECT DISTINCT committee_name`으로 채우고, 결과 다이얼로그는 그대로 재사용한다.
- **관련 파일:** `core/database_impl/search_stats.py`, `database_dialogs_search.py`, `database_worker.py`(task 인자), `ui/main_window_common.py`
- **재사용성:** 높음. 페이지네이션, request token stale-drop, 결과 이동을 그대로 쓴다.
- **사용자 효과:** 여러 달 수집이 쌓였을 때 "법사위, 지난주, '특검'" 같은 검색이 가능해진다.
- **난이도:** Medium · **유지보수 부담:** 낮음~중간 (SQL 조건 조합 테스트)
- **위험·영향:** `created_at` 문자열 형식(ISO)에 의존해 비교하므로 형식을 테스트로 고정해야 한다. FTS 분기에도 같은 조건을 붙여야 한다.
- **ROI:** Medium · **우선순위:** **P2** (E-4로 DB 데이터가 쌓인 뒤 가치가 커진다)
- **완료 기준·검증:** 위원회와 기간 조합 각각에서 결과 건수가 기대값과 같다. 조건이 없으면 기존 결과와 동일하다. 빈 검색어는 기존처럼 `[]`를 반환한다.

### E-6. 발언자 전환 표시 (옵션)

- **분류:** 기존 데이터 재활용 / 출력 품질
- **현재 상태 [코드 확인]:** 파이프라인은 `speaker_changed`, `speaker_color`, `speaker_channel`을 기록하고 JSON·DB에 보존한다(`core/subtitle_pipeline_impl/entries.py:109-119`, `core/models.py`). 하지만 렌더와 모든 문서 export는 이 정보를 쓰지 않는다. `iter_display_rows`(`core/timestamp_blocks.py:87`)는 `(timestamp, text)`만 받고, 문단화는 v16.14.14에서 **의도적으로 화자와 무관**하게 설계됐다.
- **구현 방향:** 기본 동작은 바꾸지 않는다. 보기 옵션 `발언자 전환 시 새 문단`(기본 OFF)을 추가한다. 켜면 `iter_display_rows`가 `speaker_changed` 엔트리에서 블록을 새로 시작하고, 문서 export(TXT/DOCX/HWPX/RTF)는 문단 앞에 구분 기호(예: `▶`)를 붙인다. `DisplayLayout`에 필드 하나를 추가해 UI 스레드 스냅샷 계약을 유지한다.
- **관련 파일:** `core/timestamp_blocks.py`, `view_render.py`(`_build_render_chunk`), `persistence_exports_text.py`·`persistence_exports_documents.py`
- **재사용성:** 높음. 데이터는 이미 있다.
- **사용자 효과:** 질의·답변이 오가는 상임위 기록을 문서로 읽기 쉬워진다.
- **난이도:** Medium · **유지보수 부담:** 중간 (렌더 tail patch와 full render 경계, export 5종 회귀)
- **위험·영향 [추정]:** `speaker_changed`는 알려진 화자색 채널에서만 켜진다(`entry_policy.py`, parity M1-M4). 본회의 일반 자막(화자 분리 없음)에서는 효과가 없을 수 있다. **구현 전에 실사이트 세션 JSON에서 `speaker_changed` 비율을 먼저 측정**하고, 의미 있는 빈도일 때만 진행한다. 이름 식별은 범위 밖이다(§7).
- **ROI:** Medium (측정 결과에 좌우) · **우선순위:** **P2**
- **완료 기준·검증:** 옵션 OFF면 기존 `tests/test_timestamp_blocks.py`가 그대로 통과한다. ON이면 `speaker_changed` 엔트리마다 새 행이 시작되고, tail patch 이후에도 full render 결과와 같다.

---

## 4. 신규 기능 제안

### N-1. 방송 시작 대기 후 자동 수집

- **분류:** 신규 기능 / 작업 흐름 자동화
- **현재 상태 [코드 확인]:** 생중계가 아닌 위원회로 시작하면 `xcode_not_live`/`no_live`(`core/live_list.py:244-252`)나 "현재 중계 없음" 안내 뒤 수집이 끝나고 재시도하지 않는다(CLAUDE.md §4.3). 오전 10시 회의를 기록하려면 사용자가 그 시각에 자리에 있어야 한다. 생중계 목록 조회는 `LiveBroadcastDialog`(`ui/dialogs.py:95`) 안에 `QNetworkAccessManager`, 10초 timeout, stale reply 무시와 함께 묶여 있다.
- **구현 방향:**
  1. 다이얼로그의 fetch 로직을 재사용 가능한 `LiveListFetcher(QObject)`로 추출한다. 다이얼로그는 이를 사용하도록 바꾸고 동작은 유지한다.
  2. 시작 버튼 옆에 `⏳ 방송 대기` 동작을 둔다. 현재 URL의 `xcode`로 `Config.LIVE_BROADCAST_REFRESH_INTERVAL`(30초)마다 조회하고, `select_live_broadcast_row(target_xcode=...)`가 `ok`가 되면 `apply_live_broadcast_to_url` 뒤 기존 `_start()`를 호출한다. 순수 함수는 모두 그대로 재사용한다.
  3. 대기에 들어가기 전에 dirty 세션과 URL 정책 검증을 **미리** 통과시킨다. 자동 시작 시점에 모달 프롬프트가 뜨면 무인 동작이 막히기 때문이다. 대기 중에는 시작·URL 변경을 잠그고, 취소와 최대 대기 시간(예: 12시간)을 둔다. 상태바와 트레이 상태에 `대기 중 (위원회명, 마지막 확인 시각)`을 표시한다.
  4. 모호한 후보(`ambiguous_xcode`)면 자동 시작하지 않고 알림만 보낸다. 기존 "안전 우선 자동 선택" 정책을 유지한다.
- **관련 파일:** `ui/dialogs.py`, 새 모듈 `ui/main_window_impl/live_wait.py`(mixin), `ui/runtime_controls.py`, `core/live_list.py`(변경 없음), `subtitle_extractor.spec`(hidden import)
- **재사용성:** 높음. 선택 정책, URL 적용, 위원회 식별(`committee_catalog`), 시작 경로가 모두 있다.
- **사용자 효과:** 회의 시작 전에 걸어 두고 자리를 비울 수 있다. 기자·연구자 사용 시나리오의 핵심 불편을 해소한다.
- **난이도:** Medium~High · **유지보수 부담:** 중간 (새 상태 머신 하나, 타이머 수명)
- **위험·영향:** 30초 폴링은 기존 다이얼로그와 같은 부하라 사이트 부담은 늘지 않는다. 대기 상태와 수집 상태가 섞이지 않도록 `_apply_capture_controls_state`에 대기 상태를 명시적으로 추가해야 한다. 종료 진단(`shutdown_diagnostic`)에도 대기 타이머를 포함한다.
- **ROI:** High · **우선순위:** **P2** (Phase 3의 핵심)
- **완료 기준·검증:** fake fetcher가 `no_live → no_live → live`를 돌려주면 `_start`가 정확히 한 번 호출된다. dirty 세션이면 대기 진입이 거부된다. 취소하면 타이머와 active reply가 정리된다. 모호한 후보면 시작하지 않는다. 대기 중 앱을 종료해도 늦은 응답이 무시된다.

### N-2. 방송 종료 감지와 자동 중지

- **분류:** 신규 기능 / 작업 흐름 자동화
- **현재 상태 [코드 확인]:** 수집 중 방송 종료를 감지하는 로직이 없다. `xstat`는 시작 시점 선택(`capture_live.py:168`)과 목록 표시(`dialogs.py:336-362`)에서만 쓴다. 회의가 끝나도 Chrome과 worker가 사용자가 중지할 때까지 계속 돈다.
- **구현 방향:** 수집 중 N-1의 `LiveListFetcher`로 같은 주기에 현재 `xcgcd`의 `xstat`를 확인한다. **연속 K회(예: 3회, 약 90초)** 생중계가 아니면 "방송 종료 감지" 알림(E-1 경로)을 띄운다. 옵션 `방송 종료 시 자동 중지`(기본 OFF)가 켜져 있으면 유예 시간(예: 10분) 뒤 `_stop()`을 호출하고, E-4가 켜져 있으면 저장까지 이어진다. 유예 중에 `xstat`가 다시 1이 되면 취소한다.
- **관련 파일:** N-1과 동일 + `runtime_lifecycle_stop.py`, `core/models.py`(`CaptureQualityState`에 `broadcast_end_detections` 카운터 선택)
- **재사용성:** 높음 (N-1 fetcher, 기존 `_stop`, E-4)
- **사용자 효과:** 무인 수집이 "대기 → 수집 → 종료 → 저장"으로 완결된다. 밤새 Chrome이 켜져 있는 일도 없어진다.
- **난이도:** Medium · **유지보수 부담:** 중간
- **위험·영향 [추정]:** 정회(휴회) 중에 `xstat`가 어떻게 바뀌는지, 같은 `xcgcd`로 재개되는지는 코드로 확인할 수 없다. 오탐이 나면 기록이 잘린다. 그래서 (1) 기본 OFF, (2) 연속 판정과 긴 유예, (3) 구현 전에 실사이트 정회 사례에서 `live_list.asp` 응답을 기록하는 관찰 단계를 거친다. 이 관찰은 기존 `scripts/check_live_list_drift.py`를 확장하면 된다.
- **ROI:** Medium~High · **우선순위:** **P2** (N-1 다음)
- **완료 기준·검증:** fake 응답 `live×n → off×3`이면 알림 1회, 옵션 ON이면 유예 뒤 `_stop` 1회. `off×2 → live`면 아무 일도 없다. 유예 중 복귀하면 취소된다. 수동 중지 후에는 감시 타이머가 정리된다.

### N-3. CSV 내보내기

- **분류:** 신규 기능 (작음) / 활용 범위 확대
- **현재 상태 [코드 확인]:** 데스크톱은 TXT/SRT/VTT/DOCX/HWPX/HWP/RTF/JSON을 지원한다. Chrome 확장은 CSV와 MD를 지원한다(`docs/CHROME_EXTENSION_PARITY.md:21`). 연구·시민단체(README 활용 사례)가 표 계산이나 분석 도구로 옮기려면 지금은 JSON을 직접 가공해야 한다.
- **구현 방향:** `파일 → CSV 저장`을 추가한다. 열은 `entry_id, start_time(ISO), end_time, text, speaker_changed, speaker_channel`. archived segment와 active tail iterator를 그대로 스트리밍하고(기존 TXT export 경로), `csv` 표준 모듈과 `utf-8-sig`(Excel 호환, 기존 TXT 예외 정책과 동일)로 원자 저장한다. 수식 주입을 막기 위해 `= + - @`로 시작하는 셀에는 `'`를 붙인다. 문단화(`DisplayLayout`)는 적용하지 않는다. CSV는 원자료 형식이다.
- **관련 파일:** `persistence_exports_text.py`, `persistence_exports_dispatch.py`, `core/export_text.py`, `ui/menus.py`
- **재사용성:** 높음
- **사용자 효과:** 수집 결과를 Excel이나 분석 도구로 바로 가져갈 수 있다.
- **난이도:** Low · **유지보수 부담:** 낮음
- **위험·영향:** 새 형식이 하나 늘어 export 회귀 매트릭스가 커진다. 동작 위험은 거의 없다.
- **ROI:** Medium · **우선순위:** **P2**
- **완료 기준·검증:** 한글, 쉼표, 개행, 따옴표, `=`로 시작하는 텍스트가 섞인 세션을 `csv.reader`로 다시 읽으면 원본과 일치한다(수식 방어 접두 제외). runtime archive 세션에서도 엔트리 수가 같다. 저장 중 중복 실행 가드가 동작한다.

---

## 5. 유지보수·운영 개선

### M-1. 사이트 계약 드리프트 정기 점검 (CI schedule)

- **분류:** 안정성 / 유지보수
- **현재 상태 [코드 확인]:** `scripts/check_live_list_drift.py`와 `RUN_LIVE_SMOKE=1` live contract smoke는 있지만, `.github/workflows/`(ci.yml, release.yml)에 `schedule`이 없다. 사이트가 바뀌면 사용자가 먼저 알게 된다. 이 프로젝트에서 가장 잦은 외부 변경 요인(xcode 99→97, 위원회 개명, DNS 변경)이 모두 이 범주였다.
- **구현 방향:** 주 1회(평일 오전 KST) `workflow_dispatch` + `schedule` 워크플로를 추가한다. `check_live_list_drift.py --fail-on-drift --fail-on-name-drift`와 live contract smoke를 실행하고, 실패하면 이슈를 생성하거나 실패 알림을 받는다.
- **관련 파일:** `.github/workflows/`(신규 `site-drift.yml`), `scripts/check_live_list_drift.py`
- **재사용성:** 매우 높음 (스크립트 완비)
- **효과:** 사이트 변경을 사용자 신고보다 먼저 감지한다.
- **난이도:** Low · **유지보수 부담:** 낮음
- **위험 [추정]:** GitHub hosted runner(해외 IP)에서 `assembly.webcast.go.kr`에 접근할 수 있는지 확인되지 않았다. 차단되면 self-hosted runner나 로컬 작업 스케줄러로 대체해야 한다. 첫 수동 실행으로 확인한다.
- **ROI:** High · **우선순위:** **P1**
- **완료 기준·검증:** 수동 실행이 성공하고 drift 보고 JSON이 artifact로 남는다. 의도적으로 기대 xcode를 바꾼 브랜치에서는 실패한다.

### M-2. 파이프라인 타이밍 게이트의 CI 편입

- **분류:** 성능 회귀 방지
- **현재 상태 [코드 확인]:** `docs/STRUCTURE_PERF_AUDIT.md` §8은 "`measure_pipeline_timing.py --check`를 CI에서 계속 실행한다"고 권고한다. 그러나 `ci.yml`에도 `tests/`에도 이 스크립트를 실행하는 곳이 없다. 이 게이트는 첫 commit 2.2초 이내(`FIRST_COMMIT_BUDGET_MS`)와 reset 경계 발언 보존이라는 **의미론** 조건을 검사하므로, fallback commit 게이트 회귀를 잡는 데 직접 쓸모가 있다.
- **구현 방향:** ci.yml 주 job에 `python scripts/measure_pipeline_timing.py --check --output timing.json` 단계를 추가하고 결과를 artifact로 올린다. 벽시계 노이즈가 문제가 되면 합성 시계 기반 항목만 게이트로 쓰고 실측값은 기록만 한다.
- **관련 파일:** `.github/workflows/ci.yml`, `scripts/measure_pipeline_timing.py`
- **난이도:** Low · **유지보수 부담:** 낮음
- **위험:** CI 러너 성능 편차로 불안정해질 수 있다. 첫 2주는 `continue-on-error`로 관찰한 뒤 강제로 바꾼다.
- **ROI:** Medium · **우선순위:** **P1**
- **완료 기준·검증:** CI에서 `ok: true`가 나오고, fallback 최대 대기 상수를 일부러 늘린 브랜치에서는 실패한다.

### M-3. AI 컨텍스트 문서 단일화와 변경 이력 분리

- **분류:** 유지보수성
- **현재 상태 [코드 확인]:** `CLAUDE.md`(904줄), `AGENTS.md`(842줄), `GEMINI.md`(840줄)가 거의 같은 내용을 따로 유지한다. 이미 어긋나 있다.
  - 2026-11-05/07/08 감사 후속 단락은 `CLAUDE.md`에만 있다(`AGENTS.md`·`GEMINI.md`에는 0건).
  - `GEMINI.md`는 섹션 번호가 8.6 → 8.5 순서로 뒤바뀌어 있다.
  - 최근 30개 커밋에서 세 파일이 30회 수정됐다. AGENTS.md §4.5 체크리스트는 매 변경마다 4개 문서를 함께 고치도록 요구한다.
- **구현 방향:** `AGENTS.md`를 단일 원본으로 삼는다(규칙·구조·불변 계약만, 약 300줄 목표). `CLAUDE.md`와 `GEMINI.md`는 "AGENTS.md를 읽어라" + 에이전트별 차이(Spec Kit 블록 등)만 두는 얇은 포인터로 바꾼다. 버전별 변경 메모(§6, 약 500줄)는 `CHANGELOG.md`로 옮기고, README 변경 이력과 통합하거나 링크한다. `Config.VERSION`의 원천(README 첫 줄)은 유지한다.
- **관련 파일:** `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `README.md`, 신규 `CHANGELOG.md`, `tests/test_encoding_hygiene.py`(핵심 한글 문자열 검사가 문서 내용에 의존하는지 확인)
- **난이도:** Low · **유지보수 부담:** 이후 크게 감소
- **위험:** 문서 내용을 검사하는 테스트가 있으면 함께 조정해야 한다. 에이전트 도구별 자동 로드 규칙(CLAUDE.md 자동 로드 등)은 포인터 파일로 충족된다.
- **ROI:** High · **우선순위:** **P1**
- **완료 기준·검증:** 세 파일의 규칙 본문 중복이 없다. 전체 pytest가 green이다. 버전 변경 시 수정해야 하는 파일 수가 README + CHANGELOG + AGENTS 3개 이하가 된다.

### M-4. FTS 인덱스와 실제 검색 경로의 불일치 정리

- **분류:** 성능 / 유지보수
- **현재 상태 [코드 확인]:** FTS5 테이블(`core/database_impl/fts.py:17`, 기본 `unicode61` 토크나이저)과 트리거를 매 시작 시 보장하고 조건부 rebuild까지 수행한다. 하지만 UI 검색은 두 곳 모두 `syntax="literal"`(`database_dialogs_search.py:89, 185`), 즉 `LIKE '%q%'` 전체 스캔이다. 결과적으로 쓰기마다 FTS 유지 비용을 내면서 읽기에서는 이득이 없다. 한국어 부분 일치에 `unicode61` 토큰이 맞지 않아 literal을 택한 것은 합리적이다.
- **구현 방향 (측정 후 결정):** 실사용 DB 크기에서 literal 검색 지연을 먼저 측정한다. 체감 문제가 있으면 `tokenize='trigram'` FTS 테이블로 바꿔 3자 이상 literal 검색을 인덱스로 처리하고, 2자 이하(예: "법안")는 기존 LIKE로 둔다. 문제가 없으면 현 상태를 유지하되, FTS가 "향후 확장용으로 유지되지만 UI 검색에는 쓰지 않는다"는 사실을 문서에 명시한다.
- **관련 파일:** `core/database_impl/fts.py`, `search_stats.py`, `schema.py`(migration)
- **난이도:** Medium · **유지보수 부담:** 중간 (FTS 마이그레이션·rebuild)
- **위험:** trigram은 인덱스 크기가 텍스트의 수 배다. 기존 DB 마이그레이션(additive)과 degraded mode(FTS 불가) 경로를 유지해야 한다. 이 환경의 SQLite는 3.53이지만 사용자 Python 번들 버전은 3.34 이상인지 확인해야 한다.
- **ROI:** Low (현재) → Medium (E-4로 DB가 커진 뒤) · **우선순위:** **P3**
- **완료 기준·검증:** 측정 보고(DB 크기별 검색 ms)를 남긴다. 전환한다면 literal 검색 결과 집합이 전환 전후로 동일하다는 회귀를 둔다.

### 기존 감사 잔여 과제 인계 (신규 제안 아님)

다음은 기존 감사가 이미 기록한 후속 과제다. 이 문서는 우선순위만 매긴다.

| 과제 | 출처 | 권장 우선순위 |
|---|---|---|
| 다행 배치 baseline 재압축 amortize (ISSUE-S01) | `docs/STRUCTURE_PERF_AUDIT.md` §4 | P3. ARM64 폴백 최악 ~70ms/틱으로 예산 안이다. 코어 의미론 변경이라 parity 벡터를 동반해야 한다 |
| ui/ 파사드 `__all__` 확립 | 같은 문서 §5 | P3 |
| x64 Rust 활성 단가 측정 CI화 | 같은 문서 §7 | P3 (M-2와 같은 워크플로에 붙이면 저렴하다) |

---

## 6. 구현 가치·우선순위 비교표

| ID | 제안 | 분류 | 난이도 | 유지보수 부담 | ROI | 우선순위 | 근거 수준 |
|---|---|---|---|---|---|---|---|
| E-1 | 트레이·최소화 시 알림 표시 | 기능 결함 보완 | Low | 낮음 | High | **P0** | 코드 확인 |
| E-2 | DB 검색 스니펫·저장본 중복 | 사용성 | Low | 낮음 | High | **P1** | 코드 확인 |
| E-4 | 종료 시 세션 자동 저장 | 자동화·연계 | Medium | 낮음 | High | **P1** | 코드 확인 |
| M-1 | 사이트 드리프트 정기 점검 | 운영 안정성 | Low | 낮음 | High | **P1** | 코드 확인 + 접근성 추정 |
| M-2 | 타이밍 게이트 CI 편입 | 회귀 방지 | Low | 낮음 | Medium | **P1** | 코드 확인 |
| M-3 | AI 문서 단일화·CHANGELOG | 유지보수 | Low | 감소 | High | **P1** | 코드 확인 |
| E-3 | 알림 적중 이력·이동 | 연계 | Low~Med | 낮음 | Medium | P2 | 코드 확인 |
| E-5 | DB 검색 조건 | 사용성 | Medium | 낮음~중간 | Medium | P2 | 코드 확인 |
| E-6 | 발언자 전환 표시 | 데이터 재활용 | Medium | 중간 | Medium(측정 의존) | P2 | 코드 확인 + 빈도 추정 |
| N-1 | 방송 시작 대기 자동 수집 | 신규·자동화 | Med~High | 중간 | High | P2 | 코드 확인 |
| N-2 | 방송 종료 감지·자동 중지 | 신규·자동화 | Medium | 중간 | Med~High | P2 | 사이트 동작 추정 |
| N-3 | CSV 내보내기 | 신규(작음) | Low | 낮음 | Medium | P2 | 코드 확인 |
| M-4 | FTS·검색 경로 정리 | 성능 | Medium | 중간 | Low→Medium | P3 | 코드 확인 + 측정 필요 |

---

## 7. 단계별 로드맵

### Phase 1: 적은 비용으로 효과가 큰 개선 (약 1~2주)

1. **E-1** 트레이·최소화 알림. 다른 작업과 독립적이고 바로 체감된다.
2. **E-2** DB 검색 스니펫과 `latest_only`.
3. **M-3** 문서 단일화. 이후 모든 작업의 문서 갱신 비용을 줄이므로 먼저 하는 편이 낫다.
4. **M-1, M-2** CI 워크플로 두 개. M-1은 첫 수동 실행으로 러너 접근성부터 확인한다.

**완료 판단:** 전체 pytest와 pyright 0 errors, 신규 회귀 테스트 통과, 수동 확인(트레이 풍선 표시, DB 검색 결과 줄에 검색어 표시).

### Phase 2: 기존 기능의 완성도·사용성 (약 2~3주)

1. **E-4** 종료 시 자동 저장 (기본 OFF로 배포, 피드백 뒤 기본값 재검토)
2. **E-3** 알림 적중 이력
3. **E-5** DB 검색 조건
4. **N-3** CSV 내보내기

**완료 판단:** fake worker 기반 "수집 → 중지 → 자동 저장 → DB 검색 조건 조회" 통합 테스트 1건이 전 과정을 통과한다.

### Phase 3: 실질 가치가 높은 신규 기능 (약 3~4주, 실사이트 관찰 포함)

1. **사전 관찰:** 실제 회의 시작·정회·종료 시점의 `live_list.asp` 응답을 기록한다(`check_live_list_drift.py` 확장). N-2 판정 규칙과 E-6 진행 여부를 이 데이터로 정한다.
2. **N-1** 방송 시작 대기 (`LiveListFetcher` 추출 포함)
3. **N-2** 방송 종료 감지 (기본 OFF, 연속 판정 + 유예)
4. **E-6** 발언자 전환 표시 (관찰 데이터에서 `speaker_changed` 빈도가 의미 있을 때만)

**완료 판단:** fake fetcher 시나리오 테스트와 함께, 실사이트에서 "대기 → 자동 시작 → 종료 감지 → 자동 저장" 1회 이상을 수동으로 검증해 `PROJECT_AUDIT.md` 후속 기록에 남긴다.

### Phase 4: 장기 고도화

- **M-4** FTS trigram 전환 여부 결정 (E-4 이후 DB 크기 측정 결과 기준)
- 기존 감사 인계 과제(ISSUE-S01 amortize, ui/ `__all__`, x64 단가 측정)
- DB가 커진 뒤 사용자 요구가 확인되면, 보류한 "DB 용량 관리"(§8)를 재검토

---

## 8. 보류하거나 구현하지 않는 것이 적절한 제안

| 제안 | 판단 | 이유 |
|---|---|---|
| 발언자 **이름** 식별, AI 요약·분류 (LLM 연동) | 구현하지 않음 | 원본 DOM에는 화자색만 있고 이름이 없다. 새 외부 의존성과 비용이 생기고, README의 중립성 원칙("평가나 분석을 제공하지 않습니다")과 충돌한다 |
| 공식 회의록 자동 연동·대조 | 보류 | 별도 사이트·형식 계약이 늘어난다. 공개 시점이 수일 뒤라 실시간 수집 목적과 거리가 있다 |
| 한 창에서 여러 위원회 동시 수집 | 구현하지 않음 | 다중 인스턴스와 archive 소유권(`owner.json` lease)이 이미 지원된다. 단일 창 다중 run은 큐·archive·UI 상태를 모두 복수화해야 해서 복잡도 대비 이득이 작다 |
| 수집 중 수동 북마크(별도 필드) | 보류 | `SubtitleEntry` 필드를 추가하면 JSON·runtime·DB·parity 전 계약의 lossless round-trip을 늘려야 한다. 주요 수요는 E-3(알림 적중 이력)으로 먼저 충족하고 반응을 본다 |
| Markdown 내보내기 | 보류 | TXT와 차이가 작다. CSV(N-3)만 원자료 형식으로서 가치가 분명하다 |
| 다국어(i18n) | 구현하지 않음 | 대상 사이트와 자막이 한국어 전용이고 사용자층도 국내다 |
| 통합 설정 다이얼로그 | 보류 | 메뉴 기반 설정이 이미 동작한다(AGENTS.md §10에서 완료 처리). 새 옵션(E-4, N-2, E-6)이 3개 이상 쌓이면 "자동화" 하위 메뉴로 묶는 정도면 충분하다 |
| DB 암호화·보존 기간·일괄 삭제 | 보류 (기존 결정 유지) | 2026-08-11 감사에서 범위 밖으로 명시했다. E-4 이후 DB 증가를 측정해 실제 문제가 될 때 재검토한다 |
| ARM64용 Rust `.pyd` 빌드 | 보류 | 폴백이 정확하고 성능 예산 안이다(STRUCTURE_PERF_AUDIT). 빌드·검증 매트릭스만 늘어난다 |
| macOS/Linux 정식 지원 | 보류 | HWP/COM과 Windows 업데이트 helper 등 핵심 경로가 Windows 전용이다. 크로스플랫폼 수요는 Chrome 확장이 담당한다 |
| 자막 파이프라인 suffix 코어 변경 | 구현하지 않음 | `PIPELINE_LOCK.md`로 고정되어 있다. 이 문서의 어떤 제안도 코어 의미론 변경을 요구하지 않는다 |

---

## 9. 최우선 권장 작업 (상세)

**1) E-1 트레이·최소화 상태 알림 (P0, Low)**
`_check_keyword_alert`에 창 가시성 분기, `tray_icon.showMessage`, 키워드별 쿨다운을 추가한다. 테스트는 fake tray 객체로 "숨김 → 호출 1회, 쿨다운 → 0회, 표시 → 토스트만"을 확인한다. 반나절~1일 규모다.

**2) E-2 DB 검색 정확도 (P1, Low)**
`_format_db_search_item`을 일치 위치 중심 스니펫 + 툴팁으로 바꾸고, `search_subtitles(latest_only=True)`를 추가한다. 테스트는 "300자 중 250번째 일치가 보인다"와 "3회 저장해도 1건"이다. 1일 규모다.

**3) E-4 종료 시 세션 자동 저장 (P1, Medium)**
기존 `_start_async_session_snapshot_save`를 대화상자 없이 호출하는 옵션이다. 종료 drain과 finalize 뒤 스냅샷을 잡는 순서를 지키고, run당 1회, `for_app_exit` 제외를 테스트로 고정한다. 2~3일 규모다. 이 작업이 들어가야 DB 검색(E-2, E-5)과 이후 무인 수집(N-1, N-2)의 가치가 실제로 생긴다.

세 작업 모두 파이프라인 코어, 큐 sequence 계약, 저장 포맷을 변경하지 않는다. 신규 기능 체크리스트(AGENTS.md §4.5)의 원자 저장, operation ID, control 큐 규칙을 그대로 따른다.
