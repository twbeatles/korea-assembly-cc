# 국회 의사중계 자막 추출기 — Claude Code 안내

이 파일은 포인터다. 규칙·구조·불변 계약의 단일 원본은 [`AGENTS.md`](AGENTS.md)이며,
버전별 변경 메모는 [`CHANGELOG.md`](CHANGELOG.md), 버전 원천은 `README.md` 첫 줄이다.
작업 전 `AGENTS.md`를 먼저 읽어라. 문서와 코드가 충돌하면 코드가 기준이다.

버전 표기: 이 파일에 버전을 적지 않는다. 현재 버전은 `README.md` 첫 줄(`Config.VERSION` 원천)과 `AGENTS.md` 항목 6을 본다.

## Claude Code 고유 메모

- 이 저장소에 Spec Kit 설정이 있으면 그 블록 규칙을 `AGENTS.md` §4 신규 기능 체크리스트보다 우선 적용한다.
  충돌 시 `AGENTS.md` 공통 작업 규칙 4항(코드 근거 우선)에 따라 불일치를 기록한다.
- `muse.workflow` 확정 전사(plain) 요청이 오면 인라인 `script` 실행보다 저장된 워크플로를 우선한다.
