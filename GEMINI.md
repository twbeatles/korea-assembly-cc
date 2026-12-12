# 국회 의사중계 자막 추출기 — Gemini 안내

이 파일은 포인터다. 규칙·구조·불변 계약의 단일 원본은 [`AGENTS.md`](AGENTS.md)이며,
버전별 변경 메모는 [`CHANGELOG.md`](CHANGELOG.md), 버전 원천은 `README.md` 첫 줄이다.
작업 전 `AGENTS.md`를 먼저 읽어라. 문서와 코드가 충돌하면 코드가 기준이다.

버전 표기: 이 파일에 버전을 적지 않는다. 현재 버전은 `README.md` 첫 줄(`Config.VERSION` 원천)과 `AGENTS.md` 항목 6을 본다.

## Gemini 고유 메모

- 긴 컨텍스트 재확인 시 `AGENTS.md` §5(파일 구조)·§4(핵심 규칙)부터 다시 읽고, §6 변경 요약은 최신 항목만 확인한다.
- 전체 테스트가 무거우면 `AGENTS.md` §4.5의 영역별 회귀 파일부터 실행한다.
